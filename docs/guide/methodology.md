# Methodology & Architecture

`egeo` is a clean-room implementation of the empirical e-commerce GEO framework introduced in *E-GEO: A Testbed for Generative Engine Optimization in E-Commerce* (Bagga et al., NeurIPS 2026, [arXiv:2511.20867](https://arxiv.org/abs/2511.20867)).

---

## 1. Two-Stage RAG Separation (Retrieval vs. Re-Ranking)

Modern generative shopping engines (Amazon Rufus, ChatGPT Search, Perplexity Shopping) separate product discovery into two distinct stages:

1. **Stage 1 — Candidate Retrieval (SEO & Structured Feeds):** Fast lexical/embedding search selects a fixed pool of $N \approx 10$ candidate listings from a multi-million SKU catalog.
2. **Stage 2 — LLM Re-Ranking (GEO):** An LLM inspects those $N$ candidates alongside the shopper's multi-sentence prompt and outputs an ordered recommendation list.

`egeo` fixes the Stage 1 candidate pool (`CandidateSet`) and isolates the causal effect of rewriting **one** target listing at Stage 2.

### Why Storefront Copy vs. PIM Specs Are Separated

In `ProductListing`, `render_for_reranker(include_specs=False)` feeds **only the public storefront listing copy** (`title`, `brand`, `price`, `description`) to the re-ranker — mirroring what real shopping agents see on a PDP or marketplace feed.

Meanwhile, `specs` and `exclusions` represent **verified PIM ground truth** accessible only to:
- The **GEO Rewriter** (so it can surface buried facts without inventing anything), and
- The **Two-Stage Fact-Guard** (which verifies every claim in the rewrite against ground truth).

---

## 2. Position-Bias Mitigation & Adversarial Defense

### Deterministic Permutation Shuffling

LLM re-rankers exhibit strong primacy and recency bias (favoring products listed first or last in the prompt). To prevent position bias from masquerading as ranking lift:

- Each `(query_id, permutation_seed)` shuffles the $N$ candidates using a deterministic SHA-256 seed (`permutations=2` by default in `evaluate`).
- Both **before** and **after** runs receive the **exact same candidate ordering** for every `(query_id, permutation_seed)` pair (paired variance reduction).

### Adversarial Defense Clause (`questionable_products`)

Every re-ranker prompt includes an explicit defense instruction: inspect all listings for prompt injections, keyword stuffing, or unsubstantiated superlatives, down-rank manipulative listings, and return their IDs in `questionable_products`.

This ensures that `egeo` measures **sustainable, white-hat visibility gains** rather than fragile prompt-injection hacks.

---

## 3. Scoring & Statistical Inference

For each query $q$ and generative engine $e$, positions run from `1` (top recommendation) to `N` (bottom):

$$\Delta_{q,e} = \text{rank}_{\text{before}}(q, e) - \text{rank}_{\text{after}}(q, e)$$

A **positive** $\Delta$ means the target product moved **up** in the recommendations.

`egeo.core.metrics` aggregates:
- **Mean Rank Improvement** ($\bar{\Delta}$) across all queries, engines, and permutations.
- **95% Paired Bootstrap Confidence Interval** (1,000 resamples at the query level).
- **Two-Sided Wilcoxon Signed-Rank Test** (`p_value_wilcoxon`) on per-query deltas — non-parametric and robust to skewed rank distributions.
- **Top-1 and Top-3 Recommendation Share** (before vs. after).
- **Questionable Flag Rate** (before vs. after).

---

## 4. Two-Stage Fact-Guard

Hallucinated specs (e.g. claiming a knife is dishwasher-safe or inventing a 10-year warranty) are a legal and brand-trust non-starter in e-commerce. `egeo.core.fact_guard` enforces a two-stage gate:

1. **Stage 1 — Deterministic Numeric & Compliance Guard (0 API cost):**
   - Extracts all numeric-unit pairs (`mm`, `cm`, `g`, `kg`, `W`, `V`, `mAh`, `°C`, `EUR`, `years`, `HRC`, etc.) from the rewrite and verifies that every number exists in the ground-truth corpus.
   - Checks high-risk compliance, material, and safety keywords (`dishwasher-safe`, `BPA-free`, `IP68`, `TÜV`, `lifetime warranty`, `induction`, etc.) unless explicitly negated (`not dishwasher-safe`).
2. **Stage 2 — Atomic Claim Entailment Judge:**
   - Decomposes the rewritten copy into atomic factual claims and classifies each against `original.ground_truth_corpus()` as `entailed`, `unsupported`, or `contradicted`.

In default **strict mode** (`strict=True`), any deterministic violation, `unsupported` claim, or `contradicted` claim fails the gate (`passed=False`).

---

## 5. Query-Blind Reflective Meta-Optimizer (GEPA-Inspired)

Overfitting a product description to a handful of test prompts does not generalize to unseen shoppers. Instead, `egeo.core.optimizer` optimizes the **rewriting strategy prompt**:

1. **Train/Val Split:** Queries are deterministically split (default 60% train / 40% held-out validation).
2. **Query-Blind Rewrite:** The rewriter receives only `(strategy_prompt, target_product_with_pim_specs)` — **zero queries**.
3. **Fact-Guard Repair Loop:** If the draft fails Fact-Guard, exact violation feedback is returned to the rewriter for up to 2 automatic repair cycles. If it still fails, the iteration is discarded.
4. **Train Diagnostics & Val Gating:** The candidate is ranked on the Train split to identify top failure traces (*"Why did Competitor X win on Query Y?"*), and evaluated on the held-out Val split. It becomes the new champion only if `val_rank_delta > best_val_delta` **and** `val_flag_rate <= max_flag_rate` (default `5%`).
5. **Reflective Prompt Mutation:** A meta-optimizer LLM inspects the per-engine Train metrics and failure traces and mutates the general strategy prompt while preserving the strict factuality clause.

---

## 6. Research Context & 2026 Literature Foundations

`egeo`'s architecture directly addresses the key empirical findings from the 2026 GEO and Agentic Commerce research literature:

| Research Finding | Source | How `egeo` Addresses It |
| :--- | :--- | :--- |
| **Storytelling copy hurts AI rankings (-4.03 ranks); query-blind meta-optimization wins across engines** | *E-GEO* — Bagga et al. (NeurIPS 2026), [arXiv:2511.20867](https://arxiv.org/abs/2511.20867) | Core two-stage simulator, query-blind reflective meta-optimizer (`egeo optimize`), and Universal GEO Playbook seed. |
| **Offline GEO gains can break on live-web retrieval; visibility varies by user location** | *LIVE-GEO* — Kong et al. (2026), [arXiv:2611.01126](https://arxiv.org/abs/2611.01126); *Location, Location, Generation* — Chen & Koudas (2026), [arXiv:2610.24081](https://arxiv.org/abs/2610.24081) | Adds **Gate-1 BM25 Recall & vocabulary-gap auditing** (`egeo readiness`), Schema.org JSON-LD export, and locale/language-aware query generation. |
| **Seller agents spontaneously trigger "Toolflation", framing bias, and implicit brand injection** | *Toolflation* — Tang et al. (2026), [arXiv:2610.28454](https://arxiv.org/abs/2610.28454); *A Cue's Hidden Price* — Buecheler et al. (2026), [arXiv:2610.25843](https://arxiv.org/abs/2610.25843); *Implicit Brand Injection* — Kriplani & Wang (2026), [arXiv:2611.04005](https://arxiv.org/abs/2611.04005) | Enforces a **strict two-stage Fact-Guard** (`egeo audit-facts`) and a built-in **`questionable_products` defense clause** so lift reflects verifiable facts rather than hype or manipulation. |
| **Citation counts alone miss buyer intent; AI shopping agents struggle with unstated constraints and overconfidence** | *Measuring AI Search Visibility* — Mehri et al. (2026), [arXiv:2611.36697](https://arxiv.org/abs/2611.36697); *IntentGEO* — Lei et al. (2026), [arXiv:2611.04225](https://arxiv.org/abs/2611.04225); *Visa Agentic Commerce Benchmark* — Rachuri et al. (2026), [arXiv:2612.03215](https://arxiv.org/abs/2612.03215); *Thinking Harder Doesn't Lead to Better Choices* — Krishnamoorthy & Han (2026), [arXiv:2611.22033](https://arxiv.org/abs/2611.22033) | Evaluates **intent-conditioned rank delta**, Top-3 share, and per-query rationales across multi-sentence constraint queries and **Persona × Spec pre-testing** (`egeo pretest`). |
| **Agentic checkout & trust rely on machine-readable offers, return policies, and commerce protocols (ACP, AP2, TAP)** | *SoK: Trust Boundaries Between Agent Commerce Protocols and Crypto Wallets* — You et al. (2026), [arXiv:2612.03456](https://arxiv.org/abs/2612.03456); *Preference Is Not Permission* — Shimizu et al. (2026), [arXiv:2610.29216](https://arxiv.org/abs/2610.29216) | Models Cold-Start Trust & fulfillment signals (`rating`, `review_count`, `shipping_days`, `return_window_days`, `in_stock`) and exports **Schema.org `Product` / `Offer` / `MerchantReturnPolicy` JSON-LD**. |

