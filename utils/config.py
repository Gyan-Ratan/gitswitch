"""
config.py — Manages the gitswitch state file at ~/.gitswitch/accounts.json
"""
import json
import os
from pathlib import Path
from typing import Optional


GITSWITCH_DIR = Path.home() / ".gitswitch"
ACCOUNTS_FILE = GITSWITCH_DIR / "accounts.json"


def ensure_config_dir() -> None:
    """Create ~/.gitswitch/ if it doesn't exist."""
    GITSWITCH_DIR.mkdir(parents=True, exist_ok=True)


def load_accounts() -> list[dict]:
    """Load all accounts from the config file. Returns empty list if not found."""
    ensure_config_dir()
    if not ACCOUNTS_FILE.exists():
        return []
    try:
        with open(ACCOUNTS_FILE, "r") as f:
            data = json.load(f)
        return data.get("accounts", [])
    except (json.JSONDecodeError, KeyError):
        return []


def save_accounts(accounts: list[dict]) -> None:
    """Save accounts list to the config file."""
    ensure_config_dir()
    with open(ACCOUNTS_FILE, "w") as f:
        json.dump({"accounts": accounts}, f, indent=2)


def get_account(nickname: str) -> Optional[dict]:
    """Find an account by nickname. Returns None if not found."""
    for acc in load_accounts():
        if acc.get("nickname") == nickname:
            return acc
    return None


def account_exists(nickname: str) -> bool:
    return get_account(nickname) is not None


def add_account(account: dict) -> None:
    """Add a new account. Raises ValueError if nickname already exists."""
    accounts = load_accounts()
    if any(a.get("nickname") == account["nickname"] for a in accounts):
        raise ValueError(f"Account '{account['nickname']}' already exists.")
    accounts.append(account)
    save_accounts(accounts)


def remove_account(nickname: str) -> bool:
    """Remove an account by nickname. Returns True if found and removed."""
    accounts = load_accounts()
    new_accounts = [a for a in accounts if a.get("nickname") != nickname]
    if len(new_accounts) == len(accounts):
        return False
    save_accounts(new_accounts)
    return True


def update_account(nickname: str, updates: dict) -> bool:
    """Update fields of an existing account. Returns True on success."""
    accounts = load_accounts()
    for i, acc in enumerate(accounts):
        if acc.get("nickname") == nickname:
            accounts[i].update(updates)
            save_accounts(accounts)
            return True
    return False


def get_all_nicknames() -> list[str]:
    return [a.get("nickname", "") for a in load_accounts()]


# ─── Provider helpers ───────────────────────────────────────────────────────


PROVIDER_HOSTS = {
    "github": "github.com",
    "gitlab": "gitlab.com",
    "bitbucket": "bitbucket.org",
}

PROVIDER_SSH_TEST_USERS = {
    "github": "git",
    "gitlab": "git",
    "bitbucket": "git",
}

PROVIDER_SSH_PAGES = {
    "github": "https://github.com/settings/ssh/new",
    "gitlab": "https://gitlab.com/-/profile/keys",
    "bitbucket": "https://bitbucket.org/account/settings/ssh-keys/",
}


def provider_host(provider: str) -> str:
    return PROVIDER_HOSTS.get(provider, "github.com")


def provider_ssh_key_page(provider: str) -> str:
    return PROVIDER_SSH_PAGES.get(provider, PROVIDER_SSH_PAGES["github"])


def host_alias(nickname: str, provider: str) -> str:
    """E.g. github.com-personal, gitlab.com-work"""
    return f"{provider_host(provider)}-{nickname}"


def ssh_key_name(nickname: str) -> str:
    return f"{nickname}_ed25519"


def git_config_file_path(nickname: str) -> Path:
    return Path.home() / ".config" / "git" / f"{nickname}.config"
