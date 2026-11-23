# egeo

**Local-first Generative Engine Optimization (GEO) simulator, reflective meta-optimizer, strict Fact-Guard, and MCP server for e-commerce.**

`egeo` is a clean-room, MIT-licensed open-core implementation of the two-stage e-commerce GEO methodology (*Bagga et al., NeurIPS 2026, arXiv:2511.20867*): fixed retrieval candidate sets, multi-LLM re-ranking with position-bias mitigation and adversarial defense clauses, strict ground-truth factuality gating, and GEPA-inspired query-blind prompt meta-optimization.

## Why `egeo`?

- **Transparent, No-Blackbox Methodology:** Measure exact `mean_rank_delta = original_rank - rewritten_rank`, 95% paired bootstrap confidence intervals, Wilcoxon p-values, Top-3 recommendation share, and adversarial flag rates.
- **Strict Two-Stage Fact-Guard:** Combines a zero-cost deterministic numeric/unit & compliance guard with an atomic claim entailment judge so optimized listings never hallucinate specs or warranties.
- **Query-Blind Reflective Meta-Optimization:** Optimizes the *rewriting strategy* on a train split and validates on held-out queries without leaking test queries to the rewriter.
- **Agentic-Native (`egeo-mcp`):** Ships with a ready-to-use FastMCP server for Claude Desktop, Claude Code, Codex, Goose, and Antigravity.
- **Client-Ready Pitch Reports:** Generates 100% self-contained standalone HTML reports with before/after diffs, multi-LLM breakdowns, and filterable query-level rationales.

## Quickstart

```bash
pip install -e ".[dev]"

# 1. Generate the built-in offline demo dataset (1 target, 9 competitors, 12 constraint queries)
egeo init-demo --out ./demo

# 2. Run an instant zero-cost offline simulation & optimization
egeo optimize --dataset ./demo --provider mock --max-iter 2 --out ./demo_results

# 3. Run against live LLMs via OpenRouter (1 key for GPT, Claude, Gemini, DeepSeek, Llama)
export OPENROUTER_API_KEY="sk-or-..."
egeo optimize --dataset ./demo \
  --engines openai/gpt-5,anthropic/claude-sonnet-4.5,google/gemini-3-flash-preview \
  --max-iter 3 \
  --out ./live_results
```

## Python API

```python
import egeo

bundle = egeo.load_dataset("./demo")
trace = egeo.optimize(
    target=bundle.target,
    candidate_sets=bundle.to_candidate_sets(),
    provider="mock",  # or "auto" with OPENROUTER_API_KEY / OPENAI_API_KEY
    max_iter=2,
)
print(f"Mean Rank Delta: {trace.val_report.mean_rank_delta:+.2f}")
egeo.render_report(trace.val_report, output_path="pitch_report.html")
```

## MCP Server (`egeo-mcp`)

Add to your MCP client configuration:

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

## License

MIT License. Clean-room implementation inspired by *E-GEO: A Testbed for Generative Engine Optimization in E-Commerce* (arXiv:2511.20867).
