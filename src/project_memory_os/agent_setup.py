"""Auto-install Project Memory OS Agent Skill into detected AI coding agents.

Supports the open Agent Skills (`SKILL.md`) progressive-disclosure standard across:
  - Universal (`~/.agents/skills/project-memory-os`)
  - Antigravity / Gemini CLI (`~/.gemini/config/skills/project-memory-os`)
  - Claude Code (`~/.claude/skills/project-memory-os`)
  - OpenAI Codex CLI (`~/.codex/skills/project-memory-os`)
"""

from __future__ import annotations

import shutil
from pathlib import Path

SKILL_NAME = "project-memory-os"

AGENT_TARGETS: dict[str, tuple[Path, Path]] = {
    # key -> (parent indicator dir to auto-detect, target skill dir)
    "universal": (Path.home(), Path.home() / ".agents" / "skills" / SKILL_NAME),
    "gemini": (Path.home() / ".gemini", Path.home() / ".gemini" / "config" / "skills" / SKILL_NAME),
    "claude": (Path.home() / ".claude", Path.home() / ".claude" / "skills" / SKILL_NAME),
    "codex": (Path.home() / ".codex", Path.home() / ".codex" / "skills" / SKILL_NAME),
}


def bundled_skill_text() -> str:
    pkg_skill = Path(__file__).resolve().parent / "skill_data" / "SKILL.md"
    if pkg_skill.is_file():
        return pkg_skill.read_text(encoding="utf-8")
    repo_skill = Path(__file__).resolve().parents[2] / "SKILL.md"
    if repo_skill.is_file():
        return repo_skill.read_text(encoding="utf-8")
    raise FileNotFoundError("Bundled SKILL.md not found in project_memory_os package.")


def resolve_targets(agents_arg: str) -> list[tuple[str, Path]]:
    spec = agents_arg.strip().lower()
    if spec == "all":
        return [(k, v[1]) for k, v in AGENT_TARGETS.items()]
    if spec in ("", "auto"):
        selected: list[tuple[str, Path]] = []
        for key, (detect_dir, dst) in AGENT_TARGETS.items():
            if key == "universal" or detect_dir.exists():
                selected.append((key, dst))
        return selected
    selected = []
    for raw in spec.split(","):
        key = raw.strip()
        if key not in AGENT_TARGETS:
            raise ValueError(f"Unknown agent target '{key}'. Choose from: auto, all, {', '.join(AGENT_TARGETS)}")
        selected.append((key, AGENT_TARGETS[key][1]))
    return selected


def run_setup(agents: str = "auto", dry_run: bool = False, uninstall: bool = False) -> int:
    targets = resolve_targets(agents)
    action = "Uninstall" if uninstall else "Install"
    print(f"=== pmos setup ({action} Agent Skill: {SKILL_NAME}) ===")

    if uninstall:
        for key, dst in targets:
            if dst.exists() or dst.is_symlink():
                if dry_run:
                    print(f"  DRY-RUN remove [{key}]: {dst}")
                else:
                    if dst.is_symlink() or dst.is_file():
                        dst.unlink()
                    else:
                        shutil.rmtree(dst)
                    print(f"  REMOVED [{key}]: {dst}")
            else:
                print(f"  SKIP [{key}] (not installed): {dst}")
        return 0

    content = bundled_skill_text()
    for key, dst in targets:
        skill_file = dst / "SKILL.md"
        if dry_run:
            print(f"  DRY-RUN install [{key}]: {skill_file}")
            continue
        if dst.is_symlink():
            dst.unlink()
        dst.mkdir(parents=True, exist_ok=True)
        skill_file.write_text(content, encoding="utf-8")
        print(f"  INSTALLED [{key}]: {skill_file}")

    print("\n[OK] AI coding agents will now recognize `开工`/`start session`, `收工`/`handoff`, `初始化项目记忆`, and `记录决策`.")
    print("Tip: Inside any project directory, run `pmos init` (or `pmos bootstrap owner/repo`).")
    return 0
