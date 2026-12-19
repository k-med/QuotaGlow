"""QuotaGlow command line. Only explicitly selected providers are read."""

import argparse
import fcntl
import os
import shutil
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

from . import __version__, bars, feeds, providers, sources
from .dashboard import dashboard


def _state(provider):
    base = Path(os.environ.get("XDG_STATE_HOME", ""))
    if not base.is_absolute():
        base = Path.home() / ".local/state"
    return base / "quotaglow" / f"{provider}.mode"


def _mode(provider):
    try:
        choice = _state(provider).read_text().strip()
    except (OSError, UnicodeError):
        choice = None
    return choice if choice in bars.MODES else bars.MODES[0]


def _cycle(provider, reverse):
    path = _state(provider)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        index = bars.MODES.index(_mode(provider)) + (-1 if reverse else 1)
        mode = bars.MODES[index % len(bars.MODES)]
        with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as tmp:
            tmp.write(mode + "\n")
        try:
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    return mode


def _parser():
    parser = argparse.ArgumentParser(prog="quotaglow", description=__doc__)
    parser.add_argument("--version", action="version", version=f"QuotaGlow {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    show = commands.add_parser("show", help="print one status update for a bar")
    show.add_argument("provider", choices=sources.NAMES)
    show.add_argument("--format", choices=bars.FORMATS, default="text")
    show.add_argument("--mode", choices=bars.MODES, help="override the saved mode")
    show.add_argument("--notify", action="store_true", help="send details to the desktop")
    dash = commands.add_parser("dashboard", help="show selected quotas in your terminal")
    dash.add_argument("providers", metavar="PROVIDER", nargs="*", help=", ".join(sources.NAMES))
    for command in (dash, show):
        group = command.add_mutually_exclusive_group()
        group.add_argument(
            "--refresh", action="store_true", help="request fresh data where supported"
        )
        group.add_argument("--demo", action="store_true", help="use only built-in sample readings")
    cycle = commands.add_parser("cycle", help="switch the saved display mode")
    cycle.add_argument("provider", choices=sources.NAMES)
    cycle.add_argument("--reverse", action="store_true")
    ingest = commands.add_parser("ingest", help="import a single JSON object from standard input")
    ingest.add_argument("provider", choices=("claude", "copilot", "custom"))
    ingest.add_argument("--budget", type=float, help="personal monthly Copilot AI credit budget")
    return parser


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "cycle":
        try:
            print(_cycle(args.provider, args.reverse))
        except OSError:
            parser.exit(1, "Unable to save display mode. Check your state directory.\n")
    elif args.command == "ingest":
        if (args.provider == "copilot") != (args.budget is not None):
            parser.error("Use --budget only with copilot. A positive monthly budget is required.")
        if args.provider == "claude":
            providers.ingest_claude(sys.stdin.buffer)
        elif not feeds.ingest(args.provider, sys.stdin.buffer, args.budget):
            parser.exit(
                1,
                "Import failed. Check the data format, period and cache permissions.\n",
            )
    elif args.command == "dashboard":
        if not args.providers and not args.demo:
            parser.error("Select providers for live usage, or use dashboard --demo.")
        if any(name not in sources.NAMES for name in args.providers):
            parser.error("Choose from " + ", ".join(sources.NAMES))
        selected = dict.fromkeys(args.providers or list(sources.NAMES)[:-1])
        rows = [sources.read(p, args.demo, args.refresh) for p in selected]
        color = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
        print(dashboard(rows, args.demo, color, shutil.get_terminal_size((90, 24)).columns))
    else:
        data = sources.read(args.provider, args.demo, args.refresh)
        if args.notify:
            try:
                subprocess.run(
                    ["notify-send", "--", "QuotaGlow", escape(bars.tooltip(data))],
                    check=True,
                    timeout=5,
                    env=sources.child_env(),
                    capture_output=True,
                )
            except (OSError, subprocess.SubprocessError):
                parser.exit(
                    1,
                    "Cannot send notification. Check notify-send and the desktop service.\n",
                )
        else:
            mode = args.mode or ("compact" if args.demo else _mode(args.provider))
            print(bars.render(data, args.format, mode))
    return 0
