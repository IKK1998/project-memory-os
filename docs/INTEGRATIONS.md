# Open-Source Ecosystem Integrations

`project-memory-os` (`pmos`) keeps its core **zero-dependency** (pure Python 3 standard library + Git) while interoperating cleanly with modern open-source AI agent and reproducible-research tools.

---

## 1. Multi-Agent Standards (`AGENTS.md` + `CLAUDE.md` + Cursor + `SKILL.md`)

`AGENTS.md` is the single source of truth for project rules. To avoid duplicating prompt instructions across tools, pass `--with claude,cursor` (or `--with all`) during `pmos init` or `pmos bootstrap`:

- **`AGENTS.md`** — Primary constitution read natively by Codex CLI, Antigravity, Copilot, Windsurf, Aider, etc.
- **`CLAUDE.md`** — Thin 10-line pointer delegating Claude Code straight to `AGENTS.md` + `docs/handoff/CURRENT.md`.
- **`.cursor/rules/project-memory.mdc`** — Thin Cursor rule pointing Cursor directly to `AGENTS.md`.
- **`SKILL.md`** — Progressive-disclosure Agent Skill installed automatically via `pmos setup` (into `~/.agents/skills`, `~/.gemini/config/skills`, `~/.claude/skills`, `~/.codex/skills`).

---

## 2. Beads (`bd`) — Dependency-Aware Task Graph for Multi-Agent Swarms

When `docs/handoff/TASKS.md` exceeds ~50 interdependent tasks or parallel agents claim work concurrently, layer [Beads](https://github.com/steveyegge/beads) on top:

- Keep `docs/handoff/CURRENT.md` as the concise human executive snapshot.
- When `.beads/` exists in the repo and `bd` is installed, **`pmos start` automatically runs `bd ready`** and displays unblocked tasks below `TASKS.md`.

---

## 3. DVC (Data Version Control) — Hash Pointers for Massive Remote Datasets

For multi-gigabyte datasets, `.h5ad` / `.parquet` files, or model checkpoints:

```bash
uv tool install "dvc[ssh]"
dvc init
dvc remote add -d lab_srv ssh://hpc-server/data/dvc-store
dvc add data/processed/dataset_v1.h5ad
git add data/processed/dataset_v1.h5ad.dvc .gitignore
```

`pmos start` and `pmos doctor` automatically detect `.dvc/` and report tracked pointer counts while `pre-commit` keeps raw data out of Git.

---

## 4. GitHub Spec Kit (`specify-cli`) — Spec-Driven Development

For large software features, pair `pmos` with [GitHub Spec Kit](https://github.com/github/spec-kit):

```bash
uv tool install specify-cli
specify init --here
```

- Map constitutional invariants into `AGENTS.md`.
- Place feature specs under `docs/specs/` (or `.specify/`); `pmos doctor` automatically detects Spec Kit repos.

---

## 5. GitHub Actions CI (`--with ci`)

Running `pmos init --with ci` (or `pmos bootstrap owner/repo --with claude,cursor,ci`) generates `.github/workflows/pmos-check.yml`, enforcing on every push and pull request:
- `python3 scripts/sync_index.py` passes with **0 broken Markdown links**
- `docs/handoff/CURRENT.md` remains compact (`<= 180` lines)

---

## 6. Private SSH Bare Hub (Multi-Laptop + Compute Server Workflow)

For private academic/enterprise projects that must stay off public clouds:

```bash
# Preview the exact SSH commands safely:
pmos bare "hpc-server:/srv/git/my-project.git" --work-dir "/srv/work/my-project"

# Execute remotely to create chmod-700 bare hub + clean-only post-receive hook:
pmos bare "hpc-server:/srv/git/my-project.git" --work-dir "/srv/work/my-project" --run
```
