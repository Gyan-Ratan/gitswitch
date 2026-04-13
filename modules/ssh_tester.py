"""
ssh_tester.py — Test SSH connections for all (or specific) configured accounts.
"""
import time
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.text import Text
from rich import box

from utils.config import load_accounts, host_alias as build_host_alias
from utils.ssh_utils import test_ssh_connection, test_ssh_connection_verbose

console = Console()


def run(nickname: str | None = None) -> None:
    """
    Test SSH connections for all accounts, or a specific one by nickname.
    """
    accounts = load_accounts()
    if not accounts:
        console.print(Panel(
            "[yellow]No accounts configured yet.[/]\nRun [bold cyan]gitswitch setup[/] to add your first account.",
            title="[bold]SSH Tester[/]",
            border_style="yellow",
        ))
        return

    # Filter if a specific nickname was requested
    if nickname:
        accounts = [a for a in accounts if a.get("nickname") == nickname]
        if not accounts:
            console.print(f"[red]Account '[bold]{nickname}[/bold]' not found.[/]")
            return

    console.print()
    console.print(Panel(
        "[bold cyan]Testing SSH connections for all configured accounts…[/]",
        title="[bold]🔑 SSH Connection Tester[/]",
        border_style="cyan",
    ))
    console.print()

    results = []

    with Progress(
        SpinnerColumn(spinner_name="dots"),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        for acc in accounts:
            nick = acc.get("nickname", "?")
            provider = acc.get("provider", "github")
            alias = acc.get("ssh_host_alias") or build_host_alias(nick, provider)

            task = progress.add_task(
                f"Testing [cyan]{nick}[/] ([dim]{alias}[/])…", total=None
            )
            try:
                success, output = test_ssh_connection(alias)
            except Exception as e:
                success, output = False, str(e)
            finally:
                progress.remove_task(task)

            results.append({
                "nickname": nick,
                "provider": provider,
                "alias": alias,
                "success": success,
                "output": output,
            })

    # ─── Results table ────────────────────────────────────────────────────────
    table = Table(
        box=box.ROUNDED,
        border_style="bright_black",
        header_style="bold bright_white",
        show_lines=True,
    )
    table.add_column("Account", style="bold cyan", no_wrap=True)
    table.add_column("Provider", style="dim")
    table.add_column("SSH Alias", style="dim yellow")
    table.add_column("Status", justify="center")
    table.add_column("Response", overflow="fold")

    for r in results:
        if r["success"]:
            status_text = Text("✅ Connected", style="bold green")
        else:
            status_text = Text("❌ Failed", style="bold red")

        output_preview = r["output"][:80] + "…" if len(r["output"]) > 80 else r["output"]
        output_style = "green" if r["success"] else "red"

        table.add_row(
            r["nickname"],
            r["provider"],
            r["alias"],
            status_text,
            Text(output_preview, style=output_style),
        )

    console.print(table)
    console.print()

    # ─── Summary + hints ─────────────────────────────────────────────────────
    passed = sum(1 for r in results if r["success"])
    failed = [r for r in results if not r["success"]]

    if failed:
        console.print(
            f"[bold red]{len(failed)} connection(s) failed.[/] Common fixes:\n"
            "  1. Make sure you added the public key to your provider account.\n"
            "  2. Run [bold cyan]gitswitch health[/] to diagnose SSH agent issues.\n"
            "  3. Run [bold cyan]gitswitch test --verbose <nickname>[/] for detailed SSH debug output.\n"
        )
    else:
        console.print(
            f"[bold green]All {passed} connection(s) successful![/] 🎉\n"
        )


def run_verbose(nickname: str) -> None:
    """Show full verbose SSH output for a single account."""
    from utils.config import get_account, host_alias as build_host_alias

    acc = get_account(nickname)
    if not acc:
        console.print(f"[red]Account '[bold]{nickname}[/bold]' not found.[/]")
        return

    alias = acc.get("ssh_host_alias") or build_host_alias(nickname, acc.get("provider", "github"))
    console.print(Panel(
        f"Running [bold cyan]ssh -vvv git@{alias}[/]…\n[dim]This may take a few seconds.[/]",
        title=f"[bold]Verbose SSH Test — {nickname}[/]",
        border_style="yellow",
    ))

    output = test_ssh_connection_verbose(alias)
    console.print(output)
