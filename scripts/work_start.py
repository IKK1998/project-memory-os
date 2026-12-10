#!/usr/bin/env python3
"""Start-of-session / receive-handoff entrypoint (Project Memory OS).

Read-only inspection first; only runs `git pull --ff-only` when the working tree
is clean, remote passes policy allowlist (if private), and branch is behind.
Automatically surfaces Beads (`bd ready`) and DVC status when present.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SSH_FAST_CMD = "ssh -o BatchMode=yes -o ConnectTimeout=8"


def run_cmd(cmd: list[str], cwd: Path, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    return subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True, check=False)


def load_config(repo_root: Path) -> dict:
    cfg_path = repo_root / ".project_memory.json"
    if cfg_path.is_file():
        return json.loads(cfg_path.read_text(encoding="utf-8"))
    return {"mode": "software-general", "allow_public_remotes": True, "allowed_remotes": []}


def detect_tool(name: str) -> tuple[str | None, str]:
    path = shutil.which(name)
    if not path:
        return None, "missing"
    flag = "-V" if name == "ssh" else "--version"
    ver = subprocess.run([path, flag], text=True, capture_output=True, check=False)
    lines = (ver.stdout or ver.stderr).strip().splitlines()
    return path, lines[0] if lines else "available"


def remote_allowed(url: str, cfg: dict, extra_allow: str = "") -> tuple[bool, str]:
    if not url:
        return True, "no remote configured"
    if cfg.get("allow_public_remotes", True):
        return True, "public/general remotes permitted"
    allowed = set(cfg.get("allowed_remotes", []))
    if extra_allow:
        allowed.add(extra_allow)
    env_allow = os.environ.get("PMOS_ALLOW_REMOTE", "").strip()
    if env_allow:
        allowed.add(env_allow)
    if not allowed:
        low = url.lower()
        if any(h in low for h in ("github.com", "gitlab.com", "bitbucket.org", "gitee.com", "http://", "https://")):
            return False, "private mode blocks public/HTTP(S) remotes unless explicitly allowlisted"
        return True, "private SSH/local remote"
    if url in allowed:
        return True, "matches allowlist"
    return False, f"remote not in .project_memory.json allowed_remotes ({sorted(allowed)})"


def print_file_preview(path: Path, title: str, max_lines: int = 75) -> None:
    print(f"\n=== {title} ({path.name}) ===")
    if not path.is_file():
        print("  [WARN] File not found.")
        return
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in lines[:max_lines]:
        print(f"  {line}")
    if len(lines) > max_lines:
        print(f"  ... ({len(lines)} lines total; read full file for details)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Start work / receive handoff check.")
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--offline", action="store_true", help="Skip remote fetch.")
    parser.add_argument("--no-pull", action="store_true", help="Fetch only; do not ff-only pull.")
    parser.add_argument("--allow-remote", default="", help="Temporary extra allowlisted remote URL.")
    args = parser.parse_args()

    project_path = Path(args.repo).resolve()
    now_str = datetime.now().astimezone().isoformat(timespec="seconds")
    print("=== Session Start / Handoff Check (Project Memory OS) ===")
    print(f"Time : {now_str}")
    print(f"Host : {socket.gethostname()}")
    print(f"Path : {project_path}")

    print("\n=== Tooling ===")
    for tool in ("git", "python3", "ssh", "agy", "codex", "claude", "bd", "dvc"):
        p, info = detect_tool(tool)
        if p or tool in ("git", "python3"):
            tag = "[OK]" if p else "[--]"
            print(f"  {tag} {tool}: {info}")

    top = run_cmd(["git", "rev-parse", "--show-toplevel"], cwd=project_path)
    if top.returncode != 0:
        print("\n[ERROR] Not inside a Git repository.")
        return 1

    repo_root = Path(top.stdout.strip()).resolve()
    cfg = load_config(repo_root)
    branch = run_cmd(["git", "symbolic-ref", "--short", "HEAD"], cwd=repo_root).stdout.strip() or "(detached)"
    head_sha = run_cmd(["git", "rev-parse", "--short", "HEAD"], cwd=repo_root).stdout.strip() or "(no commits)"
    hooks_path = run_cmd(["git", "config", "--get", "core.hooksPath"], cwd=repo_root).stdout.strip() or "(default)"
    remote_url = run_cmd(["git", "remote", "get-url", args.remote], cwd=repo_root).stdout.strip()
    porcelain = [ln for ln in run_cmd(["git", "status", "--porcelain"], cwd=repo_root).stdout.splitlines() if ln.strip()]

    print("\n=== Git & Policy ===")
    print(f"  Project : {cfg.get('project_name', repo_root.name)} ({cfg.get('mode', 'unknown')})")
    print(f"  Branch  : {branch} @ {head_sha}")
    print(f"  Hooks   : {hooks_path}")
    print(f"  Remote  : {remote_url or '(none)'}")
    print(f"  Tree    : {'CLEAN' if not porcelain else f'DIRTY ({len(porcelain)} changes)'}")
    for ln in porcelain[:15]:
        print(f"    {ln}")
    if len(porcelain) > 15:
        print(f"    ... and {len(porcelain) - 15} more")

    ok_rem, rem_msg = remote_allowed(remote_url, cfg, args.allow_remote)
    if not ok_rem:
        print(f"\n[BLOCKED] Remote policy violation: {rem_msg}")
        return 2

    if not args.offline and remote_url and head_sha != "(no commits)":
        print(f"\n=== Remote Sync ({args.remote}/{branch}) ===")
        fetch = run_cmd(["git", "fetch", "--prune", args.remote], cwd=repo_root, extra_env={"GIT_SSH_COMMAND": SSH_FAST_CMD})
        if fetch.returncode != 0:
            print("  [WARN] Remote unreachable; continuing in offline mode (latest remote unverified).")
            if fetch.stderr.strip():
                print(f"  Detail: {fetch.stderr.strip().splitlines()[0]}")
        else:
            ref = f"{args.remote}/{branch}"
            rev = run_cmd(["git", "rev-list", "--left-right", "--count", f"HEAD...{ref}"], cwd=repo_root)
            if rev.returncode == 0 and rev.stdout.strip():
                ahead, behind = [int(x) for x in rev.stdout.strip().split()]
                print(f"  Ahead: {ahead} | Behind: {behind}")
                if behind > 0 and ahead == 0:
                    if porcelain:
                        print("  [STOP] Dirty working tree and behind remote; skipping auto-pull. Resolve locally first.")
                    elif args.no_pull:
                        print("  [INFO] --no-pull set; skipping fast-forward.")
                    else:
                        pull = run_cmd(["git", "pull", "--ff-only", args.remote, branch], cwd=repo_root, extra_env={"GIT_SSH_COMMAND": SSH_FAST_CMD})
                        if pull.returncode == 0:
                            new_sha = run_cmd(["git", "rev-parse", "--short", "HEAD"], cwd=repo_root).stdout.strip()
                            print(f"  [SYNCED] Fast-forwarded cleanly to {new_sha}")
                        else:
                            print(f"  [ERROR] Fast-forward failed: {pull.stderr.strip()}")
                elif behind > 0 and ahead > 0:
                    print("  [STOP] Branch diverged from remote; inspect and merge manually (no force push).")
                elif ahead > 0:
                    print("  [INFO] Local branch is ahead of remote (unpushed local commits).")
                else:
                    print("  [OK] Up to date with remote.")
            else:
                print(f"  [INFO] Remote branch {ref} does not exist yet (will be created on first push).")
    elif args.offline:
        print("\n=== Offline Mode: skipped remote fetch ===")

    print_file_preview(repo_root / "docs/handoff/CURRENT.md", "Handoff Snapshot", max_lines=75)
    print_file_preview(repo_root / "docs/handoff/TASKS.md", "Active Tasks", max_lines=40)

    # Optional OSS integrations: Beads (`bd ready`) & DVC pointer notice
    if (repo_root / ".beads").is_dir() and shutil.which("bd"):
        bd = run_cmd(["bd", "ready"], cwd=repo_root)
        if bd.returncode == 0 and bd.stdout.strip():
            print("\n=== Beads Ready Tasks (`bd ready`) ===")
            for ln in bd.stdout.splitlines()[:25]:
                print(f"  {ln}")
    if (repo_root / ".dvc").is_dir():
        dvc_files = list(repo_root.rglob("*.dvc"))
        print(f"\n=== DVC Data Pointers ===\n  Detected .dvc/ repo ({len(dvc_files)} tracked pointer file(s))")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
