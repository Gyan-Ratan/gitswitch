# Contributing to gitswitch

First off — thank you for taking the time to contribute! 🎉

## Getting Started

1. **Fork** the repository
2. **Clone** your fork:
   ```bash
   git clone https://github.com/<your-username>/gitswitch.git
   cd gitswitch
   ```
3. **Install in dev mode:**
   ```bash
   pip install -e ".[dev]"
   ```
4. **Create a branch:**
   ```bash
   git checkout -b feature/my-awesome-feature
   ```

## Project Structure

```
gitswitch/
├── gitswitch.py          # Main entry point + CLI parser + interactive menu
├── modules/
│   ├── setup_wizard.py   # 7-step account setup wizard
│   ├── account_manager.py# List, status, remove accounts
│   ├── repo_importer.py  # Smart clone + batch clone
│   ├── ssh_tester.py     # SSH connection testing
│   └── health_check.py   # Diagnostics + auto-fix
├── utils/
│   ├── config.py         # ~/.gitswitch/accounts.json read/write
│   ├── ssh_utils.py      # SSH key gen, agent, config manipulation
│   ├── git_utils.py      # gitconfig read/write, identity detection
│   └── platform_utils.py # macOS vs Linux abstraction
```

## Contribution Areas

### 🪟 Windows Support
The main gap. Key differences:
- `ssh-add` has no `--apple-use-keychain` flag (just `ssh-add`)
- Clipboard: `clip` command
- No `xdg-open` — use `start`
- Path separators
- Check `platform_utils.py` for all platform-specific code

### 🐚 Shell Completion
Add bash/zsh/fish tab completion for sub-commands and account nicknames.

### 🔑 Token-based Auth
Some providers (GitLab, Bitbucket) prefer HTTPS + tokens over SSH for certain workflows.

### 🧪 Tests
We have no automated tests yet! A great first contribution. Use `pytest`. Key areas:
- `utils/config.py` — pure functions, easy to unit test
- `modules/repo_importer.py` — `parse_repo_url()` should have comprehensive URL tests
- `utils/git_utils.py` — gitconfig manipulation

### 📝 Documentation
- Improve README with GIFs (use `asciinema`)
- Add `--help` examples
- Write a getting-started tutorial

## Code Style

- Python 3.10+ syntax (use `match`, `X | Y` union types where appropriate)
- Use `rich` for ALL terminal output — no bare `print()` statements
- Keep modules focused: business logic in `modules/`, I/O utilities in `utils/`
- Type-hint all function signatures

## Submitting a PR

- Keep PRs focused on a single feature or fix
- Describe what you changed and why
- Include before/after if it's a UI change
- Reference any related issue

## Reporting Bugs

Open an issue with:
1. Your OS and Python version
2. The command you ran
3. The full error output
4. Your `gitswitch list` output (redact any sensitive info)

## Questions?

Open a Discussion on GitHub or reach out via issues.

---

**Thank you for making gitswitch better for everyone! 🚀**
