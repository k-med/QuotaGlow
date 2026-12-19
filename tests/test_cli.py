"""Real executable and installer tests with a disposable, offline home."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from quotaglow import bars, feeds, providers, sources
from quotaglow.dashboard import dashboard

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "bin/quotaglow"
MARKER = "discard-this-field"


class Commands(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = {"HOME": temp.name, "PATH": os.environ["PATH"], "LANG": "C.UTF-8"}

    def call(self, *args, data=None, command=(BIN,), code=0):
        proc = subprocess.run(
            [*command, *args],
            input=data,
            text=True,
            capture_output=True,
            env=self.env,
            cwd=self.home,
            timeout=10,
        )
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertNotIn(MARKER, proc.stdout + proc.stderr)
        return proc.stdout

    def test_dashboard_requires_explicit_providers(self):
        self.call("dashboard", code=2)
        self.call("dashboard", "../other", code=2)
        self.call("show", "codex", "--demo", "--refresh", code=2)
        text = self.call("dashboard", "--demo")
        self.assertNotIn("\x1b", text)
        self.assertIn("Synthetic data", text)
        self.assertIn("Copilot", text)
        self.assertIn("Claude Code", text)
        self.assertFalse(list(self.home.iterdir()))

    def test_demo_never_reads_live_sources(self):
        with (
            patch.object(sources, "_native", side_effect=AssertionError),
            patch.object(providers, "read", side_effect=AssertionError),
            patch.object(feeds, "read", side_effect=AssertionError),
        ):
            for name in sources.NAMES:
                entry = sources.read(name, demo=True)
                for fmt in bars.FORMATS:
                    self.assertTrue(bars.render(entry, fmt))
                self.assertIn("reset in", dashboard([entry], True, True, 40))
                self.assertIn("\x1b[", dashboard([entry], True, True, 90))

    def test_redacts_native_and_limits_key_inheritance(self):
        row = {"label": MARKER, "reset": MARKER, "remaining": 72}
        output = {"plan": MARKER, "bar": {"available": True, "windows": [row]}}
        child = subprocess.CompletedProcess([], 0, stdout=json.dumps(output))
        with (
            patch.dict("os.environ", {"QUOTAGLOW_ZAI_API_KEY": MARKER}),
            patch("subprocess.run", return_value=child) as run,
        ):
            entry = sources.read("google", refresh=True)
        self.assertIn("--refresh", run.call_args.args[0])
        self.assertNotIn("QUOTAGLOW_ZAI_API_KEY", run.call_args.kwargs["env"])
        self.assertEqual(entry["windows"][0]["remaining"], 72)
        self.assertNotIn(MARKER, json.dumps(entry))

    def test_empty_then_saved_mode(self):
        self.assertIn("—", self.call("show", "claude"))
        self.assertEqual(self.call("cycle", "claude").strip(), "dual")
        event = {"workspace": MARKER, "rate_limits": {"five_hour": {"used_percentage": 61}}}
        self.assertEqual(self.call("ingest", "claude", data=json.dumps(event)), "")
        self.assertIn("5h 39%", self.call("show", "claude"))
        self.assertEqual(self.call("cycle", "claude", "--reverse").strip(), "compact")
        self.assertEqual(self.call("show", "claude").strip(), "Claude Code 39%")
        self.assertEqual(self.call("cycle", "claude", "--reverse").strip(), "risk")
        self.assertIn("OK", self.call("show", "claude"))
        self.assertIn("43%", self.call("show", "claude", "--demo"))

    def test_custom_ingest_ignores_arbitrary_text(self):
        rows = [
            {"minutes": 300, "remaining": 58.5, "label": MARKER},
            {"minutes": 10080, "remaining": 12},
        ]
        self.call("ingest", "custom", data=json.dumps({"windows": rows}))
        for invalid in (
            [],
            [rows[0]] * 2,
            [{"minutes": 60, "remaining": True}],
            [{"minutes": 60, "remaining": -1}],
            [1],
        ):
            self.call("ingest", "custom", data=json.dumps({"windows": invalid}), code=1)
        self.call("ingest", "custom", data=MARKER, code=1)
        output = json.loads(self.call("show", "custom", "--format", "json"))
        self.assertEqual(output["percentage"], 12)
        self.assertEqual(output["class"], "low")
        self.assertEqual(output["windows"][0], {"label": "5h", "remaining": 59, "reset": ""})
        cache = self.home / ".cache/quotaglow/custom.json"
        self.assertEqual(cache.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(MARKER, cache.read_text())

    def test_copilot_budget(self):
        now = datetime.now(UTC)
        item = {
            "product": "Copilot AI Credits",
            "unitType": "ai-credits",
            "grossQuantity": 125,
            "model": MARKER,
        }
        report = {
            "user": MARKER,
            "timePeriod": {"year": now.year, "month": now.month},
            "usageItems": [item, item],
        }
        self.call("ingest", "copilot", data=json.dumps(report), code=2)
        self.call("ingest", "copilot", "--budget", "1000", data=json.dumps(report))
        output = self.call("show", "copilot", "--format", "json")
        self.assertEqual(json.loads(output)["percentage"], 75)
        cache = (self.home / ".cache/quotaglow/copilot.json").read_text()
        self.assertNotIn(MARKER, cache)
        self.assertNotIn("grossQuantity", cache)
        self.call("ingest", "copilot", "--budget", "nan", data=json.dumps(report), code=1)
        self.call("ingest", "copilot", "--budget", "200", data=json.dumps(report))
        exhausted = json.loads(self.call("show", "copilot", "--format", "json"))
        self.assertFalse(exhausted["blocked"])
        self.assertEqual(exhausted["class"], "critical")
        report["timePeriod"]["day"] = 8
        self.call("ingest", "copilot", "--budget", "1000", data=json.dumps(report), code=1)

    def test_cache_expiry_and_rollover(self):
        event = b'{"windows":[{"minutes": 60, "remaining": 19}]}'
        stamp = datetime(2026, 1, 31, 23, tzinfo=UTC).timestamp()
        report = b'{"timePeriod":{"year":2026,"month":1},"usageItems":[]}'
        with patch.dict(os.environ, self.env, clear=True), patch("time.time") as clock:
            clock.return_value = stamp
            self.assertTrue(feeds.ingest("custom", BytesIO(event)))
            self.assertTrue(feeds.ingest("copilot", BytesIO(report), 0.69))
            self.assertEqual(feeds.read("copilot")["windows"][0]["remaining"], 100)
            clock.return_value += 901
            self.assertTrue(feeds.read("custom")["stale"])
            clock.return_value += 3600
            self.assertFalse(feeds.read("copilot")["available"])
            self.assertFalse(feeds.ingest("copilot", BytesIO(report), 1000))

    def test_install_update_remove(self):
        installer = (sys.executable, ROOT / "install.py")
        command = self.home / ".local/bin/quotaglow"
        root = self.home / ".local/share/quotaglow"
        self.call(command=installer)
        self.assertFalse(root.exists())
        for _ in range(2):
            self.call("--apply", command=installer)
            self.assertEqual(
                self.call("show", "codex", "--demo", command=(command,)).strip(), "Codex 61%"
            )
            self.assertEqual(len(list(root.glob("plugins/*/plugin.toml"))), 4)
            self.assertEqual(len(list(root.glob("plugins/*/graphs.luau"))), 3)
            for provider in ("codex", "google", "grok"):
                helper = root / f"bin/noctalia-{provider}-usage"
                reading = self.call("--no-refresh", "--graphs", command=(helper,))
                self.assertEqual(json.loads(reading)["quota_graphs"], [])
        self.assertFalse((self.home / ".config").exists())
        self.call("--uninstall", "--apply", command=installer)
        self.assertFalse(root.exists())
        self.assertFalse(command.is_symlink())

    def test_installer_preserves_unrelated_files(self):
        installer = (sys.executable, ROOT / "install.py")
        command = self.home / ".local/bin/quotaglow"
        command.parent.mkdir(parents=True)
        command.write_text(MARKER)
        self.call("--apply", command=installer, code=1)
        self.assertEqual(command.read_text(), MARKER)
        command.unlink()
        self.call("--apply", command=installer)
        extra = self.home / ".local/share/quotaglow/local"
        extra.write_text(MARKER)
        self.call("--apply", command=installer, code=1)
        self.call("--apply", "--uninstall", command=installer, code=1)
        self.assertTrue(extra.exists())
