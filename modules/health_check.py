"""
health_check.py — Diagnose common multi-account Git/SSH setup issues.
Auto-fix options for common problems.
"""
import os
import shutil
import stat
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.prompt import Confirm
from rich import box

from utils.git_utils import (
    check_git_version,
    git_version_sufficient,
    read_gitconfig,
    GIT_CONFIG_DIR,
    GITCONFIG_FILE,
)
from utils.ssh_utils import (
    SSH_DIR,
    SSH_CONFIG_FILE,
    list_agent_keys,
    add_key_to_agent,
    add_to_known_hosts,
)
from utils.config import load_accounts, provider_host, GITSWITCH_DIR

console = Console()

PASS = Text("✅ OK", style="bold green")
WARN = Text("⚠️  Warning", style="bold yellow")
FAIL = Text("❌ Fail", style="bold red")
INFO = Text("ℹ️  Info", style="bold blue")


def _check(label: str, status: Text, detail: str = "") -> dict:
    return {"label": label, "status": status, "detail": detail}


def run() -> None:
    """Run all health checks and display a rich diagnostic table."""
    console.print()
    console.print(Panel(
        "[bold cyan]Running system health checks…[/]",
        title="[bold]🩺 gitswitch Health Check[/]",
        border_style="cyan",
    ))
    console.print()

    checks = []
    auto_fixable = []

    # ── 1. Git installed & version ─────────────────────────────────────────
    ver = check_git_version()
    if not ver:
        checks.append(_check("Git installed", FAIL, "git not found in PATH. Install git first."))
    elif not git_version_sufficient():
        checks.append(_check(
            "Git version", WARN,
            f"{ver} — Upgrade to ≥2.13 for conditional includes to work.\n"
            "  macOS: brew install git   Linux: sudo apt install git"
        ))
    else:
        checks.append(_check("Git version", PASS, ver))

    # ── 2. SSH agent running ───────────────────────────────────────────────
    sock = os.environ.get("SSH_AUTH_SOCK", "")
    if sock and Path(sock).exists():
        checks.append(_check("SSH agent", PASS, f"Socket: {sock}"))
    else:
        checks.append(_check(
            "SSH agent", WARN,
            "SSH_AUTH_SOCK not set or socket missing. Your keys may not be loaded.\n"
            "  Fix: eval \"$(ssh-agent -s)\"  then re-run gitswitch"
        ))

    # ── 3. SSH keys loaded in agent ────────────────────────────────────────
    loaded_keys = list_agent_keys()
    accounts = load_accounts()
    missing_from_agent = []

    for acc in accounts:
        key_name = acc.get("ssh_key_name", "")
        key_path = SSH_DIR / key_name if key_name else None
        if key_path and key_path.exists():
            if not any(str(key_path) in k for k in loaded_keys):
                missing_from_agent.append((acc["nickname"], key_path))

    if not accounts:
        checks.append(_check("Keys in agent", INFO, "No accounts configured."))
    elif missing_from_agent:
        names = ", ".join(n for n, _ in missing_from_agent)
        checks.append(_check(
            "Keys in agent", WARN,
            f"Missing from agent: {names}\n"
            "  Auto-fix available → type 'y' below"
        ))
        auto_fixable.append(("add_missing_keys", missing_from_agent))
    else:
        checks.append(_check("Keys in agent", PASS, f"{len(loaded_keys)} key(s) loaded"))

    # ── 4. ~/.ssh/config permissions ──────────────────────────────────────
    if SSH_CONFIG_FILE.exists():
        mode = oct(stat.S_IMODE(SSH_CONFIG_FILE.stat().st_mode))
        if mode == "0o600":
            checks.append(_check("SSH config perms", PASS, f"{SSH_CONFIG_FILE} → {mode}"))
        else:
            checks.append(_check(
                "SSH config perms", WARN,
                f"{SSH_CONFIG_FILE} has permissions {mode} (should be 0o600)\n"
                "  Auto-fix available → type 'y' below"
            ))
            auto_fixable.append(("fix_ssh_config_perms", SSH_CONFIG_FILE))
    else:
        checks.append(_check("SSH config", WARN, "~/.ssh/config not found — will be created on first account setup."))

    # ── 5. SSH private key permissions ────────────────────────────────────
    bad_key_perms = []
    for acc in accounts:
        key_name = acc.get("ssh_key_name", "")
        if key_name:
            key_path = SSH_DIR / key_name
            if key_path.exists():
                mode = stat.S_IMODE(key_path.stat().st_mode)
                if mode != 0o600:
                    bad_key_perms.append(key_path)

    if bad_key_perms:
        checks.append(_check(
            "SSH key perms", WARN,
            f"{len(bad_key_perms)} private key(s) have wrong permissions.\n"
            "  Auto-fix available → type 'y' below"
        ))
        auto_fixable.append(("fix_key_perms", bad_key_perms))
    else:
        checks.append(_check("SSH key perms", PASS, "All private keys are 0o600"))

    # ── 6. Account git config files exist ─────────────────────────────────
    missing_git_configs = []
    for acc in accounts:
        cfg_path = GIT_CONFIG_DIR / f"{acc.get('nickname', '')}.config"
        if not cfg_path.exists():
            missing_git_configs.append((acc["nickname"], cfg_path))

    if missing_git_configs:
        names = ", ".join(n for n, _ in missing_git_configs)
        checks.append(_check(
            "Git account configs", FAIL,
            f"Missing: {names}\n"
            "  Run [bold cyan]gitswitch setup[/] or [bold cyan]gitswitch setup --repair <nickname>[/]"
        ))
    elif accounts:
        checks.append(_check("Git account configs", PASS, f"All {len(accounts)} config file(s) found"))
    else:
        checks.append(_check("Git account configs", INFO, "No accounts configured."))

    # ── 7. .gitconfig includeIf entries ──────────────────────────────────
    if accounts:
        gitconfig = read_gitconfig()
        missing_includes = []
        for acc in accounts:
            wdir = acc.get("workspace_dir", "")
            if wdir and wdir not in gitconfig and wdir.replace(str(Path.home()), "~") not in gitconfig:
                missing_includes.append(acc["nickname"])

        if missing_includes:
            checks.append(_check(
                ".gitconfig includes", WARN,
                f"Missing includeIf for: {', '.join(missing_includes)}\n"
                "  Run [bold cyan]gitswitch setup --repair <nickname>[/] to restore"
            ))
        else:
            checks.append(_check(".gitconfig includes", PASS, "All includeIf entries present"))

    # ── 8. known_hosts coverage ───────────────────────────────────────────
    known_hosts = SSH_DIR / "known_hosts"
    if known_hosts.exists():
        content = known_hosts.read_text()
        missing_hosts = []
        seen_providers = set()
        for acc in accounts:
            host = provider_host(acc.get("provider", "github"))
            if host not in seen_providers and host not in content:
                missing_hosts.append(host)
            seen_providers.add(host)

        if missing_hosts:
            checks.append(_check(
                "known_hosts", WARN,
                f"Missing host keys for: {', '.join(missing_hosts)}\n"
                "  Auto-fix available → type 'y' below"
            ))
            auto_fixable.append(("add_known_hosts", missing_hosts))
        else:
            checks.append(_check("known_hosts", PASS, "All provider host keys present"))
    else:
        checks.append(_check("known_hosts", WARN, "~/.ssh/known_hosts not found (will be created on first SSH connection)."))

    # ─── Render table ─────────────────────────────────────────────────────
    table = Table(
        box=box.ROUNDED,
        border_style="bright_black",
        header_style="bold bright_white",
        show_lines=True,
    )
    table.add_column("Check", style="bold", no_wrap=True)
    table.add_column("Status", justify="center")
    table.add_column("Details", overflow="fold")

    for c in checks:
        table.add_row(c["label"], c["status"], c["detail"])

    console.print(table)
    console.print()

    # ─── Auto-fix prompt ──────────────────────────────────────────────────
    if not auto_fixable:
        console.print("[bold green]Everything looks healthy! 🎉[/]\n")
        return

    console.print("[bold yellow]Some issues can be auto-fixed.[/]\n")

    for fix_type, fix_data in auto_fixable:
        if fix_type == "add_missing_keys":
            if Confirm.ask(f"  → Add {len(fix_data)} missing key(s) to SSH agent?"):
                for nick, key_path in fix_data:
                    ok = add_key_to_agent(key_path)
                    icon = "✅" if ok else "❌"
                    console.print(f"    {icon} {nick}: {key_path}")

        elif fix_type == "fix_ssh_config_perms":
            if Confirm.ask(f"  → Fix permissions on {fix_data}? (chmod 600)"):
                fix_data.chmod(0o600)
                console.print(f"    ✅ Fixed: {fix_data}")

        elif fix_type == "fix_key_perms":
            if Confirm.ask(f"  → Fix permissions on {len(fix_data)} private key(s)? (chmod 600)"):
                for kp in fix_data:
                    kp.chmod(0o600)
                    console.print(f"    ✅ Fixed: {kp}")

        elif fix_type == "add_known_hosts":
            if Confirm.ask(f"  → Fetch and add host keys for: {', '.join(fix_data)}?"):
                for host in fix_data:
                    try:
                        add_to_known_hosts(host)
                        console.print(f"    ✅ Added: {host}")
                    except Exception as e:
                        console.print(f"    ❌ Failed for {host}: {e}")

    console.print()
