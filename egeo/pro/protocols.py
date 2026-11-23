"""Extension protocols for optional commercial `egeo_pro` plugins."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from egeo.contracts.models import ConstraintQuery, ProductListing


@runtime_checkable
class BenchmarkPackProvider(Protocol):
    """Protocol for curated industry query packs (e.g. egeo-pro)."""

    def list_packs(self) -> list[str]: ...

    def load_queries(self, pack_name: str, limit: int | None = None) -> list[ConstraintQuery]: ...


@runtime_checkable
class CompetitorFeedProvider(Protocol):
    """Protocol for live competitor discovery (Amazon, Google Shopping, Idealo)."""

    async def fetch_competitors(
        self, target: ProductListing, limit: int = 9
    ) -> list[ProductListing]: ...


@runtime_checkable
class ReportBrandingProvider(Protocol):
    """Protocol for white-label agency report customization."""

    @property
    def brand_name(self) -> str: ...

    @property
    def accent_hex(self) -> str: ...

    @property
    def footer_html(self) -> str: ...
