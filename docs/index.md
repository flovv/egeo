# egeo Documentation

Welcome to **`egeo`** — the local-first, open-core Generative Engine Optimization (GEO) simulator, reflective meta-optimizer, strict Fact-Guard, and MCP server for e-commerce.

## Documentation Map

| Guide | What You'll Learn |
| :--- | :--- |
| **[Quickstart](guide/quickstart.md)** | Install `egeo`, run the zero-cost offline demo in 2 minutes, and switch to live multi-LLM evaluation via OpenRouter. |
| **[Use Cases & Playbooks](guide/use-cases.md)** | Five production workflows: Agency Live Pitch Audits, PIM/Shopify Feed Optimization, CI/CD Factuality Gates, Review-to-Query Constraint Mining, and Autonomous MCP Merchandising. |
| **[Methodology & Architecture](guide/methodology.md)** | Deep dive into Two-Stage RAG Re-Ranking, Position-Bias Shuffling, Adversarial Defense Clauses, Two-Stage Fact-Guard, GEPA Reflective Meta-Optimization, and Bootstrap/Wilcoxon statistics. |
| **[CLI & Data Format Reference](guide/cli-reference.md)** | Every `egeo` command, flag, exit code, and JSON/CSV/JSONL schema. |
| **[MCP Server & Agent Integration](guide/mcp-integration.md)** | Connecting `egeo-mcp` to Claude Desktop, Claude Code, Cursor, Codex, and Antigravity, plus bundled agent skills. |
| **[Design System & Brand Assets](design-system.md)** | Logo marks, SVG/JPG control images, color tokens, typography scale, spacing rules, and voice guidelines. |

## Core Design Principles

1. **No Blackbox:** Every prompt, shuffle seed, rank delta, bootstrap interval, and factuality verdict is inspectable and reproducible locally.
2. **Query-Blind Optimization:** Sellers never know exact future shopper prompts. `egeo` optimizes a transferable rewriting strategy on a training split and validates strictly on held-out queries.
3. **Zero-Hallucination Guarantee:** The two-stage Fact-Guard prevents invented specs, dimensions, warranties, or safety certifications from ever shipping to production feeds.
4. **White-Hat by Construction:** Every re-ranker call includes an adversarial defense clause (`questionable_products`) that penalizes prompt injections, "Toolflation", and hype.
5. **Agent-First Brand Ready:** Covers both **Gate-1 Retrieval & Schema.org JSON-LD** (`egeo readiness`) and **Persona × Spec Pre-Testing** (`egeo pretest`) alongside Gate-2 Re-Ranking.
6. **Local-First & Cost-Controlled:** SQLite content-hash caching (`.egeo_cache.db`) and a hard `max_cost_usd` cap keep experimentation fast and predictable.
