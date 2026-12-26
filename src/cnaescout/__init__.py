"""CNAEScout public API."""

from ._catalog import Catalog, Subclass, load_catalog, normalize_code
from ._search import Candidate, Index, SearchResult, search
from ._version import __version__

__all__ = [
    "Candidate",
    "Catalog",
    "Index",
    "SearchResult",
    "Subclass",
    "__version__",
    "load_catalog",
    "normalize_code",
    "search",
]
