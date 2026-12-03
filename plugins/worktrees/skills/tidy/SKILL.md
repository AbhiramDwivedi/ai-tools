---
name: tidy
description: Clean up merged git worktrees, stale branches, orphaned worktree processes, and behind default branches, and resolve anything deterministic cleanup refuses to delete. Use when the user runs /tidy or asks to clean up worktrees and branches.
---

# Tidy worktrees and branches

Clear merged worktrees, local and safe remote branches, orphaned processes, and a behind default branch. Deterministic cleanup deliberately refuses to guess on dirty, locked, or unmerged worktrees; this skill runs the safe sweep first, then inspects whatever stayed behind so you can resolve it cleanly.

## Step 1: Run the safe sweep

Run [worktrees.py](../../scripts/worktrees.py) (two levels up from this skill's folder; use `python`, or `py -3` on Windows if needed):

```sh
python <plugin-root>/scripts/worktrees.py tidy
```

If the user asked for a preview or dry run (`/tidy dry-run`), pass `--dry-run` and stop after reporting what would change.

The script automatically:

- Fast-forwards the local default branch when it is strictly behind `origin/<default>` and clean.
- Removes clean, unlocked, inactive worktrees whose branch is merged (covering merge commits, squash merges via `git merge-tree --write-tree`, and rebases via `git cherry`).
- Deletes merged local branches and safe remote branches.
- Stops orphaned processes tied to removed worktrees while shielding host agents (`claude`, `codex`, `agy`, `antigravity`) and ancestor processes.
- Reports unmerged `worktree-*` branches without deleting them.

## Step 2: Resolve what stayed behind

Deterministic checks stop whenever deletion could lose work. For every kept worktree, unmerged branch, or error the script reports, inspect it before acting:

- **Dirty worktree**: Run `git -C <path> status --short` and `git -C <path> diff --stat`. Distinguish stray generated files or temp logs from real code edits. If there are real edits, summarize them and ask the user whether to commit, merge, or discard them. Never pass `--force` to `git worktree remove` without explicit user approval.
- **Unmerged `worktree-*` branch**: Run `git log --oneline <default>..worktree-<name>` and `git diff --stat <default>...worktree-<name>`. Summarize what the commits contain and ask whether to merge, cherry-pick, or delete the branch.
- **Locked worktree**: Check `git worktree list --porcelain` for the lock reason. Confirm no active session or agent owns it before running `git worktree unlock <path>` and retrying `tidy`.
- **Stuck process or Windows file lock**: Run `worktrees.py stop-procs <path> --dry-run` to inspect matching processes, run `stop-procs <path>` if safe, then re-run `worktrees.py tidy`.
- **Corrupt `slots.json`**: If the script reports an unreadable `<git-common-dir>/ai-worktrees/slots.json`, confirm no agents are running, ask before deleting it, and re-run `tidy`.

## Step 3: Verify final state

Run `python <plugin-root>/scripts/worktrees.py status` and give a short summary of what was cleaned and what (if anything) was intentionally kept.
