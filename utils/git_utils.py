"""
git_utils.py — Read/write .gitconfig conditional includes,
               create per-account ~/.config/git/<nickname>.config files,
               detect which account is active in the current directory.
"""
import re
import subprocess
from pathlib import Path
from typing import Optional


GITCONFIG_FILE = Path.home() / ".gitconfig"
GIT_CONFIG_DIR = Path.home() / ".config" / "git"


# ─── Per-account config ───────────────────────────────────────────────────────


def write_account_git_config(
    nickname: str,
    display_name: str,
    email: str,
    git_username: str,
    provider: str = "github",
) -> Path:
    """
    Create ~/.config/git/<nickname>.config with [user] and [provider] blocks.
    Returns the path to the created file.
    """
    GIT_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    config_path = GIT_CONFIG_DIR / f"{nickname}.config"

    content = (
        f"[user]\n"
        f"    name = {display_name}\n"
        f"    email = {email}\n"
        f"\n"
        f"[{provider}]\n"
        f"    user = {git_username}\n"
    )
    config_path.write_text(content)
    return config_path


def remove_account_git_config(nickname: str) -> bool:
    """Remove ~/.config/git/<nickname>.config. Returns True if it existed."""
    config_path = GIT_CONFIG_DIR / f"{nickname}.config"
    if config_path.exists():
        config_path.unlink()
        return True
    return False


# ─── Global .gitconfig conditional includes ──────────────────────────────────


def _normalize_path(path: str) -> str:
    """Replace the user's home with ~ for portability."""
    home = str(Path.home())
    return path.replace(home, "~")


def read_gitconfig() -> str:
    if GITCONFIG_FILE.exists():
        return GITCONFIG_FILE.read_text()
    return ""


def includeif_exists(workspace_dir: str) -> bool:
    """Check if an [includeIf] for a directory already exists in .gitconfig."""
    normalized = _normalize_path(str(workspace_dir))
    config = read_gitconfig()
    return normalized in config or str(workspace_dir) in config


def append_includeif(workspace_dir: str, git_config_path: str) -> None:
    """
    Append an [includeIf "gitdir:..."] block to ~/.gitconfig.
    Ensures the directory path ends with '/' (required by git).
    """
    dir_path = str(workspace_dir)
    if not dir_path.endswith("/"):
        dir_path += "/"

    normalized_dir = _normalize_path(dir_path)
    normalized_cfg = _normalize_path(str(git_config_path))

    block = (
        f'\n[includeIf "gitdir:{normalized_dir}"]\n'
        f"    path = {normalized_cfg}\n"
    )

    with open(GITCONFIG_FILE, "a") as f:
        f.write(block)


def remove_includeif(workspace_dir: str) -> bool:
    """
    Remove an [includeIf] block from ~/.gitconfig.
    Returns True if it was found and removed.
    """
    if not GITCONFIG_FILE.exists():
        return False

    dir_path = str(workspace_dir)
    if not dir_path.endswith("/"):
        dir_path += "/"

    config = GITCONFIG_FILE.read_text()
    normalized = _normalize_path(dir_path)

    # Match the full 2-line block
    pattern = re.compile(
        r'\[includeIf "gitdir:' + re.escape(normalized) + r'"\]\n'
        r'    path = .*\n',
        re.MULTILINE,
    )
    new_config, count = pattern.subn("", config)
    if count == 0:
        # Also try with the literal path (no ~ substitution)
        pattern2 = re.compile(
            r'\[includeIf "gitdir:' + re.escape(dir_path) + r'"\]\n'
            r'    path = .*\n',
            re.MULTILINE,
        )
        new_config, count = pattern2.subn("", config)

    if count > 0:
        GITCONFIG_FILE.write_text(new_config)
        return True
    return False


def ensure_gitconfig_defaults() -> None:
    """
    Ensure ~/.gitconfig has sane defaults if it doesn't exist yet.
    Does NOT overwrite existing settings.
    """
    config = read_gitconfig()
    additions = []

    if "[core]" not in config:
        additions.append("[core]\n    editor = nano\n    excludesfile = ~/.gitignore_global\n")
    if "[init]" not in config:
        additions.append("[init]\n    defaultBranch = main\n")

    if additions:
        with open(GITCONFIG_FILE, "a") as f:
            f.write("\n" + "\n".join(additions))


# ─── Current directory detection ─────────────────────────────────────────────


def get_current_git_identity() -> Optional[dict]:
    """
    Return the active Git identity (name, email, config source) in the CWD.
    Returns None if not inside a git repo.
    """
    try:
        name_result = subprocess.run(
            ["git", "config", "--show-origin", "user.name"],
            capture_output=True, text=True
        )
        email_result = subprocess.run(
            ["git", "config", "--show-origin", "user.email"],
            capture_output=True, text=True
        )
        if name_result.returncode != 0:
            return None

        def parse_show_origin(output: str):
            parts = output.strip().split("\t", 1)
            if len(parts) == 2:
                return parts[0].replace("file:", ""), parts[1]
            return None, output.strip()

        source, name = parse_show_origin(name_result.stdout)
        _, email = parse_show_origin(email_result.stdout)
        return {"name": name, "email": email, "source": source}
    except Exception:
        return None


def get_global_git_identity() -> dict:
    """Fetch the global user name and email from git config."""
    def run(args):
        r = subprocess.run(args, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""

    return {
        "name": run(["git", "config", "--global", "user.name"]),
        "email": run(["git", "config", "--global", "user.email"]),
    }


def check_git_version() -> Optional[str]:
    """Returns the installed git version string, or None if git is not found."""
    result = subprocess.run(["git", "--version"], capture_output=True, text=True)
    if result.returncode == 0:
        return result.stdout.strip()
    return None


def git_version_sufficient() -> bool:
    """Check if git version >= 2.13 (required for conditional includes)."""
    ver_str = check_git_version()
    if not ver_str:
        return False
    match = re.search(r"(\d+)\.(\d+)", ver_str)
    if not match:
        return False
    major, minor = int(match.group(1)), int(match.group(2))
    return (major, minor) >= (2, 13)
