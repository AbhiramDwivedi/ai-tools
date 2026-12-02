"""Unit tests for pure decision logic in worktrees.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import git_ops  # noqa: E402
import worktrees as wt  # noqa: E402


class TestIsolationAndNested(unittest.TestCase):
    def test_needs_worktree_read_only_and_explicit(self) -> None:
        ro = wt.no_isolate_types("custom-reader")
        self.assertFalse(wt.needs_worktree(None, "research", True, ro))
        self.assertFalse(wt.needs_worktree(None, "Explore", True, ro))
        self.assertFalse(wt.needs_worktree(None, "plugin:reviewer", True, ro))
        self.assertFalse(wt.needs_worktree(None, "custom-reader", True, ro))
        self.assertTrue(wt.needs_worktree(None, "general-purpose", True, ro))
        self.assertTrue(wt.needs_worktree("inherit", "self", True, ro))
        self.assertFalse(wt.needs_worktree("share", "self", True, ro))
        self.assertFalse(wt.needs_worktree("worktree", "general-purpose", True, ro))
        self.assertFalse(wt.needs_worktree(None, "general-purpose", False, ro))

    def test_ignored_dirs_and_nested(self) -> None:
        raw = 'services/\n"quoted/"\n../escape/\nnode_modules/\nplain.txt\n'
        self.assertEqual(wt.ignored_dirs(raw), ["services", "node_modules"])
        entries = [
            {"name": "api", "kind": "dir", "is_link": False},
            {"name": "link", "kind": "dir", "is_link": True},
            {"name": ".git", "kind": "dir", "is_link": False},
            {"name": "README.md", "kind": "file", "is_link": False},
        ]
        self.assertEqual(wt.child_dirs("services", entries), ["services/api"])
        self.assertTrue(wt.skip_for_nested(["services/api"], False))
        self.assertFalse(wt.skip_for_nested(["services/api"], True))
        self.assertFalse(wt.skip_for_nested([], False))
        self.assertIn(".worktree-setup.ps1", wt.nested_warning(["a", "b", "c", "d"], ".worktree-setup.ps1"))
        self.assertIn("+1 more", wt.nested_warning(["a", "b", "c", "d"], ".worktree-setup.ps1"))


class TestPathsAndProcesses(unittest.TestCase):
    def test_mentions_whole_path_boundary(self) -> None:
        self.assertTrue(wt.mentions("node C:/repo/.worktrees/a1/server.js", "C:\\repo\\.worktrees\\a1", True))
        self.assertFalse(wt.mentions("node C:/repo/.worktrees/a12/server.js", "C:\\repo\\.worktrees\\a1", True))
        self.assertFalse(wt.mentions("echo /other/repo/.worktrees/a1", "/repo/.worktrees/a1", False))

    def test_is_agent_process(self) -> None:
        self.assertTrue(wt.is_agent_process("C:\\bin\\claude.exe --resume"))
        self.assertTrue(wt.is_agent_process("node /usr/lib/@anthropic-ai/claude-code/cli.js"))
        self.assertTrue(wt.is_agent_process("/usr/local/bin/codex exec"))
        self.assertTrue(wt.is_agent_process("agy chat"))
        self.assertTrue(wt.is_agent_process("antigravity.exe --workspace ."))
        self.assertFalse(wt.is_agent_process("node server.js"))

    def test_select_victims_shields_self_ancestors_and_agents(self) -> None:
        snap = wt.Snapshot(
            self_pid=100,
            procs=[
                wt.Proc(pid=10, ppid=1, cmd="agy"),
                wt.Proc(pid=50, ppid=10, cmd="powershell.exe C:/repo/.worktrees/w1"),
                wt.Proc(pid=100, ppid=50, cmd="python probe"),
                wt.Proc(pid=200, ppid=1, cmd="node C:/repo/.worktrees/w1/app.js"),
                wt.Proc(pid=201, ppid=200, cmd="node worker.js"),
                wt.Proc(pid=300, ppid=1, cmd="sh C:/repo/.worktrees/w1/wrap.sh"),
                wt.Proc(pid=301, ppid=300, cmd="codex"),
                wt.Proc(pid=400, ppid=1, cmd="python -m http.server 4010"),
            ],
            listeners=[wt.Listener(port=4010, pid=400)],
        )
        victims = wt.select_victims(snap, ["C:/repo/.worktrees/w1"], [4010], windows=True)
        self.assertEqual(victims.roots, [200, 400])
        self.assertEqual(victims.tree, [200, 201, 400])
        self.assertEqual(victims.spared, [300])

    def test_parse_windows_and_unix_snapshots(self) -> None:
        win = '{"self": 42, "procs": {"ProcessId": 99, "ParentProcessId": 1, "CommandLine": "node app.js"}, "listen": {"LocalPort": 4010, "OwningProcess": 99}}'
        snap_w = wt.parse_windows_snapshot(win)
        self.assertEqual(snap_w.self_pid, 42)
        self.assertEqual(len(snap_w.procs), 1)
        self.assertEqual(snap_w.listeners[0], wt.Listener(port=4010, pid=99))

        unix = "SELF 77\n  100   1 100 node app.js\n---\nLISTEN 0 128 127.0.0.1:4010 0.0.0.0:* users:((\"node\",pid=100,fd=12))\n"
        snap_u = wt.parse_unix_snapshot(unix)
        self.assertEqual(snap_u.self_pid, 77)
        self.assertEqual(snap_u.procs[0].pid, 100)
        self.assertEqual(snap_u.listeners[0], wt.Listener(port=4010, pid=100))


class TestSlotsAndState(unittest.TestCase):
    def test_slot_claim_reuse_and_release(self) -> None:
        s = wt.State()
        s, slot1 = wt.claim_slot(s, "/repo/.worktrees/a", "a", 1000, False)
        self.assertEqual(slot1, 1)
        s, slot1_again = wt.claim_slot(s, "/repo/.worktrees/a", "a", 2000, False)
        self.assertEqual(slot1_again, 1)
        s, slot2 = wt.claim_slot(s, "/repo/.worktrees/b", "b", 2000, False)
        self.assertEqual(slot2, 2)
        self.assertEqual(wt.port_range(4000, slot2), (4020, 4029))
        s = wt.release_slot(s, "/repo/.worktrees/a", False)
        self.assertIsNone(wt.slot_of(s, "/repo/.worktrees/a", False))
        s, slot_reclaimed = wt.claim_slot(s, "/repo/.worktrees/c", "c", 3000, False)
        self.assertEqual(slot_reclaimed, 1)

    def test_parse_state_strict_rejects_corrupt(self) -> None:
        self.assertIsNotNone(wt.parse_state_strict(None))
        self.assertIsNone(wt.parse_state_strict("{bad json"))
        self.assertIsNone(wt.parse_state_strict("[]"))
        self.assertIsNone(wt.parse_state_strict('{"slots": [], "active": {}}'))
        self.assertEqual(git_ops.lock_step(5_000), "wait")
        self.assertEqual(git_ops.lock_step(15_000), "break")


class TestGitMergeDetection(unittest.TestCase):
    def test_is_git_merge_true_cases(self) -> None:
        self.assertTrue(wt.is_git_merge("git merge worktree-a"))
        self.assertTrue(wt.is_git_merge("git -C /repo merge --ff-only worktree-a"))
        self.assertTrue(wt.is_git_merge("echo ok && git.exe merge worktree-a"))
        self.assertTrue(wt.is_git_merge("GIT_EDITOR=true /usr/bin/git merge worktree-a"))

    def test_is_git_merge_false_cases(self) -> None:
        self.assertFalse(wt.is_git_merge("git merge-base HEAD main"))
        self.assertFalse(wt.is_git_merge("gh pr merge 42"))
        self.assertFalse(wt.is_git_merge('git commit -m "git merge worktree-a"'))
        self.assertFalse(wt.is_git_merge("cat <<EOF\ngit merge worktree-a\nEOF"))
        self.assertFalse(wt.is_git_merge("$msg = @'\ngit merge worktree-a\n'@\necho $msg"))


class TestTidyAndSelfCleanDecisions(unittest.TestCase):
    def test_decide_self_clean_guards(self) -> None:
        base = wt.SelfCleanFacts(
            path="/repo/.worktrees/a",
            registered=True,
            branch="worktree-a",
            locked=None,
            is_session=False,
            active=False,
            dirty=False,
            in_main="ancestor",
            main_branch="main",
        )
        plan = wt.decide_self_clean(base)
        self.assertEqual(plan.kind, "remove")
        self.assertEqual(plan.delete_flag, "-d")

        # Tree-merged earns -D on main, but not when main checkout is on a worktree-* branch
        tree_plan = wt.decide_self_clean(wt.SelfCleanFacts(**{**base.__dict__, "in_main": "tree"}))
        self.assertEqual(tree_plan.kind, "remove")
        self.assertEqual(tree_plan.delete_flag, "-D")

        crew_plan = wt.decide_self_clean(
            wt.SelfCleanFacts(**{**base.__dict__, "in_main": "tree", "main_branch": "worktree-lead"})
        )
        self.assertEqual(crew_plan.kind, "skip")

        # Detached main HEAD refuses deletion
        detached = wt.decide_self_clean(wt.SelfCleanFacts(**{**base.__dict__, "main_branch": None}))
        self.assertEqual(detached.kind, "skip")

        # Dirty or locked refuses deletion
        dirty = wt.decide_self_clean(wt.SelfCleanFacts(**{**base.__dict__, "dirty": True}))
        self.assertEqual(dirty.kind, "skip")
        locked = wt.decide_self_clean(wt.SelfCleanFacts(**{**base.__dict__, "locked": "in use"}))
        self.assertEqual(locked.kind, "skip")

    def test_decide_branch_and_main_sync(self) -> None:
        # Agent branch squash-merged via content check
        f = wt.BranchFacts(
            branch="worktree-feat",
            is_protected=False,
            git_merged=False,
            unpushed=2,
            content_merged=True,
            worktree=wt.BranchWorktreeInfo("/repo/.worktrees/feat", True, False, None, False, False, False),
        )
        p = wt.decide_branch(f)
        self.assertEqual(p.kind, "delete")
        self.assertEqual(p.via, "content in the default branch")

        # Non-agent branch sitting on main without merged PR is skipped
        f_hand = wt.BranchFacts(branch="experiment", is_protected=False, git_merged=True, unpushed=0, pr_numbers=[])
        self.assertEqual(wt.decide_branch(f_hand).kind, "skip")

        # Main sync skips dirty checkout
        sync_dirty = wt.decide_main_sync("main", "aaa", "bbb", True, "/repo", True)
        self.assertEqual(sync_dirty.kind, "none")
        self.assertIn("uncommitted changes", sync_dirty.reason or "")

        sync_clean = wt.decide_main_sync("main", "aaa", "bbb", True, "/repo", False)
        self.assertEqual(sync_clean.kind, "merge-ff")

    def test_included_files_and_cherry_and_stop(self) -> None:
        self.assertEqual(
            wt.included_files([".env", "../secret", "/abs", "tracked.txt"], ".env\n../secret\n/abs\n"),
            [".env"],
        )
        self.assertTrue(wt.cherry_merged(0, "- abc123\n- def456\n"))
        self.assertFalse(wt.cherry_merged(0, "- abc123\n+ def456\n"))
        self.assertFalse(wt.cherry_merged(0, ""))

        dirty = wt.DirtyWorktree(path="/repo/.worktrees/a", branch="worktree-a", files=2)
        self.assertTrue(wt.decide_stop(False, dirty)["block"])
        self.assertFalse(wt.decide_stop(True, dirty)["block"])
        self.assertFalse(wt.decide_stop(False, None)["block"])


if __name__ == "__main__":
    unittest.main()
