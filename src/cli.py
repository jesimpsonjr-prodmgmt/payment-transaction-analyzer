"""Payment Transaction Analyzer — CLI entry point."""
from __future__ import annotations

import logging
import sys

import click
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel

load_dotenv()

console = Console()
logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")


@click.group()
def cli():
    """Payment Transaction Analyzer — analyze auth rates, declines, and chargebacks."""


@cli.command()
@click.option("--db",      default="sqlite", type=click.Choice(["sqlite", "postgres"]), show_default=True)
@click.option("--records", default=10_000,   show_default=True, help="Number of transactions to generate")
@click.option("--days",    default=90,        show_default=True, help="Days of history to generate")
def init(db, records, days):
    """Initialize database schema and seed with sample data."""
    from src.database import get_connection
    from src.sample_data import generate

    console.print(Panel.fit("[bold cyan]Payment Transaction Analyzer[/bold cyan]", border_style="cyan"))
    console.print(f"\n[dim]Initializing {db} database with {records:,} transactions ({days} days of history)...[/dim]")

    conn = get_connection(db)
    conn.init_schema()
    console.print("  [green]✓[/green] Schema created")

    generate(conn, num_records=records, days_back=days)
    console.print(f"  [green]✓[/green] Seeded {records:,} transactions")
    console.print("\n[green]Done.[/green] Run [bold]python -m src.cli analyze[/bold] to see your report.\n")


@cli.command()
@click.option("--db",      default="sqlite", type=click.Choice(["sqlite", "postgres"]), show_default=True)
@click.option("--period",  default="30d",    show_default=True, help="Analysis window, e.g. 30d, 90d")
@click.option("--output",  default="terminal", type=click.Choice(["terminal", "csv"]), show_default=True)
@click.option("--file",    default=None,     help="Output file path (for --output csv)")
@click.option("--charts",  is_flag=True,     help="Generate PNG charts in output/")
@click.option("--mcc",     default=None,     help="Filter by MCC code")
@click.option("--merchant",default=None,     help="Filter by merchant name (partial match)")
def analyze(db, period, output, file, charts, mcc, merchant):
    """Run payment transaction analysis and generate a report."""
    from src.database import get_connection
    from src import reports

    conn = get_connection(db)

    if not conn.table_exists("transactions"):
        console.print("[red]Error:[/red] Database not initialized. Run [bold]python -m src.cli init[/bold] first.")
        sys.exit(1)

    if output == "terminal":
        report = reports.generate_terminal_report(conn, period, mcc_code=mcc, merchant=merchant)
        console.print(report)

    elif output == "csv":
        out_path = file or "output/report.csv"
        path = reports.export_csv(conn, period, output_path=out_path)
        console.print(f"\n[green]CSV saved to:[/green] {path}\n")

    if charts:
        console.print("\n[dim]Generating charts...[/dim]")
        saved = reports.generate_charts(conn, period)
        for p in saved:
            console.print(f"  [green]✓[/green] {p}")
        console.print()


if __name__ == "__main__":
    cli()
