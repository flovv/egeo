---
name: egeo-optimize
description: Optimize e-commerce product listings for generative shopping engines using egeo's query-blind reflective meta-optimizer (GEPA-inspired) with Train/Val splitting and strict Fact-Guard gating. Use when rewriting Shopify, Shopware, Akeneo PIM, or Amazon product descriptions to improve AI shopping recommendations without hallucinating specs.
---

# egeo-optimize — Query-Blind Reflective GEO Optimization

## When to Use

- You have a product listing whose storefront copy is vague, emotional ("storytelling"), or unstructured, while verified specifications exist in PIM `specs` / `exclusions`.
- You want to systematically improve re-ranking performance across multiple LLMs without overfitting to specific test queries.
- You need an auditable optimization trace (`optimization_trace.json`) and a ready-to-publish `optimized_product.json`.

## Core Principles (Universal GEO Playbook)

1. **Query-Blindness:** Never pass target test queries to the rewriter. Optimize the general rewriting strategy on a training split and validate strictly on held-out queries.
2. **Storefront vs. PIM Separation:** Keep `ProductListing.description` as the public storefront copy and `ProductListing.specs` / `exclusions` as verified ground truth.
3. **Zero Hallucinations:** Keep `strict_factuality=True` so any invented dimension, warranty, material, or certification triggers automatic repair or rejection.
4. **Honest Exclusions:** Surface explicit "Not suitable for / Limitations" bullets — LLM re-rankers reward transparent negative constraints.

## Workflow

### Step 1: Choose Optimization Depth

- **Fast Pitch Mode (`--max-iter 1`):** Single-pass Universal GEO Playbook rewrite + Fact-Guard + held-out validation (~15–30 seconds).
- **Full Meta-Optimization (`--max-iter 3`):** Iterative reflection over Train-split loss diagnostics with held-out Val champion gating.

### Step 2: Execute Optimization

**Via MCP (`egeo-mcp`):**
Call `optimize_listing` with `target_product`, `competitors`, `queries`, `max_iter=3`, and `strict_factuality=True`.

**Via CLI:**
```bash
egeo optimize \
  --dataset ./dataset_dir \
  --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview \
  --max-iter 3 \
  --permutations 1 \
  --out ./opt_results
```

**Via Python API:**
```python
import egeo

bundle = egeo.load_dataset("./dataset_dir")
trace = egeo.optimize(
    target=bundle.target,
    candidate_sets=bundle.to_candidate_sets(),
    max_iter=3,
    strict_factuality=True,
    max_cost_usd=3.00,
)
```

### Step 3: Verify Champion Acceptance Before Publishing

Only promote `optimized_product.json` to production PIM/shop feeds if ALL of the following hold:
- `val_report.factuality.passed is True`
- `val_report.questionable_flag_rate_after <= 0.05`
- `val_report.mean_rank_delta > 0` on the held-out validation split

### Step 4: Export Artifacts

Deliver:
- `optimized_product.json` (store the optimized `description` in a structured GEO/Spec block in the PIM, keeping brand storytelling separate for human hero sections).
- `pitch_report.html` for stakeholder sign-off.
