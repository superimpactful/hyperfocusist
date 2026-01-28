"""
Command-line interface for Hyperfocusist.

Provides commands for:
- Syncing Hyperfocus attributes to all tasks
- Viewing tasks by section or priority
- Running in daemon mode for automatic updates
- Managing Hyperfocus labels
"""

import os
import sys
import time
from pathlib import Path

import click
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from .client import TodoistHyperfocusClient
from .hyperfocus import HyperfocusSection, Urgency


# Load environment variables from .env file
load_dotenv()

console = Console()


def get_client() -> TodoistHyperfocusClient:
    """Get a configured Hyperfocus client."""
    try:
        return TodoistHyperfocusClient()
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        console.print(
            "\n[yellow]Tip:[/yellow] Set your Todoist API token:\n"
            "  export TODOIST_API_TOKEN=your_token_here\n"
            "  or create a .env file with TODOIST_API_TOKEN=your_token_here"
        )
        sys.exit(1)


def format_urgency(urgency: Urgency) -> str:
    """Format urgency with color."""
    colors = {
        Urgency.MAXIMUM: "red",
        Urgency.HIGH: "orange1",
        Urgency.MEDIUM: "yellow",
        Urgency.LOW: "green",
        Urgency.NONE: "dim",
    }
    return f"[{colors.get(urgency, 'white')}]{urgency.value}[/]"


def format_section(section: HyperfocusSection) -> str:
    """Format section with color."""
    colors = {
        HyperfocusSection.DO: "red bold",
        HyperfocusSection.QUEUE: "orange1",
        HyperfocusSection.REVIEW: "yellow",
        HyperfocusSection.REVIEW_IGNORE: "dim",
        HyperfocusSection.NEW: "blue",
    }
    return f"[{colors.get(section, 'white')}]{section.value}[/]"


@click.group()
@click.version_option()
def main():
    """
    Hyperfocusist - Todoist Hyperfocus Extension

    Add urgency, section, and score attributes to your Todoist tasks
    for enhanced prioritization using an Eisenhower-matrix inspired system.
    """
    pass


@main.command()
@click.option("--force", "-f", is_flag=True, help="Force update all tasks")
@click.option("--dry-run", "-n", is_flag=True, help="Show what would be done without making changes")
@click.option("--project", "-p", help="Only sync tasks in this project ID")
def sync(force: bool, dry_run: bool, project: str):
    """
    Sync Hyperfocus attributes to all tasks.

    Calculates urgency, section, and score for each task based on
    due date and priority, then applies corresponding labels.
    """
    client = get_client()

    if dry_run:
        console.print("[yellow]Dry run mode - no changes will be made[/yellow]\n")

    with console.status("[bold green]Syncing tasks..."):
        result = client.sync_all_tasks(force=force, dry_run=dry_run, project_id=project)

    # Display results
    console.print(Panel(
        f"[green]{result.summary}[/green]",
        title="Sync Complete",
        border_style="green",
    ))

    if result.errors:
        console.print("\n[red]Errors:[/red]")
        for error in result.errors:
            console.print(f"  - {error}")


@main.command()
@click.option("--limit", "-l", default=10, help="Number of tasks to show")
def top(limit: int):
    """
    Show top priority tasks across all sections.

    Tasks are sorted by section priority (DO > Queue > Review > Review/Ignore > New)
    and then by score within each section.
    """
    client = get_client()

    with console.status("[bold green]Fetching tasks..."):
        tasks = client.get_top_tasks(limit=limit)

    if not tasks:
        console.print("[yellow]No tasks found[/yellow]")
        return

    table = Table(title=f"Top {limit} Priority Tasks")
    table.add_column("#", style="dim", width=3)
    table.add_column("Task", style="white", no_wrap=False)
    table.add_column("Section", justify="center")
    table.add_column("Score", justify="center")
    table.add_column("Urgency", justify="center")

    for i, (task, hf) in enumerate(tasks, 1):
        table.add_row(
            str(i),
            task.content[:50] + ("..." if len(task.content) > 50 else ""),
            format_section(hf.section),
            str(hf.score),
            format_urgency(hf.urgency),
        )

    console.print(table)


@main.command()
@click.argument("section", type=click.Choice(["DO", "Queue", "Review", "Review/Ignore", "New"]))
def show(section: str):
    """
    Show all tasks in a specific Hyperfocus section.

    SECTION is one of: DO, Queue, Review, Review/Ignore, New
    """
    client = get_client()

    with console.status(f"[bold green]Fetching {section} tasks..."):
        tasks = client.get_tasks_by_section(section)

    if not tasks:
        console.print(f"[yellow]No tasks in {section} section[/yellow]")
        return

    table = Table(title=f"{section} Tasks ({len(tasks)} total)")
    table.add_column("Score", justify="center", width=6)
    table.add_column("Task", style="white", no_wrap=False)
    table.add_column("Urgency", justify="center")
    table.add_column("Due", justify="right")

    for task, hf in tasks:
        due_str = task.due.date if task.due else "-"
        table.add_row(
            str(hf.score),
            task.content[:60] + ("..." if len(task.content) > 60 else ""),
            format_urgency(hf.urgency),
            due_str,
        )

    console.print(table)


@main.command()
@click.option("--interval", "-i", default=300, help="Sync interval in seconds (default: 300)")
def daemon(interval: int):
    """
    Run in daemon mode, syncing periodically.

    This keeps Hyperfocus attributes up-to-date as tasks change.
    Press Ctrl+C to stop.
    """
    client = get_client()

    console.print(f"[green]Starting Hyperfocusist daemon (sync every {interval}s)[/green]")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")

    try:
        while True:
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            console.print(f"[dim][{timestamp}][/dim] Syncing...", end=" ")

            try:
                result = client.sync_all_tasks()
                console.print(
                    f"[green]Done[/green] - "
                    f"{result.new_tasks} new, {result.updated_tasks} updated, "
                    f"{result.unchanged_tasks} unchanged"
                )
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")

            time.sleep(interval)

    except KeyboardInterrupt:
        console.print("\n[yellow]Daemon stopped[/yellow]")


@main.command()
@click.confirmation_option(prompt="Are you sure you want to remove all Hyperfocus labels?")
def clear():
    """
    Remove all Hyperfocus labels from all tasks.

    This will remove hf-urgency-*, hf-section-*, and hf-score-* labels
    from all tasks, but will not delete the labels themselves.
    """
    client = get_client()

    with console.status("[bold yellow]Removing Hyperfocus labels..."):
        modified = client.clear_all_hyperfocus_labels()

    console.print(f"[green]Removed Hyperfocus labels from {modified} tasks[/green]")


@main.command()
def filters():
    """
    Show example Todoist filter queries for Hyperfocus.

    These filters can be used in Todoist to view tasks by
    Hyperfocus attributes.
    """
    console.print(Panel(
        "[bold]Hyperfocus Filter Examples[/bold]\n\n"
        "[cyan]By Section:[/cyan]\n"
        "  @hf-section-do              - All DO tasks\n"
        "  @hf-section-queue           - All Queue tasks\n"
        "  @hf-section-review          - All Review tasks\n"
        "  @hf-section-review-ignore   - All Review/Ignore tasks\n"
        "  @hf-section-new             - All New tasks\n\n"
        "[cyan]By Urgency:[/cyan]\n"
        "  @hf-urgency-maximum         - Maximum urgency (due today/past)\n"
        "  @hf-urgency-high            - High urgency (1-7 days)\n"
        "  @hf-urgency-medium          - Medium urgency (8-14 days)\n"
        "  @hf-urgency-low             - Low urgency (15-30 days)\n"
        "  @hf-urgency-none            - No urgency (30+ days/no date)\n\n"
        "[cyan]By Score:[/cyan]\n"
        "  @hf-score-1                 - Highest priority in section\n"
        "  @hf-score-1 | @hf-score-2   - Top 2 priorities\n\n"
        "[cyan]Combined Filters:[/cyan]\n"
        "  @hf-section-do & @hf-score-1    - Top DO tasks\n"
        "  @hf-urgency-maximum & p1        - Urgent + Top Priority\n"
        "  (@hf-section-do | @hf-section-queue) & today  - Focus tasks due today\n",
        title="Todoist Filters",
        border_style="blue",
    ))


@main.command()
@click.option("--host", "-h", default="0.0.0.0", help="Host to bind to")
@click.option("--port", "-p", default=8080, help="Port to listen on")
def webhook(host: str, port: int):
    """
    Start webhook server for real-time updates.

    This starts a web server that receives Todoist webhooks and
    automatically updates Hyperfocus labels when tasks change.

    To use:
    1. Start this server: hyperfocusist webhook --port 8080
    2. Expose it publicly (e.g., ngrok http 8080)
    3. Register the webhook URL at https://developer.todoist.com/appconsole.html

    Requires: pip install hyperfocusist[webhook]
    """
    try:
        from .webhook import run_webhook_server
    except ImportError:
        console.print(
            "[red]Error:[/red] Webhook support requires Flask.\n"
            "Install with: [cyan]pip install hyperfocusist[webhook][/cyan]"
        )
        sys.exit(1)

    console.print(f"[green]Starting webhook server on {host}:{port}[/green]")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")
    console.print(f"Webhook endpoint: [cyan]http://{host}:{port}/webhook[/cyan]")
    console.print(f"Health check:     [cyan]http://{host}:{port}/health[/cyan]")
    console.print(f"Manual sync:      [cyan]POST http://{host}:{port}/sync[/cyan]\n")

    run_webhook_server(host=host, port=port)


@main.command()
def status():
    """
    Show current Hyperfocus status and statistics.
    """
    client = get_client()

    with console.status("[bold green]Analyzing tasks..."):
        tasks = client.api.get_tasks()

        # Calculate stats
        section_counts = {s.value: 0 for s in HyperfocusSection}
        urgency_counts = {u.value: 0 for u in Urgency}

        for task in tasks:
            hf = client.calculate_task_hyperfocus(task)
            section_counts[hf.section.value] += 1
            urgency_counts[hf.urgency.value] += 1

    # Section summary
    section_table = Table(title="Tasks by Section")
    section_table.add_column("Section", style="cyan")
    section_table.add_column("Count", justify="right")
    section_table.add_column("Bar", style="green")

    max_count = max(section_counts.values()) if section_counts else 1
    for section, count in section_counts.items():
        bar_len = int((count / max_count) * 20) if max_count > 0 else 0
        section_table.add_row(section, str(count), "█" * bar_len)

    # Urgency summary
    urgency_table = Table(title="Tasks by Urgency")
    urgency_table.add_column("Urgency", style="cyan")
    urgency_table.add_column("Count", justify="right")
    urgency_table.add_column("Bar", style="yellow")

    max_count = max(urgency_counts.values()) if urgency_counts else 1
    for urgency, count in urgency_counts.items():
        bar_len = int((count / max_count) * 20) if max_count > 0 else 0
        urgency_table.add_row(urgency, str(count), "█" * bar_len)

    console.print(f"\n[bold]Total Tasks:[/bold] {len(tasks)}\n")
    console.print(section_table)
    console.print()
    console.print(urgency_table)


if __name__ == "__main__":
    main()
