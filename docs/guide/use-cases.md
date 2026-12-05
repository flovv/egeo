# Use Cases & Production Playbooks

Five concrete ways e-commerce agencies, brands, and engineering teams deploy `egeo` in production.

---

## Use Case 1: Agency Live Pitch & GEO-Readiness Audit

**Scenario:** A prospect treats GEO as "SEO buzzword bingo" or assumes ChatGPT rewriting their product descriptions into emotional storytelling copy is enough.

**Goal:** Prove in a 15-minute live sales call why AI shopping assistants currently recommend their competitors — and quantify the exact rank lift achievable without inventing a single claim.

### Workflow

1. Export the prospect's hero SKU (`product.json`) plus 9 top competing listings (`competitors.json`).
2. Synthesize 20 realistic multi-sentence buyer scenarios (or load curated category queries):
   ```bash
   egeo generate-queries \
     --product ./pitch_acme/product.json \
     --n 20 \
     --lang de \
     --out ./pitch_acme/queries.json
   ```
3. Run a fast single-pass optimization (`--max-iter 1`) during the call, or a full 3-iteration audit (`--max-iter 3`) for a paid GEO-Readiness Audit:
   ```bash
   egeo optimize \
     --dataset ./pitch_acme \
     --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview \
     --max-iter 3 \
     --permutations 2 \
     --out ./pitch_acme/results
   ```
4. Share `./pitch_acme/results/pitch_report.html` directly via email or screen-share.

**Pitch Deliverable:**
- Executive KPI headline: *"Across 20 real constraint queries and 3 LLMs, your hero SKU improves by **+2.8 ranks** (95% CI `[+1.9, +3.7]`, `p < 0.01`), lifting Top-3 recommendation share from **18% → 72%** — with **100% Fact-Guard verification** and **0% adversarial flags**."*
- Query-level rationales showing *which exact missing fact* (e.g. dishwasher safety, warranty length, dimensions) previously handed the win to Competitor X.

---

## Use Case 2: PIM / Shopify / Shopware Catalog Feed Optimization

**Scenario:** An e-commerce brand maintains rich structured attributes in Akeneo / Shopware / Shopify metafields, but their storefront `description` field is outdated marketing prose.

**Goal:** Keep human brand storytelling separate from a **GEO-ready factual spec & use-case block** — optimized in batch across hero SKUs.

### Python Batch Recipe

```python
from pathlib import Path
import egeo
from egeo.io.loaders import load_products, load_queries, save_json

hero_skus = load_products("exports/hero_skus.csv")
competitors = load_products("exports/category_competitors.json")
queries = load_queries("exports/category_queries.json")

for sku in hero_skus:
    candidate_sets = [
        egeo.CandidateSet(
            query=q,
            target_product_id=sku.id,
            candidates=[sku, *competitors],
        )
        for q in queries
    ]
    trace = egeo.optimize(
        target=sku,
        candidate_sets=candidate_sets,
        engines=["openai/gpt-5", "google/gemini-3-flash-preview"],
        max_iter=2,
        strict_factuality=True,
        max_cost_usd=3.00,
    )
    if trace.val_report.factuality and trace.val_report.factuality.passed:
        out_dir = Path("optimized_feed") / sku.id
        save_json(trace.best_listing, out_dir / "listing.json")
        egeo.render_report(trace.val_report, output_path=out_dir / "audit.html")
```

**Tip:** Store `trace.best_listing.description` in a dedicated PIM attribute (e.g. `geo_structured_summary`) rendered cleanly in your PDP HTML and merchant feeds alongside your human brand copy.

---

## Use Case 3: CI/CD Hallucination & Compliance Gate

**Scenario:** Copywriters, agencies, or AI content pipelines submit rewritten product descriptions for regulated or high-liability categories (appliances, cookware, electronics, supplements, baby gear).

**Goal:** Automatically block any PR or feed update that invents numbers, voltages, dimensions, warranties, or certifications (`BPA-free`, `IP68`, `dishwasher-safe`, `TÜV`).

### Zero-Cost Stage 1 Gate (GitHub Actions)

```yaml
- name: Run egeo deterministic Fact-Guard
  run: |
    egeo audit-facts \
      --original catalog/source/sku_1042.json \
      --rewritten catalog/drafts/sku_1042.json \
      --deterministic-only \
      --strict
```

### Full Two-Stage Gate (Deterministic + LLM Claim Entailment)

```bash
export OPENROUTER_API_KEY="sk-or-..."
egeo audit-facts \
  --original catalog/source/sku_1042.json \
  --rewritten catalog/drafts/sku_1042.json \
  --strict
```

`egeo audit-facts` returns **exit code `0`** on pass and **exit code `1`** on any deterministic violation, unsupported claim, or contradiction.

---

## Use Case 4: Review & Support-Ticket Constraint Mining

**Scenario:** Classic SEO keyword tools return 2-word head terms (`"stainless toaster"`), which miss the multi-sentence constraints shoppers actually type into ChatGPT or Rufus.

**Goal:** Turn 3-star reviews, Amazon Q&As, and customer support tickets into realistic 50-word constraint queries to benchmark your catalog against real buyer objections.

### Python Recipe

```python
import egeo
from egeo.io.loaders import load_product, save_json

product = load_product("catalog/toaster.json")
pain_points = """
- Customers complain cheap 25 EUR toasters burn sourdough slices or eject toast onto the counter.
- Frequent Q&A: Are the slots wide enough for 35 mm artisanal bread and bagels?
- Return reason: Plastic outer housing gets too hot for families with small kids.
"""

queries = egeo.generate_queries(
    product=product,
    n_queries=30,
    language="en",
    customer_context=pain_points,
)
save_json([q.model_dump(mode="json") for q in queries], "benchmarks/toaster_queries.json")
```

---

## Use Case 5: Autonomous Agentic Merchandising via MCP (`egeo-mcp`)

**Scenario:** Your e-commerce ops team uses Claude Desktop, Claude Code, Codex, or Antigravity to manage Shopify/Akeneo catalogs directly.

**Goal:** Let the AI agent autonomously inspect underperforming SKUs, simulate re-ranking against competitors, rewrite copy under strict Fact-Guard verification, and generate an HTML sign-off report for the brand manager.

### Example Agent Prompt

> *"Load `product.json`, `competitors.json`, and `queries.json` from `./spring_launch`. Run `optimize_listing` via `egeo-mcp` across GPT-5, Claude Sonnet 4.5, and Gemini 3 Flash with `strict_factuality=True`. If `mean_rank_delta > 1.0` and `factuality.passed == True`, generate `./spring_launch/signoff_report.html` using `generate_pitch_report` and summarize the top 3 winning queries."*

See the [MCP Integration Guide](mcp-integration.md) for setup instructions.

---

## Use Case 6: Pre-Launch Product Spec × Consumer Persona Pre-Testing

**Scenario:** Before manufacturing SKU Variant A (€89, 5-year warranty, stamped steel) vs. Variant B (€119, 10-year warranty, forged full-tang), your product team wants to know which spec/price bundle wins AI shopping recommendations across different buyer personas.

**Goal:** Run an automated $M \text{ Spec Variants} \times K \text{ Consumer Personas}$ matrix against the real top-9 market competitors and export a color-coded **Persona × Spec-Variant HTML Heatmap**.

### CLI Quickstart (Built-In 3×3 Demo)

```bash
egeo pretest --demo --provider mock --out ./pretest_demo
```

Or run with your own JSON definitions against live LLMs:

```bash
egeo pretest \
  --variants ./variants.json \
  --personas ./personas.json \
  --competitors ./competitors.json \
  --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview \
  --out ./pretest_results
```

If any `ConsumerPersona` in `personas.json` has an empty `queries` list, `egeo` automatically synthesizes `--queries-per-persona` realistic constraint queries tailored to that persona's profile.

