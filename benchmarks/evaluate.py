"""Measure retrieval quality. Run: python benchmarks/evaluate.py

Two honest but limited measurements:
1. everyday.csv: short colloquial descriptions written and labelled by the package author.
   The "dev" split guided design choices; only the "test" split is reported as a result.
2. held-out catalogue phrases: official activity phrases removed from the index and used as
   queries. They share the official vocabulary, so this is easier than real user text.
The baseline ranks subclasses by the number of query words found in their official text.
"""

from __future__ import annotations

import csv
import dataclasses
import hashlib
import platform
import time
from pathlib import Path

from cnaescout import Catalog, Index, load_catalog, normalize_code
from cnaescout._search import _texts, tokenize

Case = tuple[str, str]


def held_out(catalog: Catalog, share: int = 10) -> tuple[Catalog, list[Case]]:
    """Remove one phrase in `share`, chosen by hash, from subclasses with enough phrases.

    Even positions were used to choose the scoring formula; only odd positions are reported.
    """
    kept, cases = [], []
    for subclass in catalog.subclasses:
        stay = []
        for text in subclass.activities:
            digest = int(hashlib.sha256(text.encode()).hexdigest(), 16)
            if len(subclass.activities) >= 5 and digest % share == 0:
                cases.append((text, subclass.code))
            else:
                stay.append(text)
        kept.append(dataclasses.replace(subclass, activities=tuple(stay)))
    return dataclasses.replace(catalog, subclasses=tuple(kept)), cases[1::2]


def ranks(index: Index, cases: list[Case]) -> list[int]:
    found = []
    for text, expected in cases:
        result = index.search(text, top_k=10)
        codes = [normalize_code(item["code"]) for item in result["candidates"]]
        found.append(codes.index(expected) + 1 if expected in codes else 0)
    return found


def baseline(catalog: Catalog, cases: list[Case]) -> list[int]:
    words = [
        (item.code, {word for text in _texts(item) for word in tokenize(text)})
        for item in catalog.subclasses
    ]
    found = []
    for text, expected in cases:
        query = set(tokenize(text))
        order = sorted(words, key=lambda row: (-len(query & row[1]), row[0]))
        codes = [code for code, _ in order[:10]]
        found.append(codes.index(expected) + 1 if expected in codes else 0)
    return found


def report(name: str, found: list[int]) -> None:
    total = len(found)
    hits = [sum(0 < rank <= k for rank in found) for k in (1, 3, 5)]
    print(
        f"{name:32} n={total:5} "
        + " ".join(f"top{k}={hit / total:.1%}" for k, hit in zip((1, 3, 5), hits, strict=True))
    )


def main() -> None:
    catalog = load_catalog()
    print(f"{catalog.edition} | Python {platform.python_version()} | {platform.system()}")
    start = time.perf_counter()
    index = Index(catalog)
    print(f"index built in {time.perf_counter() - start:.2f} s")
    with (Path(__file__).parent / "everyday.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    for split in ("dev", "test"):
        cases = [(row["description"], row["expected"]) for row in rows if row["split"] == split]
        found = ranks(index, cases)
        report(f"everyday {split}", found)
        report(f"everyday {split} (baseline)", baseline(catalog, cases))
        if split == "dev":
            for (text, expected), rank in zip(cases, found, strict=True):
                if rank != 1:
                    print(f"    rank {rank or '>10'}: {text} -> {expected}")
    reduced, cases = held_out(catalog)
    smaller = Index(reduced)
    start = time.perf_counter()
    found = ranks(smaller, cases)
    print(f"{1000 * (time.perf_counter() - start) / len(cases):.1f} ms per search")
    report("held-out phrases", found)
    report("held-out phrases (baseline)", baseline(reduced, cases))


if __name__ == "__main__":
    main()
