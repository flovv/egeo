<p align="left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/egeo-logo-lockup-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/egeo-logo-lockup-light.svg" />
    <img src="assets/egeo-logo-lockup-light.svg" alt="EGEO logo" width="220" />
  </picture>
</p>

**Test and improve how AI shopping assistants rank your products — before you rewrite a single page or manufacture a new SKU.**

[![CI](https://github.com/flovv/egeo/actions/workflows/ci.yml/badge.svg)](https://github.com/flovv/egeo/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![MCP Server](https://img.shields.io/badge/MCP-egeo--mcp-6366f1.svg)](docs/guide/mcp-integration.md)

[Docs](docs/index.md) · [Quickstart](docs/guide/quickstart.md) · [Use Cases](docs/guide/use-cases.md) · [Methodology](docs/guide/methodology.md) · [CLI Reference](docs/guide/cli-reference.md) · [MCP Setup](docs/guide/mcp-integration.md) · [Design System](docs/design-system.md)

---

## Why most product descriptions lose in AI search

When a shopper asks ChatGPT, Amazon Rufus, Claude, or Gemini for a product recommendation, two things happen:

1. **Retrieval (SEO & feeds):** A search index pulls roughly 10 candidate products.
2. **Re-ranking (GEO):** A language model reads those 10 descriptions and decides which 1 to 3 products to recommend.

In 2026, researchers at MIT and Columbia (*E-GEO*, NeurIPS 2026, [arXiv:2511.20867](https://arxiv.org/abs/2511.20867)) tested **13,746 real, multi-sentence shopping requests** against 10 Amazon listings each across five major models. Their clearest finding:

> **Rewriting product copy into emotional "storytelling" dropped products by an average of 4.03 places out of 10.**

The reason is simple. Shoppers ask AI assistants specific questions (*"under €130, forged steel, dishwasher-safe, at least an 8-year warranty, no wooden handles"*). When a description trades concrete facts for lifestyle adjectives, the model recommends a competitor whose facts are easier to verify.

---

## See the difference in 10 seconds

| Before (typical marketing copy) | After (`egeo` factual structure) |
| :--- | :--- |
| *"Elevate every evening meal into a culinary journey inspired by generations of passionate craftsmanship. Designed to bring warmth, joy, and effortless elegance to your modern kitchen table."* | **Best for:** Daily family cooking under €120.<br>- **Steel:** German X50CrMoV15 stainless (56 HRC), forged full-tang<br>- **Set:** 20 cm chef (210 g), 20 cm bread, 16 cm utility, 10 cm paring, beechwood block<br>- **Care:** Dishwasher-safe; POM riveted handles<br>- **Warranty:** 10 years, Made in Solingen<br>- **Not suitable for:** Frozen bones or hard squash rinds |

Every fact on the right already sat in the product sheet. Nothing was invented. The difference is that an AI shopping assistant — and a busy human buyer — can now verify every constraint in two seconds.

---

## What `egeo` does

`egeo` is an open-source Python tool (CLI, library, and MCP server) that runs on your own machine. It replaces guesswork with four plain checks:

1. **Measures your current rank (`egeo evaluate`)**
   Places your product next to 5–9 real competitors, shuffles the order to remove position bias, and runs 20–50 realistic buyer queries across GPT, Claude, Gemini, DeepSeek, or Llama. You get your average rank before and after, a 95% confidence interval, Top-3 share, and an offline HTML report you can email to a client or team.

2. **Rewrites without inventing facts (`egeo optimize` + `egeo audit-facts`)**
   Improves your rewriting instructions on a training set of queries and tests the result on held-out queries — **without ever showing the queries to the writer**. Before any draft is accepted, a two-stage Fact-Guard checks every number, unit, warranty, and safety claim (`W`, `cm`, `kg`, `EUR`, `dishwasher-safe`, `BPA-free`, `IP68`) against your source product data. If anything is unverified, the draft is rejected.

3. **Pre-tests product specs against buyer personas (`egeo pretest`)**
   Before you commit to a price point or feature bundle (for example, *€89 with a 5-year warranty* vs. *€119 forged full-tang with a 10-year warranty*), test multiple concepts across different buyer personas and export a color-coded Persona × Spec HTML heatmap.

4. **Checks whether agents can find and trust your listing (`egeo readiness`)**
   Checks lexical retrieval recall (BM25) against competitors, flags missing buyer terms, audits cold-start trust fields (price, stock, shipping time, return window, reviews, third-party mentions), and exports ready-to-embed **Schema.org `Product` JSON-LD**.

It also imports **Shopify JSON** (`/products.json`) and **Google Merchant Center feeds** (XML/TSV) directly via `egeo import-feed`, caches every API call in a local SQLite file (`.egeo_cache.db`), retries rate limits (`429`/`5xx`), and stops automatically if spending reaches your `max_cost_usd` limit.

---

## What `egeo` does *not* do

A good tool is honest about its boundaries:

- **It does not guarantee live rankings on Amazon or ChatGPT.** Live platforms change their retrievers, personalization, and location weighting frequently (*LIVE-GEO*, [arXiv:2611.01126](https://arxiv.org/abs/2611.01126); [arXiv:2610.24081](https://arxiv.org/abs/2610.24081)). `egeo` gives you a controlled, repeatable testbench — not a crystal ball.
- **It does not replace human product testing.** When pre-testing specs across personas, LLM judges weigh written specifications more heavily than physical feel, brand prestige, or visual design.
- **It will not write manipulative copy.** Every re-ranker prompt includes an adversarial defense clause that flags and penalizes prompt injections, keyword stuffing, and unbacked superlatives.

---

## Try it in 2 minutes (no API key required)

```bash
pip install -e .

# 1. Create a sample dataset (1 product, 9 competitors, 12 buyer queries)
egeo init-demo --out ./demo

# 2. Run a free offline optimization and open the HTML report
egeo optimize --dataset ./demo --provider mock --max-iter 2 --out ./demo_results

# 3. Try the 3x3 Persona x Spec pre-test heatmap offline
egeo pretest --demo --provider mock --out ./pretest_demo
```

Open `./demo_results/pitch_report.html` and `./pretest_demo/pretest_heatmap.html` in any browser. Both files are self-contained with zero external scripts.

---

## Run against real LLMs

One **OpenRouter** key lets you test across GPT-5, Claude Sonnet 4.5, Gemini 3 Flash, DeepSeek V3.2, and Llama 4 Maverick:

```bash
export OPENROUTER_API_KEY="sk-or-..."

egeo optimize \
  --dataset ./demo \
  --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview \
  --max-iter 3 \
  --out ./live_results
```

You can also use direct keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`) or a local OpenAI-compatible server (`OLLAMA_BASE_URL`).

---

## Use from Python, CI/CD, or an AI Assistant (MCP)

### Python

```python
import egeo

bundle = egeo.load_dataset("./demo")
trace = egeo.optimize(
    target=bundle.target,
    candidate_sets=bundle.to_candidate_sets(),
    max_iter=3,
    strict_factuality=True,
    max_cost_usd=2.50,
)
print(f"Rank change: {trace.val_report.mean_rank_delta:+.2f}")
print(f"Fact-Guard:  {trace.val_report.factuality.summary}")
egeo.render_report(trace.val_report, output_path="pitch_report.html")
```

### CI/CD Fact-Check Gate

```bash
# Exits 0 if every claim is grounded in source specs, 1 otherwise
egeo audit-facts --original ./demo/product.json --rewritten ./live_results/optimized_product.json
```

### MCP Server (`egeo-mcp`)

Add `egeo-mcp` to Claude Desktop, Claude Code, Cursor, Codex, or Antigravity:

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

Available MCP tools: `simulate_rerank`, `optimize_listing`, `audit_factuality`, `generate_pitch_report`, `pretest_specs`, and `audit_agent_readiness`. Ready-to-use agent skills live in [`skills/`](skills/).

---

## Open-source core vs. commercial extensions

- **`egeo` (MIT, this repository):** The full engine — simulation, meta-optimization, Fact-Guard, Persona × Spec pre-testing, Gate-1 readiness & Schema.org export, feed importers, CLI, MCP server, and HTML reports. Free to use commercially.
- **`egeo.pro` hooks ([`egeo/pro/protocols.py`](egeo/pro/protocols.py)):** Optional extension interfaces for teams that want managed category query packs, live competitor scraping, or white-label agency branding.

---

## Research behind `egeo`

`egeo` is an independent, clean-room MIT implementation informed by 2026 peer-reviewed and preprint research (no code, prompts, or datasets from non-commercial repos are copied here):

- **Two-stage re-ranking & storytelling penalty:** Bagga et al., *E-GEO: A Testbed for Generative Engine Optimization in E-Commerce* (NeurIPS 2026), [arXiv:2511.20867](https://arxiv.org/abs/2511.20867)
- **Live-web retrieval & location variance:** Kong et al., *LIVE-GEO* ([arXiv:2611.01126](https://arxiv.org/abs/2611.01126)); Chen & Koudas ([arXiv:2610.24081](https://arxiv.org/abs/2610.24081))
- **Seller manipulation & "Toolflation":** Tang et al., *Toolflation* ([arXiv:2610.28454](https://arxiv.org/abs/2610.28454)); Buecheler et al., *A Cue's Hidden Price* ([arXiv:2610.25843](https://arxiv.org/abs/2610.25843)); Kriplani & Wang ([arXiv:2611.04005](https://arxiv.org/abs/2611.04005))
- **Shopping agent benchmarks & protocols:** Rachuri et al., *Visa Agentic Commerce Benchmark* ([arXiv:2612.03215](https://arxiv.org/abs/2612.03215)); Krishnamoorthy & Han ([arXiv:2611.22033](https://arxiv.org/abs/2611.22033)); You et al. ([arXiv:2612.03456](https://arxiv.org/abs/2612.03456))

See [Methodology](docs/guide/methodology.md) for how each finding maps to the code.

## License

[MIT License](LICENSE)
