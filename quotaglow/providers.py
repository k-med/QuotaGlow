"""Opt-in providers. Only normalized quota readings cross the cache boundary."""

import hashlib
import json
import math
import os
import tempfile
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

_API = {
    "openrouter": ("openrouter.ai", "/api/v1/key", "Bearer "),
    "zai": ("api.z.ai", "/api/monitor/usage/quota/limit", ""),
}
_CLAUDE = {"five_hour": "5h", "seven_day": "7d", "spend_limit": "Spend"}
_LABELS = {
    "claude": tuple(_CLAUDE.values()),
    "openrouter": ("Key",),
    "zai": ("5h", "7d", "MCP"),
}
_NOTES = {
    "ok": "",
    "uncapped": "No spending cap set for this key.",
    "error": "Could not refresh quota. Check the key and connection.",
}
_TTL = {"claude": 900, "openrouter": 120, "zai": 120}
_MAX_BYTES = 1024 * 1024


def _number(value):
    return type(value) in (int, float) and abs(value) < 1e18


def _json(stream):
    raw = stream.read(_MAX_BYTES + 1)
    if len(raw) > _MAX_BYTES:
        raise ValueError("Input too large")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise TypeError("Expected a JSON object")
    return data


def _cache_path(provider, key=""):
    if not provider.isascii() or not provider.isalnum():
        raise ValueError("Invalid provider name")
    base = Path(os.environ.get("XDG_CACHE_HOME", ""))
    if not base.is_absolute():
        base = Path.home() / ".cache"
    # Keep readings from different keys separate, including during outages.
    suffix = "-" + hashlib.sha256(key.encode()).hexdigest()[:16] if key else ""
    return base / "quotaglow" / f"{provider}{suffix}.json"


def _save(path, checked, state, windows):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    staged = None
    try:
        with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as tmp:
            staged = Path(tmp.name)
            json.dump({"checked": checked, "state": state, "windows": windows}, tmp)
        staged.replace(path)
    except (OSError, ValueError, TypeError):
        if staged is not None:
            staged.unlink(missing_ok=True)
        raise


def _load(path, provider):
    try:
        with path.open("rb") as stream:
            cached = _json(stream)
        checked, state, windows = cached["checked"], cached["state"], cached["windows"]
        if not _number(checked) or state not in _NOTES or not isinstance(windows, dict):
            raise ValueError
        for label, pair in windows.items():
            if label not in _LABELS[provider] or not isinstance(pair, list):
                raise ValueError
            left, reset = pair
            if (
                type(left) is not int
                or not 0 <= left <= 100
                or type(reset) is not int
                or not 0 <= reset < 10**10
            ):
                raise ValueError
        return checked, state, windows
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return None, "error", {}


def _eta(seconds):
    if seconds <= 0:
        return ""
    minutes = math.ceil(seconds / 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def _snapshot(windows, now, stale=False, note=""):
    rows = []
    for label, (left, reset) in windows.items():
        if reset and reset <= now:
            stale = True
        rows.append({"label": label, "remaining": left, "reset": _eta(reset - now)})
    return {
        "available": bool(rows),
        "stale": bool(rows) and stale,
        "blocked": any(row["remaining"] == 0 for row in rows),
        "windows": rows,
        "note": note,
    }


def _add(windows, label, used, reset, scale=1):
    if _number(used) and 0 <= used <= 100:
        timestamp = (
            int(reset / scale) if _number(reset) and 0 < reset < scale * 10**10 else 0
        )
        windows[label] = (math.ceil(100 - used), timestamp)


def ingest_claude(stream):
    """Read one Claude Code statusLine event without persisting session data."""
    now = time.time()
    windows = {}
    try:
        limits = _json(stream).get("rate_limits")
    except (TypeError, ValueError, RecursionError, OSError):
        limits = None
    if isinstance(limits, dict):
        for name, label in _CLAUDE.items():
            item = limits.get(name)
            if isinstance(item, dict):
                _add(windows, label, item.get("used_percentage"), item.get("resets_at"))
    if not windows:
        return _snapshot({}, now, note="No Claude rate limits in this event.")
    try:
        _save(_cache_path("claude"), now, "ok", windows)
    except OSError:
        return _snapshot({}, now, note="Could not save Claude usage.")
    return _snapshot(windows, now)


def _next_reset(interval, now):
    today = datetime.fromtimestamp(now, timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    if interval == "daily":
        date = today + timedelta(days=1)
    elif interval == "weekly":
        date = today + timedelta(days=7 - today.weekday())
    elif interval == "monthly":
        date = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    else:
        return 0
    return int(date.timestamp())


def _openrouter(data, now):
    cap = data["limit"]
    if cap is None:
        return "uncapped", {}
    if not _number(cap) or cap < 0:
        raise ValueError
    left = data.get("limit_remaining")
    if cap and not _number(left):
        raise ValueError
    # Binary floating-point rounding can falsely turn a full $0.69 cap into 101%.
    percent = 0
    if cap:
        remaining = Decimal(str(min(max(left, 0), cap)))
        percent = math.ceil(100 * remaining / Decimal(str(cap)))
    return "ok", {"Key": (percent, _next_reset(data.get("limit_reset"), now))}


def _zai(data):
    windows = {}
    for item in data["limits"]:
        if not isinstance(item, dict):
            continue
        kind, unit, count = item.get("type"), item.get("unit"), item.get("number")
        if kind == "TOKENS_LIMIT" and unit == 3 and count == 5:
            label = "5h"
        elif kind == "TOKENS_LIMIT" and unit == 6:
            label = "7d"
        elif kind == "TIME_LIMIT" and unit == 5 and count == 1:
            label = "MCP"
        else:
            continue
        _add(windows, label, item.get("percentage"), item.get("nextResetTime"), 1000)
    if not windows:
        raise ValueError
    return "ok", {name: windows[name] for name in _LABELS["zai"] if name in windows}


def _fetch(provider, key, now):
    # Direct HTTPS to a fixed host. Never follow redirects or forward credentials.
    host, path, prefix = _API[provider]
    connection = HTTPSConnection(host, timeout=4)
    try:
        connection.request(
            "GET",
            path,
            headers={"Authorization": prefix + key, "Accept": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError
        data = _json(response)["data"]
        if not isinstance(data, dict):
            raise TypeError
        return _openrouter(data, now) if provider == "openrouter" else _zai(data)
    finally:
        connection.close()


def read(provider, refresh=False):
    """Read local Claude usage or a cached, explicitly enabled key quota."""
    now = time.time()
    if provider not in _LABELS:
        raise ValueError("Unknown provider")
    key = ""
    if provider in _API:
        variable = f"QUOTAGLOW_{provider.upper()}_API_KEY"
        key = os.environ.get(variable, "")
        if not key or not all("!" <= c <= "~" for c in key):
            return _snapshot({}, now, note=f"Set {variable} to enable.")
    path = _cache_path(provider, key)
    checked, state, windows = _load(path, provider)
    expired = checked is None or not 0 <= now - checked < _TTL[provider]
    if provider == "claude":
        note = "" if windows else "Waiting for a Claude Code statusLine update."
        return _snapshot(windows, now, expired, note)
    if refresh or expired:
        try:
            state, windows = _fetch(provider, key, now)
        except (
            OSError,
            HTTPException,
            ValueError,
            KeyError,
            TypeError,
            RecursionError,
        ):
            # Throttle failures, but retain the last successful reading as stale.
            state = "error"
        try:
            _save(path, now, state, windows)
        except OSError:
            pass
    return _snapshot(windows, now, state == "error", _NOTES[state])
