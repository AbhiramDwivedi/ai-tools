"""OS, git, gh, lockfile, and process wrappers for the worktrees plugin.

Standard library only. UTF-8 everywhere. Cross-platform (Windows, macOS, Linux).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional, Sequence


@dataclass(frozen=True)
class CmdResult:
    exit_code: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.exit_code == 0


@dataclass(frozen=True)
class Repo:
    top: str
    common: str
    main_root: str


def is_windows() -> bool:
    return os.name == "nt" or sys.platform.startswith("win")


def norm_path(path: str, windows: Optional[bool] = None) -> str:
    if windows is None:
        windows = is_windows()
    slashed = path.replace("\\", "/").rstrip("/")
    return slashed.lower() if windows else slashed


def run_cmd(
    argv: Sequence[str],
    cwd: Optional[str] = None,
    stdin_text: Optional[str] = None,
    env: Optional[dict[str, str]] = None,
    timeout: float = 120.0,
) -> CmdResult:
    run_env = None
    if env is not None:
        run_env = os.environ.copy()
        run_env.update(env)
    try:
        proc = subprocess.run(
            list(argv),
            cwd=cwd,
            input=stdin_text.encode("utf-8") if stdin_text is not None else None,
            capture_output=True,
            env=run_env,
            timeout=timeout,
            check=False,
        )
        return CmdResult(
            proc.returncode,
            proc.stdout.decode("utf-8", errors="replace"),
            proc.stderr.decode("utf-8", errors="replace"),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return CmdResult(-1, "", str(exc))


def git(cwd: Optional[str], *args: str, stdin_text: Optional[str] = None, timeout: float = 120.0) -> CmdResult:
    res = run_cmd(["git", *args], cwd=cwd, stdin_text=stdin_text, timeout=timeout)
    return CmdResult(res.exit_code, res.stdout.replace("\r", "").strip(), res.stderr.replace("\r", "").strip())


def git_raw(cwd: Optional[str], *args: str, stdin_text: Optional[str] = None, timeout: float = 120.0) -> CmdResult:
    res = run_cmd(["git", *args], cwd=cwd, stdin_text=stdin_text, timeout=timeout)
    return CmdResult(res.exit_code, res.stdout.replace("\r", ""), res.stderr.replace("\r", ""))


def main_checkout_of(common_dir_out: str) -> Optional[str]:
    text = common_dir_out.strip()
    if text.endswith("/.git") or text.endswith("\\.git"):
        root = text[:-5]
        return root if root else None
    return None


def repo_at(cwd: Optional[str] = None) -> Optional[Repo]:
    top = git(cwd, "rev-parse", "--show-toplevel")
    if not top.ok or not top.stdout:
        return None
    common = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common.ok:
        return None
    main_root = main_checkout_of(common.stdout)
    if main_root is None:
        return None
    return Repo(top=top.stdout, common=common.stdout, main_root=main_root)


def merges_to_same_tree(cwd: str, into: str, into_tree: str, branch: str) -> Optional[bool]:
    res = run_cmd(["git", "merge-tree", "--write-tree", into, branch], cwd=cwd, timeout=60.0)
    if res.exit_code == 0:
        first_line = res.stdout.replace("\r", "").split("\n", 1)[0].strip()
        return first_line == into_tree
    if res.exit_code == 1:
        return False
    return None


def remove_worktree(cwd: str, path: str, windows: Optional[bool] = None) -> tuple[bool, str, Optional[str]]:
    """Run `git worktree remove` without `--force`.

    On Windows, enable `core.longpaths=true`, and if git unregisters the worktree
    but fails to remove deep ignored directories (such as node_modules), remove the
    remaining directory with the `\\\\?\\` prefix only after verifying `git worktree list`
    no longer lists it.
    """
    if windows is None:
        windows = is_windows()
    args = ["git"]
    if windows:
        args.extend(["-c", "core.longpaths=true"])
    args.extend(["worktree", "remove", path])
    removed = run_cmd(args, cwd=cwd, timeout=600.0)
    if removed.ok:
        return True, "", None
    err = removed.stderr.replace("\r", "").strip().split("\n", 1)[0]
    listed = git_raw(cwd, "worktree", "list", "--porcelain")
    if not listed.ok:
        return False, err, None
    key = norm_path(path, windows)
    for line in listed.stdout.split("\n"):
        if line.startswith("worktree ") and norm_path(line[9:], windows) == key:
            return False, err, None

    if windows:
        win_path = os.path.abspath(path).replace("/", "\\")
        if not win_path.startswith("\\\\?\\"):
            win_path = f"\\\\?\\{win_path}"
        deleted = run_cmd(["cmd.exe", "/d", "/c", "rd", "/s", "/q", win_path], timeout=600.0)
    else:
        deleted = run_cmd(["rm", "-rf", "--", path], timeout=600.0)
    git(cwd, "worktree", "prune")
    if os.path.exists(path):
        del_err = deleted.stderr.replace("\r", "").strip().split("\n", 1)[0]
        return False, f"{err}; git unregistered it, and deleting the rest failed: {del_err}", None
    note = f"git worktree remove {path} failed ({err}) after unregistering it; deleted the ignored files left behind"
    return True, "", note


def windows_probe_script(with_ports: bool) -> str:
    listen_part = (
        "$l = @(Get-NetTCPConnection -State Listen | Select-Object LocalPort, OwningProcess)"
        if with_ports
        else "$l = @()"
    )
    return "; ".join(
        [
            '$ErrorActionPreference = "SilentlyContinue"',
            "$p = @(Get-CimInstance Win32_Process | Select-Object ProcessId, ParentProcessId, CommandLine)",
            listen_part,
            "[pscustomobject]@{ self = $PID; procs = $p; listen = $l } | ConvertTo-Json -Compress -Depth 3",
        ]
    )


UNIX_PROBE_SCRIPT = (
    'echo "SELF $$"; '
    "ps -eo pid=,ppid=,pgid=,args=; "
    "echo ---; "
    "(ss -ltnpH 2>/dev/null || lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null || true)"
)


def probe_processes(windows: Optional[bool] = None, with_ports: bool = False) -> Optional[str]:
    if windows is None:
        windows = is_windows()
    if windows:
        res = run_cmd(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", windows_probe_script(with_ports)],
            timeout=60.0,
        )
    else:
        res = run_cmd(["sh", "-c", UNIX_PROBE_SCRIPT], timeout=30.0)
    if not res.ok or not res.stdout.strip():
        return None
    return res.stdout


def kill_processes(
    roots: Sequence[int],
    tree: Sequence[int],
    groups: Sequence[int],
    windows: Optional[bool] = None,
) -> None:
    if windows is None:
        windows = is_windows()
    if windows:
        for pid in roots:
            run_cmd(["taskkill", "/T", "/F", "/PID", str(pid)], timeout=30.0)
        return
    for pgid in groups:
        run_cmd(["kill", "-TERM", "--", f"-{pgid}"], timeout=10.0)
    if tree:
        run_cmd(["kill", "-TERM", *[str(p) for p in tree]], timeout=10.0)
    time.sleep(1.5)
    for pgid in groups:
        run_cmd(["kill", "-KILL", "--", f"-{pgid}"], timeout=10.0)
    if tree:
        run_cmd(["kill", "-KILL", *[str(p) for p in tree]], timeout=10.0)


def copy_files(src_root: str, dst_root: str, rel_paths: Iterable[str]) -> tuple[int, Optional[str]]:
    count = 0
    try:
        for rel in rel_paths:
            src = Path(src_root) / rel
            if not src.is_file():
                continue
            dst = Path(dst_root) / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            count += 1
    except OSError as exc:
        return count, str(exc)
    return count, None


# --- Lockfile directory ---

LOCK_STALE_MS = 10_000


def lock_step(age_ms: float) -> str:
    return "break" if age_ms > LOCK_STALE_MS else "wait"


def state_dir(repo: Repo) -> Path:
    return Path(repo.common) / "ai-worktrees"


def state_file(repo: Repo) -> Path:
    return state_dir(repo) / "slots.json"


def lock_dir(repo: Repo) -> Path:
    return state_dir(repo) / "slots.lock"


def acquire_lock(lock_path: Path, max_tries: int = 200, sleep_s: float = 0.1) -> None:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    for tries in range(max_tries + 1):
        try:
            os.mkdir(lock_path)
            return
        except FileExistsError:
            try:
                mtime_ms = lock_path.stat().st_mtime * 1000.0
                age_ms = time.time() * 1000.0 - mtime_ms
                if lock_step(age_ms) == "break":
                    try:
                        os.rmdir(lock_path)
                    except OSError:
                        pass
                    continue
            except OSError:
                continue
            if tries >= max_tries:
                raise TimeoutError(f"{lock_path} stayed taken")
            time.sleep(sleep_s)


def release_lock(lock_path: Path) -> None:
    try:
        os.rmdir(lock_path)
    except OSError:
        pass


def read_text_utf8(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def write_text_utf8(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def list_dir_entries(path: Path) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    try:
        with os.scandir(path) as it:
            for entry in it:
                is_link = entry.is_symlink()
                kind = "dir" if entry.is_dir(follow_symlinks=False) else "file"
                entries.append({"name": entry.name, "kind": kind, "is_link": is_link})
    except OSError:
        return []
    return entries


def gh_available(cwd: str) -> bool:
    return run_cmd(["gh", "auth", "status"], cwd=cwd, timeout=15.0).ok


def gh_merged_prs(cwd: str, head: Optional[str] = None, limit: int = 100) -> Optional[list[dict[str, object]]]:
    args = ["gh", "pr", "list", "--state", "merged", "--limit", str(limit), "--json", "number,headRefOid,headRefName"]
    if head is not None:
        args.extend(["--head", head])
    res = run_cmd(args, cwd=cwd, timeout=60.0)
    if not res.ok:
        return None
    try:
        parsed = json.loads(res.stdout)
        return parsed if isinstance(parsed, list) else None
    except json.JSONDecodeError:
        return None


def with_lock(lock_path: Path, fn: Callable[[], object]) -> object:
    acquire_lock(lock_path)
    try:
        return fn()
    finally:
        release_lock(lock_path)
