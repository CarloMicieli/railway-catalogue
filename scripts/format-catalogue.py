#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, NoReturn, Optional

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"


def parse_json(source: str, path: Path) -> Any:
    def reject_non_finite(value: str) -> NoReturn:
        raise ValueError(f"invalid JSON value {value}")

    try:
        return json.loads(source, parse_constant=reject_non_finite)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"{format_path(path)}: invalid JSON: {exc}") from exc


def format_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def collect_paths(arguments: list[str]) -> list[Path]:
    if not MODELS_DIR.is_dir():
        raise ValueError(f"models directory not found: {format_path(MODELS_DIR)}")

    if not arguments:
        return sorted(MODELS_DIR.rglob("*.json"))

    paths: set[Path] = set()
    for argument in arguments:
        path = Path(argument)
        if not path.is_absolute():
            path = ROOT / path
        path = path.resolve()

        try:
            path.relative_to(MODELS_DIR.resolve())
        except ValueError as exc:
            raise ValueError(
                f"{format_path(path)}: path is outside the models directory"
            ) from exc

        if path.is_dir():
            paths.update(candidate.resolve() for candidate in path.rglob("*.json"))
        elif path.is_file() and path.suffix == ".json":
            paths.add(path)
        else:
            raise ValueError(f"{format_path(path)}: expected a JSON file or directory")

    return sorted(paths)


def process(path: Path, check: bool) -> tuple[bool, Optional[str]]:
    try:
        original = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        return False, f"{format_path(path)}: file is not valid UTF-8: {exc}"

    try:
        record = parse_json(original, path)
    except ValueError as exc:
        return False, str(exc)

    formatted = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    if original == formatted:
        return False, None

    if check:
        return False, f"{format_path(path)}: incorrectly formatted"

    path.write_bytes(formatted.encode("utf-8"))
    return True, None


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Format catalogue model JSON files with two-space indentation."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="report files that are not correctly formatted without changing them",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="model JSON files or directories (defaults to models/)",
    )
    args = parser.parse_args()

    try:
        paths = collect_paths(args.paths)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    errors: list[str] = []
    changed = 0
    for path in paths:
        was_changed, error = process(path, args.check)
        if error is not None:
            errors.append(error)
        elif was_changed:
            changed += 1

    if errors:
        heading = "JSON formatting check failed:" if args.check else "JSON formatting failed:"
        print(heading, file=sys.stderr)
        for error in errors:
            print(f" - {error}", file=sys.stderr)
        if args.check:
            print(
                "Run 'python3 scripts/format-catalogue.py' to fix these files.",
                file=sys.stderr,
            )
        return 1

    if args.check:
        print(f"JSON formatting passed ({len(paths)} model record(s) checked).")
    else:
        print(
            f"JSON formatting completed ({len(paths)} model record(s), "
            f"{changed} changed)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
