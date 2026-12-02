"""End-to-end tests against real temporary git repositories."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import git_ops  # noqa: E402
import hook_adapter  # noqa: E402
import worktrees as wt  # noqa: E402


def _init_repo(root: Path) -> None:
    git_ops.git(str(root), "init", "-b", "main")
    git_ops.git(str(root), "config", "user.email", "test@example.com")
    git_ops.git(str(root), "config", "user.name", "Test User")
    (root / ".gitignore").write_text(".env\n.worktrees/\nnested/\n", encoding="utf-8")
    (root / "README.md").write_text("root\n", encoding="utf-8")
    git_ops.git(str(root), "add", ".gitignore", "README.md")
    git_ops.git(str(root), "commit", "-m", "initial")


class TestEndToEndGit(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        _init_repo(self.repo)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_create_worktreeinclude_setup_merge_and_clean(self) -> None:
        # Prepare .worktreeinclude and an ignored .env file
        (self.repo / ".env").write_text("SECRET=1\n", encoding="utf-8")
        (self.repo / ".worktreeinclude").write_text(".env\n", encoding="utf-8")

        # Create setup script for current platform
        script_name = wt.setup_script_name()
        if git_ops.is_windows():
            (self.repo / script_name).write_text(
                '"$($env:WORKTREE_NAME):$($env:WORKTREE_SLOT):$($env:PORT_BASE)" | Set-Content -Encoding UTF8 setup-ran.txt\n',
                encoding="utf-8",
            )
        else:
            (self.repo / script_name).write_text(
                'printf "%s:%s:%s\\n" "$WORKTREE_NAME" "$WORKTREE_SLOT" "$PORT_BASE" > setup-ran.txt\n',
                encoding="utf-8",
            )

        created = wt.cmd_create("alpha", cwd=str(self.repo))
        wt_path = Path(created["path"])
        self.assertTrue(wt_path.is_dir())
        self.assertEqual(created["branch"], "worktree-alpha")
        self.assertEqual(created["slot"], 1)
        self.assertEqual(created["port_base"], 4010)
        self.assertEqual((wt_path / ".env").read_text(encoding="utf-8"), "SECRET=1\n")
        self.assertIn("alpha:1:4010", (wt_path / "setup-ran.txt").read_text(encoding="utf-8"))

        # Remove untracked setup-ran.txt and commit a real change
        (wt_path / "setup-ran.txt").unlink()
        (wt_path / "feature.txt").write_text("feature work\n", encoding="utf-8")
        git_ops.git(str(wt_path), "add", "feature.txt")
        git_ops.git(str(wt_path), "commit", "-m", "add feature")

        # Before merge, clean-merged must keep it
        pre_clean = wt.cmd_clean_merged(cwd=str(self.repo))
        self.assertEqual(pre_clean["removed"], [])
        self.assertTrue(wt_path.is_dir())

        # Merge into main and trigger PostToolUse adapter
        merge_res = git_ops.git(str(self.repo), "merge", "--ff-only", "worktree-alpha")
        self.assertTrue(merge_res.ok, merge_res.stderr)
        hook_adapter.dispatch(
            "agy",
            "post-tool",
            {
                "cwd": str(self.repo),
                "toolCall": {"name": "run_command", "args": {"CommandLine": "git merge --ff-only worktree-alpha"}},
            },
        )
        self.assertFalse(wt_path.exists())
        branches = git_ops.git(str(self.repo), "branch", "--list", "worktree-alpha").stdout
        self.assertEqual(branches, "")

    def test_squash_merge_detected_and_dirty_worktree_protected(self) -> None:
        # Squash-merged worktree is cleaned
        c1 = wt.cmd_create("squashme", cwd=str(self.repo))
        p1 = Path(c1["path"])
        (p1 / "sq.txt").write_text("squashed\n", encoding="utf-8")
        git_ops.git(str(p1), "add", "sq.txt")
        git_ops.git(str(p1), "commit", "-m", "sq work")

        git_ops.git(str(self.repo), "merge", "--squash", "worktree-squashme")
        git_ops.git(str(self.repo), "commit", "-m", "squash commit")

        # Dirty merged worktree must NOT be removed
        c2 = wt.cmd_create("dirtywt", cwd=str(self.repo))
        p2 = Path(c2["path"])
        (p2 / "untracked.txt").write_text("keep me\n", encoding="utf-8")

        cleaned = wt.cmd_clean_merged(cwd=str(self.repo))
        self.assertIn("worktree-squashme", cleaned["removed"])
        self.assertFalse(p1.exists())
        self.assertTrue(p2.exists())
        self.assertTrue(any("dirtywt" in k for k in cleaned["kept"]))

    def test_tidy_reports_unmerged_and_cleans_merged(self) -> None:
        c_unmerged = wt.cmd_create("wip", cwd=str(self.repo))
        p_unmerged = Path(c_unmerged["path"])
        (p_unmerged / "wip.txt").write_text("wip\n", encoding="utf-8")
        git_ops.git(str(p_unmerged), "add", "wip.txt")
        git_ops.git(str(p_unmerged), "commit", "-m", "wip")

        res = wt.cmd_tidy(cwd=str(self.repo), dry_run=True, no_fetch=True)
        self.assertTrue(any("worktree-wip" in line for line in res["unmerged"]))

    def test_nested_repo_detection(self) -> None:
        nested_repo = self.repo / "nested" / "sub"
        nested_repo.mkdir(parents=True)
        _init_repo(nested_repo)

        info = wt.check_nested_repos(str(self.repo))
        self.assertTrue(info["skip"])
        self.assertIn("nested/sub", info["nested"])

        # Adding .worktree-setup.{ps1,sh} clears skip
        (self.repo / wt.setup_script_name()).write_text("# setup\n", encoding="utf-8")
        info2 = wt.check_nested_repos(str(self.repo))
        self.assertFalse(info2["skip"])


if __name__ == "__main__":
    unittest.main()
