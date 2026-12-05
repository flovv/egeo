"""Typer + Rich CLI for egeo."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from egeo import (
    DEFAULT_ENGINES,
    __version__,
    audit_facts,
    evaluate,
    export_demo_dataset,
    generate_queries,
    load_dataset,
    optimize,
    render_report,
)
from egeo.contracts.results import EvaluationReport
from egeo.io.loaders import load_product, save_json

app = typer.Typer(
    name="egeo",
    help="Local-first Generative Engine Optimization (GEO) simulator, meta-optimizer, and Fact-Guard.",
    no_args_is_help=True,
)
console = Console()


def _parse_engines(engines_opt: str | None) -> list[str]:
    if not engines_opt:
        return list(DEFAULT_ENGINES)
    return [e.strip() for e in engines_opt.split(",") if e.strip()]


def _print_report_summary(report: EvaluationReport) -> None:
    sign = "+" if report.mean_rank_delta >= 0 else ""
    color = "green" if report.mean_rank_delta > 0 else ("red" if report.mean_rank_delta < 0 else "yellow")
    p_str = f"{report.p_value_wilcoxon:.4f}" if report.p_value_wilcoxon is not None else "n/a"
    fact_str = (
        "[green]PASSED[/green]"
        if (report.factuality and report.factuality.passed)
        else ("[red]FAILED[/red]" if report.factuality else "skipped")
    )

    console.print(
        Panel.fit(
            f"[bold]{report.target_before.title}[/bold] (`{report.target_product_id}`)\n"
            f"Mean Rank: [dim]#{report.mean_rank_before:.2f}[/dim] -> "
            f"[bold]#{report.mean_rank_after:.2f}[/bold] "
            f"([{color}]{sign}{report.mean_rank_delta:.2f} ranks[/{color}], "
            f"95% CI [{report.ci_95_low:+.2f}, {report.ci_95_high:+.2f}], p={p_str})\n"
            f"Top-3 Share: {report.top3_rate_before:.0%} -> [bold]{report.top3_rate_after:.0%}[/bold]  |  "
            f"Flag Rate: {report.questionable_flag_rate_after:.0%}  |  "
            f"Fact-Guard: {fact_str}  |  Cost: ${report.total_cost_usd:.4f}",
            title="egeo Evaluation Summary",
            border_style="blue",
        )
    )

    tbl = Table(title="Per-Engine Breakdown")
    tbl.add_column("Engine", style="cyan")
    tbl.add_column("Before", justify="right")
    tbl.add_column("After", justify="right")
    tbl.add_column("Delta", justify="right")
    tbl.add_column("Top-3", justify="right")
    tbl.add_column("Flags", justify="right")
    for eng, em in report.per_engine.items():
        d_sign = "+" if em.mean_rank_delta >= 0 else ""
        tbl.add_row(
            eng,
            f"#{em.mean_rank_before:.2f}",
            f"#{em.mean_rank_after:.2f}",
            f"{d_sign}{em.mean_rank_delta:.2f}",
            f"{em.top3_rate_before:.0%} -> {em.top3_rate_after:.0%}",
            f"{em.questionable_flag_rate_after:.0%}",
        )
    console.print(tbl)


@app.command("version")
def version_cmd() -> None:
    """Show the installed egeo version."""
    console.print(f"egeo {__version__}")


@app.command("init-demo")
def init_demo_cmd(
    out: Path = typer.Option(Path("./egeo_demo"), "--out", "-o", help="Target directory."),
) -> None:
    """Create a complete offline demo dataset (1 target, 9 competitors, 12 constraint queries)."""
    dest = export_demo_dataset(out)
    console.print(f"[green]Created demo dataset in[/green] {dest.resolve()}")
    console.print(
        f"Try running offline:\n  [bold]egeo optimize --dataset {dest} --provider mock --out {dest}/results[/bold]"
    )


@app.command("evaluate")
def evaluate_cmd(
    dataset: Path = typer.Option(..., "--dataset", "-d", help="Dataset directory or JSON file."),
    after: Path = typer.Option(..., "--after", "-a", help="Path to rewritten ProductListing JSON."),
    engines: str | None = typer.Option(None, "--engines", "-e", help="Comma-separated engine IDs."),
    provider: str = typer.Option("auto", "--provider", "-p", help="auto|openrouter|openai|anthropic|gemini|ollama|mock"),
    permutations: int = typer.Option(2, "--permutations", min=1, max=5),
    strict_factuality: bool = typer.Option(True, "--strict/--lenient"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Optional output directory for JSON + HTML report."),
) -> None:
    """Evaluate paired before vs. after re-ranking lift across LLM engines."""
    bundle = load_dataset(dataset)
    rewritten = load_product(after)
    report = evaluate(
        target_before=bundle.target,
        target_after=rewritten,
        candidate_sets=bundle.to_candidate_sets(),
        engines=_parse_engines(engines),
        provider=provider,
        permutations=permutations,
        strict_factuality=strict_factuality,
    )
    _print_report_summary(report)
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        save_json(report, out / "report.json")
        render_report(report, output_path=out / "pitch_report.html")
        console.print(f"[green]Saved[/green] {out / 'report.json'} and {out / 'pitch_report.html'}")


@app.command("optimize")
def optimize_cmd(
    dataset: Path = typer.Option(..., "--dataset", "-d", help="Dataset directory or JSON file."),
    engines: str | None = typer.Option(None, "--engines", "-e", help="Comma-separated engine IDs."),
    rewriter_model: str | None = typer.Option(None, "--rewriter", help="LLM model for rewriting."),
    provider: str = typer.Option("auto", "--provider", "-p", help="auto|openrouter|openai|anthropic|gemini|ollama|mock"),
    max_iter: int = typer.Option(3, "--max-iter", "-n", min=1, max=10),
    permutations: int = typer.Option(1, "--permutations", min=1, max=5),
    strict_factuality: bool = typer.Option(True, "--strict/--lenient"),
    out: Path = typer.Option(Path("./egeo_results"), "--out", "-o", help="Output directory."),
) -> None:
    """Run the query-blind reflective meta-optimizer with Fact-Guard gating."""
    bundle = load_dataset(dataset)
    trace = optimize(
        target=bundle.target,
        candidate_sets=bundle.to_candidate_sets(),
        engines=_parse_engines(engines),
        rewriter_model=rewriter_model,
        provider=provider,
        max_iter=max_iter,
        permutations=permutations,
        strict_factuality=strict_factuality,
    )
    _print_report_summary(trace.val_report)

    out.mkdir(parents=True, exist_ok=True)
    save_json(trace.best_listing, out / "optimized_product.json")
    save_json(trace.val_report, out / "report.json")
    save_json(trace, out / "optimization_trace.json")
    render_report(trace.val_report, output_path=out / "pitch_report.html")
    console.print(f"[green]Artifacts written to[/green] {out.resolve()}")


@app.command("audit-facts")
def audit_facts_cmd(
    original: Path = typer.Option(..., "--original", help="Original ProductListing JSON."),
    rewritten: Path = typer.Option(..., "--rewritten", help="Rewritten ProductListing JSON."),
    provider: str = typer.Option("auto", "--provider", "-p"),
    deterministic_only: bool = typer.Option(False, "--deterministic-only", help="Run zero-cost Stage 1 guard only."),
    strict: bool = typer.Option(True, "--strict/--lenient"),
) -> None:
    """Audit a rewritten product listing against ground-truth specs (exits 0 on pass, 1 on fail)."""
    orig = load_product(original)
    rew = load_product(rewritten)
    audit = audit_facts(
        original=orig,
        rewritten=rew,
        provider=provider,
        strict=strict,
        deterministic_only=deterministic_only,
    )
    color = "green" if audit.passed else "red"
    console.print(f"[{color}]{audit.summary}[/{color}]")
    for v in audit.deterministic_violations:
        console.print(f"  [red]- {v}[/red]")
    for c in audit.claims:
        if c.verdict != "entailed":
            console.print(f"  [yellow]- [{c.verdict.upper()}] {c.claim}[/yellow] ({c.evidence or ''})")
    raise typer.Exit(code=0 if audit.passed else 1)


@app.command("report")
def report_cmd(
    input_json: Path = typer.Option(..., "--input", "-i", help="Path to saved report.json."),
    out: Path = typer.Option(Path("./pitch_report.html"), "--out", "-o", help="Output HTML file."),
) -> None:
    """Render a standalone HTML pitch report from a saved EvaluationReport JSON."""
    data = json.loads(input_json.read_text(encoding="utf-8"))
    report = EvaluationReport.model_validate(data)
    render_report(report, output_path=out)
    console.print(f"[green]HTML report written to[/green] {out.resolve()}")


@app.command("generate-queries")
def generate_queries_cmd(
    product: Path = typer.Option(..., "--product", help="Target ProductListing JSON."),
    n: int = typer.Option(20, "--n", min=1, max=100),
    language: str = typer.Option("en", "--lang", help="Target query language (e.g. en, de)."),
    provider: str = typer.Option("auto", "--provider", "-p"),
    model: str = typer.Option("openai/gpt-5", "--model", "-m"),
    out: Path = typer.Option(Path("./queries.json"), "--out", "-o"),
) -> None:
    """Synthesize realistic multi-sentence buyer constraint queries for a product category."""
    prod = load_product(product)
    queries = generate_queries(
        product=prod,
        n_queries=n,
        provider=provider,
        model=model,
        language=language,
    )
    save_json([q.model_dump(mode="json") for q in queries], out)
    console.print(f"[green]Generated {len(queries)} constraint queries ->[/green] {out.resolve()}")


@app.command("import-feed")
def import_feed_cmd(
    source: Path = typer.Option(..., "--source", "-s", help="Shopify JSON or Google Merchant XML/TSV feed."),
    fmt: str = typer.Option("auto", "--format", "-f", help="auto|shopify|merchant-xml|merchant-tsv"),
    currency: str = typer.Option("EUR", "--currency", help="Fallback ISO currency code."),
    limit: int | None = typer.Option(None, "--limit", min=1, help="Optional maximum products to import."),
    out: Path = typer.Option(Path("./imported_products.json"), "--out", "-o", help="Output JSON path."),
) -> None:
    """Import Shopify JSON or Google Merchant Center (XML/TSV) feeds into egeo ProductListing JSON."""
    from egeo.io.importers import import_catalog_feed

    listings = import_catalog_feed(source, fmt=fmt, default_currency=currency, limit=limit)
    payload = listings[0].model_dump(mode="json") if len(listings) == 1 else [p.model_dump(mode="json") for p in listings]
    save_json(payload, out)
    console.print(f"[green]Imported {len(listings)} product(s) from {source.name} ->[/green] {out.resolve()}")


@app.command("pretest")
def pretest_cmd(
    variants_file: Path | None = typer.Option(None, "--variants", help="JSON file of SpecVariant list."),
    personas_file: Path | None = typer.Option(None, "--personas", help="JSON file of ConsumerPersona list."),
    competitors_file: Path | None = typer.Option(None, "--competitors", help="JSON/CSV/JSONL of competing listings."),
    demo: bool = typer.Option(False, "--demo", help="Run the built-in 3-Variant x 3-Persona demo matrix."),
    engines: str | None = typer.Option(None, "--engines", "-e", help="Comma-separated engine IDs."),
    provider: str = typer.Option("auto", "--provider", "-p", help="auto|openrouter|openai|anthropic|gemini|ollama|mock"),
    queries_per_persona: int = typer.Option(6, "--queries-per-persona", min=1, max=30),
    permutations: int = typer.Option(1, "--permutations", min=1, max=5),
    out: Path = typer.Option(Path("./egeo_pretest"), "--out", "-o", help="Output directory."),
) -> None:
    """Pre-test multiple product spec variants against multiple consumer personas (Persona x Spec Heatmap)."""
    from egeo import build_demo_pretest_inputs, pretest_matrix, render_pretest_report
    from egeo.contracts.models import ConsumerPersona, SpecVariant
    from egeo.io.loaders import load_products

    if demo:
        variants, personas, competitors = build_demo_pretest_inputs()
    else:
        if not variants_file or not personas_file or not competitors_file:
            console.print(
                "[red]Provide --variants, --personas, and --competitors (or pass --demo).[/red]"
            )
            raise typer.Exit(code=2)
        raw_v = json.loads(variants_file.read_text(encoding="utf-8"))
        raw_p = json.loads(personas_file.read_text(encoding="utf-8"))
        variants = [SpecVariant.model_validate(item) for item in raw_v]
        personas = [ConsumerPersona.model_validate(item) for item in raw_p]
        competitors = load_products(competitors_file)

    report = pretest_matrix(
        variants=variants,
        personas=personas,
        competitors=competitors,
        engines=_parse_engines(engines),
        queries_per_persona=queries_per_persona,
        provider=provider,
        permutations=permutations,
    )

    cell_map = {(c.persona_id, c.variant_id): c for c in report.cells}
    tbl = Table(title="Persona x Product-Spec Ranking Matrix (lower rank = better)")
    tbl.add_column("Persona", style="cyan")
    for v in report.variants:
        hdr = f"{v.name} *" if v.id == report.overall_winner_id else v.name
        tbl.add_column(hdr, justify="right")
    for p in report.personas:
        row_cells = [p.name]
        for v in report.variants:
            c = cell_map[(p.id, v.id)]
            star = " ★" if report.winner_by_persona.get(p.id) == v.id else ""
            row_cells.append(f"#{c.mean_rank:.2f} (Top3 {c.top3_rate:.0%}){star}")
        tbl.add_row(*row_cells)
    console.print(tbl)

    out.mkdir(parents=True, exist_ok=True)
    save_json(report, out / "pretest_report.json")
    render_pretest_report(report, output_path=out / "pretest_heatmap.html")
    console.print(
        f"[green]Overall Winner:[/green] [bold]{report.overall_winner_id}[/bold] -> "
        f"{(out / 'pretest_heatmap.html').resolve()}"
    )


@app.command("readiness")
def readiness_cmd(
    product: Path = typer.Option(..., "--product", help="Target ProductListing JSON."),
    queries: Path | None = typer.Option(None, "--queries", help="Optional queries JSON/CSV/JSONL for Gate-1 recall."),
    competitors: Path | None = typer.Option(None, "--competitors", help="Optional competitors JSON/CSV/JSONL."),
    top_k: int = typer.Option(10, "--top-k", min=1, max=50),
    export_jsonld: Path | None = typer.Option(None, "--export-jsonld", help="Optional path to save Schema.org JSON-LD."),
    out: Path | None = typer.Option(None, "--out", "-o", help="Optional path to save full readiness JSON report."),
) -> None:
    """Audit Gate-1 Retrieval readiness, Cold-Start Trust signals, and export Schema.org Product JSON-LD."""
    from egeo.core.readiness import audit_agent_readiness
    from egeo.io.loaders import load_products, load_queries

    prod = load_product(product)
    q_list = load_queries(queries) if queries else None
    c_list = load_products(competitors) if competitors else None
    report = audit_agent_readiness(prod, queries=q_list, competitors=c_list, top_k=top_k)

    color = "green" if report.agent_readiness_score >= 80 else ("yellow" if report.agent_readiness_score >= 55 else "red")
    console.print(
        Panel.fit(
            f"[bold]{prod.title}[/bold] (`{prod.id}`)\n"
            f"Agent-Readiness Score: [{color}][bold]{report.agent_readiness_score:.1f} / 100[/bold][/{color}]"
            + (
                f"\nGate-1 BM25 Recall@{report.top_k}: {report.recall_at_k:.0%} (mean rank #{report.mean_bm25_rank:.2f})"
                if report.recall_at_k is not None
                else ""
            ),
            title="egeo Agent-First Brand Readiness",
            border_style="blue",
        )
    )
    for chk in report.checks:
        tag = {"pass": "[green]PASS[/green]", "warn": "[yellow]WARN[/yellow]", "fail": "[red]FAIL[/red]"}[chk.status]
        console.print(f"  {tag} [bold]{chk.code}[/bold]: {chk.message}")
        if chk.recommendation:
            console.print(f"       [dim]-> {chk.recommendation}[/dim]")

    if export_jsonld is not None:
        save_json(report.json_ld, export_jsonld)
        console.print(f"[green]Schema.org JSON-LD written to[/green] {export_jsonld.resolve()}")
    if out is not None:
        save_json(report, out)
        console.print(f"[green]Readiness report written to[/green] {out.resolve()}")


if __name__ == "__main__":
    app()
