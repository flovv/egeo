---
name: egeo
description: Simulate multi-LLM e-commerce RAG re-ranking, optimize product listings with a query-blind reflective meta-optimizer, audit factuality against PIM specs, and render standalone HTML pitch reports.
---

# egeo — Generative Engine Optimization for E-Commerce

Use `egeo` (CLI or `egeo-mcp`) whenever you need to measure or improve how an e-commerce product listing ranks inside generative shopping assistants (ChatGPT Search, Amazon Rufus, Claude, Gemini).

## Core Workflow

1. **Prepare or bootstrap a dataset:**
   ```bash
   egeo init-demo --out ./demo
   ```
2. **Run query-blind reflective optimization + Fact-Guard:**
   ```bash
   egeo optimize --dataset ./demo --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview --max-iter 3 --out ./results
   ```
   For zero-cost offline testing or CI, pass `--provider mock`.
3. **Audit any manual or AI-generated rewrite for hallucinations:**
   ```bash
   egeo audit-facts --original ./demo/product.json --rewritten ./results/optimized_product.json
   ```
4. **Share the standalone HTML pitch report:**
   Open `./results/pitch_report.html` (100% self-contained, offline-ready).

## MCP Tools (`egeo-mcp`)

- `simulate_rerank`: Paired before/after multi-LLM re-ranking simulation with 95% bootstrap CI and adversarial flag rate.
- `optimize_listing`: Query-blind reflective meta-optimizer with strict Fact-Guard gating.
- `audit_factuality`: Two-stage factuality audit (deterministic numeric/compliance guard + atomic claim check).
- `generate_pitch_report`: Writes a standalone HTML pitch report from an `EvaluationReport` JSON payload.
