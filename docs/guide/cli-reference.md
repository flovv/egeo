# CLI & Data Format Reference

`egeo` installs two binaries:
- `egeo` — Typer + Rich command-line interface
- `egeo-mcp` — FastMCP Model Context Protocol server

---

## Commands

### `egeo init-demo`

Scaffold the built-in offline kitchen-knives benchmark dataset (`product.json`, `competitors.json`, `queries.json`).

```bash
egeo init-demo --out ./demo
```

---

### `egeo evaluate`

Run a paired before vs. after multi-LLM re-ranking simulation for an existing rewrite.

```bash
egeo evaluate \
  --dataset ./demo \
  --after ./rewritten_product.json \
  --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview \
  --provider auto \
  --permutations 2 \
  --strict \
  --out ./eval_results
```

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--dataset, -d` | *(required)* | Dataset directory (`product.json`, `competitors.*`, `queries.*`) or single `DatasetBundle` JSON file. |
| `--after, -a` | *(required)* | Path to rewritten `ProductListing` JSON file. |
| `--engines, -e` | 3 default engines | Comma-separated LLM engine identifiers. |
| `--provider, -p` | `auto` | `auto`, `openrouter`, `openai`, `anthropic`, `gemini`, `ollama`, or `mock`. |
| `--permutations` | `2` | Number of deterministic candidate shuffles per query (`1..5`). |
| `--strict / --lenient` | `--strict` | Strict Fact-Guard fails on any `unsupported` or `contradicted` claim; lenient fails only on `contradicted` or deterministic violations. |
| `--out, -o` | *(none)* | Optional output directory for `report.json` and `pitch_report.html`. |

---

### `egeo optimize`

Run the query-blind reflective meta-optimizer with Train/Val splitting and Fact-Guard gating.

```bash
egeo optimize \
  --dataset ./demo \
  --engines openai/gpt-5,google/gemini-3-flash-preview \
  --rewriter openai/gpt-5 \
  --provider auto \
  --max-iter 3 \
  --permutations 1 \
  --out ./opt_results
```

Outputs written to `--out`:
- `optimized_product.json`
- `report.json`
- `optimization_trace.json`
- `pitch_report.html`

> **Fast Pitch Mode:** Pass `--max-iter 1` to apply the built-in Universal GEO Playbook prompt + Fact-Guard in a single pass (~15–30 seconds).

---

### `egeo audit-facts`

Run the two-stage Fact-Guard standalone. Ideal for CI/CD pipelines and PIM webhooks.

```bash
egeo audit-facts \
  --original ./demo/product.json \
  --rewritten ./opt_results/optimized_product.json \
  --strict
```

- Pass `--deterministic-only` for a **zero-cost** Stage 1 numeric/unit & compliance check (no LLM calls).
- **Exit Codes:** `0` = passed, `1` = factuality violation detected.

---

### `egeo report`

Re-render a standalone HTML pitch report from any saved `report.json`.

```bash
egeo report --input ./opt_results/report.json --out ./client_pitch.html
```

---

### `egeo generate-queries`

Synthesize realistic 45–75 word buyer constraint queries for a product category.

```bash
egeo generate-queries \
  --product ./demo/product.json \
  --n 20 \
  --lang en \
  --model openai/gpt-5 \
  --out ./queries.json
```

---

### `egeo import-feed`

Convert a **Shopify JSON** (`/products.json` or Admin API export) or **Google Merchant Center feed** (RSS/Atom `.xml` or `.tsv`) directly into `egeo`-ready `ProductListing` JSON.

```bash
egeo import-feed --source ./shopify_products.json --out ./competitors.json
egeo import-feed --source ./merchant_feed.xml --limit 10 --out ./competitors.json
egeo import-feed --source ./merchant_feed.tsv --format merchant-tsv --out ./competitors.json
```

---

### `egeo pretest`

Pre-test $M$ candidate `SpecVariant` concepts against $K$ `ConsumerPersona` segments and render a standalone **Persona × Spec-Variant HTML Heatmap** (`pretest_heatmap.html`).

```bash
# Instant offline 3x3 demo
egeo pretest --demo --provider mock --out ./pretest_demo

# Custom variants & personas
egeo pretest \
  --variants ./variants.json \
  --personas ./personas.json \
  --competitors ./competitors.json \
  --out ./pretest_results
```

---

### `egeo readiness`

Audit **Gate-1 BM25 retrieval recall**, **Cold-Start Trust signals** (`rating`, `review_count`, `shipping_days`, `return_window_days`, `in_stock`, `third_party_mentions`), and export machine-readable **Schema.org `Product` JSON-LD**.

```bash
egeo readiness \
  --product ./demo/product.json \
  --queries ./demo/queries.json \
  --competitors ./demo/competitors.json \
  --export-jsonld ./product_schema.json
```

---

## Input File Formats

`egeo` loads datasets from either a single JSON file (`DatasetBundle`) or a directory containing:
- `product.json` (required)
- `competitors.json` | `competitors.jsonl` | `competitors.csv`
- `queries.json` | `queries.jsonl` | `queries.csv`

### `product.json` Schema

```json
{
  "id": "solingen_pro_set",
  "title": "SolingenCraft Kitchen Knife Set",
  "brand": "SolingenCraft",
  "price": 119.0,
  "currency": "EUR",
  "description": "Current storefront copy...",
  "specs": {
    "blade_steel": "German X50CrMoV15 stainless steel (56 HRC)",
    "warranty": "10-year manufacturer warranty",
    "maintenance": "Dishwasher-safe"
  },
  "exclusions": [
    "Not suitable for cutting frozen bones"
  ]
}
```

### `competitors.csv` Columns

| Column | Required | Notes |
| :--- | :--- | :--- |
| `id` | Yes | Unique SKU / ASIN / slug |
| `title` | Yes | Product title |
| `description` | Yes | Public listing description |
| `price` | No | Numeric price |
| `currency` | No | Default `EUR` |
| `brand` | No | Brand name |
| `specs` | No | JSON object string (e.g. `{"warranty": "5 years"}`) |
| `exclusions` | No | Pipe-delimited list (e.g. `Hand-wash only\|No induction`) |

### `queries.csv` Columns

| Column | Required | Notes |
| :--- | :--- | :--- |
| `id` | No | Auto-generated (`q_01`, ...) if omitted |
| `text` | Yes | Multi-sentence shopping query with constraints |
| `category` | No | Category tag |
| `hard_constraints` | No | Pipe-delimited list |
| `soft_preferences` | No | Pipe-delimited list |
