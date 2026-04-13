"""
account_manager.py — List, inspect, and remove configured gitswitch accounts.
"""
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Confirm
from rich.text import Text
from rich import box

from utils.config import (
    load_accounts, remove_account, get_account, host_alias as build_host_alias
)
from utils.ssh_utils import SSH_DIR
from utils.git_utils import (
    remove_account_git_config, remove_includeif, get_current_git_identity
)

console = Console()


# ─── List ─────────────────────────────────────────────────────────────────────


def list_accounts() -> None:
    """Display a rich table of all configured accounts."""
    accounts = load_accounts()
    console.print()

    if not accounts:
        console.print(Panel(
            "[yellow]No accounts configured yet.[/]\n"
            "Run [bold cyan]gitswitch setup[/] to add your first account.",
            title="[bold]Accounts[/]",
            border_style="yellow",
        ))
        return

    table = Table(
        title="[bold cyan]Configured Accounts[/]",
        box=box.ROUNDED,
        border_style="bright_black",
        header_style="bold bright_white",
        show_lines=True,
    )
    table.add_column("#", style="dim", justify="right", no_wrap=True)
    table.add_column("Nickname", style="bold cyan", no_wrap=True)
    table.add_column("Type", style="magenta")
    table.add_column("Provider", style="blue")
    table.add_column("Username", style="green")
    table.add_column("Email", style="dim")
    table.add_column("Workspace", overflow="fold", style="yellow")
    table.add_column("SSH Key", style="dim", overflow="fold")

    for i, acc in enumerate(accounts, start=1):
        nick = acc.get("nickname", "?")
        provider = acc.get("provider", "github")
        alias = acc.get("ssh_host_alias") or build_host_alias(nick, provider)
        key_path = SSH_DIR / acc.get("ssh_key_name", "—")
        key_exists = "✅ " + acc.get("ssh_key_name", "") if key_path.exists() else "❌ missing"

        table.add_row(
            str(i),
            nick,
            acc.get("account_type", "—"),
            provider,
            acc.get("git_username", "—"),
            acc.get("email", "—"),
            acc.get("workspace_dir", "—"),
            key_exists,
        )

    console.print(table)
    console.print(
        f"\n  [dim]Total: [bold white]{len(accounts)}[/bold white] account(s)[/]\n"
    )


# ─── Status (current directory) ───────────────────────────────────────────────


def show_current_status() -> None:
    """Show which Git account is active in the current working directory."""
    identity = get_current_git_identity()
    console.print()
    if not identity:
        console.print(Panel(
            "[yellow]Not inside a git repository (or git is not installed).[/]",
            title="[bold]Current Git Identity[/]",
            border_style="yellow",
        ))
        return

    # Try to match to a gitswitch account
    accounts = load_accounts()
    matched = None
    for acc in accounts:
        if acc.get("email") == identity.get("email"):
            matched = acc
            break

    lines = [
        f"  [bold]Name:[/]    {identity.get('name', '?')}",
        f"  [bold]Email:[/]   {identity.get('email', '?')}",
        f"  [bold]Source:[/]  [dim]{identity.get('source', '?')}[/]",
    ]
    if matched:
        lines.append(
            f"\n  [bold green]→ Matched gitswitch account:[/] [cyan]{matched['nickname']}[/] "
            f"([dim]{matched.get('provider', 'github')}[/])"
        )
    else:
        lines.append(
            "\n  [dim yellow]→ Not matched to any gitswitch account.[/]"
        )

    console.print(Panel(
        "\n".join(lines),
        title="[bold]📍 Current Git Identity[/]",
        border_style="cyan",
    ))
    console.print()


# ─── Remove ───────────────────────────────────────────────────────────────────


def remove(nickname: str) -> None:
    """Interactively remove an account and clean up all associated config."""
    acc = get_account(nickname)
    if not acc:
        console.print(f"[red]Account '[bold]{nickname}[/bold]' not found.[/]")
        return

    console.print()
    console.print(Panel(
        f"[bold red]You are about to remove account:[/] [cyan]{nickname}[/]\n\n"
        f"  Provider:  {acc.get('provider', '?')}\n"
        f"  Email:     {acc.get('email', '?')}\n"
        f"  Workspace: {acc.get('workspace_dir', '?')}\n\n"
        "[dim]This will remove:\n"
        "  • SSH config Host block\n"
        "  • ~/.config/git/<nickname>.config\n"
        "  • .gitconfig includeIf entry\n"
        "  • gitswitch accounts.json entry\n\n"
        "[bold yellow]Your workspace directory and actual git repos will NOT be deleted.[/][/dim]",
        title="[bold red]⚠️  Remove Account[/]",
        border_style="red",
    ))
    console.print()

    if not Confirm.ask(f"  Confirm removal of '[bold cyan]{nickname}[/bold cyan]'?"):
        console.print("[dim]Cancelled.[/]")
        return

    steps = []

    # 1. Remove SSH config Host block
    from utils.ssh_utils import remove_ssh_config_block
    alias = acc.get("ssh_host_alias") or build_host_alias(nickname, acc.get("provider", "github"))
    ok = remove_ssh_config_block(alias)
    steps.append(("SSH config block", ok))

    # 2. Remove git account config file
    ok = remove_account_git_config(nickname)
    steps.append(("Git account config", ok))

    # 3. Remove .gitconfig includeIf
    wdir = acc.get("workspace_dir", "")
    if wdir:
        ok = remove_includeif(wdir)
        steps.append((".gitconfig includeIf", ok))

    # 4. Optionally remove SSH keys
    key_name = acc.get("ssh_key_name", "")
    if key_name:
        private = SSH_DIR / key_name
        public = SSH_DIR / f"{key_name}.pub"
        if private.exists() or public.exists():
            console.print()
            if Confirm.ask(
                f"  Also delete SSH key files? [dim]({private})[/dim]",
                default=False
            ):
                if private.exists():
                    private.unlink()
                if public.exists():
                    public.unlink()
                steps.append(("SSH key files", True))
            else:
                steps.append(("SSH key files", None))  # None = skipped

    # 5. Remove from accounts.json
    remove_account(nickname)
    steps.append(("accounts.json entry", True))

    # ─── Summary ────────────────────────────────────────────
    console.print()
    for label, result in steps:
        if result is True:
            console.print(f"  [green]✅ Removed:[/] {label}")
        elif result is False:
            console.print(f"  [yellow]⚠️  Not found:[/] {label} (may already be clean)")
        else:
            console.print(f"  [dim]⏭  Skipped:[/] {label}")

    console.print()
    console.print(f"[bold green]Account '{nickname}' removed.[/] 🧹\n")
