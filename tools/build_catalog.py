"""Build the bundled catalogue from the JSON published by the IBGE CNAE API.

Usage: python tools/build_catalog.py subclasses.json --retrieved 2026-12-26
Source: https://servicodados.ibge.gov.br/api/v2/cnae/subclasses
The output is deterministic: the same input always yields the same bytes.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from cnaescout._catalog import SOURCE_URL, parse_ibge

TARGET = Path(__file__).parent.parent / "src" / "cnaescout" / "data" / "cnae-subclasses-2.3.json.gz"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--edition", default="CNAE-Subclasses 2.3")
    parser.add_argument("--retrieved", required=True, help="Download date, YYYY-MM-DD")
    args = parser.parse_args()
    raw = args.source.read_bytes()
    document = {
        "edition": args.edition,
        "source": SOURCE_URL,
        "retrieved": args.retrieved,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "subclasses": parse_ibge(json.loads(raw.decode("utf-8"))),
    }
    payload = json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))
    print(f"{TARGET.name}: {len(document['subclasses'])} subclasses, {TARGET.stat().st_size} bytes")


if __name__ == "__main__":
    main()
