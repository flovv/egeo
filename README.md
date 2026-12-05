# egeo

**Local-first Generative Engine Optimization (GEO) simulator, reflective meta-optimizer, strict Fact-Guard, and Model Context Protocol (MCP) server for e-commerce.**

[![CI](https://github.com/flovv/egeo/actions/workflows/ci.yml/badge.svg)](https://github.com/flovv/egeo/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![MCP Server](https://img.shields.io/badge/MCP-egeo--mcp-6366f1.svg)](docs/guide/mcp-integration.md)

**Docs:** [Overview](docs/index.md) · [Quickstart](docs/guide/quickstart.md) · [Use Cases](docs/guide/use-cases.md) · [Methodology](docs/guide/methodology.md) · [CLI Reference](docs/guide/cli-reference.md) · [MCP Integration](docs/guide/mcp-integration.md)

---

## Why `egeo`?

Conversational shopping assistants (ChatGPT Search, Amazon Rufus, Claude, Gemini) operate as **two-stage RAG systems**:

1. **Gate 1 — Retrieval (SEO & Feeds):** A retriever pulls ~10 candidate products from the catalog.
2. **Gate 2 — LLM Re-Ranking (GEO):** An LLM re-ranker reads those 10 product descriptions and ranks them against the shopper's multi-sentence constraints (budget, durability, materials, maintenance, compatibility).

Empirical research in 2026 has rewritten the rules of e-commerce visibility:

- **Emotional "storytelling" copy destroys AI rankings:** In *E-GEO* (MIT & Columbia, NeurIPS 2026, [arXiv:2511.20867](https://arxiv.org/abs/2511.20867)), rewriting product listings into vague marketing prose caused products to drop **-4.03 positions on average** (out of 10), while query-blind prompt meta-optimization beat manual heuristics across all five major LLMs.
- **Offline hacks don't survive live retrieval — and seller agents cause "Toolflation":** Follow-up studies (*LIVE-GEO*, [arXiv:2611.01126](https://arxiv.org/abs/2611.01126); *Toolflation*, [arXiv:2610.28454](https://arxiv.org/abs/2610.28454); *A Cue's Hidden Price*, [arXiv:2610.25843](https://arxiv.org/abs/2610.25843)) show that ungrounded hype, badge framing, and covert brand injection distort AI markets and break under live retrieval and defense filters.
- **AI shopping agents fail when constraints and policies are implicit:** Benchmarks (*Visa Agentic Commerce Benchmark*, [arXiv:2612.03215](https://arxiv.org/abs/2612.03215); *Thinking Harder Doesn't Lead to Better Choices*, [arXiv:2611.22033](https://arxiv.org/abs/2611.22033)) show that extra reasoning increases agent *confidence* rather than *correctness* — making explicit specs, honest exclusions, and machine-readable offers/return policies essential for **agent-first brands**.

`egeo` turns this entire body of research into a **transparent, no-blackbox Python package, CLI, and MCP server** covering the full agent-first loop: **Pre-Test Specs (`egeo pretest`) → Gate-1 Retrieval & Schema.org Readiness (`egeo readiness`) → Gate-2 Re-Ranking Optimization (`egeo optimize`) → Zero-Hallucination Fact-Guard (`egeo audit-facts`)**.

---

## Architecture

```text
[Target Listing + PIM Specs] ──┐
                               ├──► [egeo Multi-LLM Re-Ranker] ──► [Paired Rank Delta + 95% CI]
[Top-N Competitors +        ──┘     (Shuffled + Defense Clause)     (Top-3 Share + HTML Pitch Report)
 Long-Form Constraint Queries]

                 ▲                               │
                 │                               ▼
     [2-Stage Fact-Guard] ◄──── [Reflective Meta-Optimizer]
  (Deterministic + Claim Check)   (Query-Blind Train/Val Loop)
```

---

## Core Capabilities

| Capability | What It Does |
| :--- | :--- |
| **Multi-LLM Re-Ranker Simulator** | Evaluates paired before/after rank shifts (`original_rank - rewritten_rank`) across OpenRouter, OpenAI, Anthropic, Gemini, Ollama, or offline `mock`. Uses deterministic permutation shuffling to eliminate position bias. |
| **Adversarial Defense Clause** | Flags manipulative copy, keyword stuffing, and prompt injections (`questionable_products`), proving that gains come from genuine factual clarity — not risky hacks. |
| **Two-Stage Fact-Guard** | **Stage 1 (zero cost):** deterministic numeric/unit & compliance-keyword guard (`W`, `cm`, `kg`, `EUR`, `dishwasher-safe`, `BPA-free`, warranties). **Stage 2:** atomic claim entailment judge against ground-truth PIM specs (`strict=True` default). |
| **Query-Blind Reflective Meta-Optimizer** | Splits queries into Train/Val, rewrites the listing **without ever seeing the queries**, repairs any factuality violations automatically, and promotes a new champion only when held-out validation rank improves with near-zero flag rate. |
| **Statistical Rigor** | Reports 95% paired bootstrap confidence intervals, two-sided Wilcoxon signed-rank p-values, Top-1 / Top-3 recommendation share, and per-engine breakdowns. |
| **Standalone HTML Pitch Reports** | Exports a single, zero-dependency HTML report with KPI cards, multi-LLM charts, side-by-side word diffs, and filterable query-level rationales — ready to email or present in a sales call. |
| **Persona × Spec Pre-Testing** | Pre-tests $M$ product-spec/price concepts across $K$ consumer personas (`egeo pretest` / `pretest_specs` MCP tool) and exports a color-coded **Persona × Spec-Variant HTML Heatmap**. |
| **Gate-1 Readiness & Schema.org JSON-LD** | Audits Cold-Start Trust signals (`rating`, `review_count`, `shipping_days`, `return_window_days`, `in_stock`, `third_party_mentions`), runs BM25 Gate-1 recall + vocabulary-gap analysis, and exports ready-to-embed **Schema.org `Product` JSON-LD** (`egeo readiness`). |
| **Agentic-Native MCP Server** | Ships `egeo-mcp` (FastMCP) so Claude Desktop, Claude Code, Codex, Goose, and Antigravity can audit and optimize product feeds autonomously. |
| **Catalog Feed Importers** | Converts **Shopify JSON** (`/products.json`) and **Google Merchant Center feeds** (RSS/Atom XML & TSV) directly into `egeo`-ready `ProductListing` JSON via `egeo import-feed`. |
| **Resilient HTTP, Cache & Cost Guard** | Exponential backoff retries on `429`/`5xx`, SQLite content-hash caching (`.egeo_cache.db`, saving 60–80% on repeated runs), and a hard `max_cost_usd` budget cap. |

---

## Installation

```bash
pip install -e .          # Core package + CLI + MCP server
pip install -e ".[dev]"   # Include pytest, ruff, mypy
```

Requires Python `>=3.10`.

---

## Quickstart (2 Minutes)

### 1. Zero-Cost Offline Demo (No API Key Needed)

Bootstrap the built-in kitchen-knives demo dataset (1 target listing with fluffy storytelling copy + rich PIM specs, 9 competitors, 12 long-form constraint queries) and run a full optimization offline:

```bash
egeo init-demo --out ./demo
egeo optimize --dataset ./demo --provider mock --max-iter 2 --out ./demo_results
```

Open `./demo_results/pitch_report.html` in any browser to inspect the interactive before/after report.

### 2. Run Against Real LLMs via OpenRouter (Recommended)

One API key unlocks all five E-GEO benchmark engines:

```bash
export OPENROUTER_API_KEY="sk-or-..."

egeo optimize \
  --dataset ./demo \
  --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview \
  --max-iter 3 \
  --out ./live_results
```

You can also use `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or a local OpenAI-compatible endpoint via `OLLAMA_BASE_URL`.

### 3. Run the Fact-Guard in CI/CD

Block hallucinated product copy before it reaches Shopify, Shopware, Akeneo, or Amazon:

```bash
egeo audit-facts --original ./demo/product.json --rewritten ./live_results/optimized_product.json
# Exits 0 on 100% factual grounding, 1 on any violation
```

---

## Python API

```python
import egeo

bundle = egeo.load_dataset("./demo")

# 1. Optimize listing with query-blind reflective loop + strict Fact-Guard
trace = egeo.optimize(
    target=bundle.target,
    candidate_sets=bundle.to_candidate_sets(),
    engines=["openai/gpt-5", "anthropic/claude-sonnet-4.5", "google/gemini-3-flash-preview"],
    provider="auto",   # Uses OPENROUTER_API_KEY, or pass provider="mock" offline
    max_iter=3,
    strict_factuality=True,
)

print(f"Mean Rank Delta: {trace.val_report.mean_rank_delta:+.2f}")
print(f"Top-3 Share: {trace.val_report.top3_rate_before:.0%} -> {trace.val_report.top3_rate_after:.0%}")
print(f"Fact-Guard: {trace.val_report.factuality.summary}")

# 2. Export zero-dependency HTML pitch report
egeo.render_report(trace.val_report, output_path="pitch_report.html")
```

---

## MCP Server (`egeo-mcp`)

Connect `egeo` to Claude Desktop, Claude Code, Cursor, Codex, or Antigravity:

```json
{
  "mcpServers": {
    "egeo": {
      "command": "egeo-mcp",
      "env": {
        "OPENROUTER_API_KEY": "sk-or-..."
      }
    }
  }
}
```

Exposed MCP tools:
- `simulate_rerank` — Paired multi-LLM re-ranking simulation with 95% CI and adversarial flag rate.
- `optimize_listing` — Query-blind reflective meta-optimizer with strict Fact-Guard gating.
- `audit_factuality` — Two-stage hallucination & compliance check against ground-truth PIM specs.
- `generate_pitch_report` — Renders a standalone HTML audit report from an `EvaluationReport` JSON payload.
- `pretest_specs` — Pre-tests $M$ product-spec variants against $K$ consumer personas and optionally exports a standalone HTML heatmap.
- `audit_agent_readiness` — Audits Gate-1 BM25 retrieval recall, Cold-Start Trust signals, and exports Schema.org `Product` JSON-LD.

See [MCP Integration Guide](docs/guide/mcp-integration.md) for full schemas and agent prompts.

---

## Bundled Agent Skills

This repository ships ready-to-install agent skills under [`skills/`](skills/):

- [`skills/egeo-audit`](skills/egeo-audit/SKILL.md) — Run before/after multi-LLM GEO audits and generate client-ready HTML pitch reports.
- [`skills/egeo-optimize`](skills/egeo-optimize/SKILL.md) — Run query-blind reflective listing optimization on product feeds with Fact-Guard gating.
- [`skills/egeo-fact-guard`](skills/egeo-fact-guard/SKILL.md) — Audit AI-generated or agency product copy against ground-truth PIM specs before publishing.

---

## Open-Core Architecture

- **`egeo` (MIT, this repo):** Full simulation engine, two-stage Fact-Guard, reflective meta-optimizer, CLI, MCP server, local SQLite cache, and standalone HTML reporting.
- **`egeo.pro` Extension Protocols ([`egeo/pro/protocols.py`](egeo/pro/protocols.py)):** Clean hook interfaces for optional commercial extensions (`BenchmarkPackProvider` for curated industry query packs, `CompetitorFeedProvider` for live Amazon/Google Shopping/Idealo feeds, `ReportBrandingProvider` for white-label agency reports).

---

## Clean-Room Notice & Citation

`egeo` is an independent, 100% clean-room MIT-licensed implementation of the methodology described in:

> Puneet S. Bagga, Vivek F. Farias, Tamar Korkotashvili, Tianyi Peng, Yuhang Wu (2026). *E-GEO: A Testbed for Generative Engine Optimization in E-Commerce.* NeurIPS 2026, [arXiv:2511.20867](https://arxiv.org/abs/2511.20867).

No code, prompts, or datasets from the non-commercial research repository are copied or redistributed here.

## License

[MIT License](LICENSE)
