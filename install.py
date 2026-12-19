#!/usr/bin/env python3
"""Copy QuotaGlow into the current user's home. Never write desktop settings."""

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
TARGET = Path.home() / ".local/share/quotaglow"
LINK = Path.home() / ".local/bin/quotaglow"
COMMAND = TARGET / "bin/quotaglow"
MARKER = ".quotaglow-install.json"


def payload():
    yield Path("LICENSE")
    yield Path("bin/quotaglow")
    for filename in (
        "__init__",
        "bars",
        "cli",
        "dashboard",
        "feeds",
        "history",
        "providers",
        "sources",
    ):
        yield Path("quotaglow") / f"{filename}.py"
    for name in ("quotaglow", "codex-usage", "google-usage", "grok-usage"):
        folder = Path("plugins") / name
        if name != "quotaglow":
            yield Path("bin") / f"noctalia-{name}"
            yield folder / "benefits.luau"
            yield folder / "graphs.luau"
        for filename in (
            "plugin.toml",
            "client.luau",
            "panel.luau",
            "widget.luau",
            "translations/en.json",
        ):
            yield folder / filename


def inventory(folder):
    files = {}
    for path in folder.rglob("*"):
        if path.is_symlink():
            raise SystemExit("Unexpected symlink in the installation. Nothing changed.")
        if path.is_dir():
            continue
        if not path.is_file():
            raise SystemExit("Unexpected entry in the installation. Nothing changed.")
        if path != folder / MARKER:
            files[str(path.relative_to(folder))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def check_target():
    if LINK.is_symlink():
        if LINK.readlink() != COMMAND:
            raise SystemExit("An unrelated launcher exists at ~/.local/bin/quotaglow.")
    elif LINK.exists():
        raise SystemExit("A file already exists at ~/.local/bin/quotaglow.")
    marker = TARGET / MARKER
    if TARGET.is_symlink() or marker.is_symlink():
        raise SystemExit("Installation path is a symlink. Nothing changed.")
    if TARGET.exists():
        if not marker.is_file() or json.loads(marker.read_text()) != inventory(TARGET):
            raise SystemExit(
                "Existing installation has local changes or unrelated files. Nothing changed."
            )


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="perform the operation")
    parser.add_argument(
        "--uninstall", action="store_true", help="remove installed code and launcher"
    )
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("QuotaGlow requires Python 3.11 or newer")
    check_target()
    action = "Remove" if args.uninstall else "Install"
    print(f"{action} ~/.local/share/quotaglow and ~/.local/bin/quotaglow")
    if not args.apply:
        print("Preview only. Pass --apply to proceed.")
        return
    if args.uninstall:
        LINK.unlink(missing_ok=True)
        if TARGET.exists():
            shutil.rmtree(TARGET)
        print("Removed. Preferences, cache and bar settings are unchanged.")
        return

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    LINK.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TARGET.parent) as temp:
        new, old = Path(temp) / "new", Path(temp) / "old"
        for filename in payload():
            source, dest = SOURCE / filename, new / filename
            if source.is_symlink() or not source.is_file():
                raise SystemExit(f"Invalid source file {filename}. Nothing changed.")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
            dest.chmod(0o755 if filename.parts[0] == "bin" else 0o644)
        (new / MARKER).write_text(json.dumps(inventory(new), sort_keys=True))
        if TARGET.exists():
            TARGET.rename(old)
        try:
            new.rename(TARGET)
            if not LINK.is_symlink():
                LINK.symlink_to(COMMAND)
        except OSError:
            if not new.exists():
                TARGET.rename(new)
            if old.exists():
                old.rename(TARGET)
            raise
    print("Ready. Try ~/.local/bin/quotaglow dashboard --demo")


if __name__ == "__main__":
    try:
        run()
    except (ValueError, OSError) as error:
        raise SystemExit(
            f"Installation failed ({type(error).__name__}). Check files and permissions."
        )
