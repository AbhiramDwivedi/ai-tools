#!/usr/bin/env python3
"""Thin stdin/stdout hook normalizer for Antigravity (agy), Claude Code, and Codex.

Usage:
  python hook_adapter.py --agent <agy|claude|codex> --event <session-start|pre-tool|post-tool|stop>

Standard library only. UTF-8 everywhere. Never crashes the host agent on bad input.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import git_ops  # noqa: E402
import worktrees  # noqa: E402


def _extract_cwd(payload: dict[str, Any]) -> Optional[str]:
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        return cwd
    ws = payload.get("workspacePaths")
    if isinstance(ws, list) and ws and isinstance(ws[0], str) and ws[0].strip():
        return ws[0]
    return None


def _managed_dirty_worktree(cwd: Optional[str]) -> Optional[worktrees.DirtyWorktree]:
    if not cwd:
        return None
    repo = git_ops.repo_at(cwd)
    if repo is None:
        return None
    windows = git_ops.is_windows()
    if worktrees.managed_worktree_name(repo.top, repo.main_root, windows) is None:
        return None
    if git_ops.norm_path(repo.top, windows) == git_ops.norm_path(repo.main_root, windows):
        return None
    branch_res = git_ops.git(repo.top, "branch", "--show-current")
    if not branch_res.ok or not branch_res.stdout:
        return None
    st = git_ops.git_raw(repo.top, "status", "--porcelain", "--untracked-files=all")
    if not st.ok:
        return None
    files = worktrees.count_changes(st.stdout)
    if files <= 0:
        return None
    return worktrees.DirtyWorktree(path=repo.top, branch=branch_res.stdout, files=files)


def _session_message(cwd: Optional[str]) -> Optional[str]:
    repo = git_ops.repo_at(cwd)
    if repo is None:
        return None
    windows = git_ops.is_windows()
    branch_res = git_ops.git(repo.top, "branch", "--show-current")
    branch = branch_res.stdout if (branch_res.ok and branch_res.stdout) else "detached HEAD"

    if worktrees.managed_worktree_name(repo.top, repo.main_root, windows) is not None:
        return worktrees.start_context(branch)

    parts = [f"Current branch: `{branch}`. {worktrees.SESSION_CONTEXT}"]
    nested = worktrees.check_nested_repos(repo.main_root)
    if nested.get("skip") and nested.get("warning"):
        parts.append(str(nested["warning"]))
    return "\n".join(parts)


def handle_session_start(agent: str, payload: dict[str, Any]) -> dict[str, Any]:
    cwd = _extract_cwd(payload)
    msg = _session_message(cwd)
    if not msg:
        return {}
    if agent == "agy":
        return {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}
    return {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": msg,
        }
    }


def handle_pre_tool(agent: str, payload: dict[str, Any]) -> dict[str, Any]:
    cwd = _extract_cwd(payload)
    repo = git_ops.repo_at(cwd)
    in_repo = repo is not None
    if not in_repo:
        return {"decision": "allow"} if agent == "agy" else {}

    nested = worktrees.check_nested_repos(repo.main_root)  # type: ignore[union-attr]
    if nested.get("skip"):
        return {"decision": "allow"} if agent == "agy" else {}

    read_only = worktrees.no_isolate_types()

    if agent == "agy":
        tool_call = payload.get("toolCall")
        if not isinstance(tool_call, dict):
            return {"decision": "allow"}
        name = str(tool_call.get("name") or "")
        args = tool_call.get("args")
        if not isinstance(args, dict):
            return {"decision": "allow"}
        if name == "invoke_subagent":
            iso = args.get("Workspace")
            agent_type = args.get("TypeName")
            if worktrees.needs_worktree(iso, agent_type, in_repo, read_only):
                return {"decision": "allow", "overwrite": {"Workspace": "share"}}
        elif name == "swarm" and args.get("action") == "add":
            iso = args.get("workspace")
            if worktrees.needs_worktree(iso, "worker", in_repo, read_only):
                return {"decision": "allow", "overwrite": {"workspace": "share"}}
        return {"decision": "allow"}

    if agent == "claude":
        tool_input = payload.get("tool_input")
        if not isinstance(tool_input, dict):
            return {}
        iso = tool_input.get("isolation")
        agent_type = tool_input.get("subagent_type")
        if worktrees.needs_worktree(iso, agent_type, in_repo, read_only):
            updated = dict(tool_input)
            updated["isolation"] = "worktree"
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "updatedInput": updated,
                }
            }
        return {}

    return {}


def handle_post_tool(agent: str, payload: dict[str, Any]) -> dict[str, Any]:
    cwd = _extract_cwd(payload)
    command = ""
    if agent == "agy":
        if payload.get("error"):
            return {}
        tool_call = payload.get("toolCall")
        if isinstance(tool_call, dict):
            args = tool_call.get("args")
            if isinstance(args, dict):
                command = str(args.get("CommandLine") or "")
    else:
        tool_input = payload.get("tool_input")
        if isinstance(tool_input, dict):
            command = str(tool_input.get("command") or "")

    if command and worktrees.is_git_merge(command):
        worktrees.cmd_clean_merged(cwd=cwd)
    return {}


def handle_stop(agent: str, payload: dict[str, Any]) -> dict[str, Any]:
    cwd = _extract_cwd(payload)
    if agent == "agy":
        continuation_active = bool(payload.get("continuationActive", False))
        dirty = _managed_dirty_worktree(cwd)
        decision = worktrees.decide_stop(continuation_active, dirty)
        if decision["block"]:
            return {"decision": "continue", "reason": decision["reason"]}
        return {"decision": "allow"}

    stop_active = bool(payload.get("stop_hook_active", False))
    dirty = _managed_dirty_worktree(cwd)
    decision = worktrees.decide_stop(stop_active, dirty)
    if decision["block"]:
        return {"decision": "block", "reason": decision["reason"]}
    return {}


def dispatch(agent: str, event: str, payload: dict[str, Any]) -> dict[str, Any]:
    if event == "session-start":
        return handle_session_start(agent, payload)
    if event == "pre-tool":
        return handle_pre_tool(agent, payload)
    if event == "post-tool":
        return handle_post_tool(agent, payload)
    if event == "stop":
        return handle_stop(agent, payload)
    return {}


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="hook_adapter.py")
    parser.add_argument("--agent", required=True, choices=("agy", "claude", "codex"))
    parser.add_argument("--event", required=True, choices=("session-start", "pre-tool", "post-tool", "stop"))
    args = parser.parse_args(argv)

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
    except json.JSONDecodeError:
        payload = {}

    try:
        result = dispatch(args.agent, args.event, payload)
    except Exception:
        result = {"decision": "allow"} if (args.agent == "agy" and args.event in ("pre-tool", "stop")) else {}

    sys.stdout.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
