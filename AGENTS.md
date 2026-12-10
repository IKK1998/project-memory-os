# project-memory-os — Agent Constitution & Control Plane

> Open `AGENTS.md` standard — human-owned project rules. AI agents MUST follow these
> constraints and MUST NOT silently rewrite human policy. Dynamic session state belongs in
> `docs/handoff/CURRENT.md`; rationale for major choices belongs in `docs/decisions/ADR-*.md`.

## Repository Security & Hygiene Boundaries (Initialized 2026-12-10)
- **Zero Secrets in Git**: NEVER commit `.env`, API tokens, private keys, credentials, `.sqlite` runtime DBs, or AI chat state (`~/.gemini`, `~/.codex`, `~/.claude`).
- **Size Discipline**: Keep single committed files `< 25 MB`; store large binaries/datasets externally (or via DVC/LFS) and document locations in `docs/PROJECT_MAP.md`.
- **Primary Remote**: `git@github.com:IKK1998/project-memory-os.git`
- **Detected Tech Stack**: `Python`

## Session Start, Handoff & Anti-Forgetting Protocol
1. **Start / Resume (`开工` / `start session`)**: Run `python3 scripts/work_start.py` (or `pmos start`), read `docs/handoff/CURRENT.md` and `docs/handoff/TASKS.md` (plus `docs/PROJECT_MAP.md` after a break).
2. **Ground Truth Precedence**: `CURRENT.md` is a timestamped snapshot; actual repository files, Git history, and live remote state take precedence. Report any discrepancy before acting.
3. **No Implicit Execution**: Reading handoff docs does NOT authorize launching heavy remote compute, transferring large data, or auto-committing.
4. **Wrap Up (`收工` / `handoff`)**: Only when explicitly requested, run `python3 scripts/sync_index.py`, update `docs/handoff/CURRENT.md` (`<= 180 lines`) and `TASKS.md`, explicitly stage verified files via `scripts/work_handoff.py` (or `pmos handoff`), commit (verified by `scripts/hooks/pre-commit`), and push.
5. **Preserve "Why" (`记录决策` / `write ADR`)**: Whenever rejecting a flawed hypothesis/method or locking a key design choice, record a concise ADR via `pmos adr "Short Title"`.
6. **Non-Destructive Archiving (`归档旧版` / `archive`)**: Move superseded outputs to `archive/pre_<topic>_YYYYMMDD/` (Git-ignored) rather than mixing stale files with locked results.

## Domain / Methodological Guardrails (Project-Specific)
- *(Add verified experimental design facts, statistical guardrails, or engineering invariants here as they are confirmed.)*
