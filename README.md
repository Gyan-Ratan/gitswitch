# gitswitch

> 🔐 **One command to rule all your Git accounts.** Stop manually editing SSH configs, `.gitconfig` files, and memorizing clone URL patterns. `gitswitch` does it all for you.

[![PyPI version](https://img.shields.io/pypi/v/gitswitch.svg?color=brightgreen)](https://pypi.org/project/gitswitch/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Linux-lightgrey)](https://github.com/Gyan-Ratan/gitswitch)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

---

## The Problem

Managing multiple GitHub/GitLab/Bitbucket accounts on one machine is painful. You need to:

- Generate separate SSH keys for each account
- Edit `~/.ssh/config` with custom `Host` aliases
- Set up `~/.gitconfig` with `[includeIf]` blocks per directory
- Remember to clone repos with the right SSH alias (`git@github.com-work:...` not `git@github.com:...`)
- Debug identity issues when you accidentally commit as the wrong user

Most devs either Google this every time or have a 30-step personal guide. **`gitswitch` automates 100% of this.**

---

## Features

| Feature | Description |
|---|---|
| 🧙 **Setup Wizard** | 7-step interactive wizard — SSH key gen, SSH config, git config, all wired up |
| 📦 **Smart Clone** | Paste any HTTPS or SSH URL → auto-detects account → clones with the right SSH alias |
| 📋 **Batch Clone** | Give it a text file of URLs → clones them all into the right folders |
| 🔑 **SSH Tester** | Tests all your accounts at once with clear ✅/❌ output |
| 🩺 **Health Check** | Diagnoses 8 common issues and auto-fixes most of them |
| 🗂️ **Account Manager** | List, remove, and inspect configured accounts |
| 🌍 **Multi-provider** | GitHub, GitLab, and Bitbucket |
| 🖥️ **Cross-platform** | macOS (Keychain) and Linux |

---

## Install

```bash
pip install gitswitch
```

Or install from source:

```bash
git clone https://github.com/Gyan-Ratan/gitswitch.git
cd gitswitch
pip install -e .
```

**Requires:** Python 3.10+, Git 2.13+, OpenSSH

---

## Quick Start

```bash
gitswitch
```

That's it. The interactive menu guides you through everything.

---

## Usage

### Interactive Menu (Recommended for Beginners)

```
$ gitswitch

   ██████╗ ██╗████████╗███████╗██╗    ██╗██╗████████╗ ██████╗██╗  ██╗
  ██╔════╝ ██║╚══██╔══╝██╔════╝██║    ██║██║╚══██╔══╝██╔════╝██║  ██║
  ██║  ███╗██║   ██║   ███████╗██║ █╗ ██║██║   ██║   ██║     ███████║
  ██║   ██║██║   ██║   ╚════██║██║███╗██║██║   ██║   ██║     ██╔══██║
  ╚██████╔╝██║   ██║   ███████║╚███╔███╔╝██║   ██║   ╚██████╗██║  ██║
   ╚═════╝ ╚═╝   ╚═╝   ╚══════╝ ╚══╝╚══╝ ╚═╝   ╚═╝    ╚═════╝╚═╝  ╚═╝

  Multi-account Git Manager   v1.0.0   GitHub · GitLab · Bitbucket   macOS · Linux

  ╭─────────────────────────────────────╮
  │  Main Menu                          │
  │                                     │
  │  3 account(s) configured            │
  │                                     │
  │  [1]  Setup a new account           │
  │  [2]  List configured accounts      │
  │  [3]  Show current Git identity     │
  │  [4]  Clone a repository            │
  │  [5]  Batch clone from file         │
  │  [6]  Test SSH connections          │
  │  [7]  Health check & auto-fix       │
  │  [8]  Remove an account             │
  │  [q]  Quit                          │
  ╰─────────────────────────────────────╯
```

### Sub-commands (for Power Users)

```bash
# Add a new account (interactive 7-step wizard)
gitswitch setup

# List all configured accounts
gitswitch list

# Show which Git identity is active in the current directory
gitswitch status

# Clone a repo (auto-detects the right account)
gitswitch clone https://github.com/mycompany/backend.git
gitswitch clone git@gitlab.com:myuser/project.git

# Batch clone from a file
gitswitch clone --batch repos.txt

# Test all SSH connections
gitswitch test

# Test a specific account
gitswitch test personal

# Verbose SSH debug for a specific account
gitswitch test --verbose work

# Run health checks + auto-fix
gitswitch health

# Remove an account
gitswitch remove old-client
```

---

## The Setup Wizard (Step by Step)

When you run `gitswitch setup`, it walks you through 7 steps automatically:

```
Step 1/7 — Account Details
  Account nickname: personal
  Account type: [1] personal
  Provider: [1] github
  Full name: Gyan Ratan
  Email: me@gmail.com
  GitHub username: Gyan-Ratan
  Workspace directory: ~/Workspace/personal

Step 2/7 — Generate SSH Key
  ✅ Key generated: ~/.ssh/personal_ed25519
  ✅ Public key:    ~/.ssh/personal_ed25519.pub

Step 3/7 — SSH Config
  ✅ Added Host block 'github.com-personal' to ~/.ssh/config

Step 4/7 — SSH Agent
  ✅ Key added to SSH agent (Keychain on macOS)

Step 5/7 — Add Public Key to Provider
  ✅ Public key copied to clipboard
  → Opening GitHub SSH settings page...
  → Paste the key, save it, then press Enter

  Testing SSH connection to github.com-personal…
  ✅ SSH connection verified! — Hi Gyan-Ratan! You've successfully authenticated.

Step 6/7 — Git Config
  ✅ Created: ~/.config/git/personal.config
  ✅ Added includeIf to ~/.gitconfig → ~/Workspace/personal/**

Step 7/7 — Workspace & Finalise
  ✅ Created workspace: ~/Workspace/personal

  ✅ Account 'personal' is fully configured! 🎉
```

---

## Smart Clone

`gitswitch clone` can take **any** GitHub/GitLab/Bitbucket URL:

```bash
# HTTPS URL from the GitHub website
gitswitch clone https://github.com/HautMondeAdmin/miww-website.git

# SSH URL
gitswitch clone git@gitlab.com:mycompany/backend.git

# gitswitch auto-detects the account and rewrites the URL:
#   git clone git@github.com-hautmonde:HautMondeAdmin/miww-website.git ~/Workspace/clients/hautmonde/miww-website
```

---

## Batch Clone

Create a `repos.txt` file:

```
# Personal repos
https://github.com/Gyan-Ratan/portfolio.git → personal
https://github.com/Gyan-Ratan/dotfiles.git → personal

# Work repos
https://github.com/mycompany/backend.git → work
https://github.com/mycompany/frontend.git → work

# Client repos
https://github.com/HautMondeAdmin/miww-website.git → hautmonde
```

Then run:

```bash
gitswitch clone --batch repos.txt
```

---

## Workspace Structure

`gitswitch` organises your repos like this (fully customisable):

```
~/Workspace/
├── personal/         ← git identity: Gyan-Ratan <me@gmail.com>
│   ├── portfolio/
│   └── dotfiles/
├── work/             ← git identity: Gyan <work@company.com>
│   ├── backend/
│   └── frontend/
├── clients/
│   └── hautmonde/    ← git identity: GyanDev <dev@hautmonde.com>
│       └── miww-website/
└── freelance/        ← git identity: Gr3Ko <freelance@email.com>
    └── project-x/
```

Git automatically uses the right identity based on directory — no manual switching needed.

---

## Health Check

```bash
$ gitswitch health

╭──────────────────────────────────────────────────────╮
│  System Health Check                                  │
├─────────────────┬────────────┬──────────────────────┤
│ Check           │ Status     │ Details              │
├─────────────────┼────────────┼──────────────────────┤
│ Git version     │ ✅ OK      │ git version 2.43.0   │
│ SSH agent       │ ✅ OK      │ Socket: /tmp/...     │
│ Keys in agent   │ ⚠️ Warning │ Missing: client1     │
│ SSH config perms│ ✅ OK      │ ~/.ssh/config 0o600  │
│ SSH key perms   │ ✅ OK      │ All keys are 0o600   │
│ Git configs     │ ✅ OK      │ 3 config file(s)     │
│ .gitconfig      │ ✅ OK      │ All includeIf present│
│ known_hosts     │ ✅ OK      │ All host keys present│
╰─────────────────┴────────────┴──────────────────────╯

→ Add 1 missing key(s) to SSH agent? [Y/n]: y
  ✅ client1: ~/.ssh/client1_ed25519
```

---

## Docker

```bash
# Build
docker-compose build

# Run interactively
docker-compose run --rm gitswitch

# Run a sub-command directly
docker-compose run --rm gitswitch list
docker-compose run --rm gitswitch test
```

---

## How It Works

### SSH Setup
gitswitch creates one SSH key pair per account and adds a custom `Host` alias to `~/.ssh/config`:

```
# personal (github)
Host github.com-personal
    HostName github.com
    User git
    IdentityFile ~/.ssh/personal_ed25519
    AddKeysToAgent yes
    UseKeychain yes      # macOS only
```

### Git Identity Switching
gitswitch writes a per-account config file and adds a `gitdir` conditional include to `~/.gitconfig`:

```ini
# ~/.gitconfig
[includeIf "gitdir:~/Workspace/personal/"]
    path = ~/.config/git/personal.config

[includeIf "gitdir:~/Workspace/work/"]
    path = ~/.config/git/work.config
```

```ini
# ~/.config/git/personal.config
[user]
    name = Gyan Ratan
    email = me@gmail.com

[github]
    user = Gyan-Ratan
```

Git automatically loads the right identity based on which directory you're in. Zero manual switching.

---

## Requirements

- Python 3.10+
- Git 2.13+ (for `gitdir` conditional includes)
- OpenSSH (pre-installed on macOS and most Linux distros)
- `xclip` or `xsel` on Linux for clipboard support (optional)

---

## Contributing

We welcome contributions! See [CONTRIBUTING.md](./CONTRIBUTING.md) for guidelines.

Common areas for contribution:
- Windows support
- GitLab/Bitbucket-specific features (PAT tokens, deploy keys)
- Shell completion (bash/zsh/fish)
- GUI wrapper

---

## License

[MIT](./LICENSE) © Gyan Ratan
