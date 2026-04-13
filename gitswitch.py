#!/usr/bin/env python3
"""
gitswitch — Multi-account Git manager for developers.
Interactive Rich TUI + sub-commands.

Usage:
    gitswitch                  → Interactive menu
    gitswitch setup            → Add a new account
    gitswitch list             → List configured accounts
    gitswitch status           → Show active Git identity in current folder
    gitswitch clone [url]      → Clone a repo into the correct account folder
    gitswitch clone --batch <file> → Batch clone from a file
    gitswitch test [nickname]  → Test SSH connections
    gitswitch test --verbose <nick> → Verbose SSH debug for one account
    gitswitch health           → Run health checks & auto-fix
    gitswitch remove <nick>    → Remove an account
"""
import sys
import argparse
from pathlib import Path

# Make sure modules/ and utils/ are importable when running as a script
sys.path.insert(0, str(Path(__file__).parent))

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.prompt import Prompt
from rich.rule import Rule
from rich import box

console = Console()

# ─── ASCII brand ──────────────────────────────────────────────────────────────

BANNER = """
[bold cyan]   ██████╗ ██╗████████╗███████╗██╗    ██╗██╗████████╗ ██████╗██╗  ██╗[/]
[bold cyan]  ██╔════╝ ██║╚══██╔══╝██╔════╝██║    ██║██║╚══██╔══╝██╔════╝██║  ██║[/]
[bold cyan]  ██║  ███╗██║   ██║   ███████╗██║ █╗ ██║██║   ██║   ██║     ███████║[/]
[cyan]  ██║   ██║██║   ██║   ╚════██║██║███╗██║██║   ██║   ██║     ██╔══██║[/]
[cyan]  ╚██████╔╝██║   ██║   ███████║╚███╔███╔╝██║   ██║   ╚██████╗██║  ██║[/]
[dim cyan]   ╚═════╝ ╚═╝   ╚═╝   ╚══════╝ ╚══╝╚══╝ ╚═╝   ╚═╝    ╚═════╝╚═╝  ╚═╝[/]
"""

VERSION = "1.0.0"


def _print_banner() -> None:
    console.print(BANNER)
    console.print(
        f"  [dim]Multi-account Git Manager[/]  [bold]v{VERSION}[/]  "
        "[dim]GitHub · GitLab · Bitbucket[/]  "
        "[dim]macOS · Linux[/]\n"
    )


# ─── Interactive menu ─────────────────────────────────────────────────────────


def interactive_menu() -> None:
    """Show the main interactive TUI menu."""
    _print_banner()

    from utils.config import load_accounts

    accounts = load_accounts()
    acc_count = len(accounts)
    account_hint = (
        f"[dim]{acc_count} account(s) configured[/]"
        if acc_count else "[yellow]No accounts configured yet[/]"
    )

    console.print(Panel(
        f"  {account_hint}\n\n"
        "  [bold cyan][1][/bold cyan]  Setup a new account\n"
        "  [bold cyan][2][/bold cyan]  List configured accounts\n"
        "  [bold cyan][3][/bold cyan]  Show current Git identity\n"
        "  [bold cyan][4][/bold cyan]  Clone a repository\n"
        "  [bold cyan][5][/bold cyan]  Batch clone from file\n"
        "  [bold cyan][6][/bold cyan]  Test SSH connections\n"
        "  [bold cyan][7][/bold cyan]  Health check & auto-fix\n"
        "  [bold cyan][8][/bold cyan]  Remove an account\n"
        "  [bold cyan][q][/bold cyan]  Quit",
        title="[bold]Main Menu[/]",
        border_style="bright_black",
        padding=(1, 4),
    ))

    choice = Prompt.ask("  [bold]Select option[/]", default="q").strip().lower()

    if choice == "1":
        from modules.setup_wizard import run
        run()
    elif choice == "2":
        from modules.account_manager import list_accounts
        list_accounts()
    elif choice == "3":
        from modules.account_manager import show_current_status
        show_current_status()
    elif choice == "4":
        from modules.repo_importer import run as clone_run
        clone_run()
    elif choice == "5":
        batch_file = Prompt.ask("  Batch file path")
        from modules.repo_importer import run_batch
        run_batch(batch_file)
    elif choice == "6":
        from modules.ssh_tester import run as test_run
        test_run()
    elif choice == "7":
        from modules.health_check import run as health_run
        health_run()
    elif choice == "8":
        nick = Prompt.ask("  Account nickname to remove")
        from modules.account_manager import remove
        remove(nick)
    elif choice in ("q", "quit", "exit", ""):
        console.print("\n[dim]Goodbye! 👋[/]\n")
        sys.exit(0)
    else:
        console.print(f"  [yellow]Unknown option:[/] {choice}")


# ─── CLI argument parser ──────────────────────────────────────────────────────


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gitswitch",
        description="Multi-account Git manager — GitHub, GitLab, Bitbucket",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  gitswitch setup\n"
            "  gitswitch clone https://github.com/user/repo.git\n"
            "  gitswitch clone --batch repos.txt\n"
            "  gitswitch test personal\n"
            "  gitswitch test --verbose work\n"
            "  gitswitch remove old-client\n"
        ),
    )
    parser.add_argument("--version", action="version", version=f"gitswitch {VERSION}")

    sub = parser.add_subparsers(dest="command")

    # setup
    p_setup = sub.add_parser("setup", help="Add a new Git account (interactive wizard)")
    p_setup.add_argument("--repair", metavar="NICKNAME", help="Re-run setup for an existing account")

    # list
    sub.add_parser("list", help="List all configured accounts")

    # status
    sub.add_parser("status", help="Show active Git identity in the current directory")

    # clone
    p_clone = sub.add_parser("clone", help="Clone a repo into the correct account folder")
    p_clone.add_argument("url", nargs="?", help="Repository URL (SSH or HTTPS)")
    p_clone.add_argument("--batch", metavar="FILE", help="Batch clone from a text file")
    p_clone.add_argument("--dry-run", action="store_true", help="Parse and plan without actually cloning")

    # test
    p_test = sub.add_parser("test", help="Test SSH connections for configured accounts")
    p_test.add_argument("nickname", nargs="?", help="Test only this account")
    p_test.add_argument("--verbose", action="store_true", help="Show full SSH debug output")

    # health
    sub.add_parser("health", help="Run health checks and offer auto-fixes")

    # remove
    p_remove = sub.add_parser("remove", help="Remove a configured account")
    p_remove.add_argument("nickname", help="Account nickname to remove")

    return parser


# ─── Main ─────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = build_parser()

    # No sub-command → interactive menu
    if len(sys.argv) == 1:
        interactive_menu()
        return

    args = parser.parse_args()

    if args.command == "setup":
        from modules.setup_wizard import run
        run(repair_nickname=args.repair)

    elif args.command == "list":
        from modules.account_manager import list_accounts
        list_accounts()

    elif args.command == "status":
        from modules.account_manager import show_current_status
        show_current_status()

    elif args.command == "clone":
        if args.batch:
            from modules.repo_importer import run_batch
            run_batch(args.batch, dry_run=args.dry_run)
        else:
            from modules.repo_importer import run as clone_run
            clone_run(url=args.url, dry_run=args.dry_run)

    elif args.command == "test":
        from modules.ssh_tester import run as test_run, run_verbose
        if args.verbose and args.nickname:
            run_verbose(args.nickname)
        else:
            test_run(nickname=args.nickname)

    elif args.command == "health":
        from modules.health_check import run as health_run
        health_run()

    elif args.command == "remove":
        from modules.account_manager import remove
        remove(args.nickname)

    else:
        interactive_menu()


if __name__ == "__main__":
    main()
