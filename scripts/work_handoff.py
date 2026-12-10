#!/usr/bin/env python3
"""End-of-session / handoff entrypoint (Project Memory OS).

Default mode is a read-only preview. Explicit whitelist staging (`--commit --files ...`)
is strictly separated from remote push (`--push`), and enforces `.project_memory.json`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SSH_FAST_CMD = "ssh -o BatchMode=yes -o ConnectTimeout=8"
MAX_CURRENT_LINES = 180

FORBIDDEN_BASENAMES = {".env", "auth.json", "id_rsa", "id_ed25519", "id_ecdsa"}
FORBIDDEN_PATH_PARTS = {"archive", ".claude", ".codex", ".gemini", ".venv", "venv", "__pycache__"}
SECRET_PATTERNS = [
    re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(rb"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(rb"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(rb"\bsk-(?:proj-|live-|ant-)?[A-Za-z0-9_-]{24,}\b"),
    re.compile(rb"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
]


def run_cmd(cmd: list[str], cwd: Path, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    return subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True, check=False)


def load_config(repo_root: Path) -> dict:
    cfg_path = repo_root / ".project_memory.json"
    if cfg_path.is_file():
        return json.loads(cfg_path.read_text(encoding="utf-8"))
    return {
        "mode": "software-general",
        "allow_public_remotes": True,
        "allowed_remotes": [],
        "max_file_mb": 25,
        "forbidden_exts": [".sqlite", ".db", ".pem", ".key", ".p12", ".pfx", ".secret"],
        "forbidden_suffixes": [],
    }


def fmt_size(num_bytes: int) -> str:
    if num_bytes >= 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.2f} MB"
    if num_bytes >= 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes} B"


def remote_allowed(url: str, cfg: dict, extra_allow: str = "") -> tuple[bool, str]:
    if not url:
        return False, "no remote configured"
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
            return False, "private mode blocks public/HTTP(S) remotes"
        return True, "private SSH/local remote"
    if url in allowed:
        return True, "matches allowlist"
    return False, f"remote not in allowed_remotes ({sorted(allowed)})"


def validate_files(repo_root: Path, rel_paths: list[str], cfg: dict) -> tuple[list[str], int]:
    errors: list[str] = []
    total_bytes = 0
    max_bytes = int(float(cfg.get("max_file_mb", 10)) * 1024 * 1024)
    forb_exts = {e.lower() for e in cfg.get("forbidden_exts", [])}
    forb_sufs = tuple(s.lower() for s in cfg.get("forbidden_suffixes", []))

    for rel in rel_paths:
        p = Path(rel)
        low_name = p.name.lower()
        low_rel = rel.lower()
        if any(part in FORBIDDEN_PATH_PARTS for part in p.parts):
            errors.append(f"Forbidden directory: {rel}")
        if low_name in FORBIDDEN_BASENAMES or low_name.startswith(".env."):
            errors.append(f"Forbidden credential filename: {rel}")
        if p.suffix.lower() in forb_exts or any(low_rel.endswith(s) for s in forb_sufs):
            errors.append(f"Forbidden extension: {rel}")

        full = repo_root / rel
        if not full.exists():
            tracked = run_cmd(["git", "ls-files", "--error-unmatch", "--", rel], cwd=repo_root)
            if tracked.returncode != 0:
                errors.append(f"File does not exist and is not tracked: {rel}")
            continue
        if full.is_dir():
            errors.append(f"Pass explicit file paths, not directories: {rel}")
            continue

        size = full.stat().st_size
        total_bytes += size
        if size > max_bytes:
            errors.append(f"Exceeds {cfg.get('max_file_mb', 10)} MB limit ({fmt_size(size)}): {rel}")
        elif size <= 2 * 1024 * 1024 and p.suffix.lower() not in {".pdf", ".png", ".jpg", ".jpeg"}:
            blob = full.read_bytes()
            if b"\x00" not in blob[:4096]:
                for pat in SECRET_PATTERNS:
                    if pat.search(blob):
                        errors.append(f"Potential secret detected inside: {rel}")
                        break
    return errors, total_bytes


def main() -> int:
    parser = argparse.ArgumentParser(description="Preview, commit (whitelist), and push a session handoff.")
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--files", nargs="*", default=[], help="Explicit whitelist of files to stage.")
    parser.add_argument("--commit", action="store_true", help="Commit --files whitelist locally.")
    parser.add_argument("-m", "--message", default="", help="Commit message (required with --commit).")
    parser.add_argument("--push", action="store_true", help="Push current branch to authorized remote.")
    parser.add_argument("--allow-remote", default="", help="Temporary extra allowlisted remote URL.")
    args = parser.parse_args()

    top = run_cmd(["git", "rev-parse", "--show-toplevel"], cwd=Path(args.repo).resolve())
    if top.returncode != 0:
        print("[ERROR] Not inside a Git repository.")
        return 1
    repo_root = Path(top.stdout.strip()).resolve()
    cfg = load_config(repo_root)

    branch = run_cmd(["git", "symbolic-ref", "--short", "HEAD"], cwd=repo_root).stdout.strip()
    if not branch:
        print("[BLOCKED] Detached HEAD; refuse handoff commit/push.")
        return 1
    head_sha = run_cmd(["git", "rev-parse", "--short", "HEAD"], cwd=repo_root).stdout.strip() or "(no commits)"
    remote_url = run_cmd(["git", "remote", "get-url", args.remote], cwd=repo_root).stdout.strip()

    print("=== Session Handoff (Project Memory OS) ===")
    print(f"Time   : {datetime.now().astimezone().isoformat(timespec='seconds')}")
    print(f"Host   : {socket.gethostname()}")
    print(f"Branch : {branch} @ {head_sha}")
    print(f"Remote : {args.remote} -> {remote_url or '(none)'}")

    # Check CURRENT.md length
    cur_md = repo_root / "docs/handoff/CURRENT.md"
    if cur_md.is_file():
        n_lines = len(cur_md.read_text(encoding="utf-8", errors="replace").splitlines())
        if n_lines > MAX_CURRENT_LINES:
            print(f"[WARN] docs/handoff/CURRENT.md has {n_lines} lines (recommended <= {MAX_CURRENT_LINES}).")

    # Run sync_index.py pre-flight
    sync_py = repo_root / "scripts/sync_index.py"
    if sync_py.is_file():
        sync_res = run_cmd([sys.executable, str(sync_py)], cwd=repo_root)
        if sync_res.returncode != 0:
            print("[BLOCKED] scripts/sync_index.py failed:")
            print(sync_res.stdout.strip())
            print(sync_res.stderr.strip())
            return 2

    porcelain = [ln for ln in run_cmd(["git", "status", "--porcelain=v1"], cwd=repo_root).stdout.splitlines() if ln.strip()]
    print(f"\nWorking tree: {'CLEAN' if not porcelain else f'{len(porcelain)} item(s)'}")
    for ln in porcelain[:30]:
        print(f"  {ln}")
    if len(porcelain) > 30:
        print(f"  ... ({len(porcelain) - 30} more)")

    whitelist: list[str] = []
    for raw in args.files:
        p = Path(raw)
        if p.is_absolute():
            rel = p.resolve().relative_to(repo_root).as_posix()
        else:
            rel = Path(raw).as_posix()
            while rel.startswith("./"):
                rel = rel[2:]
        if rel not in whitelist:
            whitelist.append(rel)

    if whitelist:
        errs, total_b = validate_files(repo_root, whitelist, cfg)
        print(f"\nWhitelist ({len(whitelist)} files, {fmt_size(total_b)}):")
        if errs:
            print("[BLOCKED] Validation failed:")
            for e in errs:
                print(f"  - {e}")
            return 2

    if not args.commit and not args.push:
        print("\n[PREVIEW_OK] Read-only preview. Use --commit -m '...' --files ... to commit, and --push to push.")
        return 0

    if args.commit:
        if not whitelist:
            print("[BLOCKED] --commit requires explicit --files whitelist.")
            return 2
        if not args.message.strip():
            print("[BLOCKED] --commit requires a non-empty -m message.")
            return 2

        existing_staged = [ln.strip() for ln in run_cmd(["git", "diff", "--cached", "--name-only"], cwd=repo_root).stdout.splitlines() if ln.strip()]
        unrelated = [f for f in existing_staged if f not in set(whitelist)]
        if unrelated:
            print(f"[BLOCKED] Unrelated pre-staged files found: {unrelated}")
            return 3

        add_p = run_cmd(["git", "add", "--", *whitelist], cwd=repo_root)
        if add_p.returncode != 0:
            print(f"[ERROR] git add failed: {add_p.stderr.strip()}")
            return 4

        if run_cmd(["git", "diff", "--cached", "--quiet"], cwd=repo_root).returncode != 0:
            extra_env = {"PMOS_ALLOW_REMOTE": args.allow_remote.strip()} if args.allow_remote.strip() else None
            c_proc = run_cmd(["git", "commit", "-m", args.message.strip()], cwd=repo_root, extra_env=extra_env)
            if c_proc.returncode != 0:
                print("[ERROR] Commit blocked or failed:")
                print(c_proc.stdout.strip())
                print(c_proc.stderr.strip())
                return 5
            new_sha = run_cmd(["git", "rev-parse", "--short", "HEAD"], cwd=repo_root).stdout.strip()
            print(f"[OK] Committed locally: {branch}@{new_sha}")
        else:
            print("[WARN] No staged delta relative to HEAD; skipped empty commit.")

    if not args.push:
        print("[LOCAL_ONLY] Local commit ready. Run with --push when ready to sync remote.")
        return 0

    ok_rem, rem_msg = remote_allowed(remote_url, cfg, args.allow_remote)
    if not ok_rem:
        print(f"[BLOCKED] Push denied: {rem_msg}")
        return 7

    p_proc = run_cmd(["git", "push", args.remote, branch], cwd=repo_root, extra_env={"GIT_SSH_COMMAND": SSH_FAST_CMD})
    if p_proc.returncode != 0:
        print(f"[FAILED] Push failed:\n{p_proc.stderr.strip()}")
        return 8

    final_sha = run_cmd(["git", "rev-parse", "--short", "HEAD"], cwd=repo_root).stdout.strip()
    print(f"[HANDOFF_SYNCED_OK] Pushed {branch}@{final_sha} -> {remote_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
