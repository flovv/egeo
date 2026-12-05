"""Core Pydantic v2 input models for egeo."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, model_validator

SpecValue = str | int | float | bool | list[str]


class ProductListing(BaseModel):
    """Canonical representation of an e-commerce product listing.

    Separates unstructured listing copy from structured PIM specs and explicit
    exclusions (negative constraints), which LLM re-rankers weigh heavily.
    """

    id: str = Field(..., min_length=1, description="Unique product identifier (SKU / ASIN / slug).")
    title: str = Field(..., min_length=1, description="Product title.")
    description: str = Field(..., min_length=1, description="Main product description / bullet copy.")
    specs: dict[str, SpecValue] = Field(
        default_factory=dict,
        description="Structured ground-truth specifications (dimensions, material, warranty, etc.).",
    )
    exclusions: list[str] = Field(
        default_factory=list,
        description="Explicit negative constraints (e.g. 'Not suitable for induction cooktops').",
    )
    price: float | None = Field(default=None, ge=0.0, description="Optional product price.")
    currency: str = Field(default="EUR", description="ISO 4217 currency code.")
    brand: str | None = Field(default=None, description="Brand or manufacturer name.")
    url: str | None = Field(default=None, description="Optional canonical product URL.")
    rating: float | None = Field(
        default=None, ge=0.0, le=5.0, description="Average star rating (0.0-5.0)."
    )
    review_count: int | None = Field(
        default=None, ge=0, description="Number of verified customer reviews (0 for cold-start launch)."
    )
    shipping_days: int | None = Field(
        default=None, ge=0, description="Estimated delivery time in days."
    )
    return_window_days: int | None = Field(
        default=None, ge=0, description="Return / trial window in days (e.g. 30, 60)."
    )
    in_stock: bool = Field(default=True, description="Current inventory availability.")
    third_party_mentions: list[str] = Field(
        default_factory=list,
        description="Earned media / third-party citations (e.g. 'Wirecutter pick', 'r/BuyItForLife').",
    )
    metadata: dict[str, Any] = Field(default_factory=dict, description="Arbitrary extra fields.")

    def render_for_reranker(self, *, include_specs: bool = False) -> str:
        """Render the listing into a clean, compact text block for an LLM re-ranker.

        By default (`include_specs=False`), only the public storefront copy (`title`, `brand`,
        `price`, trust/fulfillment signals, `description`) is shown to the re-ranker, mirroring
        real e-commerce RAG feeds. Set `include_specs=True` when passing full PIM ground-truth
        data to the GEO rewriter or pre-testing specs.
        """
        lines: list[str] = [f"Title: {self.title}"]
        if self.brand:
            lines.append(f"Brand: {self.brand}")
        if self.price is not None:
            lines.append(f"Price: {self.price:.2f} {self.currency}")
        if not self.in_stock:
            lines.append("Availability: Out of stock")
        if self.rating is not None or self.review_count is not None:
            r_str = f"{self.rating:.1f}/5.0" if self.rating is not None else "unrated"
            c_str = f"{self.review_count} reviews" if self.review_count is not None else "unknown count"
            lines.append(f"Reviews: {r_str} ({c_str})")
        fulfillment: list[str] = []
        if self.shipping_days is not None:
            fulfillment.append(f"{self.shipping_days}-day shipping")
        if self.return_window_days is not None:
            fulfillment.append(f"{self.return_window_days}-day returns")
        if fulfillment:
            lines.append("Fulfillment: " + ", ".join(fulfillment))
        if self.third_party_mentions:
            lines.append("Third-Party Mentions: " + "; ".join(self.third_party_mentions))
        lines.append(f"Description: {self.description}")
        if include_specs and self.specs:
            spec_parts = []
            for key, val in self.specs.items():
                formatted = ", ".join(val) if isinstance(val, list) else str(val)
                spec_parts.append(f"{key}: {formatted}")
            lines.append("Specifications: " + "; ".join(spec_parts))
        if include_specs and self.exclusions:
            lines.append("Not suitable for / Limitations: " + "; ".join(self.exclusions))
        return "\n".join(lines)

    def ground_truth_corpus(self) -> str:
        """Return all verified factual fields concatenated for fact-checking."""
        parts = [self.title, self.description]
        if self.brand:
            parts.append(f"Brand: {self.brand}")
        if self.price is not None:
            parts.append(f"Price: {self.price:.2f} {self.currency}")
        if self.rating is not None:
            parts.append(f"Rating: {self.rating:.1f}/5.0")
        if self.review_count is not None:
            parts.append(f"Reviews: {self.review_count}")
        if self.shipping_days is not None:
            parts.append(f"Shipping: {self.shipping_days} days")
        if self.return_window_days is not None:
            parts.append(f"Returns: {self.return_window_days} days")
        for mention in self.third_party_mentions:
            parts.append(f"Mention: {mention}")
        for key, val in self.specs.items():
            formatted = ", ".join(val) if isinstance(val, list) else str(val)
            parts.append(f"{key}: {formatted}")
        for item in self.exclusions:
            parts.append(f"Exclusion: {item}")
        return "\n".join(parts)


class ConstraintQuery(BaseModel):
    """Long-form conversational shopping query with explicit constraints."""

    id: str = Field(..., min_length=1, description="Unique query identifier.")
    text: str = Field(..., min_length=1, description="Natural-language multi-sentence shopping query.")
    category: str | None = Field(default=None, description="Product category label.")
    hard_constraints: list[str] = Field(
        default_factory=list,
        description="Must-have buyer constraints extracted from the query.",
    )
    soft_preferences: list[str] = Field(
        default_factory=list,
        description="Nice-to-have buyer preferences.",
    )


class CandidateSet(BaseModel):
    """Fixed retrieval candidate pool for a single query (Stage 1 output -> Stage 2 input)."""

    query: ConstraintQuery
    target_product_id: str = Field(..., min_length=1)
    candidates: list[ProductListing] = Field(..., min_length=2)

    @model_validator(mode="after")
    def _validate_target_present(self) -> CandidateSet:
        ids = [c.id for c in self.candidates]
        if len(ids) != len(set(ids)):
            raise ValueError("Candidate listings within a CandidateSet must have unique IDs.")
        if self.target_product_id not in ids:
            raise ValueError(
                f"target_product_id '{self.target_product_id}' not found in candidates: {ids}"
            )
        return self

    def with_replaced_target(self, new_target: ProductListing) -> CandidateSet:
        """Return a shallow copy with the target listing replaced by `new_target`."""
        updated = [
            new_target.model_copy(update={"id": self.target_product_id})
            if c.id == self.target_product_id
            else c
            for c in self.candidates
        ]
        return CandidateSet(
            query=self.query,
            target_product_id=self.target_product_id,
            candidates=updated,
        )


class DatasetBundle(BaseModel):
    """Self-contained dataset bundle loaded from JSON/directory for CLI and MCP workflows."""

    target: ProductListing
    competitors: list[ProductListing] = Field(..., min_length=1)
    queries: list[ConstraintQuery] = Field(..., min_length=1)

    def to_candidate_sets(self) -> list[CandidateSet]:
        """Build one CandidateSet per query using the shared competitor pool."""
        candidates = [self.target, *self.competitors]
        return [
            CandidateSet(
                query=q,
                target_product_id=self.target.id,
                candidates=candidates,
            )
            for q in self.queries
        ]


class ConsumerPersona(BaseModel):
    """Target consumer segment for concept and product-spec pre-testing."""

    id: str = Field(..., min_length=1, description="Unique persona identifier (e.g. 'budget_family').")
    name: str = Field(..., min_length=1, description="Human-readable persona label.")
    description: str = Field(
        ...,
        min_length=1,
        description="Buyer priorities, budget bounds, use-cases, and pain points.",
    )
    queries: list[ConstraintQuery] = Field(
        default_factory=list,
        description="Optional pre-authored queries. If empty, egeo synthesizes queries automatically.",
    )


class SpecVariant(BaseModel):
    """Candidate product concept / spec bundle evaluated in a pretest matrix."""

    id: str = Field(..., min_length=1, description="Unique variant identifier (e.g. 'v_pro_119').")
    name: str = Field(..., min_length=1, description="Human-readable variant label.")
    listing: ProductListing

