# project-memory-os — 3-Minute Project Onboarding Map

> **Purpose**: Open this single file after weeks or months away to understand the entire
> project in 3 minutes—where truth lives, how to reproduce it, and what pitfalls were solved.
> Last updated: `2026-12-10`.

## 1. One-Paragraph Mission & Current Scope
When you work across multiple machines (laptop, desktop, remote GPU/HPC server) or return to a complex codebase / scientific analysis weeks later—especially alongside AI coding agents (Claude Code, Codex CLI, Antigravity, Cursor, Copilot)—context breaks down in four predictable ways:

- **Detected Stack**: `Python`
- **Key Entrypoints**: `pyproject.toml`
- **Top-Level Layout**: `docs/`, `scripts/`, `src/`, `tests/`

## 2. Where Everything Lives
| Asset | Location | Notes |
| :--- | :--- | :--- |
| Project Constitution | [`AGENTS.md`](../AGENTS.md) | Hard boundaries, privacy & domain guardrails |
| Live Handoff Snapshot | [`docs/handoff/CURRENT.md`](handoff/CURRENT.md) | Always `<= 180` lines; latest status & next step |
| Active Task Board | [`docs/handoff/TASKS.md`](handoff/TASKS.md) | Ready / In-Progress / Blocked items |
| Milestone History | [`docs/handoff/MILESTONES.md`](handoff/MILESTONES.md) | Compact chronological archive |
| Decision Log (ADRs) | [`docs/decisions/INDEX.md`](decisions/INDEX.md) | *Why* key methods were chosen or rejected |
| Feature / Analysis Specs | [`docs/specs/README.md`](specs/README.md) | Pre-execution plans & acceptance criteria |

- **Data / External Assets**: *(Document storage bucket, DB, or fixture locations here.)*

## 3. Quick Commands
```bash
# Start session / check sync on any laptop or server
pmos start        # or: python3 scripts/work_start.py

# Safe handoff preview / commit / push
pmos handoff      # or: python3 scripts/work_handoff.py

# Refresh indexes & check 0 broken Markdown links
pmos check        # or: python3 scripts/sync_index.py

# Record a major design or scientific decision (ADR)
pmos adr "Short Decision Title"

# Run full control-plane health & security audit
pmos doctor
```

## 4. Known Pitfalls & Resolved Dead Ends
- *(Link key `docs/decisions/ADR-*.md` entries here so nobody repeats solved mistakes.)*
