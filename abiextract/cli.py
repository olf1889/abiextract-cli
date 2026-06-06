"""Command line entry point for the ABI extractor."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .extract import AbiError, event_topics, load_abi, selectors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="abiextract",
        description="Extract function selectors and event topics from an ABI JSON file.",
    )
    parser.add_argument("abi", type=Path, help="path to the ABI JSON document")
    parser.add_argument("--selectors", action="store_true", help="print function selectors only")
    parser.add_argument("--topics", action="store_true", help="print event topic0 hashes only")
    parser.add_argument("--json", dest="as_json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--out", type=Path, help="write output to this file")
    return parser


def collect(args: argparse.Namespace) -> dict:
    """Build the record document described by the parsed arguments."""
    entries = load_abi(args.abi)
    everything = not (args.selectors or args.topics)
    document: dict = {}
    if args.selectors or everything:
        document["selectors"] = [record.as_dict() for record in selectors(entries)]
    if args.topics or everything:
        document["topics"] = [record.as_dict() for record in event_topics(entries)]
    return document


def render_text(document: dict) -> str:
    lines = []
    for record in document.get("selectors", ()):
        lines.append(f"{record['selector']}  {record['signature']}")
    for record in document.get("topics", ()):
        lines.append(f"{record['topic0']}  {record['signature']}  indexed={record['indexed']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        document = collect(args)
    except AbiError as exc:
        print(f"abiextract: {exc}", file=sys.stderr)
        return 2
    if args.as_json:
        text = json.dumps(document, indent=2) + "\n"
    else:
        text = render_text(document) + "\n"
    if args.out is not None:
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
