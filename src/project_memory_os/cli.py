"""Bilingual CLI (`pmos`) for Project Memory OS."""

from __future__ import annotations

import argparse
import json
import shlex
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from . import __version__
from .agent_setup import run_setup
from .doctor import run_doctor
from .scaffolder import bootstrap_from_github, initialize_project


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for cand in (cur, *cur.parents):
        if (cand / ".project_memory.json").is_file() or (cand / ".git").exists():
            return cand
    return cur


def prompt_choice(question: str, options: list[tuple[str, str]], default_idx: int = 0) -> str:
    print(f"\n{question}")
    for i, (val, desc) in enumerate(options, 1):
        mark = " (default)" if (i - 1) == default_idx else ""
        print(f"  [{i}] {val} — {desc}{mark}")
    while True:
        raw = input(f"Select [1-{len(options)}] (Enter = {default_idx + 1}): ").strip()
        if not raw:
            return options[default_idx][0]
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1][0]
        print("  Invalid choice, please enter a number.")


def prompt_text(question: str, default: str = "") -> str:
    suffix = f" [default: {default}]" if default else " [Enter to skip]"
    raw = input(f"{question}{suffix}: ").strip()
    return raw or default


def parse_extras(raw: str) -> set[str]:
    if not raw.strip():
        return set()
    return {x.strip().lower() for x in raw.split(",") if x.strip()}


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.target).expanduser().resolve()
    interactive = not args.non_interactive and args.mode is None and sys.stdin.isatty()

    mode = args.mode
    project_name = args.project_name
    remote_url = args.remote_url
    remote_workspace = args.remote_workspace
    init_git = args.init_git
    extras = parse_extras(args.with_extras)

    if interactive:
        print(f"=== pmos init Interactive Wizard -> {target} ===")
        mode = prompt_choice(
            "1. Choose control-plane mode:",
            [
                ("software-general", "Software / Open-Source (GitHub allowed, 25 MB limit, zero secrets)"),
                ("research-private", "Private Research / Lab (10 MB limit, blocks public GitHub, remote data manifest)"),
            ],
            default_idx=0,
        )
        project_name = prompt_text("2. Project name", default=project_name or target.name)
        remote_url = prompt_text("3. Git remote URL (e.g. git@github.com:org/repo.git or srv:/data/repo.git)", default=remote_url)
        if mode == "research-private":
            remote_workspace = prompt_text("4. Remote compute workspace (e.g. hpc:/data/work/proj)", default=remote_workspace)
        else:
            ans_b = input("4. Generate CLAUDE.md + Cursor rules + GitHub CI bridges? [Y/n]: ").strip().lower()
            if ans_b in ("", "y", "yes"):
                extras.update({"claude", "cursor", "ci"})
        if not (target / ".git").exists() and not init_git:
            ans = input("5. Target is not a Git repo yet. Run `git init`? [Y/n]: ").strip().lower()
            init_git = ans in ("", "y", "yes")

    return initialize_project(
        target=target,
        mode=mode,
        project_name=project_name,
        remote_url=remote_url,
        remote_workspace=remote_workspace,
        init_git=init_git,
        force=args.force,
        dry_run=args.dry_run,
        extras=extras,
    )


def cmd_bootstrap(args: argparse.Namespace) -> int:
    dest = Path(args.dest) if args.dest else None
    extras = parse_extras(args.with_extras)
    return bootstrap_from_github(
        repo_spec=args.repo_spec,
        dest=dest,
        mode=args.mode,
        use_ssh=args.ssh,
        extras=extras,
        force=args.force,
    )


def cmd_setup(args: argparse.Namespace) -> int:
    return run_setup(agents=args.agents, dry_run=args.dry_run, uninstall=args.uninstall)


def cmd_start(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.repo))
    script = root / "scripts" / "work_start.py"
    if not script.is_file():
        print(f"[ERROR] {script} not found. Run `pmos init` inside this project first.")
        return 1
    cmd = [sys.executable, str(script), "--repo", str(root)]
    if args.offline:
        cmd.append("--offline")
    if args.no_pull:
        cmd.append("--no-pull")
    if args.allow_remote:
        cmd += ["--allow-remote", args.allow_remote]
    return subprocess.run(cmd, cwd=root, check=False).returncode


def cmd_handoff(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.repo))
    script = root / "scripts" / "work_handoff.py"
    if not script.is_file():
        print(f"[ERROR] {script} not found. Run `pmos init` (or `pmos init --force`) first.")
        return 1
    cmd = [sys.executable, str(script), "--repo", str(root), "--remote", args.remote]
    if args.files:
        cmd += ["--files", *args.files]
    if args.commit:
        cmd.append("--commit")
    if args.message:
        cmd += ["-m", args.message]
    if args.push:
        cmd.append("--push")
    if args.allow_remote:
        cmd += ["--allow-remote", args.allow_remote]
    return subprocess.run(cmd, cwd=root, check=False).returncode


def cmd_check(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.repo))
    script = root / "scripts" / "sync_index.py"
    if not script.is_file():
        print(f"[ERROR] {script} not found. Run `pmos init` first.")
        return 1
    return subprocess.run([sys.executable, str(script)], cwd=root, check=False).returncode


def cmd_doctor(args: argparse.Namespace) -> int:
    target = args.target if getattr(args, "target", None) else args.repo
    return run_doctor(find_repo_root(Path(target)))


def cmd_adr(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.repo))
    script = root / "scripts" / "new_adr.py"
    if not script.is_file():
        print(f"[ERROR] {script} not found. Run `pmos init` first.")
        return 1
    cmd = [sys.executable, str(script), "--title", args.title, "--status", args.status]
    if args.context:
        cmd += ["--context", args.context]
    if args.rejected:
        cmd += ["--rejected", args.rejected]
    if args.decision:
        cmd += ["--decision", args.decision]
    if args.evidence:
        cmd += ["--evidence", args.evidence]
    return subprocess.run(cmd, cwd=root, check=False).returncode


def cmd_archive(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.repo))
    date_tag = datetime.now().astimezone().strftime("%Y%m%d")
    slug = "".join(ch if (ch.isalnum() or ch in "-_") else "_" for ch in args.label.strip()).strip("_") or "legacy"
    dest_dir = root / "archive" / f"pre_{slug}_{date_tag}"
    dest_dir.mkdir(parents=True, exist_ok=True)

    moved: list[str] = []
    for raw in args.paths:
        src = Path(raw)
        if not src.is_absolute():
            src = (Path.cwd() / src).resolve()
        if not src.exists():
            print(f"[WARN] Skipping missing path: {raw}")
            continue
        dst = dest_dir / src.name
        if dst.exists():
            stamp = datetime.now().strftime("%H%M%S")
            dst = dest_dir / f"{src.stem}_{stamp}{src.suffix}"
        shutil.move(str(src), str(dst))
        moved.append(f"{src} -> {dst.relative_to(root)}")
        print(f"MOVED: {src.name} -> {dst.relative_to(root)}")

    readme = dest_dir / "README.txt"
    note_lines = [
        f"Archived at: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"Label: {args.label}",
        f"Reason: {args.reason or 'Superseded by newer version'}",
        "Items:",
        *[f"  - {m}" for m in moved],
        "",
    ]
    with readme.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(note_lines))

    sync_py = root / "scripts" / "sync_index.py"
    if sync_py.is_file():
        return subprocess.run([sys.executable, str(sync_py)], cwd=root, check=False).returncode
    return 0


def cmd_bare(args: argparse.Namespace) -> int:
    if ":" not in args.ssh_target:
        print("[ERROR] Format: <ssh_alias:/remote/path/repo.git>, e.g. hpc-server:/srv/git/myproj.git")
        return 1
    host, bare_path = args.ssh_target.split(":", 1)
    work_dir = args.work_dir.strip()

    remote_cmds = [
        f"mkdir -p {shlex.quote(bare_path)}",
        f"chmod 700 {shlex.quote(bare_path)}",
        f"git init --bare {shlex.quote(bare_path)}",
    ]
    if work_dir:
        hook_body = (
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            f"WORK_DIR={shlex.quote(work_dir)}\n"
            'if [ ! -d "$WORK_DIR/.git" ]; then\n'
            '  echo "[post-receive] Workspace not cloned yet at $WORK_DIR; skipping."\n'
            "  exit 0\n"
            "fi\n"
            'if [ -n "$(git -C "$WORK_DIR" status --porcelain)" ]; then\n'
            '  echo "[post-receive] WARNING: $WORK_DIR is dirty; skipping auto fast-forward."\n'
            "  exit 0\n"
            "fi\n"
            'git -C "$WORK_DIR" fetch origin\n'
            'git -C "$WORK_DIR" merge --ff-only FETCH_HEAD\n'
            'echo "[post-receive] Fast-forwarded $WORK_DIR cleanly."\n'
        )
        remote_cmds.append(
            f"cat > {shlex.quote(bare_path + '/hooks/post-receive')} << 'PMOS_HOOK'\n"
            f"{hook_body}PMOS_HOOK"
        )
        remote_cmds.append(f"chmod +x {shlex.quote(bare_path + '/hooks/post-receive')}")

    script = " && ".join(remote_cmds[:3])
    if work_dir:
        script += "\n" + "\n".join(remote_cmds[3:])

    print(f"=== Private Bare Repo Setup ({host}:{bare_path}) ===")
    if not args.run:
        print("Preview mode (pass --run to execute via SSH):\n")
        print(f"ssh {shlex.quote(host)} bash -s << 'EOF'\n{script}\nEOF")
        return 0

    proc = subprocess.run(["ssh", host, "bash", "-s"], input=script + "\n", text=True, check=False)
    if proc.returncode == 0:
        print(f"\n[OK] Private bare hub ready: {host}:{bare_path}")
        print(f"Next: pmos init --mode research-private --init-git --remote-url {host}:{bare_path}")
    return proc.returncode


def cmd_status(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.repo))
    cfg_path = root / ".project_memory.json"
    print(f"=== pmos status -> {root} ===")
    if not cfg_path.is_file():
        print("  [NOT INITIALIZED] Run `pmos init` to install Project Memory OS here.")
        return 0
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    print(f"  Project   : {cfg.get('project_name')}")
    print(f"  Mode      : {cfg.get('mode')} (max_file_mb={cfg.get('max_file_mb')}, allow_public={cfg.get('allow_public_remotes')})")
    print(f"  Allowed   : {cfg.get('allowed_remotes') or '(default policy)'}")
    print(f"  Workspace : {cfg.get('remote_workspace') or '(unset)'}")
    hooks = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=root, text=True, capture_output=True, check=False).stdout.strip()
    print(f"  Git Hooks : {hooks or '(unset! run: git config core.hooksPath scripts/hooks)'}")
    return 0


HELP_BANNER = f"""
========================================================================
  pmos v{__version__} — Project Memory OS (Git-Backed Agent Control Plane)
========================================================================

Core Commands:
  pmos setup                      Auto-install Agent Skill into Claude/Codex/Gemini/Cursor (~/.agents)
  pmos init [DIR]                 Smart-scan & initialize project memory (interactive or --mode flags)
  pmos bootstrap <owner/repo>     Clone a GitHub repo and auto-configure its entire PMOS control plane
  pmos start [--offline]          Session start: verify policy, ff-only pull, show CURRENT + TASKS (+ Beads)
  pmos handoff [--commit --push]  Session wrap-up: safe preview, explicit whitelist commit, remote push
  pmos doctor                     10-point health, security, broken-link, size & OSS-ecosystem audit
  pmos adr "<title>"              Record a numbered Architecture/Analysis Decision Record (ADR)
  pmos archive <label> <paths..>  Move superseded files to Git-ignored archive/ & re-check links
  pmos check                      Refresh docs/decisions/INDEX.md & verify 0 broken Markdown links
  pmos bare <host:/path.git>      Create private chmod-700 SSH bare hub + clean auto-sync hook
  pmos status                     Quick read-only control-plane summary

Quick Examples:
  pmos setup                                               # Enable AI skill across installed agents
  pmos bootstrap IKK1998/my-app --with claude,cursor,ci    # Clone GitHub repo & auto-init control plane
  pmos init . -m research-private --init-git               # Private research/lab repo (10 MB, no public push)
  pmos init . -m software-general --with all --init-git    # Software repo + Claude/Cursor/CI bridges
  pmos adr "Use pseudobulk DE over cell-level Wilcoxon"    # Record rationale so nobody repeats dead ends

Run `pmos <command> -h` for detailed options.
========================================================================
""".strip()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pmos", add_help=False)
    p.add_argument("-h", "--help", action="store_true")
    p.add_argument("-V", "--version", action="version", version=f"pmos {__version__}")
    sub = p.add_subparsers(dest="command")

    # help
    p_help = sub.add_parser("help", help="Show command cheat sheet")
    p_help.set_defaults(func=lambda _a: (print(HELP_BANNER), 0)[1])

    # setup
    p_setup = sub.add_parser("setup", help="Auto-install SKILL.md into detected AI coding agents")
    p_setup.add_argument("--agents", default="auto", help="auto (default), all, or comma-separated: universal,gemini,claude,codex")
    p_setup.add_argument("--dry-run", action="store_true", help="Preview without writing")
    p_setup.add_argument("--uninstall", action="store_true", help="Remove installed skill directories")
    p_setup.set_defaults(func=cmd_setup)

    # init
    p_init = sub.add_parser("init", help="Smart-scan & initialize Project Memory OS in any directory")
    p_init.add_argument("target", nargs="?", default=".", help="Target directory (default: .)")
    p_init.add_argument("-m", "--mode", choices=["software-general", "research-private"], default=None)
    p_init.add_argument("-n", "--project-name", default="")
    p_init.add_argument("-r", "--remote-url", default="")
    p_init.add_argument("-w", "--remote-workspace", default="")
    p_init.add_argument("--with", dest="with_extras", default="", help="Optional bridges: claude,cursor,ci,all")
    p_init.add_argument("--init-git", action="store_true")
    p_init.add_argument("--force", action="store_true")
    p_init.add_argument("--dry-run", action="store_true")
    p_init.add_argument("-y", "--non-interactive", action="store_true")
    p_init.set_defaults(func=cmd_init)

    # bootstrap (from GitHub)
    p_boot = sub.add_parser("bootstrap", help="Clone a GitHub repo (owner/repo or URL) and auto-configure PMOS")
    p_boot.add_argument("repo_spec", help="GitHub owner/repo or clone URL")
    p_boot.add_argument("--dest", default="", help="Optional destination directory")
    p_boot.add_argument("-m", "--mode", choices=["software-general", "research-private"], default=None)
    p_boot.add_argument("--ssh", action="store_true", help="Clone via git@github.com SSH instead of HTTPS")
    p_boot.add_argument("--with", dest="with_extras", default="", help="Optional bridges: claude,cursor,ci,all (default: claude,cursor)")
    p_boot.add_argument("--force", action="store_true")
    p_boot.set_defaults(func=cmd_bootstrap)

    # start
    p_start = sub.add_parser("start", help="Session start: check policy, ff-only sync, preview CURRENT & TASKS")
    p_start.add_argument("--repo", default=".")
    p_start.add_argument("--offline", action="store_true")
    p_start.add_argument("--no-pull", action="store_true")
    p_start.add_argument("--allow-remote", default="")
    p_start.set_defaults(func=cmd_start)

    # handoff
    p_ho = sub.add_parser("handoff", help="Session wrap-up: safe preview, whitelist commit, and optional push")
    p_ho.add_argument("--repo", default=".")
    p_ho.add_argument("--remote", default="origin")
    p_ho.add_argument("--files", nargs="*", default=[])
    p_ho.add_argument("--commit", action="store_true")
    p_ho.add_argument("-m", "--message", default="")
    p_ho.add_argument("--push", action="store_true")
    p_ho.add_argument("--allow-remote", default="")
    p_ho.set_defaults(func=cmd_handoff)

    # doctor
    p_doc = sub.add_parser("doctor", help="Run full control-plane health, security, and OSS-integration audit")
    p_doc.add_argument("target", nargs="?", default="", help="Optional target directory")
    p_doc.add_argument("--repo", default=".")
    p_doc.set_defaults(func=cmd_doctor)

    # check
    p_chk = sub.add_parser("check", help="Rebuild ADR index & verify 0 broken Markdown links")
    p_chk.add_argument("--repo", default=".")
    p_chk.set_defaults(func=cmd_check)

    # adr
    p_adr = sub.add_parser("adr", help="Create a numbered ADR in docs/decisions/ and refresh INDEX.md")
    p_adr.add_argument("title")
    p_adr.add_argument("--status", default="Accepted", choices=["Proposed", "Accepted", "Superseded", "Deprecated"])
    p_adr.add_argument("--context", default="")
    p_adr.add_argument("--rejected", default="")
    p_adr.add_argument("--decision", default="")
    p_adr.add_argument("--evidence", default="")
    p_adr.add_argument("--repo", default=".")
    p_adr.set_defaults(func=cmd_adr)

    # archive
    p_arc = sub.add_parser("archive", help="Safely archive superseded files to Git-ignored archive/ folder")
    p_arc.add_argument("label")
    p_arc.add_argument("paths", nargs="+")
    p_arc.add_argument("--reason", default="")
    p_arc.add_argument("--repo", default=".")
    p_arc.set_defaults(func=cmd_archive)

    # bare
    p_bare = sub.add_parser("bare", help="Generate/run chmod-700 private SSH bare repo + clean post-receive hook")
    p_bare.add_argument("ssh_target")
    p_bare.add_argument("--work-dir", default="")
    p_bare.add_argument("--run", action="store_true")
    p_bare.set_defaults(func=cmd_bare)

    # status
    p_st = sub.add_parser("status", help="Quick read-only control-plane summary")
    p_st.add_argument("--repo", default=".")
    p_st.set_defaults(func=cmd_status)

    return p


def main(argv: list[str] | None = None) -> int:
    raw_argv = sys.argv[1:] if argv is None else argv
    if not raw_argv or raw_argv[0] in ("-h", "--help"):
        print(HELP_BANNER)
        return 0
    parser = build_parser()
    args = parser.parse_args(raw_argv)
    if not getattr(args, "command", None) or getattr(args, "help", False):
        print(HELP_BANNER)
        return 0
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
