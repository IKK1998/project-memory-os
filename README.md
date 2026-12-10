# Project Memory OS (`pmos`)

> **Zero-dependency, Git-backed project memory, cross-machine handoff, ADR decision log, and multi-agent control plane (`AGENTS.md` + `SKILL.md`).**

[English](README.md) | [简体中文](README.zh-CN.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero%20(stdlib%20only)-brightgreen.svg)](pyproject.toml)

---

## Why Project Memory OS?

When you work across multiple machines (laptop, desktop, remote GPU/HPC server) or return to a complex codebase / scientific analysis weeks later—especially alongside AI coding agents (Claude Code, Codex CLI, Antigravity, Cursor, Copilot)—context breaks down in four predictable ways:

1. **Ephemeral chat amnesia**: Critical "why we rejected X" rationale stays trapped in a dead AI chat thread on another laptop.
2. **Cross-machine drift**: People try to copy `~/.claude` / `~/.gemini` SQLite DBs or leave stale drafts scattered across machines.
3. **Silent doc & link rot**: Handoff docs bloat to 1,000+ lines while Markdown links silently break.
4. **Accidental leaks**: Secrets (`.env`, API tokens, private keys) or gigabyte datasets (`.h5ad`, `.parquet`, `.rds`) accidentally get pushed to GitHub.

**`pmos`** solves all four with **pure Python 3 standard library + Git**—no database daemon, no vendor lock-in, and full compatibility with open-source ecosystems (**`AGENTS.md`**, **`SKILL.md`**, **Beads**, **DVC**, **GitHub Spec Kit**, **Claude Code**, **Cursor**).

---

## Architecture (5-Layer Separation of Concerns)

```mermaid
flowchart TB
    A["1. Constitution (AGENTS.md)<br/>Human-owned rules, privacy & invariants"] --> B["2. 3-Min Onboarding Map (docs/PROJECT_MAP.md)<br/>Auto-scanned stack, layout & commands"]
    B --> C["3. Bounded Handoff (docs/handoff/)<br/>CURRENT.md (<=180 lines) · TASKS.md · MILESTONES.md"]
    C --> D["4. Decision Memory (docs/decisions/ADR-*.md)<br/>Why alternatives were accepted or rejected"]
    D --> E["5. Automated Guardrails (.project_memory.json + scripts/)<br/>work_start · work_handoff · sync_index · pre-commit · doctor"]
```

---

## 30-Second Quickstart

### 1. Install `pmos` directly from GitHub
```bash
# Recommended (uv)
uv tool install git+https://github.com/IKK1998/project-memory-os.git

# Or pipx / pip
pipx install git+https://github.com/IKK1998/project-memory-os.git
# pip install git+https://github.com/IKK1998/project-memory-os.git
```

### 2. Auto-configure your AI coding agents (one command)
```bash
pmos setup
```
Automatically detects installed agent directories (`~/.agents/skills`, `~/.gemini/config/skills`, `~/.claude/skills`, `~/.codex/skills`) and installs the progressive-disclosure `SKILL.md`.

*(Also compatible with open skill installers directly from GitHub via root `SKILL.md`.)*

### 3. Bootstrap any GitHub repo OR initialize an existing local project
```bash
# Option A: Clone any GitHub repo & auto-configure full PMOS + Claude/Cursor bridges
pmos bootstrap owner/repo --with claude,cursor,ci

# Option B: Smart-scan & initialize inside your current project (interactive wizard)
pmos init

# Option C: Non-interactive preset for private academic / ML / bioinformatics labs
pmos init . --mode research-private --init-git --remote-url hpc:/srv/git/my-study.git
```

`pmos init` **automatically scans** your repo (Python / Node / React / Rust / Go / R / Docker / README / Git history) to pre-populate `docs/PROJECT_MAP.md` and `AGENTS.md`, wires `git config core.hooksPath scripts/hooks`, and never overwrites existing files unless `--force` is passed.

---

## Core CLI Commands

| Command | Purpose |
| :--- | :--- |
| `pmos setup` | Auto-install `SKILL.md` into detected AI agents (`--agents auto\|all\|universal,gemini,claude,codex`) |
| `pmos init [DIR]` | Smart-scan & initialize 5-layer control plane (`--mode software-general\|research-private`, `--with claude,cursor,ci,all`) |
| `pmos bootstrap <owner/repo>` | Clone a GitHub repo and auto-configure its entire PMOS control plane in one shot |
| `pmos start [--offline]` | Safe start-of-session check: policy verify, clean `ff-only` pull, preview `CURRENT.md` + `TASKS.md` (+ `bd ready` if Beads is active) |
| `pmos handoff` | Read-only preview by default; `--commit -m "..." --files ...` for explicit whitelist staging; `--push` for policy-checked remote sync |
| `pmos doctor` | Full 9-point health, security, broken-link, file-size, hooks, and OSS-ecosystem audit |
| `pmos adr "<title>"` | Create numbered `docs/decisions/ADR-XXXX-*.md` and auto-refresh `docs/decisions/INDEX.md` |
| `pmos archive <label> <paths..>` | Safely move superseded files into Git-ignored `archive/pre_<label>_YYYYMMDD/`, write provenance `README.txt`, and verify 0 broken links |
| `pmos check` | Refresh ADR index and check 0 broken relative Markdown links across all active docs |
| `pmos bare <host:/path.git>` | Generate (or `--run`) a `chmod 700` private SSH bare Git hub with non-destructive `post-receive` fast-forward hook |
| `pmos status` | Quick read-only control-plane summary |

---

## Two Built-In Security Presets

| Policy | `software-general` | `research-private` |
| :--- | :---: | :---: |
| Public GitHub / GitLab remotes | Allowed | **Blocked by default** (explicit SSH allowlist only) |
| Max single committed file | `25 MB` | `10 MB` |
| Secret & private-key scanning (`pre-commit`) | Enabled | Enabled |
| Raw scientific data block (`.h5ad`, `.rds`, `.fastq.gz`, `.parquet`, `.pkl`, …) | Optional | **Enforced** + `docs/manifests/REMOTE_DATA.tsv` |
| AI runtime & DB protection (`.claude/`, `.gemini/`, `.codex/`, `*.sqlite`) | Enforced | Enforced |

---

## Open-Source Ecosystem Compatibility

`pmos` stays **zero-dependency** at its core while interoperating smoothly with leading open-source tools (see [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md)):

- **`AGENTS.md` Open Standard** (Agentic AI Foundation / Linux Foundation) + thin auto-generated `CLAUDE.md` & `.cursor/rules/project-memory.mdc` pointers (single source of truth).
- **Beads (`bd`)**: If `.beads/` exists in a repo, `pmos start` automatically displays `bd ready` unblocked tasks right below `TASKS.md`.
- **DVC**: `pmos start` & `pmos doctor` recognize `.dvc/` data-pointer repos cleanly for multi-gigabyte datasets.
- **GitHub Spec Kit (`specify-cli`)**: `docs/specs/` aligns directly with Spec-Driven Development.
- **GitHub Actions CI**: `--with ci` adds `.github/workflows/pmos-check.yml` to enforce 0 broken links and `CURRENT.md <= 180 lines` on every PR.

---

## Development & Testing

```bash
git clone https://github.com/IKK1998/project-memory-os.git
cd project-memory-os
pip install -e .
python3 -m unittest discover -s tests -v
pmos doctor
```

## License

[MIT](LICENSE) © 2026 IKK1998
