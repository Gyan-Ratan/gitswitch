"""
ssh_utils.py — SSH key generation, agent management, config file manipulation,
               and connection testing. Supports macOS and Linux.
"""
import os
import re
import subprocess
from pathlib import Path
from typing import Optional, Tuple

from utils.platform_utils import ssh_add_keychain_flag, is_macos


SSH_DIR = Path.home() / ".ssh"
SSH_CONFIG_FILE = SSH_DIR / "config"


# ─── Key generation ──────────────────────────────────────────────────────────


def generate_ssh_key(key_name: str, email: str) -> Tuple[Path, Path]:
    """
    Generate an ed25519 SSH key pair at ~/.ssh/<key_name>.
    Returns (private_key_path, public_key_path).
    Raises RuntimeError on failure.
    """
    SSH_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    private = SSH_DIR / key_name
    public = SSH_DIR / f"{key_name}.pub"

    if private.exists():
        raise FileExistsError(
            f"SSH key already exists: {private}\n"
            "Use a different nickname or remove the existing key first."
        )

    result = subprocess.run(
        ["ssh-keygen", "-t", "ed25519", "-C", email, "-f", str(private), "-N", ""],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ssh-keygen failed:\n{result.stderr}")

    # Fix permissions
    private.chmod(0o600)
    public.chmod(0o644)

    return private, public


# ─── Agent management ────────────────────────────────────────────────────────


def start_ssh_agent() -> Optional[dict]:
    """Start ssh-agent if not already running. Returns env vars to set."""
    if os.environ.get("SSH_AUTH_SOCK"):
        return None  # Already running

    result = subprocess.run(["ssh-agent", "-s"], capture_output=True, text=True)
    if result.returncode != 0:
        return None

    env_vars = {}
    for line in result.stdout.splitlines():
        match = re.match(r"^(\w+)=([^;]+);", line)
        if match:
            os.environ[match.group(1)] = match.group(2)
            env_vars[match.group(1)] = match.group(2)
    return env_vars


def add_key_to_agent(key_path: Path) -> bool:
    """Add SSH key to agent (with keychain on macOS). Returns True on success."""
    start_ssh_agent()
    flags = ssh_add_keychain_flag()
    result = subprocess.run(
        ["ssh-add"] + flags + [str(key_path)],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


def list_agent_keys() -> list[str]:
    """Return fingerprints of keys currently loaded in the SSH agent."""
    result = subprocess.run(["ssh-add", "-l"], capture_output=True, text=True)
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def is_key_in_agent(key_path: Path) -> bool:
    """Check whether a specific key is currently loaded in the SSH agent."""
    result = subprocess.run(
        ["ssh-add", "-l"], capture_output=True, text=True
    )
    return str(key_path) in result.stdout


# ─── SSH config management ───────────────────────────────────────────────────


def read_ssh_config() -> str:
    """Read the current ~/.ssh/config content, or empty string if missing."""
    if SSH_CONFIG_FILE.exists():
        return SSH_CONFIG_FILE.read_text()
    return ""


def host_alias_exists(host_alias: str) -> bool:
    """Check whether a Host entry already exists in ~/.ssh/config."""
    config = read_ssh_config()
    # Look for 'Host <alias>' on its own line
    pattern = re.compile(r"^\s*Host\s+" + re.escape(host_alias) + r"\s*$", re.MULTILINE)
    return bool(pattern.search(config))


def append_ssh_config_block(
    nickname: str,
    provider: str,
    host_alias: str,
    key_name: str,
) -> None:
    """
    Append a new Host block to ~/.ssh/config.
    Handles GitHub, GitLab, and Bitbucket.
    """
    from utils.config import provider_host

    hostname = provider_host(provider)
    key_path = SSH_DIR / key_name
    use_keychain = "yes" if is_macos() else "no"

    block = (
        f"\n# {nickname} ({provider})\n"
        f"Host {host_alias}\n"
        f"    HostName {hostname}\n"
        f"    User git\n"
        f"    IdentityFile {key_path}\n"
        f"    AddKeysToAgent yes\n"
    )
    if is_macos():
        block += "    UseKeychain yes\n"

    SSH_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(SSH_CONFIG_FILE, "a") as f:
        f.write(block)

    SSH_CONFIG_FILE.chmod(0o600)


def remove_ssh_config_block(host_alias: str) -> bool:
    """
    Remove a Host block from ~/.ssh/config by host alias.
    Returns True if block was found and removed.
    """
    if not SSH_CONFIG_FILE.exists():
        return False

    config = SSH_CONFIG_FILE.read_text()
    # Pattern: 'Host <alias>' ... until the next blank line + 'Host ' or EOF
    pattern = re.compile(
        r"\n?# .*?\n" + r"Host " + re.escape(host_alias) + r"\n(?:[ \t]+.*\n)*",
        re.MULTILINE,
    )
    new_config, count = pattern.subn("", config)
    if count == 0:
        return False

    SSH_CONFIG_FILE.write_text(new_config)
    return True


def read_public_key(key_name: str) -> str:
    """Read the public key content for a given key name."""
    pub_path = SSH_DIR / f"{key_name}.pub"
    if not pub_path.exists():
        raise FileNotFoundError(f"Public key not found: {pub_path}")
    return pub_path.read_text().strip()


# ─── Connection testing ───────────────────────────────────────────────────────


def test_ssh_connection(host_alias: str) -> Tuple[bool, str]:
    """
    Test SSH connection to a provider via its host alias.
    Returns (success: bool, output: str).
    """
    result = subprocess.run(
        ["ssh", "-T", "-o", "StrictHostKeyChecking=accept-new",
         "-o", "BatchMode=yes", f"git@{host_alias}"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    output = result.stdout.strip() or result.stderr.strip()
    # GitHub/GitLab return exit code 1 on successful auth (it's not a shell)
    success = (
        "successfully authenticated" in output.lower()
        or "welcome to gitlab" in output.lower()
        or "logged in as" in output.lower()
    )
    return success, output


def test_ssh_connection_verbose(host_alias: str) -> str:
    """Run ssh -vvv for debugging. Returns full verbose output."""
    result = subprocess.run(
        ["ssh", "-vvv", "-T", "-o", "StrictHostKeyChecking=accept-new",
         f"git@{host_alias}"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    return result.stdout + result.stderr


# ─── Known hosts ─────────────────────────────────────────────────────────────


def add_to_known_hosts(hostname: str) -> None:
    """Add a host's ed25519 key to ~/.ssh/known_hosts if not already there."""
    known_hosts = SSH_DIR / "known_hosts"
    result = subprocess.run(
        ["ssh-keyscan", "-t", "ed25519", hostname],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode == 0 and result.stdout:
        with open(known_hosts, "a") as f:
            f.write(result.stdout)
