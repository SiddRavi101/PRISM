#!/usr/bin/env python3
"""
PRISM — Policy Regulatory Intelligence and System Mapping
Entry point and CLI interface.
"""
from __future__ import annotations
import argparse
import logging
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

from config.settings import (
    CONFIDENCE_THRESHOLD, DATA_DIR, LOG_LEVEL, OUTPUT_DIR,
    NIST_BASELINE_PATH, SYSTEMS_PATH,
)
from prism.pipeline import PipelineConfig, PRISMPipeline

console = Console()


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def print_banner() -> None:
    console.print(Panel.fit(
        "[bold cyan]PRISM[/bold cyan]\n"
        "[dim]Policy Regulatory Intelligence and System Mapping[/dim]\n"
        "[dim]v0.1 | NIST 800-53 Rev 5 Baseline[/dim]",
        border_style="cyan",
    ))


def print_report_summary(report) -> None:
    console.print()
    console.print("[bold green]Pipeline Complete[/bold green]")
    console.print()

    summary_table = Table(title="Pipeline Summary", box=box.ROUNDED, show_header=True)
    summary_table.add_column("Metric", style="cyan")
    summary_table.add_column("Value", justify="right", style="bold")

    summary_table.add_row("Documents analyzed", str(report.documents_analyzed))
    summary_table.add_row("Impact briefs generated", str(len(report.impact_briefs)))
    summary_table.add_row("Control gaps identified", str(len(report.gap_analysis)))
    summary_table.add_row("Draft POA&M items", str(len(report.poam_items)))
    summary_table.add_row("Review flags", f"[{'red' if report.review_flags else 'green'}]{len(report.review_flags)}[/]")

    console.print(summary_table)

    if report.review_flags:
        console.print()
        console.print("[bold yellow]⚠  Human Review Required[/bold yellow]")
        for flag in report.review_flags[:10]:
            console.print(f"  [yellow]•[/yellow] {flag}")
        if len(report.review_flags) > 10:
            console.print(f"  [dim]… and {len(report.review_flags) - 10} more (see JSON summary)[/dim]")

    if report.impact_briefs:
        console.print()
        briefs_table = Table(title="Impact Briefs", box=box.SIMPLE)
        briefs_table.add_column("Policy ID", style="cyan", max_width=25)
        briefs_table.add_column("Controls Triggered", justify="right")
        briefs_table.add_column("High Conf", justify="right", style="green")
        briefs_table.add_column("Low Conf", justify="right", style="yellow")
        briefs_table.add_column("Review?", justify="center")

        for brief in report.impact_briefs[:15]:
            briefs_table.add_row(
                brief.policy_id,
                str(brief.total_controls_triggered),
                str(brief.high_confidence_count),
                str(brief.low_confidence_count),
                "[yellow]YES[/yellow]" if brief.needs_review else "[green]No[/green]",
            )
        console.print(briefs_table)

    console.print()
    console.print(f"[dim]Reports written to:[/dim] [cyan]{OUTPUT_DIR}[/cyan]")


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="prism",
        description="PRISM — Policy Regulatory Intelligence and System Mapping",
    )
    p.add_argument(
        "--sources",
        nargs="+",
        choices=["federal_register", "cisa"],
        default=["federal_register", "cisa"],
        help="Ingestion sources to poll (default: all)",
    )
    p.add_argument(
        "--max-docs",
        type=int,
        default=50,
        metavar="N",
        help="Maximum documents to process per run (default: 50)",
    )
    p.add_argument(
        "--threshold",
        type=float,
        default=CONFIDENCE_THRESHOLD,
        metavar="FLOAT",
        help=f"Confidence threshold for review flagging (default: {CONFIDENCE_THRESHOLD})",
    )
    p.add_argument(
        "--output-dir",
        type=Path,
        default=OUTPUT_DIR,
        help="Directory to write reports (default: ./output)",
    )
    p.add_argument(
        "--log-level",
        default=LOG_LEVEL,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity",
    )
    return p


def main() -> int:
    args = build_arg_parser().parse_args()
    setup_logging(args.log_level)
    print_banner()

    config = PipelineConfig(
        nist_baseline_path=NIST_BASELINE_PATH,
        systems_path=SYSTEMS_PATH,
        output_dir=args.output_dir,
        confidence_threshold=args.threshold,
        sources=args.sources,
        max_documents=args.max_docs,
    )

    try:
        pipeline = PRISMPipeline(config)
        report = pipeline.run()
        print_report_summary(report)
        return 0
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted.[/yellow]")
        return 130
    except Exception as exc:
        console.print(f"\n[bold red]Pipeline error:[/bold red] {exc}")
        logging.exception("Pipeline failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
