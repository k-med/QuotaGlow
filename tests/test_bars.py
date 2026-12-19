"""Bar contracts use synthetic counters and programs on a temporary PATH."""

import configparser
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from quotaglow.bars import FORMATS, MODES, render, tooltip

EXAMPLES = Path(__file__).resolve().parents[1] / "examples/bars"
SAMPLE = {
    "provider": "codex",
    "name": "Codex",
    "available": True,
    "blocked": False,
    "stale": False,
    "windows": [
        {"label": "5h", "remaining": 72, "reset": "1h 32m"},
        {"label": "7d", "remaining": 18, "reset": "2d"},
    ],
    "note": "Sample only",
}


class BarTests(unittest.TestCase):
    def test_compact_dual_eta_risk(self):
        expected = ["Codex 18%", "Codex 5h 72% · 7d 18%", "Codex 2d", "Codex LOW"]
        self.assertEqual([render(SAMPLE, "text", mode) for mode in MODES], expected)
        for fmt in FORMATS:
            for mode in MODES:
                with self.subTest(fmt=fmt, mode=mode):
                    lines = render(SAMPLE, fmt, mode).splitlines()
                    self.assertEqual(len(lines), 3 if fmt == "i3blocks" else 1)

    def test_json_contracts_and_privacy(self):
        data = {**SAMPLE, "account": "unwanted", "email": "private"}
        for fmt in ("waybar", "eww", "json"):
            row = json.loads(render(data, fmt))
            self.assertEqual(row["percentage"], 18)
            self.assertEqual(row["text"], "Codex 18%")
            self.assertEqual(row["class"], "low")
            self.assertEqual(row["alt"], row["class"])
            self.assertEqual(row["tooltip"], tooltip(SAMPLE))
            self.assertIn("5h · 72% left", row["tooltip"])
            self.assertNotIn("account", row)
            self.assertNotIn("email", row)
        self.assertEqual(json.loads(render(data, "json"))["windows"], SAMPLE["windows"])

    def test_unavailable_blocked_and_stale(self):
        self.assertEqual(render({**SAMPLE, "available": False}, "text"), "Codex —")
        self.assertEqual(render({**SAMPLE, "blocked": True}, "text"), "Codex LIMIT")
        self.assertEqual(render({**SAMPLE, "stale": True}, "text"), "Codex 18%~")
        for change in ("unavailable", "blocked", "stale"):
            data = (
                {**SAMPLE, "available": False}
                if change == "unavailable"
                else {**SAMPLE, change: True}
            )
            result = json.loads(render(data, "waybar"))
            self.assertEqual(result["alt"], change)
        self.assertNotIn(
            "percentage", json.loads(render({"available": False}, "waybar"))
        )
        for remaining, state in (
            (0, "blocked"),
            (0.1, "critical"),
            (5, "critical"),
            (20, "low"),
            (21, "ok"),
            (100, "ok"),
        ):
            row = {**SAMPLE, "windows": [{"remaining": remaining}]}
            self.assertEqual(json.loads(render(row, "waybar"))["class"], state)

    def test_bad_values_and_more_than_two_windows(self):
        rows = [{"remaining": n} for n in (-1, 101, None, "27", True, float("nan"))]
        self.assertEqual(
            render({**SAMPLE, "windows": [None, *rows]}, "text"), "Codex —"
        )
        windows = SAMPLE["windows"] + [{"label": "1d", "remaining": 3}]
        self.assertEqual(
            render({**SAMPLE, "windows": windows}, "text", "dual"),
            "Codex 5h 72% · 1d 3%",
        )
        with self.assertRaises(ValueError):
            render(SAMPLE, "no-such-format")
        with self.assertRaises(ValueError):
            render(SAMPLE, "text", "no-such-mode")

    def test_untrusted_label(self):
        bad = "<b>A&B</b>\n%{A:cmd:}\t\x1b[0m\u202e\udfff"
        data = {**SAMPLE, "name": bad, "note": bad}
        for fmt in FORMATS:
            row = render(data, fmt)
            self.assertNotIn("\x1b", row)
            self.assertNotIn("\u202e", row)
            row.encode("utf-8")
        result = json.loads(render(data, "waybar"))
        self.assertIn("&lt;b&gt;A&amp;B&lt;/b&gt;", result["text"])
        self.assertNotIn("<b>", result["tooltip"])
        self.assertNotIn("%{", render(data, "polybar"))
        i3 = render(data, "i3blocks").splitlines()
        self.assertEqual(len(i3), 3)
        self.assertEqual(i3[1], "18%")
        self.assertRegex(i3[2], "^#[0-9a-f]{6}$")


class ExampleTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = directory.name
        self.bin = Path(self.home) / ".local/bin"
        self.bin.mkdir(parents=True)
        for name in ("quotaglow", "eww"):
            stub = self.bin / name
            stub.write_text('#!/bin/sh\necho "$*"\n')
            stub.chmod(0o755)

    def run_example(self, command, **variables):
        return subprocess.check_output(
            ["/bin/sh", "-c", command],
            text=True,
            env={"HOME": self.home, "PATH": str(self.bin), **variables},
        ).splitlines()

    def test_waybar_polybar_examples(self):
        waybar = json.loads((EXAMPLES / "waybar.jsonc").read_text())
        module = waybar[waybar["modules-right"][0]]
        self.assertEqual(module["return-type"], "json")
        self.assertFalse(module["escape"])
        config = configparser.ConfigParser(interpolation=None)
        config.read(EXAMPLES / "polybar.ini")
        polybar = config["module/quotaglow"]
        self.assertEqual(polybar["type"], "custom/script")
        self.assertEqual(polybar["label"], "%output%")
        for fmt, section in (("waybar", module), ("polybar", polybar)):
            self.assertEqual(
                self.run_example(section["exec"]), [f"show codex --format {fmt}"]
            )
        for way_key, poly_key, action in (
            ("on-click", "click-left", "show codex --notify"),
            ("on-click-right", "click-right", "show codex --refresh"),
            ("on-scroll-up", "scroll-up", "cycle codex"),
            ("on-scroll-down", "scroll-down", "cycle codex --reverse"),
        ):
            self.assertEqual(self.run_example(module[way_key]), [action])
            self.assertEqual(self.run_example(polybar[poly_key]), [action])

    def test_eww_commands(self):
        source = (EXAMPLES / "eww.yuck").read_text()
        poll = re.search(r'"(~/[^"]+ --format eww)"', source)[1]
        actions = dict(re.findall(r':(on\w+) "([^"]+)"', source))
        self.assertEqual(self.run_example(poll), ["show codex --format eww"])
        self.assertEqual(self.run_example(actions["onclick"]), ["show codex --notify"])
        self.assertEqual(
            self.run_example(actions["onrightclick"]),
            ["show codex --refresh", "poll qg_codex"],
        )
        for direction, extra in (("up", ""), ("down", " --reverse")):
            script = actions["onscroll"].replace("{}", direction)
            self.assertEqual(
                self.run_example(script), ["cycle codex" + extra, "poll qg_codex"]
            )

    def test_i3blocks_buttons(self):
        command = (
            (EXAMPLES / "i3blocks.conf")
            .read_text()
            .split("command=", 1)[1]
            .splitlines()[0]
        )
        stub = self.bin / "quotaglow"
        stub.write_text('#!/bin/sh\necho "$*" >> "$HOME/calls"\necho "$*"\n')
        for variable in ("button", "BLOCK_BUTTON"):
            for button, action in [
                ("", None),
                ("1", "show codex --notify"),
                ("3", "show codex --refresh"),
                ("4", "cycle codex"),
                ("5", "cycle codex --reverse"),
            ]:
                calls = Path(self.home) / "calls"
                calls.write_text("")
                out = self.run_example(command, **{variable: button})
                self.assertEqual(out, ["show codex --format i3blocks"])
                expected = ([action] if action else []) + out
                self.assertEqual(calls.read_text().splitlines(), expected)
