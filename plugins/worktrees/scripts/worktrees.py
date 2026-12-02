#!/usr/bin/env python3
"""Cross-agent git worktree manager (pure decision logic + CLI).

Standard library only. UTF-8 everywhere. Cross-platform (Windows, macOS, Linux).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import git_ops  # noqa: E402
from git_ops import (  # noqa: E402
    Repo,
    is_windows,
    lock_step,
    main_checkout_of,
    norm_path,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

WORKTREES_DIR = ".worktrees"
READ_ONLY_AGENTS = (
    "explore",
    "plan",
    "research",
    "claude-code-guide",
    "statusline-setup",
    "scout",
    "reviewer",
)
MAX_SLOT = 99
ACTIVE_FOR_MS = 24 * 60 * 60_000
GONE_GRACE_MS = 10 * 60_000
DEFAULT_PORT_BASE = 4000

PATH_CHAR_RE = re.compile(r"[A-Za-z0-9._-]")
HEX_SHA_RE = re.compile(r"^[0-9a-f]{7,64}$", re.IGNORECASE)
AGENT_PROC_RE = re.compile(
    r"(^|[\\/\s\"'])(claude|codex|agy|antigravity)(\.exe)?([\"'\s]|$)|"
    r"@anthropic-ai[\\/]claude-code|"
    r"@openai[\\/]codex",
    re.IGNORECASE,
)

SESSION_CONTEXT = (
    "Editing agents work in git worktrees on `worktree-*` branches under `.worktrees/`. "
    "Before relying on an agent's work or starting an agent that depends on it, review and merge its branch: "
    "`git merge --ff-only worktree-<name>` for a relay leg, a normal merge otherwise. "
    "Once you merge it, clean merged worktrees automatically or run `worktrees.py tidy`."
)


def start_context(branch: str) -> str:
    return (
        f"You are working in a git worktree on branch `{branch}`. Commit your changes on that branch "
        "before you finish, with a message that says what they are; uncommitted work doesn't reach the "
        "main session. Don't push."
    )


# ---------------------------------------------------------------------------
# Pure logic: agent isolation & nested repos
# ---------------------------------------------------------------------------


def no_isolate_types(*extras: Any) -> set[str]:
    result = {t.strip().lower() for t in READ_ONLY_AGENTS if t.strip()}
    for extra in extras:
        if isinstance(extra, str):
            items = extra.split(",")
        elif isinstance(extra, (list, tuple, set)):
            items = [str(x) for x in extra]
        else:
            continue
        for item in items:
            cleaned = item.strip().lower()
            if cleaned:
                result.add(cleaned)
    return result


def needs_worktree(
    isolation: Optional[str],
    agent_type: Optional[str],
    in_repo: bool,
    read_only: set[str],
) -> bool:
    if isolation is not None and isolation != "" and isolation != "inherit":
        return False
    if not in_repo:
        return False
    kind = agent_type.strip().lower() if isinstance(agent_type, str) and agent_type.strip() else "general-purpose"
    bare = kind.rsplit(":", 1)[-1]
    return kind not in read_only and bare not in read_only


def ignored_dirs(ls_files_out: str, cap: int = 200) -> list[str]:
    out: list[str] = []
    for entry in ls_files_out.replace("\r", "").split("\n"):
        if not entry.endswith("/") or entry.startswith('"'):
            continue
        if ".." in entry.split("/"):
            continue
        out.append(entry[:-1])
        if len(out) >= cap:
            break
    return out


def child_dirs(parent: str, entries: Sequence[dict[str, Any]], cap: int = 200) -> list[str]:
    out: list[str] = []
    for entry in entries:
        if entry.get("kind") == "dir" and not entry.get("is_link") and entry.get("name") != ".git":
            out.append(f"{parent}/{entry['name']}")
            if len(out) >= cap:
                break
    return out


def skip_for_nested(nested: Sequence[str], has_setup: bool) -> bool:
    return len(nested) > 0 and not has_setup


def nested_warning(nested: Sequence[str], script: str) -> str:
    named = ", ".join(nested[:3])
    if len(nested) > 3:
        named += f", +{len(nested) - 3} more"
    return (
        f"worktrees: agents run in the main checkout because this repo ignores nested git repos "
        f"({named}) that a worktree would not contain. Add {script} to create their worktrees."
    )


def setup_script_name(windows: Optional[bool] = None) -> str:
    if windows is None:
        windows = is_windows()
    return ".worktree-setup.ps1" if windows else ".worktree-setup.sh"


# ---------------------------------------------------------------------------
# Pure logic: paths & process matching
# ---------------------------------------------------------------------------


def worktree_root_of(path: str) -> Optional[str]:
    match = re.match(r"^(.*[\\/]\.worktrees[\\/][^\\/]+)", path)
    return match.group(1) if match else None


def managed_worktree_name(path: str, main_root: str, windows: bool) -> Optional[str]:
    prefix = norm_path(main_root, windows) + f"/{WORKTREES_DIR}/"
    p = norm_path(path, windows)
    if not p.startswith(prefix):
        return None
    rest = p[len(prefix) :]
    if not rest or "/" in rest:
        return None
    return rest


def mentions(command: str, path: str, windows: bool) -> bool:
    cmd = norm_path(command, windows)
    target = norm_path(path, windows)
    if not target:
        return False
    start = 0
    while True:
        idx = cmd.find(target, start)
        if idx == -1:
            return False
        before = cmd[idx - 1] if idx > 0 else ""
        after = cmd[idx + len(target)] if idx + len(target) < len(cmd) else ""
        before_ok = before == "" or not (PATH_CHAR_RE.match(before) or before == "/")
        after_ok = after == "" or not PATH_CHAR_RE.match(after)
        if before_ok and after_ok:
            return True
        start = idx + 1


def worktree_mentions(command: str, prefix: str, windows: bool) -> list[str]:
    cmd = norm_path(command, windows)
    found: list[str] = []
    seen: set[str] = set()
    start = 0
    while True:
        idx = cmd.find(prefix, start)
        if idx == -1:
            break
        m = re.match(r"^[^/\"'\s;,]+", cmd[idx + len(prefix) :])
        if m:
            hit = prefix + m.group(0)
            if hit not in seen:
                seen.add(hit)
                found.append(hit)
        start = idx + 1
    return found


def is_agent_process(command: str) -> bool:
    return bool(AGENT_PROC_RE.search(command))


@dataclass(frozen=True)
class Proc:
    pid: int
    ppid: int
    cmd: str
    pgid: Optional[int] = None


@dataclass(frozen=True)
class Listener:
    port: int
    pid: int


@dataclass(frozen=True)
class Snapshot:
    self_pid: int
    procs: list[Proc]
    listeners: list[Listener]


@dataclass(frozen=True)
class Victims:
    roots: list[int]
    tree: list[int]
    spared: list[int]


def ancestors(pid: int, procs: Sequence[Proc]) -> list[int]:
    parent = {p.pid: p.ppid for p in procs}
    seen: list[int] = []
    at = parent.get(pid)
    while at is not None and at > 0 and at not in seen:
        seen.append(at)
        at = parent.get(at)
    return seen


def descendants(pid: int, procs: Sequence[Proc]) -> list[int]:
    out: list[int] = []
    queue = [pid]
    while queue:
        at = queue.pop(0)
        for p in procs:
            if p.ppid == at and p.pid != pid and p.pid not in out:
                out.append(p.pid)
                queue.append(p.pid)
    return out


def select_victims(
    snapshot: Snapshot,
    paths: Sequence[str],
    port_list: Sequence[int],
    windows: bool,
) -> Victims:
    procs = snapshot.procs
    shielded = {snapshot.self_pid, *ancestors(snapshot.self_pid, procs)}
    for p in procs:
        if is_agent_process(p.cmd):
            shielded.add(p.pid)
    port_set = set(port_list)
    listening = {l.pid for l in snapshot.listeners if l.port in port_set}
    matched = [
        p
        for p in procs
        if p.pid not in shielded
        and p.pid > 4
        and (p.pid in listening or any(mentions(p.cmd, path, windows) for path in paths))
    ]
    spared: list[int] = []
    safe: set[int] = set()
    for p in matched:
        if any(d in shielded for d in descendants(p.pid, procs)):
            spared.append(p.pid)
        else:
            safe.add(p.pid)
    roots = sorted(pid for pid in safe if not any(a in safe for a in ancestors(pid, procs)))
    tree: set[int] = set()
    for root in roots:
        for pid in [root, *descendants(root, procs)]:
            if pid not in shielded:
                tree.add(pid)
    return Victims(roots=roots, tree=sorted(tree), spared=spared)


def safe_groups(snapshot: Snapshot, roots: Sequence[int]) -> list[int]:
    shielded = {snapshot.self_pid, *ancestors(snapshot.self_pid, snapshot.procs)}
    for p in snapshot.procs:
        if is_agent_process(p.cmd):
            shielded.add(p.pid)
    shielded_groups = {p.pgid for p in snapshot.procs if p.pid in shielded and p.pgid is not None}
    by_pid = {p.pid: p for p in snapshot.procs}
    out: list[int] = []
    for pid in roots:
        proc = by_pid.get(pid)
        if proc is not None and proc.pgid == pid and pid > 1 and pid not in shielded_groups:
            out.append(pid)
    return out


def parse_windows_snapshot(raw_json: str) -> Snapshot:
    data = json.loads(raw_json)
    raw_procs = data.get("procs")
    if isinstance(raw_procs, dict):
        raw_procs = [raw_procs]
    elif not isinstance(raw_procs, list):
        raw_procs = []
    raw_listen = data.get("listen")
    if isinstance(raw_listen, dict):
        raw_listen = [raw_listen]
    elif not isinstance(raw_listen, list):
        raw_listen = []
    procs = [
        Proc(
            pid=int(p.get("ProcessId", 0)),
            ppid=int(p.get("ParentProcessId", 0)),
            cmd=str(p.get("CommandLine") or ""),
        )
        for p in raw_procs
        if isinstance(p, dict)
    ]
    listeners = [
        Listener(
            port=int(l.get("LocalPort", 0)),
            pid=int(l.get("OwningProcess", 0)),
        )
        for l in raw_listen
        if isinstance(l, dict)
    ]
    return Snapshot(self_pid=int(data.get("self", 0)), procs=procs, listeners=listeners)


def parse_unix_snapshot(text: str) -> Snapshot:
    self_pid = 0
    procs: list[Proc] = []
    listeners: list[Listener] = []
    in_sockets = False
    for line in text.replace("\r", "").split("\n"):
        t = line.strip()
        if not t:
            continue
        if t.startswith("SELF "):
            try:
                self_pid = int(t[5:].strip())
            except ValueError:
                pass
        elif t == "---":
            in_sockets = True
        elif not in_sockets:
            m = re.match(r"^(\d+)\s+(\d+)\s+(\d+)\s+(.*)$", t)
            if m:
                procs.append(Proc(pid=int(m.group(1)), ppid=int(m.group(2)), pgid=int(m.group(3)), cmd=m.group(4)))
        else:
            # ss -ltnpH format
            if "pid=" in t:
                cols = t.split()
                if len(cols) >= 4 and ":" in cols[3]:
                    try:
                        port = int(cols[3].rsplit(":", 1)[-1])
                    except ValueError:
                        continue
                    for pm in re.finditer(r"pid=(\d+)", t):
                        listeners.append(Listener(port=port, pid=int(pm.group(1))))
            else:
                # lsof -nP -iTCP -sTCP:LISTEN format
                cols = t.split()
                if len(cols) >= 9 and cols[1].isdigit():
                    pid = int(cols[1])
                    addr_col = cols[8]
                    if ":" in addr_col:
                        port_part = addr_col.rsplit(":", 1)[-1].split("->", 1)[0]
                        if port_part.isdigit():
                            listeners.append(Listener(port=int(port_part), pid=pid))
    return Snapshot(self_pid=self_pid, procs=procs, listeners=listeners)


# ---------------------------------------------------------------------------
# Pure logic: slots & state
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Slot:
    path: str
    name: str
    at: int


@dataclass
class State:
    slots: dict[str, Slot] = field(default_factory=dict)
    active: dict[str, dict[str, Any]] = field(default_factory=dict)


def port_range(base: int, slot: int) -> tuple[int, int]:
    start = base + slot * 10
    return start, start + 9


def ports(base: int, slot: int) -> list[int]:
    start, _ = port_range(base, slot)
    return list(range(start, start + 10))


def slot_of(state: State, path: str, windows: bool) -> Optional[int]:
    key = norm_path(path, windows)
    for k, slot in state.slots.items():
        if norm_path(slot.path, windows) == key:
            try:
                return int(k)
            except ValueError:
                return None
    return None


def claim_slot(state: State, path: str, name: str, at_ms: int, windows: bool) -> tuple[State, int]:
    held = slot_of(state, path, windows)
    if held is not None:
        return state, held
    slot = 1
    while str(slot) in state.slots:
        slot += 1
    if slot > MAX_SLOT:
        raise RuntimeError(f"all {MAX_SLOT} worktree slots are taken")
    new_slots = dict(state.slots)
    new_slots[str(slot)] = Slot(path=path, name=name, at=at_ms)
    return State(slots=new_slots, active=dict(state.active)), slot


def release_slot(state: State, path: str, windows: bool) -> State:
    held = slot_of(state, path, windows)
    if held is None:
        return state
    new_slots = dict(state.slots)
    new_slots.pop(str(held), None)
    return State(slots=new_slots, active=dict(state.active))


def mark_active(state: State, path: str, at_ms: int, windows: bool) -> State:
    new_active = dict(state.active)
    new_active[norm_path(path, windows)] = {"path": path, "at": at_ms}
    return State(slots=dict(state.slots), active=new_active)


def mark_done(state: State, path: str, windows: bool) -> State:
    new_active = dict(state.active)
    new_active.pop(norm_path(path, windows), None)
    return State(slots=dict(state.slots), active=new_active)


def is_active(state: State, path: str, now_ms: int, windows: bool) -> bool:
    hit = state.active.get(norm_path(path, windows))
    if not isinstance(hit, dict):
        return False
    at = hit.get("at")
    return isinstance(at, (int, float)) and (now_ms - at) < ACTIVE_FOR_MS


def sweep_active(
    state: State,
    now_ms: int,
    finished: Sequence[str],
    gone: Sequence[str],
    windows: bool,
) -> State:
    drop = {norm_path(p, windows) for p in (*finished, *gone)}
    new_active: dict[str, dict[str, Any]] = {}
    for key, val in state.active.items():
        if (now_ms - val["at"]) < ACTIVE_FOR_MS and key not in drop:
            new_active[key] = val
    return State(slots=dict(state.slots), active=new_active)


def parse_state_strict(text: Optional[str]) -> Optional[State]:
    """Parse slots.json strictly. Returns None if present but invalid JSON/schema."""
    if text is None:
        return State()
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(raw, dict):
        return None
    raw_slots = raw.get("slots", {})
    raw_active = raw.get("active", {})
    if not isinstance(raw_slots, dict) or not isinstance(raw_active, dict):
        return None
    parsed_slots: dict[str, Slot] = {}
    for k, v in raw_slots.items():
        if not isinstance(v, dict) or not isinstance(v.get("path"), str):
            return None
        parsed_slots[str(k)] = Slot(
            path=v["path"],
            name=str(v.get("name", "")),
            at=int(v.get("at", 0)),
        )
    parsed_active: dict[str, dict[str, Any]] = {}
    for k, v in raw_active.items():
        if not isinstance(v, dict) or not isinstance(v.get("path"), str) or not isinstance(v.get("at"), (int, float)):
            return None
        parsed_active[str(k)] = {"path": v["path"], "at": int(v["at"])}
    return State(slots=parsed_slots, active=parsed_active)


def serialize_state(state: State) -> str:
    payload = {
        "slots": {k: {"path": v.path, "name": v.name, "at": v.at} for k, v in state.slots.items()},
        "active": state.active,
    }
    return json.dumps(payload, indent=2) + "\n"


# ---------------------------------------------------------------------------
# Pure logic: .worktreeinclude & create planning
# ---------------------------------------------------------------------------


def included_files(candidates: Sequence[str], check_ignore_out: str) -> list[str]:
    ignored = {line for line in check_ignore_out.replace("\r", "").split("\n") if line}
    out: list[str] = []
    for f in candidates:
        if f not in ignored:
            continue
        if re.match(r"^([\\/]|[A-Za-z]:)", f):
            continue
        if ".." in re.split(r"[\\/]", f):
            continue
        out.append(f)
    return out


def plan_create(path_exists: bool, branch_exists: bool, head: Optional[str]) -> dict[str, str]:
    if path_exists:
        return {"kind": "reuse"}
    if branch_exists:
        return {"kind": "add-branch"}
    if head is None or not HEX_SHA_RE.match(head.strip()):
        return {"kind": "default"}
    return {"kind": "add-new", "base": head.strip()}


# ---------------------------------------------------------------------------
# Pure logic: shell command merge detection
# ---------------------------------------------------------------------------


def without_bodies(command: str) -> str:
    lines = command.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        ps = re.search(r"@['\"][ \t\r]*$", line)
        if ps:
            out.append(line[: ps.start()])
            j = i + 1
            while j < len(lines) and not re.match(r"^['\"]@", lines[j]):
                j += 1
            if j >= len(lines):
                break
            rest = lines[j][2:]
            if rest.strip():
                out.append(rest)
            i = j + 1
            continue
        out.append(line)
        ends: list[tuple[str, bool]] = []
        for m in re.finditer(r"(?<!<)<<(?!<)(-?)[ \t]*(?:'([^']*)'|\"([^\"]*)\"|([A-Za-z_]\w*))", line):
            word = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4))
            ends.append((word, m.group(1) == "-"))
        stop = False
        for word, dash in ends:
            j = i + 1
            while j < len(lines):
                cand = lines[j].rstrip("\r")
                if dash:
                    cand = cand.lstrip("\t")
                if cand == word:
                    break
                j += 1
            if j >= len(lines):
                stop = True
                break
            i = j
        if stop:
            break
        i += 1
    return "\n".join(out)


def is_git_merge(command: str) -> bool:
    text = without_bodies(command)
    stack: list[dict[str, Any]] = [{"kind": "top", "words": [], "word": "", "has": False, "q": "", "depth": 0}]
    cmds: list[list[str]] = []

    def flush(f: dict[str, Any]) -> None:
        if f["has"]:
            f["words"].append(f["word"])
        f["word"] = ""
        f["has"] = False

    def end(f: dict[str, Any]) -> None:
        flush(f)
        if f["words"]:
            cmds.append(f["words"])
        f["words"] = []

    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        f = stack[-1]
        nxt = text[i + 1] if i + 1 < n else None
        if f["q"] == "'":
            if c == "'":
                f["q"] = ""
            else:
                f["word"] += c
            i += 1
            continue
        if f["q"] == '"':
            if c == '"':
                f["q"] = ""
            elif c == "\\":
                if nxt is not None and nxt in '\\"$`':
                    f["word"] += nxt
                    i += 2
                    continue
                f["word"] += c
            elif c == "$" and nxt == "(":
                stack.append({"kind": "sub", "words": [], "word": "", "has": False, "q": "", "depth": 0})
                i += 2
                continue
            elif c == "`":
                stack.append({"kind": "bt", "words": [], "word": "", "has": False, "q": "", "depth": 0})
            else:
                f["word"] += c
            i += 1
            continue

        if c in ("'", '"'):
            f["q"] = c
            f["has"] = True
        elif c == "\\":
            if nxt is not None:
                f["word"] += nxt
                f["has"] = True
                i += 2
                continue
        elif c == "$" and nxt == "(":
            end(f)
            f["depth"] += 1
            i += 2
            continue
        elif c == "(":
            end(f)
            f["depth"] += 1
        elif c == ")":
            end(f)
            if f["depth"] > 0:
                f["depth"] -= 1
            elif f["kind"] == "sub":
                stack.pop()
        elif c == "`":
            end(f)
            if f["kind"] == "bt":
                stack.pop()
        elif c in ("\n", ";", "|", "&"):
            end(f)
        elif c in (" ", "\t", "\r"):
            flush(f)
        else:
            f["word"] += c
            f["has"] = True
        i += 1

    if len(stack) != 1 or stack[0]["q"] != "":
        return False
    end(stack[0])

    git_flags_with_arg = {
        "-C",
        "-c",
        "--git-dir",
        "--work-tree",
        "--namespace",
        "--super-prefix",
        "--config-env",
    }
    for words in cmds:
        k = 0
        while k < len(words) and re.match(r"^[A-Za-z_]\w*=", words[k]):
            k += 1
        if k >= len(words):
            continue
        exe = words[k]
        if not (exe in ("git", "git.exe") or re.search(r"[\\/]git(\.exe)?$", exe, re.IGNORECASE)):
            continue
        k += 1
        while k < len(words):
            w = words[k]
            if not w.startswith("-"):
                if w == "merge":
                    return True
                break
            if w in git_flags_with_arg:
                k += 2
                continue
            k += 1
    return False


# ---------------------------------------------------------------------------
# Pure logic: worktree parsing, cherry, tidy, self-clean, stop
# ---------------------------------------------------------------------------


def cherry_merged(exit_code: int, stdout: str) -> bool:
    if exit_code != 0:
        return False
    lines = [line for line in stdout.replace("\r", "").split("\n") if line]
    return bool(lines) and all(line.startswith("- ") for line in lines)


@dataclass
class Worktree:
    path: str
    head: Optional[str] = None
    branch: Optional[str] = None
    locked: Optional[str] = None
    prunable: bool = False
    bare: bool = False


def parse_worktrees(porcelain: str) -> list[Worktree]:
    out: list[Worktree] = []
    cur: Optional[Worktree] = None
    for line in porcelain.replace("\r", "").split("\n"):
        if line.startswith("worktree "):
            cur = Worktree(path=line[9:])
            out.append(cur)
        elif cur is None:
            continue
        elif line.startswith("HEAD "):
            cur.head = line[5:]
        elif line.startswith("branch "):
            cur.branch = re.sub(r"^refs/heads/", "", line[7:])
        elif line == "locked" or line.startswith("locked "):
            cur.locked = line[7:] or "locked"
        elif line == "prunable" or line.startswith("prunable "):
            cur.prunable = True
        elif line == "bare":
            cur.bare = True
    return out


@dataclass(frozen=True)
class BranchWorktreeInfo:
    path: str
    exists: bool
    dirty: bool
    locked: Optional[str]
    is_main: bool
    is_session: bool
    is_active: bool = False


@dataclass(frozen=True)
class BranchFacts:
    branch: str
    is_protected: bool
    git_merged: bool
    unpushed: int
    pr_numbers: Optional[list[int]] = None
    ahead: Optional[int] = None
    in_merged_pr: Optional[int] = None
    content_merged: Optional[bool] = None
    worktree: Optional[BranchWorktreeInfo] = None
    remote_safe: Optional[bool] = None


@dataclass(frozen=True)
class BranchPlan:
    kind: str  # "skip" | "delete"
    branch: str
    reason: str = ""
    via: str = ""
    worktree_path: Optional[str] = None
    prune: bool = False
    allow_force: bool = False
    delete_remote: bool = False
    remote_note: Optional[str] = None


def decide_branch(f: BranchFacts) -> BranchPlan:
    def skip(reason: str) -> BranchPlan:
        return BranchPlan(kind="skip", branch=f.branch, reason=reason)

    if f.is_protected:
        return skip("default or checked-out branch")
    if f.worktree and f.worktree.is_main:
        return skip("checked out in the main checkout")
    if f.worktree and f.worktree.is_session:
        return skip("this session works in its worktree")

    pr_merged = f.pr_numbers is not None and len(f.pr_numbers) > 0
    agent = f.branch.startswith("worktree-")
    by_ancestry = f.git_merged and agent
    by_content = not pr_merged and not by_ancestry and agent and f.content_merged is True
    by_squash = (
        not pr_merged
        and not by_ancestry
        and agent
        and f.content_merged is None
        and f.in_merged_pr is not None
    )

    if not pr_merged and not by_ancestry and not by_content and not by_squash:
        if agent and f.content_merged is False:
            return skip("not merged: merging it into the default branch would change files")
        gh_note = " (gh unavailable)" if f.pr_numbers is None else ""
        if f.git_merged:
            return skip(f"no merged PR{gh_note}; only worktree-* branches count as merged by being in the default branch")
        if f.pr_numbers is not None:
            return skip("no merged PR, and not in the default branch")
        return skip("not in the default branch (gh unavailable)")

    if pr_merged:
        via = f"PR #{f.pr_numbers[0]}"  # type: ignore[index]
    elif by_ancestry:
        via = "in the default branch"
    elif by_content:
        via = "content in the default branch"
    else:
        via = f"in merged PR #{f.in_merged_pr}"

    also = f" ({via})" if (by_content or by_squash) else ""
    if f.worktree and f.worktree.locked is not None:
        return skip(f"worktree is locked ({f.worktree.locked}){also}")
    if f.worktree and f.worktree.is_active:
        return skip(f"its agent has not stopped yet{also}")
    if f.worktree and f.worktree.dirty:
        return skip(f"worktree has uncommitted changes{also}")
    if f.unpushed > 0 and not by_content:
        s = "" if f.unpushed == 1 else "s"
        return skip(f"{f.unpushed} commit{s} on no remote and in no merged PR")

    return BranchPlan(
        kind="delete",
        branch=f.branch,
        via=via,
        worktree_path=f.worktree.path if (f.worktree and f.worktree.exists) else None,
        prune=bool(f.worktree and not f.worktree.exists),
        allow_force=True,
        delete_remote=f.remote_safe is True,
        remote_note="remote branch has commits outside the merge; left it" if f.remote_safe is False else None,
    )


def find_merged_pr(
    tip: str,
    heads: Sequence[tuple[int, str]],
    present: set[str],
    contains: set[str],
) -> Optional[int]:
    for number, head in heads:
        if head in present and (head == tip or head in contains):
            return number
    return None


@dataclass(frozen=True)
class MainSync:
    kind: str  # "none" | "update-ref" | "merge-ff"
    reason: Optional[str] = None
    from_sha: Optional[str] = None
    to_sha: Optional[str] = None
    worktree: Optional[str] = None


def decide_main_sync(
    branch: str,
    local_sha: Optional[str],
    remote_sha: Optional[str],
    behind: bool,
    checked_out_path: Optional[str],
    checked_out_dirty: bool,
) -> MainSync:
    if local_sha is None or remote_sha is None or local_sha == remote_sha:
        return MainSync(kind="none")
    if not behind:
        return MainSync(kind="none", reason=f"{branch} has commits not on origin/{branch}; not fast-forwarded")
    if checked_out_path is None:
        return MainSync(kind="update-ref", from_sha=local_sha, to_sha=remote_sha)
    if checked_out_dirty:
        return MainSync(
            kind="none",
            reason=f"{branch} is behind origin but its checkout has uncommitted changes; not fast-forwarded",
        )
    return MainSync(kind="merge-ff", worktree=checked_out_path, to_sha=remote_sha)


def describe_plan(plan: BranchPlan) -> str:
    if plan.kind == "skip":
        return f"skip {plan.branch}: {plan.reason}"
    parts: list[str] = []
    if plan.worktree_path:
        parts.append(f"remove worktree {plan.worktree_path}")
    elif plan.prune:
        parts.append("prune its missing worktree")
    parts.append("delete branch")
    if plan.delete_remote:
        parts.append(f"delete origin/{plan.branch}")
    if plan.remote_note:
        parts.append(plan.remote_note)
    return f"{plan.branch} ({plan.via}): {'; '.join(parts)}"


def unmerged_agent_work(facts: Sequence[BranchFacts]) -> list[str]:
    out: list[str] = []
    for f in facts:
        if not f.branch.startswith("worktree-") or f.is_protected or f.git_merged:
            continue
        if f.pr_numbers and len(f.pr_numbers) > 0:
            continue
        if not (f.content_merged is False or (f.content_merged is None and f.in_merged_pr is None)):
            continue
        if f.worktree and (f.worktree.is_main or f.worktree.is_session or f.worktree.is_active):
            continue
        if (f.ahead or 0) > 0:
            s = "" if f.ahead == 1 else "s"
            out.append(f"unmerged agent work: {f.branch} ({f.ahead} commit{s})")
    return out


@dataclass(frozen=True)
class SelfCleanFacts:
    path: str
    registered: bool
    branch: Optional[str]
    locked: Optional[str]
    is_session: bool
    active: bool
    dirty: bool
    in_main: Optional[str]  # "ancestor" | "tree" | "cherry" | None
    main_branch: Optional[str]


@dataclass(frozen=True)
class SelfCleanPlan:
    kind: str  # "remove" | "skip"
    path: str
    branch: Optional[str] = None
    delete_flag: Optional[str] = None
    reason: str = ""
    forget: bool = False


def decide_self_clean(f: SelfCleanFacts) -> SelfCleanPlan:
    def skip(reason: str, forget: bool = False) -> SelfCleanPlan:
        return SelfCleanPlan(kind="skip", path=f.path, reason=reason, forget=forget)

    if f.is_session:
        return skip("the session works in it", forget=True)
    if not f.registered:
        return skip("no longer a registered worktree", forget=True)
    if not f.branch or not f.branch.startswith("worktree-"):
        return skip(f"not on a worktree-* branch ({f.branch or 'detached'})")
    if f.active:
        return skip("its agent has not stopped yet")
    if f.locked is not None:
        return skip(f"locked ({f.locked})")
    if f.dirty:
        return skip("uncommitted changes")
    if f.in_main is None:
        return skip(f"{f.branch} is not in the main checkout's HEAD yet")
    if f.main_branch is None:
        return skip("the main checkout is on no branch (detached or unreadable)")
    if f.in_main == "ancestor":
        return SelfCleanPlan(kind="remove", path=f.path, branch=f.branch, delete_flag="-d")
    if f.main_branch.startswith("worktree-"):
        return skip(f"{f.branch} is not in the main checkout's HEAD yet")
    return SelfCleanPlan(kind="remove", path=f.path, branch=f.branch, delete_flag="-D")


@dataclass(frozen=True)
class DirtyWorktree:
    path: str
    branch: str
    files: int


def count_changes(porcelain: str) -> int:
    return sum(1 for line in porcelain.replace("\r", "").split("\n") if line.strip())


def decide_stop(continuation_active: bool, dirty: Optional[DirtyWorktree]) -> dict[str, Any]:
    if dirty is None or dirty.files <= 0 or continuation_active:
        return {"block": False, "reason": ""}
    s = "" if dirty.files == 1 else "s"
    reason = (
        f"Your worktree `{dirty.path}` has uncommitted changes ({dirty.files} file{s}). "
        f"Commit them on `{dirty.branch}` with a message that says what they are, then finish."
    )
    return {"block": True, "reason": reason}


# ---------------------------------------------------------------------------
# Impure operations
# ---------------------------------------------------------------------------


def now_ms() -> int:
    return int(time.time() * 1000)


def load_state(repo: Repo) -> Optional[State]:
    text = git_ops.read_text_utf8(git_ops.state_file(repo))
    return parse_state_strict(text)


def update_state(repo: Repo, fn) -> tuple[bool, Any]:
    lock_path = git_ops.lock_dir(repo)
    git_ops.acquire_lock(lock_path)
    try:
        current = load_state(repo)
        if current is None:
            return False, None
        new_state, value = fn(current)
        git_ops.write_text_utf8(git_ops.state_file(repo), serialize_state(new_state))
        return True, value
    finally:
        git_ops.release_lock(lock_path)


def copy_included(repo: Repo, dst_path: str) -> str:
    include_file = Path(repo.main_root) / ".worktreeinclude"
    if not include_file.is_file():
        return ""
    listed = git_ops.git_raw(
        repo.main_root,
        "ls-files",
        "--others",
        "--ignored",
        f"--exclude-from={include_file}",
    )
    candidates = [line for line in listed.stdout.split("\n") if line]
    if not candidates:
        return ".worktreeinclude matched no files"
    checked = git_ops.git_raw(
        repo.main_root,
        "check-ignore",
        "--stdin",
        stdin_text="\n".join(candidates) + "\n",
    )
    files = included_files(candidates, checked.stdout)
    if not files:
        return ".worktreeinclude matched no ignored files"
    count, err = git_ops.copy_files(repo.main_root, dst_path, files)
    if err:
        return f".worktreeinclude copy failed: {err}"
    return f"copied {count} .worktreeinclude file(s)"


def check_nested_repos(cwd: Optional[str] = None) -> dict[str, Any]:
    repo = git_ops.repo_at(cwd)
    if repo is None:
        return {"in_repo": False, "nested": [], "has_setup": False, "skip": False, "warning": ""}
    ls = git_ops.git_raw(
        repo.main_root,
        "-c",
        "core.quotePath=false",
        "ls-files",
        "--others",
        "--ignored",
        "--exclude-standard",
        "--directory",
    )
    if not ls.ok:
        return {"in_repo": True, "nested": [], "has_setup": False, "skip": False, "warning": ""}
    nested: list[str] = []
    main = Path(repo.main_root)
    for rel in ignored_dirs(ls.stdout):
        if (main / rel / ".git").exists():
            nested.append(rel)
            continue
        entries = git_ops.list_dir_entries(main / rel)
        for child in child_dirs(rel, entries):
            if (main / child / ".git").exists():
                nested.append(child)
    script = setup_script_name()
    has_setup = (main / script).is_file()
    skip = skip_for_nested(nested, has_setup)
    warning = nested_warning(nested, script) if skip else ""
    return {
        "in_repo": True,
        "nested": nested,
        "has_setup": has_setup,
        "skip": skip,
        "script": script,
        "warning": warning,
    }


def stop_worktree_processes(
    paths: Sequence[str],
    port_list: Sequence[int],
    dry_run: bool = False,
) -> list[str]:
    if not paths and not port_list:
        return []
    windows = is_windows()
    raw = git_ops.probe_processes(windows=windows, with_ports=bool(port_list))
    if raw is None:
        return ["could not list processes; stopped nothing"]
    try:
        snap = parse_windows_snapshot(raw) if windows else parse_unix_snapshot(raw)
    except (ValueError, KeyError, json.JSONDecodeError):
        return ["could not parse process snapshot; stopped nothing"]
    victims = select_victims(snap, paths, port_list, windows)
    by_pid = {p.pid: p.cmd for p in snap.procs}

    def label(pid: int) -> str:
        return f"{pid} {by_pid.get(pid, '')[:80]}".strip()

    notes = [f"spared {label(pid)}: its tree holds a host agent process" for pid in victims.spared]
    if not victims.roots:
        return notes
    if dry_run:
        return [*notes, *(f"would stop {label(pid)}" for pid in victims.roots)]
    groups = [] if windows else safe_groups(snap, victims.roots)
    git_ops.kill_processes(victims.roots, victims.tree, groups, windows=windows)
    return [*notes, *(f"stopped {label(pid)}" for pid in victims.roots)]


def clean_worktree_runtime(
    repo: Repo,
    wt_path: str,
    port_base: int,
    release: bool,
) -> list[str]:
    windows = is_windows()
    state = load_state(repo)
    slot = slot_of(state, wt_path, windows) if state is not None else None
    port_list = ports(port_base, slot) if slot is not None else []
    notes = stop_worktree_processes([wt_path], port_list, dry_run=False)
    free_slot = slot is not None and (release or not Path(wt_path).exists())
    if state is not None and (free_slot or norm_path(wt_path, windows) in state.active):
        def _upd(s: State):
            next_s = release_slot(s, wt_path, windows) if free_slot else s
            return mark_done(next_s, wt_path, windows), None

        update_state(repo, _upd)
    return notes


def run_setup_script(
    repo: Repo,
    wt_path: str,
    name: str,
    slot: int,
    port_base: int,
) -> Optional[str]:
    windows = is_windows()
    script_name = setup_script_name(windows)
    script_path = Path(repo.main_root) / script_name
    if not script_path.is_file():
        return None
    env = {
        "WORKTREE_PATH": wt_path,
        "WORKTREE_NAME": name,
        "WORKTREE_SLOT": str(slot),
        "PORT_BASE": str(port_base + slot * 10),
        "REPO_ROOT": repo.main_root,
    }
    if windows:
        argv = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)]
    else:
        argv = ["sh", str(script_path)]
    res = git_ops.run_cmd(argv, cwd=wt_path, env=env, timeout=600.0)
    if res.ok:
        return f"ran {script_name}"
    err_line = (res.stderr or res.stdout).replace("\r", "").strip().split("\n", 1)[0]
    return f"{script_name} failed (exit {res.exit_code}): {err_line}"


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def cmd_create(
    name: str,
    from_ref: Optional[str] = None,
    port_base: int = DEFAULT_PORT_BASE,
    cwd: Optional[str] = None,
    mark_as_active: bool = False,
) -> dict[str, Any]:
    repo = git_ops.repo_at(cwd)
    if repo is None:
        raise RuntimeError("not inside a git repository")
    clean_name = name.strip()
    if not clean_name or "/" in clean_name or "\\" in clean_name or clean_name in (".", ".."):
        raise RuntimeError(f"invalid worktree name: {name!r}")
    branch = f"worktree-{clean_name}"
    wt_path = str(Path(repo.main_root) / WORKTREES_DIR / clean_name)
    windows = is_windows()

    path_exists = Path(wt_path).exists()
    branch_exists = git_ops.git(repo.main_root, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}").ok
    if from_ref:
        head_res = git_ops.git(repo.main_root, "rev-parse", "--verify", from_ref)
    else:
        head_res = git_ops.git(repo.main_root, "rev-parse", "--verify", "HEAD")
    head_sha = head_res.stdout if head_res.ok else None
    plan = plan_create(path_exists, branch_exists, head_sha)

    notes: list[str] = []
    if plan["kind"] == "reuse":
        notes.append(f"reusing existing worktree at {wt_path}")
    else:
        Path(wt_path).parent.mkdir(parents=True, exist_ok=True)
        if plan["kind"] == "add-branch":
            res = git_ops.git(repo.main_root, "worktree", "add", wt_path, branch)
        elif plan["kind"] == "add-new":
            res = git_ops.git(repo.main_root, "worktree", "add", "-b", branch, wt_path, plan["base"])
        else:
            res = git_ops.git(repo.main_root, "worktree", "add", "-b", branch, wt_path)
        if not res.ok:
            raise RuntimeError(f"git worktree add failed: {res.stderr}")
        inc_note = copy_included(repo, wt_path)
        if inc_note:
            notes.append(inc_note)

    ts = now_ms()

    def _claim(s: State):
        s2, slot_num = claim_slot(s, wt_path, clean_name, ts, windows)
        if mark_as_active:
            s2 = mark_active(s2, wt_path, ts, windows)
        return s2, slot_num

    ok_state, slot = update_state(repo, _claim)
    if not ok_state or slot is None:
        raise RuntimeError(f"slots.json unreadable at {git_ops.state_file(repo)}; refusing to overwrite")

    if plan["kind"] != "reuse":
        setup_note = run_setup_script(repo, wt_path, clean_name, slot, port_base)
        if setup_note:
            notes.append(setup_note)

    p_start, p_end = port_range(port_base, slot)
    return {
        "path": wt_path,
        "branch": branch,
        "slot": slot,
        "port_base": p_start,
        "port_end": p_end,
        "notes": notes,
    }


def cmd_clean_merged(
    cwd: Optional[str] = None,
    port_base: int = DEFAULT_PORT_BASE,
) -> dict[str, Any]:
    repo = git_ops.repo_at(cwd)
    if repo is None:
        return {"removed": [], "kept": [], "notes": []}
    windows = is_windows()
    state = load_state(repo)
    if state is None:
        return {
            "removed": [],
            "kept": [],
            "notes": [f"slots.json unreadable at {git_ops.state_file(repo)}; skipped clean-merged"],
        }

    skip_roots = {norm_path(repo.main_root, windows), norm_path(repo.top, windows)}
    wt_out = git_ops.git_raw(repo.main_root, "worktree", "list", "--porcelain")
    if not wt_out.ok:
        return {"removed": [], "kept": [], "notes": []}
    worktrees = parse_worktrees(wt_out.stdout)

    main_branch_res = git_ops.git(repo.main_root, "branch", "--show-current")
    main_branch = main_branch_res.stdout if (main_branch_res.ok and main_branch_res.stdout) else None
    main_tree_res = git_ops.git(repo.main_root, "rev-parse", "HEAD^{tree}")
    main_tree = main_tree_res.stdout if main_tree_res.ok else ""

    def in_main_by(branch: str, allow_cherry: bool) -> Optional[str]:
        if git_ops.git(repo.main_root, "merge-base", "--is-ancestor", branch, "HEAD").ok:
            return "ancestor"
        if main_tree and git_ops.merges_to_same_tree(repo.main_root, "HEAD", main_tree, branch) is True:
            return "tree"
        if allow_cherry:
            ch = git_ops.git_raw(repo.main_root, "cherry", "HEAD", branch)
            if cherry_merged(ch.exit_code, ch.stdout):
                return "cherry"
        return None

    ts = now_ms()
    removed: list[str] = []
    kept: list[str] = []
    notes: list[str] = []
    finished_paths: list[str] = []

    for wt in worktrees:
        if managed_worktree_name(wt.path, repo.main_root, windows) is None:
            continue
        if norm_path(wt.path, windows) in skip_roots:
            continue
        active = is_active(state, wt.path, ts, windows)
        if active or not wt.branch or not wt.branch.startswith("worktree-"):
            continue
        dirty = False
        if wt.locked is None:
            st = git_ops.git_raw(wt.path, "status", "--porcelain")
            dirty = (not st.ok) or bool(st.stdout.strip())
        in_main = in_main_by(wt.branch, allow_cherry=(wt.locked is None and not dirty))
        plan = decide_self_clean(
            SelfCleanFacts(
                path=wt.path,
                registered=True,
                branch=wt.branch,
                locked=wt.locked,
                is_session=False,
                active=False,
                dirty=dirty,
                in_main=in_main,
                main_branch=main_branch,
            )
        )
        if plan.kind == "skip":
            if in_main is not None:
                kept.append(f"{wt.path} ({plan.reason})")
            continue
        notes.extend(clean_worktree_runtime(repo, wt.path, port_base, release=True))
        ok_rm, err_rm, rm_note = git_ops.remove_worktree(repo.main_root, wt.path, windows=windows)
        if rm_note:
            notes.append(rm_note)
        if not ok_rm:
            notes.append(f"could not remove {wt.path}: {err_rm}")
            continue
        finished_paths.append(wt.path)
        del_res = git_ops.git(repo.main_root, "branch", plan.delete_flag or "-d", plan.branch or wt.branch)
        if del_res.ok:
            removed.append(wt.branch)
        else:
            removed.append(f"{wt.branch}'s worktree (branch kept: git branch {plan.delete_flag} refused)")

    registered = {norm_path(w.path, windows) for w in worktrees}
    gone = [
        v["path"]
        for key, v in state.active.items()
        if (ts - v["at"]) >= GONE_GRACE_MS and key not in registered and not Path(v["path"]).exists()
    ]
    if finished_paths or gone:
        update_state(repo, lambda s: (sweep_active(s, ts, finished_paths, gone, windows), None))

    return {"removed": removed, "kept": kept, "notes": notes}


def cmd_tidy(
    cwd: Optional[str] = None,
    dry_run: bool = False,
    port_base: int = DEFAULT_PORT_BASE,
    no_fetch: bool = False,
) -> dict[str, Any]:
    repo = git_ops.repo_at(cwd)
    if repo is None:
        return {"lines": ["not inside a git repository"], "removed": [], "unmerged": [], "acted": False}
    windows = is_windows()
    state = load_state(repo)
    if state is None:
        return {
            "lines": [
                f"slots.json unreadable at {git_ops.state_file(repo)}: nothing removed. "
                "Delete it once no agents are running, and the next create starts it fresh."
            ],
            "removed": [],
            "unmerged": [],
            "acted": False,
        }

    lines: list[str] = []
    acted = False
    if not no_fetch:
        if not git_ops.git(repo.top, "fetch", "--prune", "origin").ok:
            lines.append("git fetch failed; using remote branches as last fetched")

    head_sym = git_ops.git(repo.top, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    default_branch = re.sub(r"^origin/", "", head_sym.stdout) if (head_sym.ok and head_sym.stdout) else "main"
    current = git_ops.git(repo.top, "branch", "--show-current").stdout
    worktrees = parse_worktrees(git_ops.git_raw(repo.top, "worktree", "list", "--porcelain").stdout)
    main_wt_entry = worktrees[0] if worktrees else None

    locals_raw = git_ops.git_raw(repo.top, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads").stdout
    locals_list: list[tuple[str, str]] = []
    for line in locals_raw.split("\n"):
        parts = line.strip().split(" ", 1)
        if len(parts) == 2:
            locals_list.append((parts[0], parts[1]))

    remotes_raw = git_ops.git_raw(repo.top, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/remotes/origin").stdout
    remotes: dict[str, str] = {}
    for line in remotes_raw.split("\n"):
        parts = line.strip().split(" ", 1)
        if len(parts) == 2:
            remotes[parts[0]] = parts[1]

    merged_ref = f"origin/{default_branch}" if f"origin/{default_branch}" in remotes else default_branch
    git_merged = set(
        git_ops.git_raw(repo.top, "branch", "--merged", merged_ref, "--format=%(refname:short)").stdout.split("\n")
    )
    has_gh = git_ops.gh_available(repo.top)

    def is_ancestor(a: str, b: str) -> bool:
        return git_ops.git(repo.top, "merge-base", "--is-ancestor", a, b).ok

    tree_res = git_ops.git(repo.top, "rev-parse", f"{merged_ref}^{{tree}}")
    main_tree = tree_res.stdout if (tree_res.ok and tree_res.stdout) else None

    merged_heads: list[tuple[int, str]] = []
    present: set[str] = set()
    in_heads: set[str] = set()
    if has_gh and any(b.startswith("worktree-") for b, _ in locals_list):
        prs = git_ops.gh_merged_prs(repo.top, limit=100) or []
        for pr in prs:
            if isinstance(pr.get("number"), int) and isinstance(pr.get("headRefOid"), str):
                merged_heads.append((pr["number"], pr["headRefOid"]))
        if merged_heads:
            check = git_ops.git_raw(
                repo.top,
                "cat-file",
                "--batch-check=%(objectname) %(objecttype)",
                stdin_text="\n".join(h for _, h in merged_heads) + "\n",
            )
            for line in check.stdout.split("\n"):
                parts = line.strip().split(" ")
                if len(parts) == 2 and parts[1] == "commit":
                    present.add(parts[0])
            if present:
                listed = git_ops.git_raw(repo.top, "rev-list", *present, "--not", merged_ref)
                if listed.ok:
                    in_heads = {line for line in listed.stdout.split("\n") if line}

    local_main = next((sha for b, sha in locals_list if b == default_branch), None)
    remote_main = remotes.get(f"origin/{default_branch}")
    default_wt = next((w for w in worktrees if w.branch == default_branch), None)
    default_wt_dirty = False
    if default_wt is not None:
        if Path(default_wt.path).exists():
            st = git_ops.git_raw(default_wt.path, "status", "--porcelain", "--untracked-files=no")
            default_wt_dirty = (not st.ok) or bool(st.stdout.strip())
        else:
            default_wt_dirty = True

    sync = decide_main_sync(
        branch=default_branch,
        local_sha=local_main,
        remote_sha=remote_main,
        behind=bool(local_main and remote_main and is_ancestor(local_main, remote_main)),
        checked_out_path=default_wt.path if default_wt else None,
        checked_out_dirty=default_wt_dirty,
    )

    ts = now_ms()
    facts: list[BranchFacts] = []
    for branch, tip in locals_list:
        wt = next((w for w in worktrees if w.branch == branch), None)
        protected_set = {default_branch, "main", "master", current}
        if main_wt_entry and main_wt_entry.branch:
            protected_set.add(main_wt_entry.branch)
        is_protected = branch in protected_set

        pr_numbers: Optional[list[int]] = None
        pr_heads: list[str] = []
        if has_gh and not is_protected:
            prs = git_ops.gh_merged_prs(repo.top, head=branch, limit=10)
            if prs is not None:
                pr_numbers = [p["number"] for p in prs if isinstance(p.get("number"), int)]
                pr_heads = [p["headRefOid"] for p in prs if isinstance(p.get("headRefOid"), str)]

        content_merged: Optional[bool] = None
        if branch.startswith("worktree-") and not is_protected and branch not in git_merged and main_tree:
            content_merged = git_ops.merges_to_same_tree(repo.top, merged_ref, main_tree, branch)

        unpushed = 0
        in_merged_pr: Optional[int] = None
        if not is_protected:
            in_merged_head = False
            if (
                content_merged is None
                and branch.startswith("worktree-")
                and not pr_numbers
                and branch not in git_merged
                and (tip in in_heads or tip in present)
            ):
                contains = {h for _, h in merged_heads if h in present and h != tip and is_ancestor(tip, h)}
                in_merged_pr = find_merged_pr(tip, merged_heads, present, contains)
                if in_merged_pr is not None:
                    in_merged_head = True
                    match_head = next((h for num, h in merged_heads if num == in_merged_pr), None)
                    if match_head:
                        pr_heads.append(match_head)
            for h in pr_heads:
                if h == tip or is_ancestor(tip, h):
                    in_merged_head = True
            if not in_merged_head:
                cnt_res = git_ops.git(repo.top, "rev-list", "--count", branch, "--not", "--remotes")
                unpushed = int(cnt_res.stdout) if (cnt_res.ok and cnt_res.stdout.isdigit()) else 0

        ahead: Optional[int] = None
        if branch.startswith("worktree-") and not is_protected:
            ah_res = git_ops.git(repo.top, "rev-list", "--count", branch, "--not", merged_ref)
            ahead = int(ah_res.stdout) if (ah_res.ok and ah_res.stdout.isdigit()) else 0

        wt_info: Optional[BranchWorktreeInfo] = None
        if wt is not None:
            exists = (not wt.prunable) and Path(wt.path).exists()
            dirty = False
            if exists:
                st = git_ops.git_raw(wt.path, "status", "--porcelain")
                dirty = (not st.ok) or bool(st.stdout.strip())
            wt_info = BranchWorktreeInfo(
                path=wt.path,
                exists=exists,
                dirty=dirty,
                locked=wt.locked,
                is_main=(wt is main_wt_entry),
                is_session=(norm_path(wt.path, windows) == norm_path(repo.top, windows)),
                is_active=is_active(state, wt.path, ts, windows),
            )

        remote_safe: Optional[bool] = None
        remote_tip = remotes.get(f"origin/{branch}")
        if remote_tip is not None:
            safe = False
            if pr_numbers is not None or in_merged_pr is not None:
                for h in pr_heads:
                    if h == remote_tip or is_ancestor(remote_tip, h):
                        safe = True
            if not safe:
                safe = is_ancestor(remote_tip, merged_ref)
            if not safe and content_merged is True:
                safe = is_ancestor(remote_tip, tip)
            remote_safe = safe

        facts.append(
            BranchFacts(
                branch=branch,
                is_protected=is_protected,
                git_merged=(branch in git_merged),
                unpushed=unpushed,
                pr_numbers=pr_numbers,
                ahead=ahead,
                in_merged_pr=in_merged_pr,
                content_merged=content_merged,
                worktree=wt_info,
                remote_safe=remote_safe,
            )
        )

    if sync.kind == "none" and sync.reason:
        lines.append(sync.reason)
    elif sync.kind != "none" and sync.to_sha:
        what = f"fast-forward {default_branch} to origin/{default_branch} ({sync.to_sha[:7]})"
        if dry_run:
            lines.append(f"would: {what}")
        else:
            if sync.kind == "update-ref":
                done = git_ops.git(repo.top, "update-ref", f"refs/heads/{default_branch}", sync.to_sha, sync.from_sha or "")
            else:
                done = git_ops.git(sync.worktree, "merge", "--ff-only", sync.to_sha)
            if done.ok:
                lines.append(f"done: {what}")
                acted = True
            else:
                lines.append(f"failed: {what} ({done.stderr})")

    plans = [decide_branch(f) for f in facts]
    removed: list[str] = []
    pruned_any = False

    for plan in plans:
        if plan.kind == "skip":
            continue
        desc = describe_plan(plan)
        if dry_run:
            lines.append(f"would: {desc}")
            continue
        if plan.worktree_path:
            lines.extend(clean_worktree_runtime(repo, plan.worktree_path, port_base, release=True))
            ok_rm, err_rm, rm_note = git_ops.remove_worktree(repo.main_root, plan.worktree_path, windows=windows)
            if rm_note:
                lines.append(rm_note)
            if not ok_rm:
                lines.append(f"failed to remove worktree {plan.worktree_path}: {err_rm}")
                continue
            acted = True
        elif plan.prune and not pruned_any:
            git_ops.git(repo.main_root, "worktree", "prune")
            pruned_any = True
            acted = True

        del_res = git_ops.git(repo.main_root, "branch", "-d", plan.branch)
        if not del_res.ok and plan.allow_force:
            del_res = git_ops.git(repo.main_root, "branch", "-D", plan.branch)
        if del_res.ok:
            removed.append(plan.branch)
            lines.append(f"done: {desc}")
            acted = True
        else:
            lines.append(f"failed to delete branch {plan.branch}: {del_res.stderr}")
            continue

        if plan.delete_remote:
            rem_res = git_ops.git(repo.main_root, "push", "origin", "--delete", plan.branch)
            if not rem_res.ok:
                lines.append(f"failed to delete origin/{plan.branch}: {rem_res.stderr}")

    # Release slots for worktrees that no longer exist on disk
    registered_paths = {norm_path(w.path, windows) for w in worktrees if not w.prunable and Path(w.path).exists()}
    orphaned_slots = [s.path for s in state.slots.values() if norm_path(s.path, windows) not in registered_paths]
    if orphaned_slots:
        orphan_ports: list[int] = []
        for p in orphaned_slots:
            s_num = slot_of(state, p, windows)
            if s_num is not None:
                orphan_ports.extend(ports(port_base, s_num))
        lines.extend(stop_worktree_processes(orphaned_slots, orphan_ports, dry_run=dry_run))
        if not dry_run:
            def _release_orphans(s: State):
                cur = s
                for p in orphaned_slots:
                    cur = mark_done(release_slot(cur, p, windows), p, windows)
                return cur, None

            update_state(repo, _release_orphans)

    unmerged = unmerged_agent_work(facts)
    lines.extend(unmerged)
    if not lines:
        lines.append("everything is clean")
    return {"lines": lines, "removed": removed, "unmerged": unmerged, "acted": acted}


def cmd_status(cwd: Optional[str] = None, port_base: int = DEFAULT_PORT_BASE) -> dict[str, Any]:
    repo = git_ops.repo_at(cwd)
    if repo is None:
        return {"in_repo": False, "worktrees": [], "unmerged": []}
    windows = is_windows()
    state = load_state(repo)
    ts = now_ms()
    worktrees = parse_worktrees(git_ops.git_raw(repo.main_root, "worktree", "list", "--porcelain").stdout)
    items: list[dict[str, Any]] = []
    for wt in worktrees:
        exists = (not wt.prunable) and Path(wt.path).exists()
        dirty_count = 0
        if exists:
            st = git_ops.git_raw(wt.path, "status", "--porcelain")
            dirty_count = count_changes(st.stdout) if st.ok else -1
        slot = slot_of(state, wt.path, windows) if state else None
        p_range = list(port_range(port_base, slot)) if slot is not None else None
        items.append(
            {
                "path": wt.path,
                "branch": wt.branch,
                "locked": wt.locked,
                "prunable": wt.prunable,
                "dirty": dirty_count,
                "slot": slot,
                "ports": p_range,
                "active": is_active(state, wt.path, ts, windows) if state else False,
            }
        )
    return {
        "in_repo": True,
        "main_root": repo.main_root,
        "worktrees": items,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="worktrees.py", description="Cross-agent git worktree manager")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    sub = parser.add_subparsers(dest="command", required=True)

    p_create = sub.add_parser("create", help="Create a managed worktree under .worktrees/<name>")
    p_create.add_argument("name", help="Worktree name (creates branch worktree-<name>)")
    p_create.add_argument("--from", dest="from_ref", default=None, help="Base ref (defaults to HEAD)")
    p_create.add_argument("--port-base", type=int, default=DEFAULT_PORT_BASE)
    p_create.add_argument("--cwd", default=None)

    p_clean = sub.add_parser("clean-merged", help="Remove clean, unlocked worktrees merged into main HEAD")
    p_clean.add_argument("--cwd", default=None)
    p_clean.add_argument("--port-base", type=int, default=DEFAULT_PORT_BASE)

    p_tidy = sub.add_parser("tidy", help="Tidy merged worktrees, branches, remotes, and stale default branch")
    p_tidy.add_argument("--dry-run", action="store_true")
    p_tidy.add_argument("--no-fetch", action="store_true")
    p_tidy.add_argument("--cwd", default=None)
    p_tidy.add_argument("--port-base", type=int, default=DEFAULT_PORT_BASE)

    p_stop = sub.add_parser("stop-procs", help="Stop processes referencing a worktree path or its slot ports")
    p_stop.add_argument("worktree_path")
    p_stop.add_argument("--port-base", type=int, default=DEFAULT_PORT_BASE)
    p_stop.add_argument("--dry-run", action="store_true")
    p_stop.add_argument("--cwd", default=None)

    p_nested = sub.add_parser("check-nested", help="Check for ignored nested git repositories")
    p_nested.add_argument("--cwd", default=None)

    p_status = sub.add_parser("status", help="Show active worktrees, slots, and dirty counts")
    p_status.add_argument("--cwd", default=None)
    p_status.add_argument("--port-base", type=int, default=DEFAULT_PORT_BASE)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            res = cmd_create(args.name, from_ref=args.from_ref, port_base=args.port_base, cwd=args.cwd)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"created {res['path']} (branch {res['branch']}, slot {res['slot']}, ports {res['port_base']}-{res['port_end']})")
                for note in res["notes"]:
                    print(f"  {note}")
            return 0

        if args.command == "clean-merged":
            res = cmd_clean_merged(cwd=args.cwd, port_base=args.port_base)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                if res["removed"]:
                    print(f"removed: {', '.join(res['removed'])}")
                if res["kept"]:
                    print(f"kept: {'; '.join(res['kept'])}")
                for note in res["notes"]:
                    print(note)
                if not res["removed"] and not res["kept"] and not res["notes"]:
                    print("nothing to clean")
            return 0

        if args.command == "tidy":
            res = cmd_tidy(cwd=args.cwd, dry_run=args.dry_run, port_base=args.port_base, no_fetch=args.no_fetch)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                for line in res["lines"]:
                    print(line)
            return 0

        if args.command == "stop-procs":
            repo = git_ops.repo_at(args.cwd)
            port_list: list[int] = []
            if repo is not None:
                state = load_state(repo)
                if state is not None:
                    slot = slot_of(state, args.worktree_path, is_windows())
                    if slot is not None:
                        port_list = ports(args.port_base, slot)
            notes = stop_worktree_processes([args.worktree_path], port_list, dry_run=args.dry_run)
            if args.json:
                print(json.dumps({"notes": notes}, indent=2))
            else:
                for note in notes or ["no matching processes"]:
                    print(note)
            return 0

        if args.command == "check-nested":
            res = check_nested_repos(cwd=args.cwd)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                if res["warning"]:
                    print(res["warning"])
                elif res["nested"]:
                    print(f"nested repos ({', '.join(res['nested'])}) covered by {res['script']}")
                else:
                    print("no ignored nested git repos")
            return 0

        if args.command == "status":
            res = cmd_status(cwd=args.cwd, port_base=args.port_base)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                if not res["in_repo"]:
                    print("not inside a git repository")
                    return 0
                for wt in res["worktrees"]:
                    slot_str = f"slot {wt['slot']} ({wt['ports'][0]}-{wt['ports'][1]})" if wt["slot"] is not None else "no slot"
                    dirty_str = f"dirty:{wt['dirty']}" if wt["dirty"] > 0 else "clean"
                    flags = [wt["branch"] or "detached", dirty_str, slot_str]
                    if wt["locked"]:
                        flags.append(f"locked:{wt['locked']}")
                    if wt["active"]:
                        flags.append("active")
                    print(f"{wt['path']}  [{', '.join(flags)}]")
            return 0
    except Exception as exc:
        print(f"worktrees error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
