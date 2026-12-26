"""Command-line interface. Inputs are never modified and outputs are never overwritten."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

from ._catalog import load_catalog
from ._search import Index
from ._version import __version__


def _rows(path: Path, id_column: str, text_column: str) -> list[tuple[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        headers = list(reader.fieldnames or [])
        if len(set(headers)) != len(headers):
            raise ValueError("Duplicate input column names")
        missing = [name for name in (id_column, text_column) if name not in headers]
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(missing)}")
        rows = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed CSV row {reader.line_num}")
            rows.append((row[id_column], row[text_column]))
    ids = [identifier for identifier, _ in rows]
    if any(not identifier.strip() for identifier in ids) or len(set(ids)) != len(ids):
        raise ValueError(f"{id_column} must be nonempty and unique")
    return rows


def _batch(index: Index, args: argparse.Namespace) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for identifier, text in _rows(args.input, args.id_column, args.text_column):
        if text.strip():
            found = index.search(text, top_k=args.top_k, min_score=args.min_score)
            results.append({"id": identifier, **found})
        else:
            results.append({"id": identifier, "query": text, "status": "empty_description"})
    return results


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cnaescout")
    parser.add_argument("--version", action="version", version=__version__)
    source = argparse.ArgumentParser(add_help=False)
    source.add_argument("--catalog", type=Path, help="JSON saved from the IBGE CNAE API")
    source.add_argument("--edition", help="Edition name; required with --catalog")
    source.add_argument("-o", "--output", type=Path, help="New JSON path; defaults to stdout")
    ranking = argparse.ArgumentParser(add_help=False)
    ranking.add_argument("--top-k", type=int, default=5)
    ranking.add_argument("--min-score", type=float, default=0.3)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser(
        "search", parents=[source, ranking], help="Suggest subclasses for one description"
    )
    one.add_argument("description")
    many = commands.add_parser(
        "batch", parents=[source, ranking], help="Suggest subclasses for each row of a CSV"
    )
    many.add_argument("input", type=Path)
    many.add_argument("--id-column", default="id")
    many.add_argument("--text-column", default="description")
    show = commands.add_parser("show", parents=[source], help="Official text of one subclass")
    show.add_argument("code")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        catalog = load_catalog(args.catalog, edition=args.edition)
        payload: dict[str, Any] = {"catalog": catalog.provenance()}
        if args.command == "show":
            try:
                subclass = catalog.get(args.code)
            except KeyError:
                raise ValueError(f"{args.code} is not in {catalog.edition}") from None
            payload["subclass"] = {
                "code": subclass.formatted,
                "description": subclass.description,
                "section": subclass.section,
                "class_description": subclass.class_description,
                "includes": subclass.includes,
                "excludes": subclass.excludes,
                "activities": subclass.activities,
            }
        elif args.command == "search":
            payload["result"] = Index(catalog).search(
                args.description, top_k=args.top_k, min_score=args.min_score
            )
        else:
            payload["results"] = _batch(Index(catalog), args)
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as file:
                file.write(text)
        else:
            sys.stdout.buffer.write(text.encode("utf-8"))
            sys.stdout.buffer.flush()
    except (OSError, ValueError, csv.Error) as error:
        print(f"cnaescout: {error}", file=sys.stderr)
        return 2
    return 0
