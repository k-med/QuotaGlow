"""Offline integration tests for the three native collectors and their widgets."""

import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = {"codex": "codex", "google": "agy", "grok": "grok"}

# Only the supported read operations are implemented. Unknown calls fail.
FAKE_CLI = """
import json
import os
import sys
from pathlib import Path

assert "QUOTAGLOW_OPENROUTER_API_KEY" not in os.environ
assert "QUOTAGLOW_ZAI_API_KEY" not in os.environ
assert Path.cwd().parent.name == "quotaglow"
assert Path(os.environ["PWD"]) == Path.cwd()
assert Path(os.environ["XDG_CACHE_HOME"]).is_absolute()

marker = "never-store-this"
if "--help" in sys.argv:
    print("  agent   Grok")
    print("  app-server  Codex")
    print("  usage   Antigravity")
elif sys.argv[1:] == ["usage", "--json"]:
    command = "usage"
    data = {
        "usage": {"upgrade_uri": "https://example.invalid/" + marker, "groups": [{"name": "Gemini", "buckets": [
            {"window": "5h", "remaining_fraction": 0.75}
        ]}]},
    }[command]
    data["email"] = marker
    print(json.dumps({"status": "SUCCESS", "command": {"data": data}}))
else:
    responses = {
        "initialize": {},
        "account/rateLimits/read": {"rateLimits": {"primary": {
            "usedPercent": 25, "windowDurationMins": 300
        }}},
        "account/usage/read": {"summary": {"lifetimeTokens": 42}},
        "_x.ai/billing": {"config": {"creditUsagePercent": 25}},
        "_x.ai/auto-topup-rule": {},
    }
    for line in sys.stdin:
        request = json.loads(line)
        if request["method"] == "initialized":
            continue
        result = dict(responses[request["method"]], email=marker, accountId=marker)
        print(json.dumps({"id": request["id"], "result": result}), flush=True)
"""


class NativeCollectors(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        self.env = {"HOME": str(self.home), "PATH": str(self.bin),
                    "XDG_CACHE_HOME": str(self.home / "cache")}

    def cache(self, provider):
        return self.home / "cache/quotaglow" / provider

    def script(self, provider):
        return ROOT / "bin" / f"noctalia-{provider}-usage"

    def invoke(self, provider, flag="--no-refresh", *flags, **extra):
        result = subprocess.run(
            [sys.executable, "-IB", str(self.script(provider)), flag, *flags],
            env={**self.env, **extra}, cwd=self.home, text=True,
            capture_output=True, check=True, timeout=10,
        )
        return json.loads(result.stdout) if result.stdout else None

    def fake_cli(self, provider):
        path = self.bin / PROVIDERS[provider]
        path.write_text(f"#!{sys.executable}\n" + FAKE_CLI)
        path.chmod(0o700)

    def test_empty_offline_reads_are_side_effect_free(self):
        for provider in PROVIDERS:
            with self.subTest(provider=provider):
                result = self.invoke(provider)
                self.assertFalse(result["bar"]["available"])
                self.assertEqual(self.invoke(provider, "--no-refresh", "--graphs")["quota_graphs"], [])
                self.assertFalse(self.cache(provider).exists())

    def test_direct_worker_isolates_keys_and_invalid_cache_roots(self):
        for provider in PROVIDERS:
            self.fake_cli(provider)
            for value in ("", "relative"):
                with self.subTest(provider=provider, value=value):
                    self.invoke(
                        provider, "--refresh-worker", XDG_CACHE_HOME=value,
                        QUOTAGLOW_OPENROUTER_API_KEY="synthetic",
                        QUOTAGLOW_ZAI_API_KEY="synthetic",
                    )
                    self.assertTrue(self.invoke(provider, XDG_CACHE_HOME=value)["bar"]["available"])
                    self.assertTrue((self.home / ".cache/quotaglow" / provider / "snapshot.json").exists())
                    self.assertFalse((self.home / value / "quotaglow").exists())

    def test_collect_and_render(self):
        for provider in PROVIDERS:
            with self.subTest(provider=provider):
                self.fake_cli(provider)
                self.invoke(provider, "--refresh-worker")
                cache = self.cache(provider)
                snapshot = cache / "snapshot.json"
                self.assertEqual(cache.stat().st_mode & 0o077, 0)
                self.assertEqual(snapshot.stat().st_mode & 0o077, 0)
                self.assertNotIn("never-store-this", snapshot.read_text())
                result = self.invoke(provider)
                self.assertTrue(result["bar"]["available"])
                self.assertFalse(result["bar"]["stale"])
                self.assertEqual(result["bar"]["ring_fraction"], 0.75)
                self.assertEqual(result["bar"]["windows"][0]["remaining"], 75)
                self.assertFalse(result["bar"]["windows"][0]["reset"])
                self.assertTrue(result["tooltip_rows"])
                self.assertNotIn("never-store-this", json.dumps(result))
                self.assertNotIn("quota_graphs", result)
                if provider == "codex":
                    self.assertEqual(result["tokens"]["lifetimeTokens"], 42)
                (cache / "refresh.json").write_text('{"ok": false}')
                self.assertTrue(self.invoke(provider)["bar"]["stale"])

    def test_history_is_private_and_only_sent_to_panels(self):
        for provider in PROVIDERS:
            with self.subTest(provider=provider):
                self.fake_cli(provider)
                self.invoke(provider, "--refresh-worker")
                history = self.cache(provider) / "quota-history.sqlite3"
                self.assertEqual(history.stat().st_mode & 0o077, 0)
                self.assertNotIn(b"never-store-this", history.read_bytes())
                before = history.stat().st_mtime_ns
                panel = self.invoke(provider, "--no-refresh", "--graphs")
                self.assertEqual(history.stat().st_mtime_ns, before)
                self.assertEqual(panel["bar"], self.invoke(provider)["bar"])
                short, week = panel["quota_graphs"][0]["charts"]
                for chart in (short, week):
                    self.assertEqual(len([point for point in chart["bins"] if point]), 1)
                    self.assertIn(False, chart["bins"])

    def test_cli_reads_native_bar_only(self):
        for provider in PROVIDERS:
            with self.subTest(provider=provider):
                self.fake_cli(provider)
                self.invoke(provider, "--refresh-worker")
                result = subprocess.run(
                    [sys.executable, "-IB", str(ROOT / "bin/quotaglow"), "show",
                     provider, "--format", "json"],
                    env=self.env, cwd=self.home, text=True,
                    capture_output=True, check=True, timeout=10,
                )
                data = json.loads(result.stdout)
                self.assertEqual(data["provider"], provider)
                self.assertEqual(data["percentage"], 75)
                self.assertNotIn("never-store-this", result.stdout)
                self.assertNotIn("tokens", data)

    def test_offline_codex_fallback_is_opt_in(self):
        path = self.home / ".codex/sessions/2000/01/01/demo.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({
            "timestamp": "2000-01-01T00:00:00Z",
            "payload": {"type": "token_count", "text": "never-store-this",
                        "rate_limits": {"primary": {"used_percent": 60, "window_minutes": 300}}},
        }))
        self.invoke("codex", "--refresh-worker")
        snapshot = self.cache("codex") / "snapshot.json"
        self.assertFalse(snapshot.exists())
        (self.cache("codex") / "refresh.json").write_text("{}")
        self.invoke("codex", "--refresh-worker", QUOTAGLOW_LOCAL_STATS="1")
        self.assertNotIn("never-store-this", snapshot.read_text())
        self.assertFalse(self.invoke("codex")["bar"]["available"])
        self.assertTrue(self.invoke("codex", QUOTAGLOW_LOCAL_STATS="1")["bar"]["stale"])

    def test_local_tokens_are_opt_in_and_index_omits_paths(self):
        files = {
            "google": ".gemini/antigravity-cli/brain/demo/.system_generated/logs/transcript.jsonl",
            "grok": ".grok/sessions/demo/run/usage.json",
        }
        for provider, suffix in files.items():
            with self.subTest(provider=provider):
                path = self.home / suffix
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps({"input_tokens": 12, "prompt": "never-store-this"}))
                with patch.dict("os.environ", self.env, clear=True):
                    module = runpy.run_path(str(self.script(provider)))
                    self.assertEqual(module["collect_local_tokens"](), ({}, []))
                    self.assertFalse(module["TOKEN_INDEX"].exists())
                    with patch.dict("os.environ", {"QUOTAGLOW_LOCAL_STATS": "1"}):
                        totals, _ = module["collect_local_tokens"]()
                        self.assertEqual(totals["lifetimeTokens"], 12)
                        index = module["TOKEN_INDEX"].read_text()
                        self.assertNotIn(str(self.home), index)
                        self.assertNotIn("never-store-this", index)

    def test_widgets_target_the_installed_helpers(self):
        for provider in PROVIDERS:
            with self.subTest(provider=provider):
                plugin = ROOT / "plugins" / f"{provider}-usage"
                client = (plugin / "client.luau").read_text()
                self.assertIn(f"~/.local/share/quotaglow/bin/{self.script(provider).name}", client)
                widget = (plugin / "widget.luau").read_text()
                self.assertIn(f'"k-med/{provider}-usage:details"', widget)


if __name__ == "__main__":
    unittest.main()
