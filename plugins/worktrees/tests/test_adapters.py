"""Tests for hook_adapter.py across Antigravity (agy), Claude Code, and Codex payloads."""

from __future__ import annotations

import json
import subprocess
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
    (root / "README.md").write_text("hello\n", encoding="utf-8")
    git_ops.git(str(root), "add", "README.md")
    git_ops.git(str(root), "commit", "-m", "initial")


class TestHookAdapters(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        _init_repo(self.repo)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_agy_session_start_and_pre_tool(self) -> None:
        out = hook_adapter.dispatch("agy", "session-start", {"cwd": str(self.repo)})
        self.assertIn("injectSteps", out)
        msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("Current branch: `main`", msg)

        # Editing subagent gets Workspace: share
        pre = hook_adapter.dispatch(
            "agy",
            "pre-tool",
            {
                "cwd": str(self.repo),
                "toolCall": {
                    "id": "t1",
                    "name": "invoke_subagent",
                    "args": {"TypeName": "self", "Role": "Builder", "Prompt": "edit"},
                },
            },
        )
        self.assertEqual(pre, {"decision": "allow", "overwrite": {"Workspace": "share"}})

        # Read-only research subagent is NOT isolated
        pre_ro = hook_adapter.dispatch(
            "agy",
            "pre-tool",
            {
                "cwd": str(self.repo),
                "toolCall": {
                    "id": "t2",
                    "name": "invoke_subagent",
                    "args": {"TypeName": "research", "Role": "Researcher", "Prompt": "read"},
                },
            },
        )
        self.assertEqual(pre_ro, {"decision": "allow"})

    def test_claude_session_start_and_pre_tool(self) -> None:
        out = hook_adapter.dispatch("claude", "session-start", {"cwd": str(self.repo)})
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("Current branch: `main`", out["hookSpecificOutput"]["additionalContext"])

        pre = hook_adapter.dispatch(
            "claude",
            "pre-tool",
            {
                "cwd": str(self.repo),
                "tool_name": "Agent",
                "tool_input": {"description": "build feature", "prompt": "do it"},
            },
        )
        self.assertEqual(pre["hookSpecificOutput"]["updatedInput"]["isolation"], "worktree")

        pre_ro = hook_adapter.dispatch(
            "claude",
            "pre-tool",
            {
                "cwd": str(self.repo),
                "tool_name": "Agent",
                "tool_input": {"subagent_type": "Explore", "prompt": "search"},
            },
        )
        self.assertEqual(pre_ro, {})

    def test_stop_guard_in_dirty_worktree_for_all_agents(self) -> None:
        created = wt.cmd_create("feat", cwd=str(self.repo))
        wt_path = Path(created["path"])
        (wt_path / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")

        agy_stop = hook_adapter.dispatch("agy", "stop", {"cwd": str(wt_path), "continuationActive": False})
        self.assertEqual(agy_stop["decision"], "continue")
        self.assertIn("uncommitted changes", agy_stop["reason"])

        agy_stop_loop = hook_adapter.dispatch("agy", "stop", {"cwd": str(wt_path), "continuationActive": True})
        self.assertEqual(agy_stop_loop["decision"], "allow")

        codex_stop = hook_adapter.dispatch("codex", "stop", {"cwd": str(wt_path), "stop_hook_active": False})
        self.assertEqual(codex_stop["decision"], "block")

        claude_stop = hook_adapter.dispatch("claude", "stop", {"cwd": str(wt_path), "stop_hook_active": True})
        self.assertEqual(claude_stop, {})

    def test_cli_stdio_roundtrip(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "hook_adapter.py"), "--agent", "agy", "--event", "session-start"],
            input=json.dumps({"cwd": str(self.repo)}),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        parsed = json.loads(proc.stdout)
        self.assertIn("injectSteps", parsed)


if __name__ == "__main__":
    unittest.main()
