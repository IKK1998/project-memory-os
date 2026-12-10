---
name: project-memory-os
description: >-
  Universal Git-backed project memory, cross-machine handoff, ADR decision log,
  and anti-forgetting control plane for research and software repositories.
  Activate whenever the user says "init project memory" / "初始化项目记忆" /
  "接入记忆系统" (initialize control plane in any repo or from GitHub),
  "start session" / "开工" / "接班" (resume work cleanly on any machine),
  "handoff" / "收工" / "交接" (verify, update handoff, commit & sync),
  "write ADR" / "记录决策" (record why a choice was made or rejected),
  or "archive superseded" / "归档旧版" (safely move outdated files to archive/).
---

# Project Memory OS (`pmos`)

A zero-dependency, Git-backed memory and multi-machine collaboration system built on the
open `AGENTS.md` and `SKILL.md` standards. Keeps complex software and research projects
instantly understandable across laptops, servers, and multi-week gaps—without ever copying
AI chat databases, huge datasets, or credentials across machines.

## 5-Layer Memory Hierarchy

1. **Constitution (`AGENTS.md`)** — Human-owned rules, privacy boundaries, and invariants.
2. **3-Minute Onboarding Map (`docs/PROJECT_MAP.md`)** — Auto-scanned architecture, data locations, and commands.
3. **Bounded Handoff State (`docs/handoff/CURRENT.md`, `TASKS.md`, `MILESTONES.md`)** — `CURRENT.md` stays `<= 180` lines.
4. **Decision Memory (`docs/decisions/ADR-XXXX-*.md`)** — Concise records of *why* choices were accepted or rejected.
5. **Automated Guardrails (`scripts/` + `.project_memory.json`)** — `work_start.py`, `work_handoff.py`, `sync_index.py`, `new_adr.py`, and `scripts/hooks/pre-commit`.

## Operational Modes

### Mode 0: `init project memory` / `初始化项目记忆`
- Choose preset: `software-general` (GitHub allowed, 25 MB limit, zero secrets) or `research-private` (10 MB limit, blocks public hosts, remote data manifest).
- Run `pmos init "<DIR>" --mode <preset> --with claude,cursor,ci` (or `pmos bootstrap <owner/repo>` to clone and auto-configure directly from GitHub).
- Refine the auto-scanned `docs/PROJECT_MAP.md` and `AGENTS.md`, then verify via `pmos doctor`.

### Mode 1: `start session` / `开工` / `接班`
- Run `pmos start` (or `python3 scripts/work_start.py`).
- Read `docs/handoff/CURRENT.md` and `docs/handoff/TASKS.md` (plus `docs/PROJECT_MAP.md` after a long break).
- Repository files, Git history, and live remote state take precedence over `CURRENT.md`.
- Reading handoff docs does NOT authorize launching heavy compute or auto-committing.
- On bare start, print a 5–7 line status summary and wait; if paired with a task, confirm sync in 1 line and proceed.

### Mode 2: `handoff` / `收工` / `交接`
- Run `pmos check` (must pass with `0 broken links`) and `pmos doctor`.
- Update `docs/handoff/CURRENT.md` (`<= 180` lines, never hardcode the commit hash being created) and `TASKS.md` (log major finished phases in `MILESTONES.md`).
- Stage explicit verified files via `pmos handoff --commit -m "..." --files ...` and push separately with `pmos handoff --push`.

### Mode 3: `write ADR` / `记录决策`
- Run `pmos adr "Short Decision Title"` and fill in Context, Rejected Alternatives, Decision, and Evidence.

### Mode 4: `archive superseded` / `归档旧版`
- Run `pmos archive <label> <paths...> --reason "..."` to move old outputs to Git-ignored `archive/pre_<label>_YYYYMMDD/` and re-verify `0 broken links`.
