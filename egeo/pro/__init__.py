"""Optional `egeo_pro` plugin discovery."""

from __future__ import annotations

import importlib
from types import ModuleType

from egeo.pro.protocols import (
    BenchmarkPackProvider,
    CompetitorFeedProvider,
    ReportBrandingProvider,
)


def load_pro_module() -> ModuleType | None:
    """Return the installed `egeo_pro` module if available, else None."""
    try:
        return importlib.import_module("egeo_pro")
    except ImportError:
        return None


def is_pro_installed() -> bool:
    """Check whether the optional commercial `egeo_pro` package is installed."""
    return load_pro_module() is not None


__all__ = [
    "BenchmarkPackProvider",
    "CompetitorFeedProvider",
    "ReportBrandingProvider",
    "is_pro_installed",
    "load_pro_module",
]
