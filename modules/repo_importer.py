"""
repo_importer.py — Smart repo cloner with multi-provider URL parsing.
Auto-routes clone to the correct account folder using SSH aliases.
Supports GitHub, GitLab, Bitbucket. Handles batch mode via a text file.
"""
import re
import subprocess
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.text import Text
from rich import box

from utils.config import load_accounts, get_account, host_alias as build_host_alias, PROVIDER_HOSTS
from utils.git_utils import get_current_git_identity

console = Console()

# ─── URL patterns ─────────────────────────────────────────────────────────────

# Match SSH and HTTPS GitHub/GitLab/Bitbucket URLs
_SSH_PATTERN = re.compile(
    r"^git@(?P<host>[^:]+):(?P<path>[^/]+/[^\s]+?)(?:\.git)?$"
)
_HTTPS_PATTERN = re.compile(
    r"^https?://(?P<host>[^/]+)/(?P<path>[^/]+/[^\s]+?)(?:\.git)?$"
)

# Map known hosts to provider names
_HOST_TO_PROVIDER = {v: k for k, v in PROVIDER_HOSTS.items()}
# Also handle aliases like "github.com-personal" → "github"
_ALIAS_TO_PROVIDER = {
    "github.com": "github",
    "gitlab.com": "gitlab",
    "bitbucket.org": "bitbucket",
}


def parse_repo_url(url: str) -> Optional[dict]:
    """
    Parse a repo URL (SSH or HTTPS) into components.
    Returns dict with: host, provider, owner, repo_name, raw_path
    Returns None if URL cannot be parsed.
    """
    url = url.strip()
    for pattern in (_SSH_PATTERN, _HTTPS_PATTERN):
        m = pattern.match(url)
        if m:
            host = m.group("host")
            path = m.group("path").rstrip("/")
            parts = path.split("/", 1)
            owner = parts[0] if parts else ""
            repo_name = parts[1].replace(".git", "") if len(parts) > 1 else ""

            # Normalise host to base domain for alias-style hosts
            base_host = host
            for known in _ALIAS_TO_PROVIDER:
                if host.startswith(known):
                    base_host = known
                    break

            provider = _ALIAS_TO_PROVIDER.get(base_host, "github")
            return {
                "original_url": url,
                "host": host,
                "provider": provider,
                "owner": owner,
                "repo_name": repo_name,
                "is_ssh": bool(_SSH_PATTERN.match(url)),
            }
    return None


def build_clone_url(alias: str, owner: str, repo_name: str) -> str:
    """Build the SSH clone URL using the gitswitch SSH alias."""
    return f"git@{alias}:{owner}/{repo_name}.git"


def _find_account_by_owner(owner: str) -> Optional[dict]:
    """Try to match a repo owner/username to a gitswitch account."""
    accounts = load_accounts()
    for acc in accounts:
        if acc.get("git_username", "").lower() == owner.lower():
            return acc
    return None


def _find_account_by_provider(provider: str) -> list[dict]:
    """Return all accounts for a given provider."""
    return [a for a in load_accounts() if a.get("provider") == provider]


def _ask_which_account(accounts: list[dict], context: str = "") -> Optional[dict]:
    """Prompt the user to pick from a list of accounts."""
    if not accounts:
        console.print("[red]No accounts configured. Run [bold]gitswitch setup[/bold] first.[/]")
        return None
    if len(accounts) == 1:
        return accounts[0]

    console.print()
    if context:
        console.print(f"  [dim]{context}[/]")

    for i, acc in enumerate(accounts, 1):
        console.print(
            f"  [dim]{i})[/] [bold cyan]{acc['nickname']}[/] "
            f"([dim]{acc.get('git_username', '?')} · {acc.get('provider', '?')}[/])"
        )
    console.print()

    choice = Prompt.ask(
        "  Select account",
        choices=[str(i) for i in range(1, len(accounts) + 1)],
        default="1",
    )
    return accounts[int(choice) - 1]


def _do_clone(clone_url: str, dest: Path, dry_run: bool = False) -> bool:
    """
    Run git clone. Returns True on success.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["git", "clone", clone_url, str(dest)]
    console.print(f"  [dim]$ {' '.join(cmd)}[/]")

    if dry_run:
        console.print("  [yellow](dry-run — skipping actual clone)[/]")
        return True

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        return True
    else:
        console.print(f"  [red]git clone failed:[/]\n{result.stderr.strip()}")
        return False


def _verify_identity(dest: Path, expected_email: str) -> bool:
    """Check that the cloned repo picked up the right git identity."""
    import os
    cwd = os.getcwd()
    try:
        os.chdir(dest)
        identity = get_current_git_identity()
        os.chdir(cwd)
        if identity and identity.get("email") == expected_email:
            return True
    except Exception:
        try:
            os.chdir(cwd)
        except Exception:
            pass
    return False


# ─── Single clone ─────────────────────────────────────────────────────────────


def run(url: str | None = None, dry_run: bool = False) -> None:
    """
    Clone a single repo into the correct account workspace.
    """
    console.print()
    console.print(Panel(
        "[bold cyan]Clone a repository into the correct account workspace[/]\n"
        "[dim]Supports GitHub, GitLab, and Bitbucket (SSH or HTTPS URLs)[/]",
        title="[bold]📦 Repo Importer[/]",
        border_style="cyan",
    ))
    console.print()

    if not url:
        url = Prompt.ask("  [bold]Repository URL[/] (SSH or HTTPS)")

    parsed = parse_repo_url(url)
    if not parsed:
        console.print(f"  [red]Could not parse URL:[/] {url}")
        console.print("  Expected format: [dim]https://github.com/owner/repo[/] or [dim]git@github.com:owner/repo.git[/]")
        return

    owner = parsed["owner"]
    repo_name = parsed["repo_name"]
    provider = parsed["provider"]

    console.print(
        f"  [bold]Parsed:[/] [cyan]{owner}[/cyan] / [bold white]{repo_name}[/bold white] "
        f"[dim]({provider})[/dim]"
    )
    console.print()

    # ── Find the right account ────────────────────────────────────────────
    account = _find_account_by_owner(owner)
    if not account:
        provider_accounts = _find_account_by_provider(provider)
        account = _ask_which_account(
            provider_accounts,
            context=f"No account matched owner '{owner}'. Pick which account to clone under:",
        )
    else:
        console.print(
            f"  [green]Auto-matched account:[/] [cyan]{account['nickname']}[/] "
            f"[dim](username: {account.get('git_username')})[/]"
        )
        if not Confirm.ask("  Use this account?", default=True):
            all_accounts = [a for a in load_accounts() if a.get("provider") == provider]
            account = _ask_which_account(all_accounts, "Pick a different account:")

    if not account:
        return

    nick = account["nickname"]
    alias = account.get("ssh_host_alias") or build_host_alias(nick, provider)
    workspace_dir = Path(account.get("workspace_dir", Path.home() / "Workspace" / nick)).expanduser()

    # ── Destination path ─────────────────────────────────────────────────
    default_dest = workspace_dir / repo_name
    dest_raw = Prompt.ask(
        f"  [bold]Clone destination[/]",
        default=str(default_dest),
    )
    dest = Path(dest_raw).expanduser()

    if dest.exists():
        console.print(f"  [yellow]⚠️  Destination already exists:[/] {dest}")
        if not Confirm.ask("  Continue anyway? (git clone will likely fail)"):
            return

    # ── Build SSH clone URL ───────────────────────────────────────────────
    clone_url = build_clone_url(alias, owner, repo_name)
    console.print()
    console.print(f"  [bold]Clone URL:[/] [cyan]{clone_url}[/]")
    console.print(f"  [bold]Destination:[/] {dest}")
    console.print()

    if not Confirm.ask("  Proceed with clone?"):
        console.print("[dim]Cancelled.[/]")
        return

    # ── Clone ─────────────────────────────────────────────────────────────
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console, transient=True) as p:
        t = p.add_task(f"Cloning [cyan]{repo_name}[/]…")
        ok = _do_clone(clone_url, dest, dry_run=dry_run)
        p.remove_task(t)

    if not ok:
        return

    console.print(f"  [green]✅ Cloned:[/] {dest}")

    # ── Verify identity ───────────────────────────────────────────────────
    expected_email = account.get("email", "")
    if expected_email and not dry_run:
        identity_ok = _verify_identity(dest, expected_email)
        if identity_ok:
            console.print(f"  [green]✅ Git identity verified:[/] {expected_email}")
        else:
            console.print(
                f"  [yellow]⚠️  Git identity check inconclusive.[/]\n"
                f"  Expected: {expected_email}\n"
                f"  Run [cyan]cd {dest} && git config user.email[/] to verify."
            )

    console.print()
    console.print(f"[bold green]Done![/] Repo is ready at [cyan]{dest}[/]\n")


# ─── Batch clone ──────────────────────────────────────────────────────────────
# Batch file format (one entry per line):
#   <url> → <nickname>
#   <url>                    (will auto-detect or prompt)


def run_batch(batch_file: str, dry_run: bool = False) -> None:
    """
    Clone multiple repos from a batch file.
    Each line: '<url> → <nickname>'  or just '<url>'
    Lines starting with # are comments.
    """
    path = Path(batch_file).expanduser()
    if not path.exists():
        console.print(f"[red]Batch file not found:[/] {path}")
        return

    lines = path.read_text().splitlines()
    entries = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "→" in line:
            parts = line.split("→", 1)
            url_part = parts[0].strip()
            nick_part = parts[1].strip()
        else:
            url_part = line
            nick_part = None
        entries.append((url_part, nick_part))

    if not entries:
        console.print("[yellow]No valid entries found in batch file.[/]")
        return

    console.print()
    console.print(Panel(
        f"[bold cyan]Batch clone — {len(entries)} repo(s)[/]\n"
        f"[dim]File: {path}[/]",
        title="[bold]📦 Batch Repo Importer[/]",
        border_style="cyan",
    ))
    console.print()

    # Preview table
    preview = Table(box=box.SIMPLE, border_style="bright_black", header_style="bold dim")
    preview.add_column("#")
    preview.add_column("URL")
    preview.add_column("Account")
    for i, (url, nick) in enumerate(entries, 1):
        preview.add_row(str(i), url, nick or "[dim]auto-detect[/]")
    console.print(preview)
    console.print()

    if not Confirm.ask(f"  Clone all {len(entries)} repo(s)?"):
        console.print("[dim]Cancelled.[/]")
        return

    results = []
    for url, nick in entries:
        parsed = parse_repo_url(url)
        if not parsed:
            results.append((url, False, "Could not parse URL"))
            continue

        # Resolve account
        if nick:
            account = get_account(nick)
            if not account:
                results.append((url, False, f"Account '{nick}' not found"))
                continue
        else:
            account = _find_account_by_owner(parsed["owner"])
            if not account:
                provider_accounts = _find_account_by_provider(parsed["provider"])
                if len(provider_accounts) == 1:
                    account = provider_accounts[0]
                else:
                    results.append((url, False, "Could not auto-detect account"))
                    continue

        alias = account.get("ssh_host_alias") or build_host_alias(account["nickname"], account.get("provider", "github"))
        workspace_dir = Path(account.get("workspace_dir", Path.home() / "Workspace")).expanduser()
        dest = workspace_dir / parsed["repo_name"]
        clone_url = build_clone_url(alias, parsed["owner"], parsed["repo_name"])

        ok = _do_clone(clone_url, dest, dry_run=dry_run)
        msg = f"→ {dest}" if ok else "Failed"
        results.append((parsed["repo_name"], ok, msg))

    # Summary table
    console.print()
    summary = Table(
        box=box.ROUNDED, border_style="bright_black",
        header_style="bold bright_white", show_lines=True
    )
    summary.add_column("Repo")
    summary.add_column("Status", justify="center")
    summary.add_column("Details")

    for repo, ok, msg in results:
        status = Text("✅ OK", style="bold green") if ok else Text("❌ Failed", style="bold red")
        summary.add_row(repo, status, msg)

    console.print(summary)
    passed = sum(1 for _, ok, _ in results if ok)
    console.print(f"\n  Cloned [bold green]{passed}[/] of [bold]{len(results)}[/] repos.\n")
