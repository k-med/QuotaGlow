"""A one-screen terminal overview, also usable as plain text."""

import json

from .bars import render

MINT = "83e2bf"
LILAC = "bcadff"
TEXT = "ebe9f4"
MUTED = "a3a2b8"
TRACK = "333445"
GOLD = "ffcb88"
RED = "ff8b9d"
SOURCES = {
    "codex": MINT,
    "claude": "ffad88",
    "google": "8fc5ff",
    "grok": "dbdff2",
    "openrouter": LILAC,
    "zai": "95dae1",
    "copilot": "f0a7ce",
    "custom": MUTED,
}


def dashboard(snapshots, demo=False, color=False, columns=88):
    def paint(s, hex_code, bold=False):
        if not color:
            return s
        rgb = ";".join(str(v) for v in bytes.fromhex(hex_code))
        weight = "1;" if bold else ""
        return f"\033[{weight}38;2;{rgb}m{s}\033[0m"

    count = len(snapshots)
    narrow = columns < 72
    width = min(86, max(34, columns - 4))
    name_size = 17
    meter_size = width - name_size - 26
    out = []
    title = "▂▄▆█  QuotaGlow"
    tag = "DEMO" if demo else "USAGE"
    if width >= 58:
        tag = f"{count:02} SOURCES    /    {tag}"
    out += [
        "",
        paint(title, MINT, True) + " " * (width - len(title) - len(tag)) + paint(tag, LILAC, True),
        "",
    ]
    if not narrow:
        out.append(
            paint(
                f"{'PROVIDER':<17}{'WINDOW':<9}{'REMAINING':<{meter_size + 7}}{'RESET IN':>10}",
                MUTED,
                True,
            )
        )
    out.append(paint("─" * width, TRACK))
    for entry in snapshots:
        data = json.loads(render(entry, "json"))
        accent = SOURCES[data["provider"]]
        name = data["name"] + (" ~" if data["stale"] else "")
        rows = data["windows"] if data["available"] else []
        if not rows:
            out.append(paint(f"●  {name:<14}", accent, True) + paint("Unavailable", MUTED))
        for index, row in enumerate(rows):
            left, reset = row["remaining"], row["reset"] or "—"
            tone = MUTED if data["stale"] else RED if left <= 5 else GOLD if left <= 20 else accent
            label = row["label"]
            head = paint(f"●  {name:<14}", accent, True) if not index else " " * name_size
            if narrow:
                if not index:
                    out.append(head)
                out.append(
                    f"   {label:<9}"
                    + paint(f"{left:3}%", tone, True)
                    + paint(f"{reset:>13}", MUTED)
                )
                continue
            filled = round(meter_size * left / 100)
            meter = paint("━" * filled, tone) + paint(
                ("━" if color else "·") * (meter_size - filled), TRACK
            )
            out.append(
                head
                + paint(f"{label:<9}", MUTED)
                + meter
                + paint(f"   {left:3}%", tone, True)
                + paint(f"{reset:>10}", TEXT)
            )
        if data["blocked"] or (not demo and data["note"]):
            message = "Limit reached" if data["blocked"] else data["note"]
            out.append(
                paint(
                    ("   " if narrow else " " * name_size) + message,
                    GOLD if data["blocked"] else MUTED,
                )
            )
        out.append("")
    out[-1] = paint("─" * width, TRACK)
    if narrow:
        out += [paint("   % left     ·     reset in", MUTED)]
    else:
        legend = paint("●  Low ≤20%", GOLD) + "    " + paint("●  Critical ≤5%", RED)
        hint = "Synthetic data" if demo else "~  Cached reading"
        out.append(legend + " " * (width - 31 - len(hint)) + paint(hint, MUTED))
    return "\n".join("  " + line for line in out)
