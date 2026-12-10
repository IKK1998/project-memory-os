"""Comprehensive control-plane health, security, and OSS-integration doctor."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
SKIP_DIRS = {".git", "archive", ".venv", "venv", "node_modules", "__pycache__", ".gemini", ".codex", ".claude"}


def _run_git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=False)


def run_doctor(repo: Path) -> int:
    root = repo.expanduser().resolve()
    top = _run_git(root, "rev-parse", "--show-toplevel")
    if top.returncode == 0 and top.stdout.strip():
        root = Path(top.stdout.strip()).resolve()

    print(f"=== pmos doctor -> {root} ===")
    warnings = 0
    errors = 0

    def ok(msg: str) -> None:
        print(f"  [PASS] {msg}")

    def warn(msg: str) -> None:
        nonlocal warnings
        warnings += 1
        print(f"  [WARN] {msg}")

    def fail(msg: str) -> None:
        nonlocal errors
        errors += 1
        print(f"  [FAIL] {msg}")

    # 1. Config & core control-plane files
    cfg_path = root / ".project_memory.json"
    if not cfg_path.is_file():
        fail(".project_memory.json missing — run `pmos init` first.")
        return 1
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    ok(f"Config loaded: project={cfg.get('project_name')} mode={cfg.get('mode')} max_file_mb={cfg.get('max_file_mb')}")

    required = [
        "AGENTS.md",
        "docs/PROJECT_MAP.md",
        "docs/handoff/CURRENT.md",
        "docs/handoff/TASKS.md",
        "docs/handoff/MILESTONES.md",
        "docs/decisions/INDEX.md",
        "scripts/work_start.py",
        "scripts/work_handoff.py",
        "scripts/sync_index.py",
        "scripts/new_adr.py",
        "scripts/hooks/pre-commit",
    ]
    missing = [r for r in required if not (root / r).is_file()]
    if missing:
        warn(f"Missing control-plane file(s): {', '.join(missing)}")
    else:
        ok(f"All {len(required)}/{len(required)} core control-plane files present")

    # 2. Git hooks wired & executable
    if (root / ".git").exists():
        hooks = _run_git(root, "config", "--get", "core.hooksPath").stdout.strip()
        hook_file = root / "scripts/hooks/pre-commit"
        if hooks == "scripts/hooks" and hook_file.is_file() and os.access(hook_file, os.X_OK):
            ok("Git core.hooksPath = scripts/hooks (pre-commit executable)")
        else:
            warn(f"Git hooks not fully wired (core.hooksPath={hooks or '(unset)'}). Run: git config core.hooksPath scripts/hooks")
    else:
        warn("Not a Git repository yet (run `git init` or `pmos init --init-git`)")

    # 3. Remote policy compliance
    if (root / ".git").exists():
        rem = _run_git(root, "remote", "get-url", "origin").stdout.strip()
        if not rem:
            warn("No `origin` remote configured (local-only mode)")
        elif not cfg.get("allow_public_remotes", True):
            allowed = set(cfg.get("allowed_remotes", []))
            low = rem.lower()
            if allowed and rem not in allowed:
                fail(f"origin `{rem}` is NOT in .project_memory.json allowed_remotes!")
            elif not allowed and any(h in low for h in ("github.com", "gitlab.com", "http://", "https://")):
                fail(f"Private mode blocks public/HTTP(S) remote `{rem}`!")
            else:
                ok(f"Private remote policy compliant: origin -> {rem}")
        else:
            ok(f"Remote configured: origin -> {rem}")

    # 4. CURRENT.md compactness
    cur = root / "docs/handoff/CURRENT.md"
    if cur.is_file():
        lines = len(cur.read_text(encoding="utf-8", errors="replace").splitlines())
        if lines <= 180:
            ok(f"docs/handoff/CURRENT.md compact ({lines}/180 lines)")
        else:
            warn(f"docs/handoff/CURRENT.md is bloated ({lines} > 180 lines); move old entries to MILESTONES.md")

    # 5. Zero broken Markdown links
    broken: list[tuple[str, str]] = []
    for md in sorted(root.rglob("*.md")):
        if any(part in SKIP_DIRS for part in md.relative_to(root).parts):
            continue
        cleaned = re.sub(r"```[\s\S]*?```", "", md.read_text(encoding="utf-8", errors="replace"))
        for m in LINK_RE.finditer(cleaned):
            raw = m.group(1).strip()
            tgt = raw.split("#")[0].strip().strip("<>")
            if not tgt or tgt.startswith(("http://", "https://", "mailto:", "file://", "conversation://", "#")):
                continue
            if not (md.parent / tgt).resolve().exists():
                broken.append((str(md.relative_to(root)), raw))
    if broken:
        fail(f"Found {len(broken)} broken Markdown link(s): {broken[0][0]} -> {broken[0][1]}")
    else:
        ok("0 broken relative Markdown links across active docs")

    # 6. Oversized tracked files check
    if (root / ".git").exists():
        max_bytes = int(float(cfg.get("max_file_mb", 25)) * 1024 * 1024)
        tracked = _run_git(root, "ls-files", "-z").stdout.split("\0")
        oversized = []
        for rel in tracked:
            if not rel:
                continue
            fp = root / rel
            if fp.is_file() and fp.stat().st_size > max_bytes:
                oversized.append((rel, fp.stat().st_size / (1024 * 1024)))
        if oversized:
            warn(f"{len(oversized)} tracked file(s) exceed {cfg.get('max_file_mb')} MB (e.g. {oversized[0][0]}: {oversized[0][1]:.2f} MB)")
        else:
            ok(f"All tracked files within {cfg.get('max_file_mb')} MB limit")

    # 7. .gitignore baseline check
    gi = root / ".gitignore"
    gi_lines = {ln.strip() for ln in gi.read_text(encoding="utf-8", errors="replace").splitlines()} if gi.is_file() else set()
    needed_gi = {".env", "archive/", "*.sqlite"}
    miss_gi = sorted(needed_gi - gi_lines)
    if miss_gi:
        warn(f".gitignore missing recommended guardrail rules: {', '.join(miss_gi)}")
    else:
        ok(".gitignore covers essential secret/archive/db guardrails")

    # 8. Cross-agent bridges & OSS ecosystem detection
    bridges = [b for b, p in (("AGENTS.md", root / "AGENTS.md"), ("CLAUDE.md", root / "CLAUDE.md"), ("Cursor rules", root / ".cursor/rules/project-memory.mdc")) if p.exists()]
    oss_active = [k for k, p in (("Beads", root / ".beads"), ("DVC", root / ".dvc"), ("SpecKit", root / ".specify"), ("GitHub CI", root / ".github/workflows")) if p.exists()]
    oss_host = [tool for tool in ("bd", "dvc", "specify", "gh", "uv") if shutil.which(tool)]
    ok(f"Agent bridges: {', '.join(bridges) or 'none'}")
    ok(f"OSS integrations in repo: {', '.join(oss_active) or 'none'} | installed on host: {', '.join(oss_host) or 'none'}")

    print(f"\nSummary: {errors} error(s), {warnings} warning(s).")
    return 1 if errors else 0
