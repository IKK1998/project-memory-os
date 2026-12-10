"""Smart repository scanner for auto-populating Project Memory OS maps & configs.

Inspects an existing local directory (or freshly cloned GitHub repo) using only
the Python standard library to detect:
  - Programming languages, frameworks, and packaging tools
  - Key top-level directories and entrypoints
  - Existing Git remote / branch / recent commits
  - First-paragraph summary from README.md (if present)
  - Optional open-source ecosystem tools (Beads, DVC, Spec Kit, Graphify, GitHub Actions)
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


IGNORE_TOP_DIRS = {
    ".git",
    ".github",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    "archive",
    ".claude",
    ".codex",
    ".gemini",
}


@dataclass
class RepoProfile:
    root: Path
    project_name: str
    is_git_repo: bool = False
    branch: str = ""
    remote_url: str = ""
    stacks: list[str] = field(default_factory=list)
    top_dirs: list[str] = field(default_factory=list)
    entrypoints: list[str] = field(default_factory=list)
    readme_summary: str = ""
    recent_commits: list[str] = field(default_factory=list)
    detected_oss_in_repo: list[str] = field(default_factory=list)
    installed_oss_tools: list[str] = field(default_factory=list)
    suggested_mode: str = "software-general"


def _run_git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _extract_readme_summary(root: Path) -> str:
    for name in ("README.md", "README.zh-CN.md", "readme.md"):
        p = root / name
        if not p.is_file():
            continue
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        paras: list[str] = []
        buf: list[str] = []
        in_code = False
        for ln in lines:
            s = ln.strip()
            if s.startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            if not s:
                if buf:
                    paras.append(" ".join(buf))
                    buf = []
                continue
            # Skip headings, badges, language switchers, HTML blocks, blockquotes
            if s.startswith(("#", "[![", "![", "[", "<", ">", "---", "===")):
                continue
            buf.append(s)
        if buf:
            paras.append(" ".join(buf))
        for para in paras:
            # Strip inline markdown links [text](url) -> text so copied summaries never create broken relative links
            plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", para)
            clean = re.sub(r"\s+", " ", plain).strip()
            if len(clean) >= 24:
                return clean[:320] + ("..." if len(clean) > 320 else "")
    return ""


def scan_repository(target: Path, project_name: str = "") -> RepoProfile:
    root = target.resolve()
    name = project_name.strip() or root.name
    profile = RepoProfile(root=root, project_name=name)

    if not root.exists():
        return profile

    # Git metadata
    if (root / ".git").exists():
        profile.is_git_repo = True
        profile.branch = _run_git(root, "symbolic-ref", "--short", "HEAD") or "(detached)"
        profile.remote_url = _run_git(root, "remote", "get-url", "origin")
        log_out = _run_git(root, "log", "-n", "5", "--oneline")
        if log_out:
            profile.recent_commits = [ln.strip() for ln in log_out.splitlines() if ln.strip()]

    # Top-level directories
    dirs = []
    for child in sorted(root.iterdir()):
        if child.is_dir() and child.name not in IGNORE_TOP_DIRS and not child.name.startswith("."):
            dirs.append(child.name)
    profile.top_dirs = dirs[:16]

    # Stack & framework detection
    stacks: list[str] = []
    entrypoints: list[str] = []

    if (root / "pyproject.toml").is_file() or (root / "setup.py").is_file() or (root / "requirements.txt").is_file():
        stacks.append("Python")
        if (root / "uv.lock").is_file():
            stacks.append("uv")
        for cand in ("pyproject.toml", "setup.py", "requirements.txt", "main.py", "app.py"):
            if (root / cand).is_file():
                entrypoints.append(cand)

    if (root / "package.json").is_file():
        stacks.append("Node.js / TypeScript")
        entrypoints.append("package.json")
        try:
            pkg = json.loads((root / "package.json").read_text(encoding="utf-8", errors="replace"))
            deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
            for fw, label in (("next", "Next.js"), ("react", "React"), ("vite", "Vite"), ("vue", "Vue"), ("tailwindcss", "Tailwind CSS")):
                if fw in deps:
                    stacks.append(label)
        except Exception:
            pass

    if (root / "Cargo.toml").is_file():
        stacks.append("Rust")
        entrypoints.append("Cargo.toml")

    if (root / "go.mod").is_file():
        stacks.append("Go")
        entrypoints.append("go.mod")

    if (root / "DESCRIPTION").is_file() or (root / "renv.lock").is_file() or any(root.glob("*.Rproj")):
        stacks.append("R")
        for cand in ("DESCRIPTION", "renv.lock"):
            if (root / cand).is_file():
                entrypoints.append(cand)

    if (root / "Makefile").is_file():
        entrypoints.append("Makefile")
    if (root / "Dockerfile").is_file() or (root / "docker-compose.yml").is_file():
        stacks.append("Docker")
    if (root / "Snakefile").is_file() or (root / "main.nf").is_file():
        stacks.append("Bioinformatics Workflow")

    # Quick heuristic for bioinformatics / research projects
    research_signals = 0
    for marker in ("Snakefile", "main.nf", "renv.lock", "environment.yml"):
        if (root / marker).is_file():
            research_signals += 1
    if any(d in {"results", "figures", "data", "notebooks"} for d in profile.top_dirs):
        research_signals += 1
    if any(root.glob("src/**/*.R")) or any(root.glob("**/*.ipynb")):
        research_signals += 1
        if "Jupyter" not in stacks and any(root.glob("**/*.ipynb")):
            stacks.append("Jupyter")

    if profile.remote_url and any(h in profile.remote_url.lower() for h in ("github.com", "gitlab.com", "bitbucket.org")):
        profile.suggested_mode = "software-general"
    elif research_signals >= 2:
        profile.suggested_mode = "research-private"
    else:
        profile.suggested_mode = "software-general"

    profile.stacks = list(dict.fromkeys(stacks))
    profile.entrypoints = list(dict.fromkeys(entrypoints))[:10]
    profile.readme_summary = _extract_readme_summary(root)

    # Detect open-source tools already present in repo
    oss_repo: list[str] = []
    if (root / ".beads").is_dir():
        oss_repo.append("beads")
    if (root / ".dvc").is_dir():
        oss_repo.append("dvc")
    if (root / ".specify").is_dir() or (root / "docs" / "specs").is_dir():
        oss_repo.append("spec-kit")
    if (root / ".github" / "workflows").is_dir():
        oss_repo.append("github-actions")
    if (root / "CLAUDE.md").is_file():
        oss_repo.append("claude-bridge")
    if (root / ".cursor" / "rules").is_dir():
        oss_repo.append("cursor-rules")
    profile.detected_oss_in_repo = oss_repo

    # Detect installed CLI tools on host
    for binary, label in (("bd", "beads"), ("dvc", "dvc"), ("specify", "spec-kit"), ("gh", "gh"), ("uv", "uv")):
        if shutil.which(binary):
            profile.installed_oss_tools.append(label)

    return profile
