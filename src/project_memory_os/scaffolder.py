"""Non-destructive project memory scaffolder & GitHub bootstrapper."""

from __future__ import annotations

import json
import re
import stat
import subprocess
from pathlib import Path

from .scanner import RepoProfile, scan_repository
from .templates import (
    NEW_ADR_PY,
    PRE_COMMIT_HOOK,
    SYNC_INDEX_PY,
    WORK_HANDOFF_PY,
    WORK_START_PY,
    gitignore_entries,
    render_agents_md,
    render_ci_workflow,
    render_claude_bridge,
    render_current_md,
    render_cursor_rule,
    render_initial_adr,
    render_local_skill,
    render_milestones_md,
    render_project_map,
    render_remote_data_manifest,
    render_specs_readme,
    render_tasks_md,
)

GITHUB_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def build_config(project_name: str, mode: str, remote_url: str, remote_workspace: str) -> dict:
    if mode == "research-private":
        return {
            "schema_version": 1,
            "project_name": project_name,
            "mode": "research-private",
            "allow_public_remotes": False,
            "allowed_remotes": [remote_url] if remote_url else [],
            "remote_workspace": remote_workspace,
            "max_file_mb": 10,
            "forbidden_exts": [
                ".h5ad", ".h5", ".rds", ".rdata", ".pkl", ".pickle", ".loom",
                ".fastq", ".bam", ".cram", ".feather", ".parquet", ".mtx",
                ".sqlite", ".db", ".zip", ".tar", ".tgz",
                ".pem", ".key", ".p12", ".pfx", ".secret",
            ],
            "forbidden_suffixes": [
                ".fastq.gz", ".fq.gz", ".tsv.gz", ".csv.gz", ".mtx.gz", ".tar.gz",
            ],
        }
    return {
        "schema_version": 1,
        "project_name": project_name,
        "mode": "software-general",
        "allow_public_remotes": True,
        "allowed_remotes": [remote_url] if remote_url else [],
        "remote_workspace": remote_workspace,
        "max_file_mb": 25,
        "forbidden_exts": [".sqlite", ".db", ".pem", ".key", ".p12", ".pfx", ".secret"],
        "forbidden_suffixes": [],
    }


def write_managed_file(path: Path, content: str, force: bool, dry_run: bool, executable: bool = False) -> str:
    if path.exists() and not force:
        return f"SKIP (exists): {path.name}"
    if dry_run:
        return f"DRY-RUN write: {path}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if executable:
        mode = path.stat().st_mode
        path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return f"WROTE: {path}"


def merge_gitignore(target: Path, entries: list[str], dry_run: bool) -> str:
    gi = target / ".gitignore"
    existing_lines = gi.read_text(encoding="utf-8", errors="replace").splitlines() if gi.is_file() else []
    existing_set = {ln.strip() for ln in existing_lines}
    missing = [e for e in entries if e.strip() not in existing_set]
    if not missing:
        return f"SKIP (.gitignore already complete): {gi}"
    if dry_run:
        return f"DRY-RUN append {len(missing)} rules to {gi}"
    prefix = "\n" if existing_lines and existing_lines[-1].strip() != "" else ""
    with gi.open("a", encoding="utf-8") as fh:
        fh.write(prefix + "\n".join(missing) + "\n")
    return f"UPDATED (.gitignore +{len(missing)} rules): {gi}"


def normalize_github_url(repo_spec: str, use_ssh: bool = False) -> tuple[str, str]:
    """Convert `owner/repo` or full GitHub URL into (clone_url, default_folder_name)."""
    spec = repo_spec.strip()
    if GITHUB_SLUG_RE.match(spec):
        folder = spec.split("/", 1)[1]
        url = f"git@github.com:{spec}.git" if use_ssh else f"https://github.com/{spec}.git"
        return url, folder
    clean = spec.rstrip("/")
    folder = clean.rsplit("/", 1)[-1]
    if folder.endswith(".git"):
        folder = folder[:-4]
    return spec, folder or "project"


def initialize_project(
    target: Path,
    mode: str | None = None,
    project_name: str = "",
    remote_url: str = "",
    remote_workspace: str = "",
    init_git: bool = False,
    force: bool = False,
    dry_run: bool = False,
    extras: set[str] | None = None,
) -> int:
    target = target.expanduser().resolve()
    extras = extras or set()

    if not target.exists():
        if dry_run:
            print(f"DRY-RUN mkdir: {target}")
        else:
            target.mkdir(parents=True, exist_ok=True)

    profile: RepoProfile = scan_repository(target, project_name=project_name)
    resolved_mode = mode or profile.suggested_mode
    resolved_name = project_name.strip() or profile.project_name
    resolved_remote = remote_url.strip() or profile.remote_url
    resolved_ws = remote_workspace.strip()

    if init_git and not (target / ".git").exists():
        if dry_run:
            print(f"DRY-RUN git init in {target}")
        else:
            subprocess.run(["git", "init"], cwd=target, check=True)
            print(f"INIT GIT: {target}")

    cfg = build_config(resolved_name, resolved_mode, resolved_remote, resolved_ws)

    plan: list[tuple[Path, str, bool]] = [
        (target / ".project_memory.json", json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", False),
        (target / "AGENTS.md", render_agents_md(resolved_name, resolved_mode, resolved_remote, resolved_ws, profile), False),
        (target / "docs/PROJECT_MAP.md", render_project_map(resolved_name, resolved_mode, resolved_ws, profile), False),
        (target / "docs/handoff/CURRENT.md", render_current_md(resolved_name, profile), False),
        (target / "docs/handoff/TASKS.md", render_tasks_md(resolved_name), False),
        (target / "docs/handoff/MILESTONES.md", render_milestones_md(resolved_name), False),
        (target / "docs/decisions/ADR-0001-project-memory-charter.md", render_initial_adr(resolved_name, resolved_mode), False),
        (target / "docs/specs/README.md", render_specs_readme(), False),
        (target / ".agents/skills/session-handoff/SKILL.md", render_local_skill(resolved_name), False),
        (target / "scripts/work_start.py", WORK_START_PY, True),
        (target / "scripts/work_handoff.py", WORK_HANDOFF_PY, True),
        (target / "scripts/sync_index.py", SYNC_INDEX_PY, True),
        (target / "scripts/new_adr.py", NEW_ADR_PY, True),
        (target / "scripts/hooks/pre-commit", PRE_COMMIT_HOOK, True),
    ]

    if resolved_mode == "research-private":
        plan.append((target / "docs/manifests/REMOTE_DATA.tsv", render_remote_data_manifest(), False))

    if "claude" in extras or "all" in extras:
        plan.append((target / "CLAUDE.md", render_claude_bridge(resolved_name), False))
    if "cursor" in extras or "all" in extras:
        plan.append((target / ".cursor/rules/project-memory.mdc", render_cursor_rule(resolved_name), False))
    if ("ci" in extras or "all" in extras) and resolved_mode == "software-general":
        plan.append((target / ".github/workflows/pmos-check.yml", render_ci_workflow(), False))

    print(f"=== Project Memory OS Bootstrap ({resolved_mode}) -> {target} ===")
    if profile.stacks:
        print(f"  Detected stack: {', '.join(profile.stacks)}")
    for path, content, is_exec in plan:
        print(" ", write_managed_file(path, content, force=force, dry_run=dry_run, executable=is_exec))

    print(" ", merge_gitignore(target, gitignore_entries(resolved_mode), dry_run=dry_run))

    if not dry_run:
        if (target / ".git").exists():
            subprocess.run(["git", "config", "core.hooksPath", "scripts/hooks"], cwd=target, check=False)
            print("  CONFIGURED: git core.hooksPath = scripts/hooks")
            if remote_url.strip():
                has_origin = subprocess.run(
                    ["git", "remote", "get-url", "origin"],
                    cwd=target,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                if has_origin.returncode != 0:
                    subprocess.run(["git", "remote", "add", "origin", remote_url.strip()], cwd=target, check=False)
                    print(f"  CONFIGURED: git remote origin = {remote_url.strip()}")

        sync_py = target / "scripts/sync_index.py"
        if sync_py.is_file():
            import sys
            res = subprocess.run([sys.executable, str(sync_py)], cwd=target, text=True, capture_output=True, check=False)
            if res.stdout.strip():
                print(" ", res.stdout.strip())
            if res.returncode != 0 and res.stderr.strip():
                print("  [WARN]", res.stderr.strip())

    print("\n[DONE] Next steps:")
    print(f"  1. Review {target / 'AGENTS.md'} and {target / 'docs/PROJECT_MAP.md'}")
    print(f"  2. Run: pmos start --offline   (or: pmos doctor)")
    return 0


def bootstrap_from_github(
    repo_spec: str,
    dest: Path | None = None,
    mode: str | None = None,
    use_ssh: bool = False,
    extras: set[str] | None = None,
    force: bool = False,
) -> int:
    clone_url, folder = normalize_github_url(repo_spec, use_ssh=use_ssh)
    target = (dest.expanduser().resolve() if dest else (Path.cwd() / folder).resolve())

    if target.exists() and (target / ".git").exists():
        print(f"=== Existing clone found at {target}; skipping git clone ===")
    elif target.exists() and any(target.iterdir()):
        print(f"[ERROR] Destination directory already exists and is not empty: {target}")
        return 1
    else:
        print(f"=== Cloning {clone_url} -> {target} ===")
        proc = subprocess.run(["git", "clone", clone_url, str(target)], check=False)
        if proc.returncode != 0:
            print(f"[ERROR] git clone failed with exit code {proc.returncode}.")
            return proc.returncode

    # Default GitHub repos to software-general + cross-agent bridges unless overridden
    resolved_extras = set(extras or set())
    if not resolved_extras:
        resolved_extras = {"claude", "cursor"}
    return initialize_project(
        target=target,
        mode=mode or "software-general",
        remote_url=clone_url,
        init_git=False,
        force=force,
        dry_run=False,
        extras=resolved_extras,
    )
