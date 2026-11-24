---
name: egeo-fact-guard
description: Audit rewritten or AI-generated e-commerce product descriptions against verified ground-truth PIM specifications and exclusions using egeo's two-stage Fact-Guard (deterministic numeric/compliance check + atomic claim entailment). Use before publishing catalog copy, in CI/CD gates, or when reviewing agency/LLM drafts for hallucinations and compliance risks.
---

# egeo-fact-guard — E-Commerce Factuality & Compliance Gate

## When to Use

- An LLM, copywriter, or agency has produced a new product description and you must verify that zero specs, numbers, warranties, or certifications were hallucinated.
- You want a deterministic CI/CD gate (exit code `0` / `1`) for Shopify, Shopware, Akeneo, or Amazon catalog PRs.
- You want to check for high-liability compliance terms (`dishwasher-safe`, `BPA-free`, `IP68`, `TÜV`, `FDA-approved`, `lifetime warranty`, `induction`, etc.) that are not backed by source specs.

## How the Two-Stage Fact-Guard Works

1. **Stage 1 — Deterministic Numeric & Compliance Guard (0 API Cost):**
   - Extracts numeric-unit claims (`mm`, `cm`, `kg`, `g`, `W`, `V`, `mAh`, `°C`, `EUR`, `years`, `HRC`, etc.) and confirms each number exists in `original.ground_truth_corpus()`.
   - Flags ungrounded high-risk compliance/safety/warranty terms (while permitting explicit negations such as `"not dishwasher-safe"`).
2. **Stage 2 — Atomic Claim Entailment Judge:**
   - Splits the rewritten text into atomic factual claims and labels each `entailed`, `unsupported`, or `contradicted` against ground truth.

## Workflow

### Fast Zero-Cost Check (Stage 1 Only — Great for CI/CD)

```bash
egeo audit-facts \
  --original ./product.json \
  --rewritten ./draft_product.json \
  --deterministic-only \
  --strict
```

### Full Two-Stage Audit (Stage 1 + LLM Claim Entailment)

**Via CLI:**
```bash
egeo audit-facts \
  --original ./product.json \
  --rewritten ./draft_product.json \
  --strict
```

**Via MCP (`egeo-mcp`):**
Call `audit_factuality(original_product=..., rewritten_text=..., strict=True)`.

### Handling Failures

If `passed == False`:
1. List every `deterministic_violations` entry and every non-`entailed` claim (`unsupported` or `contradicted`) with its `evidence`.
2. Rewrite ONLY the offending sentences using verified facts from `original.specs` / `original.exclusions`, or remove the unverified claim completely.
3. Re-run `audit_factuality` until `passed == True` with `0` violations.

## Guardrails

- Default to `strict=True` for all consumer electronics, kitchenware, health, baby, and regulated categories.
- Never suppress a Stage 1 numeric mismatch unless the ground-truth `product.json` itself was missing a verified spec (in which case update the source PIM record first).
