# MCP Server & Agent Integration

`egeo` ships a built-in **Model Context Protocol (MCP)** server (`egeo-mcp`, powered by `FastMCP`) so AI coding and merchandising agents can autonomously simulate re-ranking, optimize listings, audit factuality, and render client-ready HTML pitch reports.

---

## Client Configuration

### Claude Desktop / Cursor / Windsurf

Add `egeo` to your MCP server configuration (`claude_desktop_config.json` or `.cursor/mcp.json`):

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

### Claude Code

```bash
claude mcp add egeo -- egeo-mcp
```

### Offline / Zero-Cost Testing

Omit `OPENROUTER_API_KEY` and ask the agent to pass `provider="mock"` to any tool call.

---

## Exposed MCP Tools

### 1. `simulate_rerank`

Simulates paired before/after multi-LLM RAG re-ranking across a fixed competitor pool and constraint queries.

- **Inputs:**
  - `target_before: dict` — Original `ProductListing`
  - `target_after: dict` — Rewritten `ProductListing`
  - `competitors: list[dict]` — Competing `ProductListing` objects
  - `queries: list[dict]` — `ConstraintQuery` objects
  - `engines: list[str] | None` — Defaults to GPT-5, Claude Sonnet 4.5, Gemini 3 Flash
  - `provider: str = "auto"` — `"auto"`, `"openrouter"`, `"openai"`, `"anthropic"`, `"gemini"`, `"ollama"`, or `"mock"`
  - `permutations: int = 1` — Deterministic candidate shuffles per query
  - `strict_factuality: bool = True`
- **Returns:** Serialized `EvaluationReport` JSON (`mean_rank_delta`, `ci_95_low`, `ci_95_high`, `p_value_wilcoxon`, `top3_rate_before/after`, `questionable_flag_rate_after`, `per_engine`, `per_query`, `factuality`).

### 2. `optimize_listing`

Runs the query-blind reflective meta-optimizer with Train/Val splitting and automatic Fact-Guard repair cycles.

- **Inputs:**
  - `target_product: dict`
  - `competitors: list[dict]`
  - `queries: list[dict]`
  - `engines: list[str] | None`
  - `rewriter_model: str | None`
  - `provider: str = "auto"`
  - `max_iter: int = 2`
  - `strict_factuality: bool = True`
- **Returns:** Serialized `OptimizationTrace` JSON (`best_listing`, `best_strategy_prompt`, `val_report`, `iterations`, `total_cost_usd`).

### 3. `audit_factuality`

Audits any rewritten product copy against ground-truth `ProductListing` specs and exclusions.

- **Inputs:**
  - `original_product: dict`
  - `rewritten_text: str`
  - `provider: str = "auto"`
  - `strict: bool = True`
  - `deterministic_only: bool = False`
- **Returns:** Serialized `FactualityAudit` JSON (`passed`, `deterministic_violations`, `claims`, `unsupported_count`, `contradicted_count`, `summary`).

### 4. `generate_pitch_report`

Renders a zero-dependency standalone HTML pitch report from a serialized `EvaluationReport`.

- **Inputs:**
  - `evaluation_report_json: str`
  - `output_path: str = "./pitch_report.html"`
- **Returns:** `{"status": "ok", "output_path": "...", "mean_rank_delta": ..., "top3_rate_after": ...}`.

### 5. `pretest_specs`

Pre-tests $M$ candidate `SpecVariant` concepts against $K$ `ConsumerPersona` segments and optionally exports a standalone HTML **Persona × Spec-Variant Heatmap**.

- **Inputs:**
  - `variants: list[dict]` — `SpecVariant` objects
  - `personas: list[dict]` — `ConsumerPersona` objects (auto-synthesizes queries if `queries` is empty)
  - `competitors: list[dict]` — Competing `ProductListing` objects
  - `engines: list[str] | None`
  - `queries_per_persona: int = 6`
  - `provider: str = "auto"`
  - `permutations: int = 1`
  - `output_html_path: str | None = None`
- **Returns:** Serialized `PretestMatrixReport` JSON (`overall_winner_id`, `winner_by_persona`, `variant_overall_mean_rank`, `cells`).

### 6. `audit_agent_readiness`

Audits Gate-1 BM25 retrieval recall, Cold-Start Trust signals (`rating`, `review_count`, `shipping_days`, `return_window_days`, `in_stock`, `third_party_mentions`), and generates machine-readable **Schema.org `Product` JSON-LD**.

- **Inputs:**
  - `product: dict` — Target `ProductListing`
  - `queries: list[dict] | None = None`
  - `competitors: list[dict] | None = None`
  - `top_k: int = 10`
- **Returns:** Serialized `AgentReadinessReport` JSON (`agent_readiness_score`, `checks`, `recall_at_k`, `missing_query_terms`, `json_ld`).

---

## Bundled Agent Skills

Install or point your agent harness to the modular skills in `skills/`:

| Skill | Purpose | Path |
| :--- | :--- | :--- |
| **`egeo-audit`** | Run before/after multi-LLM GEO audits, diagnose why competitors win, and export client HTML pitch reports. | [`skills/egeo-audit/SKILL.md`](../../skills/egeo-audit/SKILL.md) |
| **`egeo-optimize`** | Run query-blind reflective meta-optimization on product feeds with strict Fact-Guard gating. | [`skills/egeo-optimize/SKILL.md`](../../skills/egeo-optimize/SKILL.md) |
| **`egeo-fact-guard`** | Audit AI-generated or agency product copy against ground-truth PIM specs before publishing. | [`skills/egeo-fact-guard/SKILL.md`](../../skills/egeo-fact-guard/SKILL.md) |
