"""Long-form conversational constraint-query synthesizer for rapid agency audits."""

from __future__ import annotations

from egeo.contracts.models import ConstraintQuery, ProductListing
from egeo.core.prompts import QUERY_SYNTHESIZER_SYSTEM_PROMPT
from egeo.integrations.llm import LLMClient, extract_json_object


async def generate_constraint_queries_async(
    *,
    product: ProductListing,
    n_queries: int = 20,
    llm_client: LLMClient,
    model: str = "openai/gpt-5",
    language: str = "en",
    customer_context: str | None = None,
) -> list[ConstraintQuery]:
    """Generate realistic multi-sentence shopping queries with hard buyer constraints."""
    user_prompt = (
        f"Generate exactly {n_queries} diverse, realistic shopping queries in language='{language}' "
        f"for the product category represented by this listing:\n\n"
        f"{product.render_for_reranker()}\n"
    )
    if customer_context:
        user_prompt += f"\nADDITIONAL CUSTOMER PAIN POINTS / REVIEWS:\n{customer_context}\n"

    resp = await llm_client.complete(
        model=model,
        system_prompt=QUERY_SYNTHESIZER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.6,
        json_mode=True,
    )
    parsed = extract_json_object(resp.content)
    raw_queries = parsed.get("queries", [])
    result: list[ConstraintQuery] = []
    for idx, item in enumerate(raw_queries[:n_queries], start=1):
        result.append(
            ConstraintQuery(
                id=str(item.get("id") or f"q_{idx:02d}"),
                text=str(item["text"]).strip(),
                category=item.get("category"),
                hard_constraints=[str(c) for c in item.get("hard_constraints", [])],
                soft_preferences=[str(p) for p in item.get("soft_preferences", [])],
            )
        )
    return result
