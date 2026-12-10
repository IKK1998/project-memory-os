#!/usr/bin/env python3
"""Create a numbered Architecture / Analysis Decision Record (ADR) and sync index."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEC_DIR = ROOT / "docs" / "decisions"


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", text.strip().lower()).strip("-")
    return s[:48] or "decision"


def next_number() -> int:
    DEC_DIR.mkdir(parents=True, exist_ok=True)
    nums = [0]
    for p in DEC_DIR.glob("ADR-*.md"):
        m = re.match(r"ADR-(\d+)", p.name)
        if m:
            nums.append(int(m.group(1)))
    return max(nums) + 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a new ADR under docs/decisions/.")
    parser.add_argument("--title", required=True, help="Short decision title.")
    parser.add_argument("--status", default="Accepted", choices=["Proposed", "Accepted", "Superseded", "Deprecated"])
    parser.add_argument("--context", default="<!-- Describe the problem, audit finding, or constraint -->")
    parser.add_argument("--rejected", default="<!-- What alternatives were rejected and why? -->")
    parser.add_argument("--decision", default="<!-- Exact method, guardrail, or architecture chosen -->")
    parser.add_argument("--evidence", default="<!-- Paths to scripts, tables, or benchmarks supporting this -->")
    args = parser.parse_args()

    num = next_number()
    today = datetime.now().astimezone().strftime("%Y-%m-%d")
    slug = slugify(args.title)
    out = DEC_DIR / f"ADR-{num:04d}-{slug}.md"

    content = f"""# ADR-{num:04d}: {args.title}

**Status**: {args.status}
**Date**: {today}

## 1. Context
{args.context}

## 2. Rejected Alternatives (Why NOT)
{args.rejected}

## 3. Decision
{args.decision}

## 4. Evidence & Provenance
{args.evidence}
"""
    out.write_text(content, encoding="utf-8")
    print(f"[OK] Created {out.relative_to(ROOT)}")

    sync_script = ROOT / "scripts" / "sync_index.py"
    if sync_script.is_file():
        subprocess.run([sys.executable, str(sync_script)], cwd=ROOT, check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
