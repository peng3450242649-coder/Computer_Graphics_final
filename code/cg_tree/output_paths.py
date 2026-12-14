"""Reserve fresh destinations before starting a study or writing derived files."""

from datetime import datetime
import json
from pathlib import Path
import sys


def new_output(parser, requested: Path | None, label: str) -> Path:
    """Use a unique default. Never merge a run into an existing nonempty directory."""
    path = requested or Path("runs") / f"{label}_{datetime.now():%Y%m%d_%H%M%S_%f}"
    try:
        path.mkdir(parents=True, exist_ok=requested is not None)
        if any(path.iterdir()):
            parser.error(f"Refusing to overwrite {path}. Choose a new or empty output directory.")
    except OSError as error:
        parser.error(f"Cannot create output directory {path}: {error}")
    print(f"Output: {path.resolve()}", flush=True)
    return path


def require_unused(parser, *paths: Path) -> None:
    for path in paths:
        if path.exists() or path.is_symlink():
            parser.error(f"Refusing to overwrite {path}. Choose a fresh destination.")


def save_verification(path: Path, report: dict) -> None:
    """Keep the first verification receipt. Subsequent checks still print their results."""
    try:
        with path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    except FileExistsError:
        print(f"Preserved existing verification: {path}", file=sys.stderr)
