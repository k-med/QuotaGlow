"""Common source names, synthetic readings and the native-to-bar boundary."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from . import feeds, providers

NAMES = {
    "codex": "Codex",
    "claude": "Claude Code",
    "google": "Antigravity",
    "grok": "Grok",
    "openrouter": "OpenRouter",
    "zai": "Z.ai",
    "copilot": "Copilot",
    "custom": "Custom",
}
SAMPLES = {
    "codex": [("5h", 82, "3h 18m"), ("7d", 61, "4d 06h")],
    "claude": [("5h", 43, "1h 12m"), ("7d", 75, "5d 14h")],
    "google": [("5h", 94, "4h 31m"), ("7d", 88, "6d 02h")],
    "grok": [("7d", 18, "1d 07h"), ("30d", 56, "16d 20h")],
    "openrouter": [("Key", 64, "9d 10h")],
    "zai": [("5h", 4, "31m"), ("7d", 34, "2d 03h")],
    "copilot": [("Budget", 71, "9d 10h")],
    "custom": [("24h", 88, "10h 27m")],
}
BIN = Path(__file__).resolve().parents[1] / "bin"


def child_env():
    return {
        k: v
        for k, v in os.environ.items()
        if k not in ("QUOTAGLOW_OPENROUTER_API_KEY", "QUOTAGLOW_ZAI_API_KEY")
    }


def _native(provider, refresh):
    command = [sys.executable, "-IB", str(BIN / f"noctalia-{provider}-usage")]
    if refresh:
        command.append("--refresh")
    unavailable = {
        "available": False,
        "windows": [],
        "note": "Check the provider CLI and sign-in, then try again.",
    }
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=8,
            env=child_env(),
        )
        bar = json.loads(result.stdout)["bar"]
        if not isinstance(bar, dict):
            return unavailable
        if not bar.get("available") and not bar.get("refreshing"):
            return unavailable
        rows = []
        for row in bar["windows"]:
            left = row["remaining"]
            if type(left) is not int or not 0 <= left <= 100:
                continue
            label = row.get("label", "")
            reset = row.get("reset", "")
            rows.append(
                {
                    "label": label
                    if re.fullmatch(r"[0-9]{1,6}[mhd]|Quota|Pool", label)
                    else "Quota",
                    "remaining": left,
                    "reset": reset if re.fullmatch(r"[0-9]{1,6}[mhd]|now", reset) else "",
                }
            )
        return {
            "available": bool(bar["available"]),
            "blocked": bool(bar.get("blocked")),
            "stale": bool(bar.get("stale")),
            "windows": rows,
            "note": "Refreshing in the background" if bar.get("refreshing") else "",
        }
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        TypeError,
        KeyError,
        RecursionError,
    ):
        return unavailable


def read(provider, demo=False, refresh=False):
    if demo:
        data = {
            "available": True,
            "note": "Demo · synthetic readings",
            "windows": [
                {"label": label, "remaining": left, "reset": reset}
                for label, left, reset in SAMPLES[provider]
            ],
        }
    elif provider in ("codex", "google", "grok"):
        data = _native(provider, refresh)
    elif provider in ("custom", "copilot"):
        data = feeds.read(provider)
    else:
        data = providers.read(provider, refresh)
    return {
        "provider": provider,
        "name": NAMES[provider],
        "blocked": False,
        "stale": False,
        **data,
    }
