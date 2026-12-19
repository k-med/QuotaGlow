"""Explicit imports. Store only numbers, timestamps and generated labels."""

import math
import re
import time
from datetime import datetime, timezone
from decimal import Decimal

from .providers import _cache_path, _json, _next_reset, _number, _save, _snapshot


def _copilot(report, budget, now):
    date = datetime.fromtimestamp(now, timezone.utc)
    period = report["timePeriod"]
    if (
        not isinstance(period, dict)
        or period.get("year") != date.year
        or period.get("month") != date.month
        or period.get("day") is not None
        or not _number(budget)
        or not 0 < budget < 10**12
    ):
        raise ValueError
    items = report["usageItems"]
    if not isinstance(items, list):
        raise ValueError
    total = Decimal(0)
    for item in items:
        if not isinstance(item, dict):
            raise ValueError
        if item["product"] != "Copilot AI Credits":
            continue
        if item["unitType"] != "ai-credits":
            raise ValueError
        used = item["grossQuantity"]
        if not _number(used) or used < 0:
            raise ValueError
        total += Decimal(str(used))
    if items and not any(item["product"] == "Copilot AI Credits" for item in items):
        raise ValueError
    target = Decimal(str(budget))
    left = min(100, math.ceil(100 * max(0, target - total) / target))
    return {"Budget": (left, _next_reset("monthly", now))}


def _custom(data):
    rows = data["windows"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 8:
        raise ValueError
    windows = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError
        minutes, left = row["minutes"], row["remaining"]
        reset = row.get("reset_at", 0)
        if (
            type(minutes) is not int
            or not 1 <= minutes <= 525600
            or not _number(left)
            or not 0 <= left <= 100
            or type(reset) is not int
            or not 0 <= reset < 10**10
        ):
            raise ValueError
        label = f"{minutes}m"
        if minutes % 1440 == 0:
            label = f"{minutes // 1440}d"
        elif minutes % 60 == 0:
            label = f"{minutes // 60}h"
        if label in windows:
            raise ValueError
        windows[label] = (math.ceil(left), reset)
    return windows


def ingest(provider, stream, budget=None):
    now = time.time()
    try:
        data = _json(stream)
        windows = _copilot(data, budget, now) if provider == "copilot" else _custom(data)
        _save(_cache_path(provider), now, "ok", windows)
        return True
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        return False


def read(provider):
    now = time.time()
    copilot = provider == "copilot"
    try:
        with _cache_path(provider).open("rb") as stream:
            data = _json(stream)
        checked, windows = data["checked"], data["windows"]
        if not _number(checked) or not isinstance(windows, dict) or not 1 <= len(windows) <= 8:
            raise ValueError
        for label, pair in windows.items():
            if not isinstance(pair, list) or not re.fullmatch(
                r"Budget" if copilot else r"[0-9]{1,6}[mhd]", label
            ):
                raise ValueError
            left, reset = pair
            if (
                type(left) is not int
                or not 0 <= left <= 100
                or type(reset) is not int
                or not 0 <= reset < 10**10
                or (copilot and reset <= now)
            ):
                raise ValueError
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return _snapshot({}, now, note=f"Waiting for quotaglow ingest {provider}.")
    stale = not 0 <= now - checked < (86400 if copilot else 900)
    note = "Estimated monthly AI credit budget · last import" if copilot else "Local feed"
    result = _snapshot(windows, now, stale, note)
    if copilot:
        result["blocked"] = False  # A personal target cannot block a GitHub account.
    return result
