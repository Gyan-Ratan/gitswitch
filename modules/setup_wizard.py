"""
setup_wizard.py — Interactive multi-step wizard to add a new Git account.
Automates SSH key generation, SSH config, git config, and workspace setup.
Supports GitHub, GitLab, and Bitbucket on macOS and Linux.
"""
import time
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.text import Text
from rich.rule import Rule
from rich import box

from utils.config import (
    account_exists, add_account, host_alias as build_host_alias,
    provider_host, provider_ssh_key_page, ssh_key_name, git_config_file_path,
    PROVIDER_HOSTS,
)
from utils.ssh_utils import (
    generate_ssh_key, add_key_to_agent, append_ssh_config_block,
    host_alias_exists, read_public_key, test_ssh_connection,
    add_to_known_hosts, SSH_DIR,
)
from utils.git_utils import (
    write_account_git_config, append_includeif, includeif_exists,
    ensure_gitconfig_defaults, git_version_sufficient, GIT_CONFIG_DIR,
)
from utils.platform_utils import copy_to_clipboard, open_url, get_os

console = Console()

ACCOUNT_TYPES = ["personal", "work", "client", "freelance", "other"]
PROVIDERS = ["github", "gitlab", "bitbucket"]


# ─── Entry point ──────────────────────────────────────────────────────────────


def run(repair_nickname: str | None = None) -> None:
    """
    Run the setup wizard. Pass repair_nickname to re-run setup for an existing account
    (useful for fixing broken configs without removing the account first).
    """
    _print_header()

    if not git_version_sufficient():
        console.print(
            "[bold red]⚠️  Git version is too old![/]\n"
            "Conditional includes (required by gitswitch) need Git ≥ 2.13.\n"
            "  macOS:  [cyan]brew install git[/]\n"
            "  Ubuntu: [cyan]sudo add-apt-repository ppa:git-core/ppa && sudo apt update && sudo apt install git[/]\n"
        )
        return

    # ── Step 1: Collect account details ──────────────────────────────────
    console.print(Rule("[bold cyan]Step 1 of 7 — Account Details[/]", style="cyan"))
    console.print()

    nick, account_type, provider, display_name, email, git_username = _collect_account_details(repair_nickname)
    if not nick:
        return

    # Derived values
    alias = build_host_alias(nick, provider)
    key_name = ssh_key_name(nick)
    key_path = SSH_DIR / key_name
    git_cfg_path = git_config_file_path(nick)
    default_workspace = _suggest_workspace(account_type, nick)

    console.print()
    workspace_dir = Prompt.ask(
        f"  [bold]Workspace directory[/] (where your repos for this account live)",
        default=str(default_workspace),
    )
    workspace_dir = Path(workspace_dir).expanduser()

    # ── Summary confirmation ───────────────────────────────────────────────
    console.print()
    _print_summary(nick, account_type, provider, display_name, email, git_username, alias, key_name, workspace_dir, git_cfg_path)

    if not Confirm.ask("  [bold]Proceed with this configuration?[/]"):
        console.print("\n[dim]Setup cancelled.[/]\n")
        return

    console.print()
    console.print(Rule("[bold cyan]Step 2 of 7 — Generate SSH Key[/]", style="cyan"))
    console.print()

    # ── Step 2: Generate SSH key ──────────────────────────────────────────
    private_key, public_key = _step_generate_key(key_name, key_path, email)
    if not private_key:
        return

    # ── Step 3: Write SSH config ──────────────────────────────────────────
    console.print(Rule("[bold cyan]Step 3 of 7 — SSH Config[/]", style="cyan"))
    console.print()
    _step_write_ssh_config(nick, provider, alias, key_name)

    # ── Step 4: Add key to SSH agent ──────────────────────────────────────
    console.print(Rule("[bold cyan]Step 4 of 7 — SSH Agent[/]", style="cyan"))
    console.print()
    _step_add_to_agent(private_key)

    # ── Step 5: Add public key to provider ───────────────────────────────
    console.print(Rule("[bold cyan]Step 5 of 7 — Add Public Key to Provider[/]", style="cyan"))
    console.print()
    _step_add_public_key_to_provider(nick, provider, key_name, alias)

    # ── Step 6: Write Git configs ─────────────────────────────────────────
    console.print(Rule("[bold cyan]Step 6 of 7 — Git Config[/]", style="cyan"))
    console.print()
    _step_write_git_config(nick, display_name, email, git_username, provider, workspace_dir, git_cfg_path)

    # ── Step 7: Create workspace directory ───────────────────────────────
    console.print(Rule("[bold cyan]Step 7 of 7 — Workspace & Finalise[/]", style="cyan"))
    console.print()
    _step_create_workspace(workspace_dir)

    # ── Save to accounts.json ─────────────────────────────────────────────
    account_record = {
        "nickname": nick,
        "account_type": account_type,
        "provider": provider,
        "display_name": display_name,
        "git_username": git_username,
        "email": email,
        "ssh_key_name": key_name,
        "ssh_host_alias": alias,
        "workspace_dir": str(workspace_dir),
        "git_config_file": str(git_cfg_path),
        "created_at": _now_iso(),
    }
    try:
        if repair_nickname:
            from utils.config import update_account
            update_account(nick, account_record)
        else:
            add_account(account_record)
    except ValueError as e:
        console.print(f"[yellow]Note: {e}[/]")

    # ── Done ──────────────────────────────────────────────────────────────
    console.print()
    console.print(Panel(
        f"[bold green]Account '[cyan]{nick}[/cyan]' is fully configured![/] 🎉\n\n"
        f"  [bold]Clone repos with:[/]\n"
        f"  [cyan]gitswitch clone <repo-url>[/]  (smart auto-routing)\n\n"
        f"  [bold]Or manually:[/]\n"
        f"  [dim]git clone git@{alias}:{git_username}/your-repo.git {workspace_dir}/your-repo[/]",
        title="[bold green]✅ Setup Complete[/]",
        border_style="green",
    ))
    console.print()


# ─── Step helpers ─────────────────────────────────────────────────────────────


def _collect_account_details(repair_nickname):
    """Interactively collect all account details. Returns tuple of fields."""

    # Nickname
    while True:
        nick = Prompt.ask("  [bold]Account nickname[/] [dim](e.g. personal, work, hautmonde — lowercase, no spaces)[/]")
        nick = nick.strip().lower().replace(" ", "-")
        if not nick:
            console.print("  [red]Nickname cannot be empty.[/]")
            continue
        if account_exists(nick) and nick != repair_nickname:
            console.print(f"  [red]Account '{nick}' already exists. Use a different nickname or remove it first.[/]")
            continue
        break

    # Account type
    console.print()
    for i, t in enumerate(ACCOUNT_TYPES, 1):
        console.print(f"    [dim]{i})[/] {t}")
    acc_type_raw = Prompt.ask(
        "  [bold]Account type[/]",
        choices=[str(i) for i in range(1, len(ACCOUNT_TYPES)+1)] + ACCOUNT_TYPES,
        default="1",
    )
    try:
        account_type = ACCOUNT_TYPES[int(acc_type_raw) - 1]
    except (ValueError, IndexError):
        account_type = acc_type_raw if acc_type_raw in ACCOUNT_TYPES else "personal"

    # Provider
    console.print()
    for i, p in enumerate(PROVIDERS, 1):
        console.print(f"    [dim]{i})[/] {p}")
    prov_raw = Prompt.ask(
        "  [bold]Provider[/]",
        choices=[str(i) for i in range(1, len(PROVIDERS)+1)] + PROVIDERS,
        default="1",
    )
    try:
        provider = PROVIDERS[int(prov_raw) - 1]
    except (ValueError, IndexError):
        provider = prov_raw if prov_raw in PROVIDERS else "github"

    # Details
    console.print()
    display_name = Prompt.ask("  [bold]Your full name[/] (for git commits)")
    email = Prompt.ask("  [bold]Email address[/] (for this account)")
    git_username = Prompt.ask(f"  [bold]{provider.capitalize()} username[/]")

    return nick, account_type, provider, display_name, email, git_username


def _step_generate_key(key_name, key_path, email):
    """Generate SSH key. Returns (private_path, public_path) or (None, None)."""
    if key_path.exists():
        console.print(f"  [yellow]SSH key already exists:[/] {key_path}")
        if not Confirm.ask("  Overwrite it?", default=False):
            console.print("  [dim]Using existing key.[/]")
            pub = SSH_DIR / f"{key_name}.pub"
            return key_path, pub
        key_path.unlink()
        pub = SSH_DIR / f"{key_name}.pub"
        if pub.exists():
            pub.unlink()

    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console, transient=True) as p:
        t = p.add_task(f"Generating ed25519 key [cyan]{key_name}[/]…")
        try:
            private, public = generate_ssh_key(key_name, email)
            p.remove_task(t)
        except Exception as e:
            p.remove_task(t)
            console.print(f"  [red]Failed to generate SSH key:[/] {e}")
            return None, None

    console.print(f"  [green]✅ Key generated:[/] {private}")
    console.print(f"  [green]✅ Public key:[/]   {public}")
    return private, public


def _step_write_ssh_config(nick, provider, alias, key_name):
    if host_alias_exists(alias):
        console.print(f"  [yellow]SSH config Host block already exists:[/] {alias} — skipping.")
    else:
        append_ssh_config_block(nick, provider, alias, key_name)
        console.print(f"  [green]✅ Added Host block '[cyan]{alias}[/cyan]' to ~/.ssh/config[/]")


def _step_add_to_agent(private_key: Path):
    ok = add_key_to_agent(private_key)
    if ok:
        console.print(f"  [green]✅ Key added to SSH agent[/]")
    else:
        console.print(
            f"  [yellow]⚠️  Could not add key to agent automatically.[/]\n"
            f"  Run manually: [cyan]ssh-add {private_key}[/]"
        )


def _step_add_public_key_to_provider(nick, provider, key_name, alias):
    """Copy public key to clipboard and guide user to add it to their Git provider."""
    pub_key = read_public_key(key_name)
    copied = copy_to_clipboard(pub_key)

    provider_page = provider_ssh_key_page(provider)

    console.print(f"  [bold]Your public key ({provider}):[/]")
    console.print()
    console.print(Panel(pub_key, border_style="bright_black", padding=(0, 2)))
    console.print()

    if copied:
        console.print("  [green]✅ Public key copied to clipboard.[/]")
    else:
        console.print("  [yellow]Could not copy to clipboard — copy the key above manually.[/]")

    console.print(f"\n  [bold]1.[/] Opening [cyan]{provider.capitalize()}[/] SSH key settings page…")
    console.print(f"     [dim]{provider_page}[/]")
    open_url(provider_page)
    console.print(f"  [bold]2.[/] Click [bold]'New SSH Key'[/] / [bold]'Add SSH Key'[/]")
    console.print(f"  [bold]3.[/] Paste the key and save it (Title suggestion: [cyan]gitswitch-{nick}[/cyan])")
    console.print()

    # Wait for confirmation
    hostname = provider_host(provider)
    add_to_known_hosts(hostname)

    while True:
        Prompt.ask("  [bold]Press Enter once you've added the key to your provider account[/]", default="")
        console.print(f"  [dim]Testing SSH connection to [cyan]{alias}[/cyan]…[/]")
        with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console, transient=True) as p:
            t = p.add_task("Testing…")
            try:
                success, output = test_ssh_connection(alias)
            except Exception as e:
                success, output = False, str(e)
            p.remove_task(t)

        if success:
            console.print(f"  [green]✅ SSH connection verified![/] — {output}")
            break
        else:
            console.print(f"  [red]❌ Connection failed:[/] {output}")
            retry = Confirm.ask("  Try again?", default=True)
            if not retry:
                console.print(
                    "  [yellow]Continuing anyway.[/] Run [cyan]gitswitch test[/] later to verify."
                )
                break


def _step_write_git_config(nick, display_name, email, git_username, provider, workspace_dir, git_cfg_path):
    GIT_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    write_account_git_config(nick, display_name, email, git_username, provider)
    console.print(f"  [green]✅ Created:[/] {git_cfg_path}")

    ensure_gitconfig_defaults()

    if includeif_exists(str(workspace_dir)):
        console.print(f"  [yellow]includeIf already exists for {workspace_dir} — skipping.[/]")
    else:
        append_includeif(str(workspace_dir), str(git_cfg_path))
        console.print(f"  [green]✅ Added includeIf to ~/.gitconfig[/] → {workspace_dir}/**")


def _step_create_workspace(workspace_dir: Path):
    if workspace_dir.exists():
        console.print(f"  [dim]Workspace already exists:[/] {workspace_dir}")
    else:
        workspace_dir.mkdir(parents=True, exist_ok=True)
        console.print(f"  [green]✅ Created workspace:[/] {workspace_dir}")


# ─── UI helpers ───────────────────────────────────────────────────────────────


def _print_header():
    console.print()
    console.print(Panel(
        "[bold cyan]Add a new Git account[/]\n"
        "[dim]This wizard will set up SSH keys, SSH config, and git conditional includes.[/]",
        title="[bold]🧙 Account Setup Wizard[/]",
        border_style="cyan",
    ))
    console.print()


def _print_summary(nick, account_type, provider, display_name, email, git_username, alias, key_name, workspace_dir, git_cfg_path):
    table = Table(box=box.SIMPLE, border_style="bright_black", show_header=False, padding=(0, 2))
    table.add_column("Field", style="bold dim")
    table.add_column("Value", style="cyan")

    table.add_row("Nickname", nick)
    table.add_row("Type", account_type)
    table.add_row("Provider", provider)
    table.add_row("Name", display_name)
    table.add_row("Email", email)
    table.add_row("Username", git_username)
    table.add_row("SSH alias", alias)
    table.add_row("SSH key", f"~/.ssh/{key_name}")
    table.add_row("Workspace", str(workspace_dir))
    table.add_row("Git config", str(git_cfg_path).replace(str(Path.home()), "~"))

    console.print(Panel(table, title="[bold]📋 Configuration Summary[/]", border_style="bright_black"))
    console.print()


def _suggest_workspace(account_type: str, nick: str) -> Path:
    base = Path.home() / "Workspace"
    if account_type == "personal":
        return base / "personal"
    elif account_type == "work":
        return base / "work"
    elif account_type == "client":
        return base / "clients" / nick
    elif account_type == "freelance":
        return base / "freelance"
    else:
        return base / nick


def _now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
