"""End-to-end tests for Project Memory OS (pmos) using stdlib unittest."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from project_memory_os.cli import main as pmos_main
from project_memory_os.scaffolder import normalize_github_url


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=cwd, text=True, capture_output=True, check=False)


class TestProjectMemoryOS(unittest.TestCase):
    def _configure_git_identity(self, repo: Path) -> None:
        _git(repo, "config", "user.name", "Test User")
        _git(repo, "config", "user.email", "test@example.com")

    def test_normalize_github_url(self) -> None:
        url, folder = normalize_github_url("IKK1998/project-memory-os", use_ssh=False)
        self.assertEqual(url, "https://github.com/IKK1998/project-memory-os.git")
        self.assertEqual(folder, "project-memory-os")

        ssh_url, ssh_folder = normalize_github_url("IKK1998/project-memory-os", use_ssh=True)
        self.assertEqual(ssh_url, "git@github.com:IKK1998/project-memory-os.git")
        self.assertEqual(ssh_folder, "project-memory-os")

    def test_software_general_full_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "demo_app"
            repo.mkdir()
            (repo / "pyproject.toml").write_text('[project]\nname = "demo_app"\n', encoding="utf-8")
            (repo / "README.md").write_text(
                "# Demo App\n\nA fast sample web application for testing automated PMOS scanning.\n",
                encoding="utf-8",
            )
            (repo / "src").mkdir()

            rc = pmos_main([
                "init", str(repo),
                "--mode", "software-general",
                "--with", "claude,cursor,ci",
                "--init-git",
                "-y",
            ])
            self.assertEqual(rc, 0)
            self._configure_git_identity(repo)

            # Smart scanner populated PROJECT_MAP.md
            pmap = (repo / "docs/PROJECT_MAP.md").read_text(encoding="utf-8")
            self.assertIn("Python", pmap)
            self.assertIn("A fast sample web application", pmap)
            self.assertTrue((repo / "CLAUDE.md").is_file())
            self.assertTrue((repo / ".cursor/rules/project-memory.mdc").is_file())
            self.assertTrue((repo / ".github/workflows/pmos-check.yml").is_file())

            # Doctor passes cleanly
            self.assertEqual(pmos_main(["doctor", "--repo", str(repo)]), 0)

            # Create ADR & verify index updated
            self.assertEqual(
                pmos_main(["adr", "Use SQLite WAL mode", "--repo", str(repo)]),
                0,
            )
            idx_text = (repo / "docs/decisions/INDEX.md").read_text(encoding="utf-8")
            self.assertIn("ADR-0002", idx_text)

            # Archive a superseded draft cleanly
            old_file = repo / "old_draft.txt"
            old_file.write_text("superseded", encoding="utf-8")
            self.assertEqual(
                pmos_main(["archive", "draft", str(old_file), "--reason", "replaced", "--repo", str(repo)]),
                0,
            )
            self.assertFalse(old_file.exists())
            archived = list((repo / "archive").glob("pre_draft_*/old_draft.txt"))
            self.assertEqual(len(archived), 1)

            # Handoff preview & explicit whitelist commit
            self.assertEqual(pmos_main(["handoff", "--repo", str(repo)]), 0)
            self.assertEqual(
                pmos_main([
                    "handoff", "--repo", str(repo),
                    "--commit", "-m", "chore: initial control plane",
                    "--files", "AGENTS.md", ".project_memory.json", "docs/PROJECT_MAP.md",
                ]),
                0,
            )

            # Start offline check
            self.assertEqual(pmos_main(["start", "--repo", str(repo), "--offline"]), 0)

    def test_research_private_precommit_guardrails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "private_study"
            repo.mkdir()
            rc = pmos_main([
                "init", str(repo),
                "--mode", "research-private",
                "--remote-url", "hpc:/srv/git/private_study.git",
                "--init-git",
                "-y",
            ])
            self.assertEqual(rc, 0)
            self._configure_git_identity(repo)

            cfg = json.loads((repo / ".project_memory.json").read_text(encoding="utf-8"))
            self.assertFalse(cfg["allow_public_remotes"])
            self.assertEqual(cfg["max_file_mb"], 10)
            self.assertTrue((repo / "docs/manifests/REMOTE_DATA.tsv").is_file())

            # Secret token must be blocked by pre-commit hook (assembled dynamically so scanners never flag the test file)
            leak = repo / "config_leak.txt"
            synthetic_token = "ghp_" + "a1b2c3d4" * 4
            leak.write_text(f"token = {synthetic_token}\n", encoding="utf-8")
            _git(repo, "add", "config_leak.txt")
            commit_res = _git(repo, "commit", "-m", "should fail")
            self.assertNotEqual(commit_res.returncode, 0)
            self.assertIn("PRE-COMMIT BLOCKED", commit_res.stdout + commit_res.stderr)
            _git(repo, "reset", "HEAD", "config_leak.txt")
            leak.unlink()

            # Forbidden scientific matrix extension must be blocked
            h5 = repo / "matrix.h5ad"
            h5.write_bytes(b"fake h5ad")
            _git(repo, "add", "-f", "matrix.h5ad")
            commit_h5 = _git(repo, "commit", "-m", "should fail h5ad")
            self.assertNotEqual(commit_h5.returncode, 0)
            self.assertIn("PRE-COMMIT BLOCKED", commit_h5.stdout + commit_h5.stderr)

    def test_bare_preview_and_setup_dry_run(self) -> None:
        self.assertEqual(pmos_main(["bare", "hpc:/srv/git/demo.git", "--work-dir", "/srv/work/demo"]), 0)
        self.assertEqual(pmos_main(["setup", "--agents", "auto", "--dry-run"]), 0)


if __name__ == "__main__":
    unittest.main()
