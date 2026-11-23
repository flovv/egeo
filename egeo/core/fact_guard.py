"""Two-stage Fact-Guard: deterministic numeric/attribute guard + atomic claim entailment."""

from __future__ import annotations

import re

from egeo.contracts.models import ProductListing
from egeo.contracts.results import FactualityAudit, FactualityClaim
from egeo.core.prompts import FACT_AUDITOR_SYSTEM_PROMPT
from egeo.integrations.llm import LLMClient, extract_json_object

# Extracts numeric values paired with common e-commerce units (DE + EN)
_NUMERIC_UNIT_RE = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s*"
    r"(mm|cm|m|inch|in|ft|kg|g|mg|lb|lbs|oz|l|ml|w|kw|v|mah|ah|°c|°f|%|"
    r"years?|yrs?|months?|jahre?n?|monate?n?|eur|€|\$|usd|pieces?|pcs|teile?n?|hrc)\b",
    re.IGNORECASE,
)

# High-risk certification / safety / compliance keywords that must never be hallucinated
_HIGH_RISK_KEYWORDS: tuple[str, ...] = (
    "dishwasher-safe",
    "dishwasher safe",
    "spülmaschinenfest",
    "bpa-free",
    "bpa free",
    "bpa-frei",
    "waterproof",
    "wasserdicht",
    "ip67",
    "ip68",
    "tüv",
    "ce-certified",
    "fda-approved",
    "lifetime warranty",
    "lebenslange garantie",
    "organic",
    "bio-zertifiziert",
    "induction",
    "induktionsgeeignet",
    "nsf-certified",
)


def _normalize_number(num_str: str) -> str:
    return num_str.replace(",", ".").rstrip("0").rstrip(".") or "0"


def run_deterministic_guard(
    original: ProductListing,
    rewritten_text: str,
) -> list[str]:
    """Check rewritten copy for ungrounded numbers/units or invented compliance claims.

    Runs locally with zero LLM cost.
    """
    violations: list[str] = []
    gt_corpus = original.ground_truth_corpus()
    gt_lower = gt_corpus.lower()
    rw_lower = rewritten_text.lower()

    # 1. Extract all ground-truth numbers (with or without units) so "10" in "10-year" matches "10 years"
    gt_numbers = {_normalize_number(n) for n in re.findall(r"\b\d+(?:[.,]\d+)?\b", gt_corpus)}

    for num_raw, unit in _NUMERIC_UNIT_RE.findall(rewritten_text):
        norm = _normalize_number(num_raw)
        if norm not in gt_numbers:
            violations.append(
                f"Ungrounded numeric claim '{num_raw} {unit}' not present in original specs."
            )

    # 2. Check high-risk certification / safety / warranty keywords
    for kw in _HIGH_RISK_KEYWORDS:
        if kw in rw_lower and kw not in gt_lower:
            # Allow negative phrasing if the exclusion mentions it ("not dishwasher-safe")
            neg_pattern = rf"(not|non|nicht|keine?)\s+{re.escape(kw)}"
            if re.search(neg_pattern, rw_lower):
                continue
            violations.append(
                f"Ungrounded high-risk attribute '{kw}' not supported by source listing/specs."
            )

    # Deduplicate while preserving order
    return list(dict.fromkeys(violations))


async def audit_factuality_async(
    *,
    original: ProductListing,
    rewritten: ProductListing | str,
    llm_client: LLMClient | None = None,
    judge_model: str = "openai/gpt-4.1-mini",
    strict: bool = True,
) -> FactualityAudit:
    """Run the two-stage Fact-Guard on a rewritten listing.

    Stage 1: Deterministic numeric/unit + compliance-keyword guard (always runs).
    Stage 2: LLM atomic claim entailment audit (runs when `llm_client` is provided).

    With `strict=True` (default), any deterministic violation, unsupported claim, or
    contradicted claim causes `passed=False`. With `strict=False`, only deterministic
    violations and `contradicted` claims fail the gate.
    """
    rewritten_text = (
        f"{rewritten.title}\n{rewritten.description}"
        if isinstance(rewritten, ProductListing)
        else rewritten
    )

    det_violations = run_deterministic_guard(original, rewritten_text)
    claims: list[FactualityClaim] = []

    if llm_client is not None:
        user_prompt = (
            f"GROUND TRUTH:\n{original.ground_truth_corpus()}\n\n"
            f"REWRITTEN LISTING:\n{rewritten_text}"
        )
        resp = await llm_client.complete(
            model=judge_model,
            system_prompt=FACT_AUDITOR_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.0,
            json_mode=True,
        )
        try:
            data = extract_json_object(resp.content)
            for item in data.get("claims", []):
                verdict = str(item.get("verdict", "unsupported")).lower()
                if verdict not in {"entailed", "unsupported", "contradicted"}:
                    verdict = "unsupported"
                claims.append(
                    FactualityClaim(
                        claim=str(item.get("claim", "")),
                        verdict=verdict,  # type: ignore[arg-type]
                        evidence=item.get("evidence"),
                    )
                )
        except Exception as exc:  # noqa: BLE001
            det_violations.append(f"Factuality judge parse error: {exc}")

    unsupported_count = sum(1 for c in claims if c.verdict == "unsupported")
    contradicted_count = sum(1 for c in claims if c.verdict == "contradicted")

    if strict:
        passed = (
            len(det_violations) == 0 and unsupported_count == 0 and contradicted_count == 0
        )
    else:
        passed = len(det_violations) == 0 and contradicted_count == 0

    if passed:
        summary = f"Passed ({len(claims)} claims verified, 0 violations)."
    else:
        summary = (
            f"Failed: {len(det_violations)} deterministic violations, "
            f"{unsupported_count} unsupported claims, {contradicted_count} contradicted claims."
        )

    return FactualityAudit(
        passed=passed,
        strict=strict,
        deterministic_violations=det_violations,
        claims=claims,
        unsupported_count=unsupported_count,
        contradicted_count=contradicted_count,
        summary=summary,
    )
