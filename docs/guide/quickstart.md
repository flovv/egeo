# Quickstart

Get your first GEO rank simulation, reflective optimization, and standalone HTML pitch report running in under 2 minutes.

---

## 1. Install `egeo`

```bash
git clone https://github.com/flovv/egeo.git
cd egeo
pip install -e ".[dev]"
```

Verify the CLI and MCP entrypoints:

```bash
egeo version
egeo --help
```

---

## 2. Run the Zero-Cost Offline Demo

`egeo` ships with a realistic built-in e-commerce benchmark (`examples/kitchen_knives_demo`):

- **1 Target Product (`solingen_pro_set`):** Starts with vague emotional agency storytelling copy, while its structured PIM `specs` and `exclusions` contain strong factual differentiators (German X50CrMoV15 steel, 56 HRC, full tang, dishwasher-safe, 10-year warranty, 119 EUR).
- **9 Competing Products:** Realistic mid-range, budget, Damascus, ceramic, and carbon-steel competitors.
- **12 Long-Form Constraint Queries:** 45–65 word conversational buyer scenarios with hard budgets, maintenance requirements, and negative constraints.

Bootstrap the dataset and run the optimizer offline with `--provider mock`:

```bash
egeo init-demo --out ./my_demo
egeo optimize --dataset ./my_demo --provider mock --max-iter 2 --out ./my_demo/results
```

This creates four artifacts in `./my_demo/results/`:

- `optimized_product.json` — Fact-verified GEO listing ready for your PIM/shop.
- `report.json` — Full paired statistical report (per-engine & per-query).
- `optimization_trace.json` — Every meta-optimizer iteration, strategy prompt, and Fact-Guard audit.
- `pitch_report.html` — Zero-dependency standalone HTML pitch report.

---

## 3. Switch to Live Multi-LLM Evaluation

### Option A: OpenRouter (Recommended — 1 Key for All 5 Engines)

```bash
export OPENROUTER_API_KEY="sk-or-..."

egeo optimize \
  --dataset ./my_demo \
  --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview \
  --max-iter 3 \
  --permutations 2 \
  --out ./live_results
```

### Option B: Direct Provider Keys or Local Models

`egeo` automatically detects whichever credentials are configured in your environment:

| Provider | Env Var | Example `--provider` / `--engines` |
| :--- | :--- | :--- |
| **OpenRouter** | `OPENROUTER_API_KEY` | `--provider openrouter --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview,deepseek/deepseek-v3.2,meta-llama/llama-4-maverick` |
| **OpenAI** | `OPENAI_API_KEY` | `--provider openai --engines openai/gpt-5` |
| **Anthropic** | `ANTHROPIC_API_KEY` | `--provider anthropic --engines anthropic/claude-sonnet-4.5` |
| **Google Gemini** | `GEMINI_API_KEY` | `--provider gemini --engines google/gemini-3-flash-preview` |
| **Ollama / vLLM** | `OLLAMA_BASE_URL` | `--provider ollama --engines llama4:latest` |
| **Offline Mock** | *(none)* | `--provider mock` |

---

## 4. Caching & Cost Control

All live LLM calls are cached by content hash in `.egeo_cache.db`. Re-running `egeo evaluate` or iterating on prompts reuses cached baseline rankings automatically.

In Python, set `max_cost_usd` to enforce a hard spend ceiling:

```python
import egeo

bundle = egeo.load_dataset("./my_demo")
trace = egeo.optimize(
    target=bundle.target,
    candidate_sets=bundle.to_candidate_sets(),
    max_iter=3,
    max_cost_usd=2.50,
    cache_path=".egeo_cache.db",
)
```
