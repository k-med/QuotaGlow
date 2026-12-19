"""Translate a normalized usage snapshot into a single bar update.

No desktop or provider dependencies. Return strings without trailing newlines.
"""

import json
import math
from html import escape

FORMATS = ("text", "json", "waybar", "i3blocks", "polybar", "eww")
MODES = ("compact", "dual", "eta", "risk")
COLORS = {
    "ok": "#a7d8b0",
    "low": "#f3c180",
    "critical": "#ef9289",
    "blocked": "#ef9289",
    "stale": "#b39fcd",
    "unavailable": "#9b9ca5",
}


def _single(value, length):
    """Keep labels on one line and strip controls, bidi overrides and surrogates."""
    if not isinstance(value, str):
        return ""
    clean = "".join(c if c.isprintable() else " " for c in value[: length * 4])
    return " ".join(clean.split())[:length]


def _fields(data):
    """Never serialize arbitrary provider fields into panel output."""
    windows = []
    for item in data.get("windows") or ():
        if not isinstance(item, dict):
            continue
        pct = item.get("remaining")
        if type(pct) not in (int, float) or not 0 <= pct <= 100:
            continue
        windows.append(
            {
                "label": _single(item.get("label"), 30) or "Quota",
                "remaining": math.ceil(pct),
                "reset": _single(item.get("reset"), 48),
            }
        )
    return {
        "provider": _single(data.get("provider"), 40),
        "name": _single(data.get("name"), 40) or "AI",
        "available": bool(data.get("available")),
        "blocked": bool(data.get("blocked")),
        "stale": bool(data.get("stale")),
        "note": _single(data.get("note"), 300),
        "windows": windows,
    }


def _state(data, pct):
    if not data["available"]:
        return "unavailable"
    if data["stale"]:
        return "stale"
    if data["blocked"] or (pct == 0 and data["provider"] != "copilot"):
        return "blocked"
    if pct is None:
        return "unavailable"
    return "critical" if pct <= 5 else "low" if pct <= 20 else "ok"


def _details(data):
    lines = [data["name"]]
    if not data["available"]:
        lines.append("Usage unavailable")
    elif not data["windows"]:
        lines.append("No percentage reported")
    if data["blocked"]:
        lines.append("Limit reached")
    if data["stale"]:
        lines.append("Cached reading · may be out of date")
    for item in data["windows"]:
        line = f"{item['label']} · {item['remaining']}% left"
        if item["reset"]:
            line += f" · reset {item['reset']}"
        lines.append(line)
    if data["note"]:
        lines.append(data["note"])
    return "\n".join(lines)


def tooltip(data):
    """Plain-text detail view for a notification or text display."""
    return _details(_fields(data))


def _display(data, mode):
    rows = data["windows"]
    tightest = min(rows, key=lambda row: row["remaining"], default=None)
    pct = tightest["remaining"] if tightest and data["available"] else None
    state = _state(data, pct)
    compact = f"{pct}%" if pct is not None else "—"
    if data["blocked"] and data["available"]:
        compact = "LIMIT"
    if mode == "risk":
        label = state.upper() if state != "unavailable" else "—"
    elif pct is None:
        label = compact
    elif mode == "eta":
        label = tightest["reset"] or "—"
    elif mode == "dual":
        # Preserve the limiting window even when the provider reports more than two.
        shown = rows[:2]
        if tightest not in shown:
            shown[-1] = tightest
        label = " · ".join(f"{row['label']} {row['remaining']}%" for row in shown)
    else:
        label = compact
    suffix = "~" if data["stale"] and mode != "risk" else ""
    return f"{data['name']} {label}{suffix}", compact + suffix, state, pct


def render(data, fmt, mode="compact"):
    """Render the same snapshot for a script module or one of the desktop bars."""
    if fmt not in FORMATS or mode not in MODES:
        raise ValueError("Unknown bar format or mode")
    fields = _fields(data)
    text, short, state, pct = _display(fields, mode)
    if fmt == "text":
        return text
    if fmt == "i3blocks":
        return "\n".join((text, short, COLORS[state]))
    if fmt == "polybar":
        # Polybar interprets %{...} in script output, including clickable actions.
        return text.replace("%{", "% {")
    details = _details(fields)
    if fmt == "waybar":
        # Waybar uses Pango markup for both the label and tooltip.
        text, details = escape(text, quote=False), escape(details, quote=False)
    result = {"text": text, "tooltip": details, "class": state, "alt": state}
    if pct is not None or fmt != "waybar":
        result["percentage"] = pct
    if fmt == "json":
        result.update(fields)
    return json.dumps(
        result, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
