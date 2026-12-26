"""Deterministic TF-IDF and term-coverage search over the official text of each subclass."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable
from functools import cache
from typing import Literal, TypedDict

from ._catalog import Catalog, Subclass, load_catalog

_WORD = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    re.findall(
        _WORD,
        "a ao aos as com da das de do dos e em entre etc na nas no nos o os ou para pela pelas "
        "pelo pelos por que se sem sob sobre sua suas seu seus um uma uns umas",
    )
)
_PLURALS = (
    ("oes", "ao"),
    ("aes", "ao"),
    ("ais", "al"),
    ("eis", "el"),
    ("ois", "ol"),
    ("uis", "ul"),
    ("ns", "m"),
    ("res", "r"),
    ("zes", "z"),
    ("ses", "s"),
    ("s", ""),
)
# The score averages two signals: TF-IDF cosine with the best single official phrase, and the
# share of distinct query terms found anywhere in the official text of the subclass.
_PHRASE_WEIGHT = 0.5
_EXCLUSION_OVERLAP = 0.5


class Candidate(TypedDict):
    """A suggested subclass and the official text behind it."""

    code: str
    description: str
    score: float
    matched_text: str
    matched_terms: list[str]
    exclusions: list[str]


class SearchResult(TypedDict):
    """Suggestions for one description. A suggestion is never a confirmed classification."""

    query: str
    status: Literal["candidates", "no_match"]
    unknown_terms: list[str]
    candidates: list[Candidate]


def _stem(word: str) -> str:
    if len(word) > 3 and not word.isdigit():
        for ending, replacement in _PLURALS:
            if word.endswith(ending) and len(word) > len(ending):
                word = word[: -len(ending)] + replacement
                break
    if len(word) > 4 and word[-1] in "aeo":
        word = word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    """Lowercase, strip accents, drop function words and reduce plural and gender endings."""
    plain = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(char for char in plain if not unicodedata.combining(char))
    return [_stem(word) for word in _WORD.findall(plain) if word not in _STOPWORDS]


class Index:
    """In-memory search index of a catalogue. Building it reads no files and writes nothing."""

    def __init__(self, catalog: Catalog) -> None:
        self.catalog = catalog
        self._phrases: list[tuple[int, str]] = []
        vocabularies: list[set[str]] = []
        phrase_terms: list[Counter[str]] = []
        for position, subclass in enumerate(catalog.subclasses):
            vocabulary: set[str] = set()
            for text in _texts(subclass):
                terms = Counter(tokenize(text))
                if terms:
                    self._phrases.append((position, text))
                    phrase_terms.append(terms)
                    vocabulary.update(terms)
            vocabularies.append(vocabulary)
        frequency = Counter(term for vocabulary in vocabularies for term in vocabulary)
        total = len(vocabularies)
        self._idf = {
            term: math.log((1 + total) / (1 + count)) + 1 for term, count in frequency.items()
        }
        self._unknown_idf = math.log(1 + total) + 1
        self._phrase_postings = self._postings(phrase_terms)
        self._owners: dict[str, list[int]] = defaultdict(list)
        for position, vocabulary in enumerate(vocabularies):
            for term in vocabulary:
                self._owners[term].append(position)

    def _postings(self, documents: Iterable[Counter[str]]) -> dict[str, list[tuple[int, float]]]:
        postings: dict[str, list[tuple[int, float]]] = defaultdict(list)
        for position, terms in enumerate(documents):
            weights = self._weights(terms)
            for term, weight in weights.items():
                postings[term].append((position, weight))
        return dict(postings)

    def _weights(self, terms: Counter[str]) -> dict[str, float]:
        raw = {
            term: (1 + math.log(count)) * self._idf.get(term, self._unknown_idf)
            for term, count in terms.items()
        }
        norm = math.sqrt(math.fsum(value * value for value in raw.values()))
        return {term: value / norm for term, value in raw.items()} if norm else {}

    def search(self, description: str, *, top_k: int = 5, min_score: float = 0.3) -> SearchResult:
        """Rank subclasses for a free-text activity description."""
        if not isinstance(description, str) or not description.strip():
            raise ValueError("Description must be nonempty text")
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer")
        if not 0 <= min_score <= 1:
            raise ValueError("min_score must be between 0 and 1")
        query = self._weights(Counter(tokenize(description)))
        phrases: dict[int, float] = defaultdict(float)
        covered: dict[int, int] = defaultdict(int)
        for term, weight in query.items():
            for position, value in self._phrase_postings.get(term, ()):
                phrases[position] += weight * value
            for owner in self._owners.get(term, ()):
                covered[owner] += 1
        best: dict[int, tuple[float, int]] = {}
        for position, score in phrases.items():
            owner = self._phrases[position][0]
            if owner not in best or (score, -position) > (best[owner][0], -best[owner][1]):
                best[owner] = (score, position)
        ranked = sorted(
            (
                (
                    round(
                        _PHRASE_WEIGHT * score + (1 - _PHRASE_WEIGHT) * covered[owner] / len(query),
                        6,
                    ),
                    self.catalog.subclasses[owner],
                    self._phrases[position][1],
                )
                for owner, (score, position) in best.items()
            ),
            key=lambda row: (-row[0], row[1].code),
        )
        candidates = [self._candidate(query, *row) for row in ranked[:top_k] if row[0] >= min_score]
        return {
            "query": description,
            "status": "candidates" if candidates else "no_match",
            "unknown_terms": sorted(term for term in query if term not in self._idf),
            "candidates": candidates,
        }

    def _candidate(
        self, query: dict[str, float], score: float, subclass: Subclass, text: str
    ) -> Candidate:
        found = set(tokenize(text))
        return {
            "code": subclass.formatted,
            "description": subclass.description,
            "score": score,
            "matched_text": text,
            "matched_terms": sorted(term for term in query if term in found),
            "exclusions": [
                line
                for line in subclass.excludes
                if math.fsum(query[term] ** 2 for term in set(tokenize(line)) if term in query)
                >= _EXCLUSION_OVERLAP
            ],
        }


def _texts(subclass: Subclass) -> tuple[str, ...]:
    return (subclass.description, *subclass.activities, *subclass.includes)


@cache
def _default_index() -> Index:
    return Index(load_catalog())


def search(description: str, *, top_k: int = 5, min_score: float = 0.3) -> SearchResult:
    """Search the bundled edition. The index is built once per process."""
    return _default_index().search(description, top_k=top_k, min_score=min_score)
