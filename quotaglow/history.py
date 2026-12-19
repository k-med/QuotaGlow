"""Time series for Noctalia's quota panels. One private database per provider."""

import math
import sqlite3
import time
from contextlib import closing
from datetime import datetime

HOUR = 3600
WEEK = 168 * HOUR
SLOTS = 60
# Codex sometimes derives the deadline from rounded seconds remaining.
RESET_TOLERANCE = 5
DATABASE = "quota-history.sqlite3"


def _samples(snapshot):
    """Persist only quota observations. The timestamp belongs to the poll, never the panel."""
    if not snapshot or snapshot.get("source") != "native":
        return
    for bucket in snapshot.get("buckets", []):
        stamp = bucket.get("sampled_at") or snapshot.get("sampled_at")
        if not stamp or not math.isfinite(stamp):
            continue
        for window in bucket.get("windows", []):
            minutes = window.get("minutes") or 0
            used = window.get("used")
            reset = window.get("reset_at") or 0
            if used is None or not math.isfinite(used) or (reset and reset <= stamp):
                continue
            yield (
                int(stamp),
                bucket["id"],
                int(minutes),
                snapshot.get("plan") or "",
                int(reset),
                min(100.0, max(0.0, used)),
            )


def record(cache, snapshot):
    """Called once under the existing collector lock, independent of panel visibility."""
    try:
        points = list(_samples(snapshot))
        if not points:
            return
        path = cache / DATABASE
        path.touch(mode=0o600, exist_ok=True)
        with closing(sqlite3.connect(path, timeout=0.3)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS samples(
                stamp INTEGER, pool TEXT, minutes INTEGER, tier TEXT, reset INTEGER, used REAL,
                PRIMARY KEY(stamp, pool, minutes)) WITHOUT ROWID""")
            db.executemany("INSERT OR REPLACE INTO samples VALUES (?,?,?,?,?,?)", points)
            db.execute("DELETE FROM samples WHERE stamp < ?", (int(time.time()) - 8 * 86400,))
    except (sqlite3.Error, OSError, ValueError, TypeError, OverflowError, KeyError):
        # A problem with optional history must never mark a good quota refresh as failed.
        return


def _read(cache, tier, now):
    path = cache / DATABASE
    if not path.exists():
        return {}
    series = {}
    try:
        with closing(
            sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.15)
        ) as db:
            for stamp, pool, minutes, reset, used in db.execute(
                """SELECT stamp,pool,minutes,reset,used FROM samples
                       WHERE stamp BETWEEN ? AND ? AND tier=? ORDER BY stamp""",
                (now - WEEK, now, tier),
            ):
                series.setdefault((pool, minutes), []).append((stamp, reset, used))
    except (sqlite3.Error, OSError):
        pass
    return series


def _changes(points):
    """Cumulative percentage points observed since the first in-range reading.

    A new cycle starts from zero. Never splice a change of reset date into the
    same counter, or count a downward correction as extra usage.
    """
    if not points:
        return []
    _, previous_reset, baseline = points[0]
    previous_used = baseline
    total = 0.0
    values = []
    for stamp, reset, used in points:
        if abs(reset - previous_reset) > RESET_TOLERANCE:
            total = values[-1][1]
            # A full, idle quota can acquire its first deadline on first use.
            fresh = stamp >= previous_reset if previous_reset else previous_used == 0
            baseline = 0.0 if fresh else used
            previous_reset = reset
        previous_used = used
        values.append((stamp, round(total + max(0, used - baseline), 3)))
    return values


def _clock(stamp, weekly):
    return datetime.fromtimestamp(stamp).strftime("%a %d %b %H:%M" if weekly else "%H:%M")


def _chart(windows, series, pool, minutes, now):
    """Use the real reset-aligned window, otherwise measure change over a trailing interval."""
    window = windows.get(minutes)
    source = (
        window or windows.get(10080) or max(windows.values(), key=lambda w: w.get("minutes") or 0)
    )
    source_minutes = int(source.get("minutes") or 0)
    reset = int(source.get("reset_at") or 0)
    duration = minutes * 60
    weekly = minutes == 10080
    label = "7-day" if weekly else "5-hour"
    native = bool(window and now < reset <= now + duration + RESET_TOLERANCE)
    start = min(now, reset - duration) if native else now - duration
    if native and source.get("started_at") and start <= source["started_at"] < now:
        start = int(source["started_at"])
    samples = series.get((pool, source_minutes), [])
    points = [p for p in samples if start <= p[0] <= now]
    if native:
        values = [
            (stamp, used) for stamp, cycle, used in points if abs(cycle - reset) <= RESET_TOLERANCE
        ]
        title = label + " window"
        metric = f"{source['used']:g}% used"
        caption = "Resets " + _clock(reset, weekly)
    else:
        values = _changes(points)
        title = "Last 7 days" if weekly else "Last 5 hours"
        unit = {
            10080: "weekly quota",
            300: "5h quota",
            43200: "monthly quota",
            1440: "daily quota",
        }.get(source_minutes, "quota")
        metric = f"{values[-1][1]:g}% of {unit}" if len(values) >= 2 else "Collecting changes"
        caption = "Since " + _clock(values[0][0], weekly) if values else "Waiting for readings"
        if window and reset and reset <= now:
            return {"title": label + " window", "message": "Reset due · waiting for a new reading"}
        if window and not reset and not source.get("used"):
            return {"title": label + " window", "message": "Starts on first use"}

    # Latest observation per time bin. Empty bins stay empty, even at the edges.
    bins = [False] * SLOTS
    span = max(1, now - start)
    for stamp, value in values:
        index = min(SLOTS - 1, (stamp - start) * SLOTS // span)
        bins[index] = {"value": value, "time": _clock(stamp, weekly)}
    peak = max((point["value"] for point in bins if point), default=0)
    scale = next((n for n in (1, 2, 5, 10, 20, 25, 50, 75, 100) if n >= peak), math.ceil(peak))
    return {
        "title": title,
        "metric": metric,
        "caption": caption,
        "bins": bins,
        "scale": scale,
        "start": _clock(start, weekly),
        "end": _clock(now, weekly),
        "native": native,
    }


def charts(cache, snapshot, result, now=None):
    """Called only by the expanded panel, never on the normal three-second bar tick."""
    if not snapshot:
        return []
    now = int(time.time() if now is None else now)
    series = _read(cache, snapshot.get("plan") or "", now)
    # The current snapshot may have been published just before its history transaction.
    for stamp, pool, minutes, _, reset, used in _samples(snapshot):
        points = series.setdefault((pool, minutes), [])
        if stamp <= now and (not points or stamp > points[-1][0]):
            points.append((stamp, reset, used))
    groups = []
    primary = result["usage_plan"].get("bucket_id")
    for bucket in result.get("buckets", []):
        pool = bucket["id"]
        if pool != primary and not (primary == "gemini" and pool == "3p"):
            continue
        windows = {int(w.get("minutes") or 0): w for w in bucket.get("windows", [])}
        if not windows:
            continue
        groups.append(
            {
                "pool": pool,
                "label": {"gemini": "Gemini", "3p": "Claude & GPT"}.get(pool, bucket["title"]),
                "charts": [_chart(windows, series, pool, minutes, now) for minutes in (300, 10080)],
            }
        )
    return groups
