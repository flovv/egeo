"""Gate-1 Retrieval (BM25) audit, Cold-Start Trust checklist, and Schema.org JSON-LD exporter."""

from __future__ import annotations

import math
import re
from collections import Counter

from egeo.contracts.models import ConstraintQuery, ProductListing
from egeo.contracts.results import AgentReadinessReport, ReadinessCheck

_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "have", "want", "need",
        "looking", "like", "not", "but", "are", "was", "were", "will", "can", "you",
        "your", "our", "their", "about", "into", "over", "under", "more", "most",
        "very", "just", "than", "also", "some", "any", "all", "one", "two", "use",
        "good", "best", "really", "would", "should", "could", "does", "dont", "hate",
        "und", "der", "die", "das", "ein", "eine", "mit", "für", "auf", "ist", "nicht",
        "aber", "oder", "auch", "wie", "bei", "von", "zu", "zum", "zur", "ich", "wir",
    }
)


def _tokenize(text: str) -> list[str]:
    return [
        tok
        for tok in re.findall(r"[a-zA-ZäöüÄÖÜß0-9]+", text.lower())
        if len(tok) > 2 and tok not in _STOPWORDS
    ]


def _bm25_ranks(
    target_id: str,
    corpus: list[ProductListing],
    queries: list[ConstraintQuery],
    *,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[int]:
    """Compute 1-based BM25 lexical retrieval ranks for `target_id` across `queries`."""
    docs = {p.id: _tokenize(p.render_for_reranker(include_specs=True)) for p in corpus}
    n_docs = len(docs)
    if n_docs == 0:
        return []
    avg_dl = sum(len(toks) for toks in docs.values()) / max(n_docs, 1)

    df: Counter[str] = Counter()
    tf_by_doc: dict[str, Counter[str]] = {}
    for pid, toks in docs.items():
        counts = Counter(toks)
        tf_by_doc[pid] = counts
        for term in counts:
            df[term] += 1

    ranks: list[int] = []
    for q in queries:
        q_terms = _tokenize(q.text)
        scored: list[tuple[float, str]] = []
        for pid, toks in docs.items():
            dl = len(toks)
            tf_map = tf_by_doc[pid]
            score = 0.0
            for term in q_terms:
                freq = tf_map.get(term, 0)
                if freq == 0:
                    continue
                n_qi = df.get(term, 0)
                idf = math.log(1.0 + (n_docs - n_qi + 0.5) / (n_qi + 0.5))
                denom = freq + k1 * (1.0 - b + b * dl / max(avg_dl, 1.0))
                score += idf * (freq * (k1 + 1.0)) / max(denom, 1e-9)
            scored.append((score, pid))
        scored.sort(key=lambda item: (-item[0], item[1]))
        ranked_ids = [pid for _, pid in scored]
        ranks.append(ranked_ids.index(target_id) + 1)
    return ranks


def build_schema_org_jsonld(listing: ProductListing) -> dict[str, object]:
    """Generate machine-readable Schema.org `Product` JSON-LD for agentic discovery."""
    offer: dict[str, object] = {
        "@type": "Offer",
        "availability": (
            "https://schema.org/InStock" if listing.in_stock else "https://schema.org/OutOfStock"
        ),
        "priceCurrency": listing.currency,
    }
    if listing.price is not None:
        offer["price"] = f"{listing.price:.2f}"
    if listing.url:
        offer["url"] = listing.url
    if listing.return_window_days is not None:
        offer["hasMerchantReturnPolicy"] = {
            "@type": "MerchantReturnPolicy",
            "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
            "merchantReturnDays": listing.return_window_days,
        }
    if listing.shipping_days is not None:
        offer["shippingDetails"] = {
            "@type": "OfferShippingDetails",
            "deliveryTime": {
                "@type": "ShippingDeliveryTime",
                "transitTime": {
                    "@type": "QuantitativeValue",
                    "minValue": 1,
                    "maxValue": listing.shipping_days,
                    "unitCode": "DAY",
                },
            },
        }

    schema: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": "Product",
        "sku": listing.id,
        "name": listing.title,
        "description": listing.description,
        "offers": offer,
    }
    if listing.brand:
        schema["brand"] = {"@type": "Brand", "name": listing.brand}
    if listing.url:
        schema["url"] = listing.url
    if listing.rating is not None and listing.review_count:
        schema["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": round(listing.rating, 2),
            "reviewCount": listing.review_count,
        }

    additional_props: list[dict[str, object]] = [
        {
            "@type": "PropertyValue",
            "name": key,
            "value": ", ".join(val) if isinstance(val, list) else str(val),
        }
        for key, val in listing.specs.items()
    ]
    for excl in listing.exclusions:
        additional_props.append(
            {"@type": "PropertyValue", "name": "not_suitable_for", "value": excl}
        )
    if additional_props:
        schema["additionalProperty"] = additional_props

    return schema


def audit_agent_readiness(
    listing: ProductListing,
    *,
    queries: list[ConstraintQuery] | None = None,
    competitors: list[ProductListing] | None = None,
    top_k: int = 10,
) -> AgentReadinessReport:
    """Audit Gate-1 Retrieval readiness, Cold-Start Trust signals, and Schema.org completeness."""
    checks: list[ReadinessCheck] = []
    points = 0.0
    max_points = 0.0

    def _add(code: str, weight: float, status: str, message: str, rec: str | None = None) -> None:
        nonlocal points, max_points
        max_points += weight
        if status == "pass":
            points += weight
        elif status == "warn":
            points += weight * 0.5
        checks.append(
            ReadinessCheck(
                code=code,
                status=status,  # type: ignore[arg-type]
                message=message,
                recommendation=rec,
            )
        )

    # 1. Pricing & Inventory Availability (mandatory for transactional shopping agents)
    if listing.price is not None and listing.in_stock:
        _add("offer_availability", 15.0, "pass", f"In stock at {listing.price:.2f} {listing.currency}.")
    elif not listing.in_stock:
        _add(
            "offer_availability",
            15.0,
            "fail",
            "Product is marked out of stock.",
            "Shopping agents filter out unavailable offers; sync real-time inventory.",
        )
    else:
        _add(
            "offer_availability",
            15.0,
            "fail",
            "Missing structured price.",
            "Populate `price` and `currency` so agents can evaluate budget constraints.",
        )

    # 2. Structured PIM Specifications
    if len(listing.specs) >= 4:
        _add("structured_specs", 20.0, "pass", f"{len(listing.specs)} structured specs present.")
    elif len(listing.specs) >= 1:
        _add(
            "structured_specs",
            20.0,
            "warn",
            f"Only {len(listing.specs)} structured spec(s) present.",
            "Add concrete material, dimensions, maintenance, compatibility, and warranty specs.",
        )
    else:
        _add(
            "structured_specs",
            20.0,
            "fail",
            "No structured specs provided.",
            "Extract verifiable PIM attributes into `specs` and Schema.org `additionalProperty`.",
        )

    # 3. Explicit Exclusions / Negative Constraints
    if listing.exclusions:
        _add("explicit_exclusions", 10.0, "pass", f"{len(listing.exclusions)} explicit exclusion(s) documented.")
    else:
        _add(
            "explicit_exclusions",
            10.0,
            "warn",
            "No explicit exclusions ('Not suitable for...') listed.",
            "State clear limitations to reduce returns and increase LLM re-ranker trust.",
        )

    # 4. Fulfillment & Return Policy (critical friction reducer for new brands)
    if listing.return_window_days is not None and listing.shipping_days is not None:
        _add(
            "fulfillment_policy",
            15.0,
            "pass",
            f"{listing.shipping_days}-day shipping and {listing.return_window_days}-day returns declared.",
        )
    elif listing.return_window_days is not None or listing.shipping_days is not None:
        _add(
            "fulfillment_policy",
            15.0,
            "warn",
            "Partial fulfillment metadata (missing either shipping or return window).",
            "Declare both `shipping_days` and `return_window_days` in Schema.org Offer.",
        )
    else:
        _add(
            "fulfillment_policy",
            15.0,
            "fail",
            "No shipping or return policy metadata.",
            "New agent-first brands should publish clear shipping & generous return windows (e.g. 30-60 days).",
        )

    # 5. Cold-Start Trust (Reviews or Earned Third-Party Citations)
    has_reviews = (listing.review_count or 0) >= 10 and (listing.rating or 0.0) >= 4.0
    if has_reviews or listing.third_party_mentions:
        _add(
            "trust_social_proof",
            20.0,
            "pass",
            "Verified social proof or third-party citations present.",
        )
    else:
        _add(
            "trust_social_proof",
            20.0,
            "warn",
            "Cold-start brand: fewer than 10 reviews and no third-party citations.",
            "Seed verified early-buyer reviews and earned third-party mentions (Reddit, review sites) alongside strong specs.",
        )

    # 6. Gate-1 Retrieval (BM25 Recall & Missing Vocabulary)
    recall_at_k: float | None = None
    mean_bm25_rank: float | None = None
    missing_terms: list[str] = []

    if queries:
        listing_tokens = set(_tokenize(listing.render_for_reranker(include_specs=True)))
        q_term_freq: Counter[str] = Counter()
        for q in queries:
            for tok in set(_tokenize(q.text)):
                if tok not in listing_tokens:
                    q_term_freq[tok] += 1
        missing_terms = [term for term, _ in q_term_freq.most_common(12)]

        if competitors:
            corpus = [listing, *competitors]
            ranks = _bm25_ranks(listing.id, corpus, queries)
            if ranks:
                mean_bm25_rank = round(sum(ranks) / len(ranks), 4)
                recall_at_k = round(sum(1 for r in ranks if r <= top_k) / len(ranks), 4)
                if recall_at_k >= 0.8:
                    _add(
                        "gate1_retrieval",
                        20.0,
                        "pass",
                        f"Gate-1 BM25 Recall@{top_k} is {recall_at_k:.0%} (mean rank #{mean_bm25_rank:.2f}).",
                    )
                elif recall_at_k >= 0.5:
                    _add(
                        "gate1_retrieval",
                        20.0,
                        "warn",
                        f"Gate-1 BM25 Recall@{top_k} is {recall_at_k:.0%} (mean rank #{mean_bm25_rank:.2f}).",
                        f"Address vocabulary gaps in your listing if factually true: {', '.join(missing_terms[:6])}.",
                    )
                else:
                    _add(
                        "gate1_retrieval",
                        20.0,
                        "fail",
                        f"Low Gate-1 BM25 Recall@{top_k}: {recall_at_k:.0%} (mean rank #{mean_bm25_rank:.2f}).",
                        f"Your product risks not entering Top-{top_k} retrieval. Missing buyer terms: {', '.join(missing_terms[:6])}.",
                    )

    score = round((points / max_points) * 100.0, 1) if max_points > 0 else 0.0
    return AgentReadinessReport(
        product_id=listing.id,
        agent_readiness_score=score,
        checks=checks,
        recall_at_k=recall_at_k,
        top_k=top_k,
        mean_bm25_rank=mean_bm25_rank,
        missing_query_terms=missing_terms,
        json_ld=build_schema_org_jsonld(listing),
    )
