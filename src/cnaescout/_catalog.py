"""Official CNAE catalogue: parsing, validation and lookup."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from dataclasses import dataclass, field
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

SOURCE_URL = "https://servicodados.ibge.gov.br/api/v2/cnae/subclasses"
_BUNDLED = "cnae-subclasses-2.3.json.gz"
_LINE = re.compile(r"\r?\n\s*-+\s*|\r?\n")


@dataclass(frozen=True, slots=True)
class Subclass:
    """One CNAE subclass with the official text that supports a suggestion."""

    code: str
    description: str
    section: str
    division: str
    group: str
    class_code: str
    class_description: str
    activities: tuple[str, ...]
    includes: tuple[str, ...]
    excludes: tuple[str, ...]

    @property
    def formatted(self) -> str:
        """Code in the official layout, such as 5611-2/01."""
        return f"{self.code[:4]}-{self.code[4]}/{self.code[5:]}"


@dataclass(frozen=True, slots=True)
class Catalog:
    """A versioned edition of the taxonomy."""

    edition: str
    source: str
    retrieved: str
    source_sha256: str
    subclasses: tuple[Subclass, ...]
    _by_code: dict[str, Subclass] = field(repr=False, compare=False)

    def get(self, code: str) -> Subclass:
        """Find a subclass by code, with or without punctuation. Unknown codes raise KeyError."""
        return self._by_code[normalize_code(code)]

    def provenance(self) -> dict[str, str | int]:
        return {
            "edition": self.edition,
            "source": self.source,
            "retrieved": self.retrieved,
            "source_sha256": self.source_sha256,
            "subclasses": len(self.subclasses),
        }


def normalize_code(code: str) -> str:
    """Return the seven digits of a subclass code. Missing leading zeros are never restored."""
    if not isinstance(code, str):
        raise ValueError("CNAE code must be text; numbers lose leading zeros")
    match = re.fullmatch(r"\s*(\d{4})-?(\d)/?(\d{2})\s*", code, flags=re.ASCII)
    if match is None:
        raise ValueError(f"Invalid CNAE subclass code: {code!r}")
    return "".join(match.groups())


def _notes(texts: list[str]) -> tuple[list[str], list[str]]:
    """Split the official notes into what a subclass covers and what it does not."""
    includes: list[str] = []
    excludes: list[str] = []
    for text in texts:
        head, *lines = [part.strip() for part in _LINE.split(text)]
        opening = re.match(r"Esta (?:sub)?classe (NÃO )?compreende[^-]*-*\s*", head)
        if opening:
            lines.insert(0, head[opening.end() :])
        else:
            lines.insert(0, head)
        target = excludes if opening and opening.group(1) else includes
        target.extend(line.strip(" -;") for line in lines if line.strip(" -;"))
    return includes, excludes


def parse_ibge(items: Any) -> list[dict[str, Any]]:
    """Convert the IBGE API payload to the compact layout, sorted by code."""
    if not isinstance(items, list) or not items:
        raise ValueError("Expected a nonempty list of subclasses")
    rows = []
    for item in items:
        try:
            klass = item["classe"]
            group = klass["grupo"]
            includes, excludes = _notes(item.get("observacoes") or [])
            rows.append(
                {
                    "code": item["id"],
                    "description": item["descricao"].strip(),
                    "section": group["divisao"]["secao"]["id"],
                    "division": group["divisao"]["id"],
                    "group": group["id"],
                    "class_code": klass["id"],
                    "class_description": klass["descricao"].strip(),
                    "activities": [
                        text.strip() for text in item.get("atividades") or [] if text.strip()
                    ],
                    "includes": includes,
                    "excludes": excludes,
                }
            )
        except (KeyError, TypeError, AttributeError) as error:
            raise ValueError(f"Unexpected IBGE subclass layout: {error!r}") from error
    return sorted(rows, key=lambda row: str(row["code"]))


def _subclass(row: dict[str, Any]) -> Subclass:
    fields: dict[str, Any] = {
        key: tuple(value) if isinstance(value, list) else value for key, value in row.items()
    }
    return Subclass(**fields)


def _build(document: dict[str, Any]) -> Catalog:
    subclasses = tuple(_subclass(row) for row in document["subclasses"])
    by_code: dict[str, Subclass] = {}
    for subclass in subclasses:
        if normalize_code(subclass.code) != subclass.code or subclass.code in by_code:
            raise ValueError(f"Invalid or duplicate subclass code: {subclass.code!r}")
        by_code[subclass.code] = subclass
    return Catalog(
        edition=document["edition"],
        source=document["source"],
        retrieved=document["retrieved"],
        source_sha256=document["source_sha256"],
        subclasses=subclasses,
        _by_code=by_code,
    )


@cache
def _bundled() -> Catalog:
    data = resources.files("cnaescout").joinpath("data", _BUNDLED).read_bytes()
    return _build(json.loads(gzip.decompress(data).decode("utf-8")))


def load_catalog(
    path: str | Path | None = None, *, edition: str | None = None, retrieved: str = "unknown"
) -> Catalog:
    """Load the bundled edition, or import a JSON file saved from the IBGE API.

    An imported file needs an explicit ``edition``, because the payload does not declare one.
    """
    if path is None:
        if edition is not None:
            raise ValueError("edition only applies to an imported file")
        return _bundled()
    if not edition:
        raise ValueError("An imported catalogue requires its edition")
    raw = Path(path).read_bytes()
    return _build(
        {
            "edition": edition,
            "source": Path(path).name,
            "retrieved": retrieved,
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "subclasses": parse_ibge(json.loads(raw.decode("utf-8-sig"))),
        }
    )
