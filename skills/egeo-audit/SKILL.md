---
name: egeo-audit
description: Run a multi-LLM e-commerce GEO re-ranking audit comparing baseline vs. rewritten product listings against competitors and long-form buyer constraint queries, diagnose why competitors win, and generate a standalone HTML pitch report. Use when evaluating an e-commerce product's visibility in AI shopping assistants (ChatGPT Search, Amazon Rufus, Claude, Gemini) or preparing an agency GEO pitch.
---

# egeo-audit — Multi-LLM GEO Visibility Audit & Pitch Report

## When to Use

- A user wants to measure how a product currently ranks in generative shopping assistants against 5–10 direct competitors.
- You need hard before/after evidence (`mean_rank_delta`, 95% bootstrap CI, Top-3 recommendation share, Wilcoxon p-value, adversarial flag rate) for a client pitch or stakeholder review.
- You need to diagnose *why* competitors outrank the target listing on specific buyer constraints.

## Workflow

### Step 1: Assemble the Benchmark Dataset

Ensure you have:
- `product.json`: Target `ProductListing` (`id`, `title`, `description`, `specs`, `exclusions`, `price`, `brand`).
- `competitors.json` (or `.csv`): Top 5–9 competing listings.
- `queries.json` (or `.csv`): 12–50 multi-sentence conversational shopping queries (45–75 words each) with explicit constraints.

If the user has no queries yet, synthesize them first (optionally seeding with real 3-star reviews, Amazon Q&As, or support tickets):

```bash
egeo generate-queries --product ./product.json --n 20 --lang en --out ./queries.json
```

To run a quick offline demo without API keys, bootstrap the built-in dataset:

```bash
egeo init-demo --out ./demo
```

### Step 2: Run the Paired Re-Ranking Simulation

**Via MCP (`egeo-mcp`):** Call `simulate_rerank` with `target_before`, `target_after`, `competitors`, `queries`, `permutations=2`, and `strict_factuality=True`.

**Via CLI:**
```bash
egeo evaluate \
  --dataset ./dataset_dir \
  --after ./rewritten_product.json \
  --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview \
  --permutations 2 \
  --out ./audit_out
```
*(Pass `--provider mock` for zero-cost offline verification.)*

### Step 3: Interpret & Present Results

Always report these five executive metrics clearly:
1. **Mean Rank Improvement (`mean_rank_delta`)** with 95% paired bootstrap CI and Wilcoxon p-value.
2. **Top-3 Recommendation Share** (`top3_rate_before` → `top3_rate_after`).
3. **Cross-Engine Consistency** (`per_engine` breakdown across GPT, Claude, Gemini, etc.).
4. **Fact-Guard Verdict** (`factuality.passed` and `factuality.summary`).
5. **Adversarial Flag Rate** (`questionable_flag_rate_after` — must remain `0%` for white-hat compliance).

Highlight the top 2–3 winning queries and top 2–3 remaining loss rationales (`per_query[*].rationale_after`) so the merchandising team knows which missing specs still cost recommendations.

### Step 4: Deliver the Standalone HTML Pitch Report

- **Via CLI:** Already generated at `./audit_out/pitch_report.html` (or run `egeo report --input report.json --out pitch_report.html`).
- **Via MCP:** Call `generate_pitch_report(evaluation_report_json=..., output_path="pitch_report.html")`.

## Guardrails

- Never optimize or evaluate on 2-word SEO keywords alone — LLM re-ranking signal comes from multi-sentence constraint queries.
- Never claim a positive lift if `questionable_flag_rate_after > 0.05` or `factuality.passed == False`.
