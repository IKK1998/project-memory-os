# ADR-0001: Adopt Project Memory OS (software-general)

**Status**: Accepted
**Date**: 2026-12-10

## 1. Context
Complex multi-session and multi-machine projects (`project-memory-os`) rapidly lose context across device switches or multi-week gaps if decisions live only inside ephemeral AI chat threads.

## 2. Rejected Alternatives (Why NOT)
- Copying `~/.gemini`, `~/.codex`, or `~/.claude` SQLite chat histories across machines (fragile, private, unversioned).
- Relying on ad-hoc chat summaries without Git pre-commit guardrails (prone to silent doc/link drift and accidental large-file or secret commits).

## 3. Decision
Adopt the Git-backed `project-memory-os` (`mode = software-general`) with separated constitution (`AGENTS.md`), 3-minute onboarding map (`docs/PROJECT_MAP.md`), bounded handoff (`docs/handoff/CURRENT.md`), ADR decision log (`docs/decisions/`), and automated `pre-commit` + `sync_index.py` checks.

## 4. Evidence & Provenance
- Config: `.project_memory.json`
- Entrypoints: `scripts/work_start.py`, `scripts/work_handoff.py`, `scripts/sync_index.py`, `scripts/hooks/pre-commit`
