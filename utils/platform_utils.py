"""
platform_utils.py — Detect OS, set platform-specific SSH and clipboard commands.
Supports macOS and Linux.
"""
import sys
import shutil
import platform


def get_os() -> str:
    """Returns 'macos', 'linux', or raises if unsupported."""
    system = platform.system()
    if system == "Darwin":
        return "macos"
    elif system == "Linux":
        return "linux"
    else:
        raise RuntimeError(
            f"Unsupported OS: {system}. gitswitch supports macOS and Linux only."
        )


def is_macos() -> bool:
    return get_os() == "macos"


def is_linux() -> bool:
    return get_os() == "linux"


def ssh_add_keychain_flag() -> list[str]:
    """Returns the correct ssh-add flag(s) for storing keys in the system keychain."""
    if is_macos():
        return ["--apple-use-keychain"]
    # Linux — use ssh-add without keychain; rely on ssh-agent
    return []


def copy_to_clipboard(text: str) -> bool:
    """
    Copy text to clipboard. Returns True on success, False if no clipboard tool found.
    """
    if is_macos():
        cmd = "pbcopy"
    else:
        # Prefer xclip, then xsel, then wl-copy (Wayland)
        if shutil.which("xclip"):
            cmd = "xclip -selection clipboard"
        elif shutil.which("xsel"):
            cmd = "xsel --clipboard --input"
        elif shutil.which("wl-copy"):
            cmd = "wl-copy"
        else:
            return False

    import subprocess
    try:
        proc = subprocess.run(
            cmd.split(), input=text.encode(), capture_output=True, timeout=5
        )
        return proc.returncode == 0
    except Exception:
        return False


def open_url(url: str) -> None:
    """Open a URL in the default browser."""
    import subprocess
    if is_macos():
        subprocess.Popen(["open", url])
    else:
        subprocess.Popen(["xdg-open", url])


def get_shell_rc_file() -> str:
    """Returns the most appropriate shell RC file path."""
    import os
    shell = os.environ.get("SHELL", "")
    home = os.path.expanduser("~")
    if "zsh" in shell:
        return os.path.join(home, ".zshrc")
    elif "bash" in shell:
        # macOS bash uses .bash_profile, Linux bash uses .bashrc
        if is_macos():
            profile = os.path.join(home, ".bash_profile")
            rc = os.path.join(home, ".bashrc")
            return profile if os.path.exists(profile) else rc
        return os.path.join(home, ".bashrc")
    # Default fallback
    return os.path.join(home, ".profile")
