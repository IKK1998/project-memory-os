---
name: session-handoff
description: >-
  Project-local cross-machine session workflow for project-memory-os.
  Activate when the user says "开工" / "接班" / "start session" (start or resume work)
  or "收工" / "交接" / "handoff" (verify, update handoff, commit & push).
---

# Session Handoff Playbook — project-memory-os

- **On `开工` / `start session`**:
  1. Run `python3 scripts/work_start.py`.
  2. Read `docs/handoff/CURRENT.md` and `docs/handoff/TASKS.md` (plus `docs/PROJECT_MAP.md` if returning after a break).
  3. If bare start, summarize status in 5–7 lines and wait; if paired with a task, confirm sync in 1 line and execute.
- **On `收工` / `handoff`**:
  1. Run `python3 scripts/sync_index.py` (must report `0` broken links).
  2. Update `docs/handoff/CURRENT.md` (`<= 180 lines`) and `docs/handoff/TASKS.md` (append completed milestones to `docs/handoff/MILESTONES.md`).
  3. Explicitly stage verified files via `python3 scripts/work_handoff.py --commit -m "..." --files ...` and push with `--push`.
