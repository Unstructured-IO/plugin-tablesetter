from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from tablesetter import __version__
from tablesetter.app.settings import TransformSettings
from tablesetter.app.transform import transform_json_bytes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tablesetter",
        description="Repair detached table headers in chunked JSON documents.",
    )
    parser.add_argument("--in", dest="input_path", help="Read JSON from a file instead of stdin.")
    parser.add_argument("--out", dest="output_path", help="Write JSON to a file instead of stdout.")
    parser.add_argument(
        "--modify-text",
        action="store_true",
        help="Also rebuild the top-level text field when text_as_html changes.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        payload = _read_input(args.input_path)
        output = transform_json_bytes(
            payload,
            settings=TransformSettings(modify_text=args.modify_text),
            pretty=args.pretty,
        )
        _write_output(args.output_path, output)
    except BrokenPipeError:
        return 0
    except Exception as exc:  # pragma: no cover - exercised through CLI integration tests
        parser.exit(1, f"tablesetter: {exc}\n")

    return 0


def _read_input(input_path: str | None) -> bytes:
    if input_path:
        return Path(input_path).read_bytes()

    if sys.stdin.buffer.isatty():
        raise ValueError("stdin is empty; provide --in or pipe JSON into tablesetter.")

    return sys.stdin.buffer.read()


def _write_output(output_path: str | None, payload: bytes) -> None:
    if output_path:
        Path(output_path).write_bytes(payload)
        return

    sys.stdout.buffer.write(payload)
