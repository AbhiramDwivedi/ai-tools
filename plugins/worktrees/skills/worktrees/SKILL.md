---
name: worktrees
description: Manage isolated git worktrees across AI coding agents. Use when creating a worktree for parallel or relay work, merging a worktree-* branch back, cleaning merged worktrees, running tidy, setting up .worktreeinclude or .worktree-setup scripts, or checking why a worktree was kept.
---

# Worktrees

Use isolated git worktrees so parallel editing agents do not overwrite each other's files or collide on dev-server ports. Each managed worktree lives at `<repo>/.worktrees/<name>` on branch `worktree-<name>`, claims a port slot (`PORT_BASE` to `PORT_BASE+9`) in `<git-common-dir>/ai-worktrees/slots.json`, and is cleaned safely after its branch is merged.

## Commands

Run the bundled CLI with Python 3.9+ (standard library only):

```sh
python scripts/worktrees.py create <name> [--from <ref>] [--port-base 4000]
python scripts/worktrees.py status
python scripts/worktrees.py clean-merged
python scripts/worktrees.py tidy [--dry-run] [--no-fetch]
python scripts/worktrees.py stop-procs <worktree-path> [--dry-run]
python scripts/worktrees.py check-nested
```

Pass `--json` before the subcommand for machine-readable output.

## Workflow rules

When working inside `.worktrees/<name>`, commit your changes on `worktree-<name>` with a clear message before finishing. Uncommitted files stay behind in the worktree and never reach the main session. Do not push unless asked.

From the main checkout, review and merge an agent's branch before relying on its work or starting a dependent leg. Use `git merge --ff-only worktree-<name>` for a relay leg, and a normal merge otherwise.

After `git merge`, the post-tool hook runs `clean-merged` and removes clean, unlocked, inactive worktrees whose branch is in the main checkout's `HEAD`. Use `tidy` to sweep merged branches across remotes, fast-forward a behind default branch, stop orphaned worktree processes, and list unmerged `worktree-*` branches.

## Safety invariants

The tool never runs `git worktree remove --force` and never deletes dirty, locked, active, or unmerged worktrees.

Merge checks cover normal merges (`git merge-base --is-ancestor`), squash merges (`git merge-tree --write-tree`), and rebased or cherry-picked commits (`git cherry`). Process cleanup matches whole path boundaries and slot ports, and never terminates the host agent (`claude`, `codex`, `agy`, `antigravity`) or any ancestor of the running process. If `slots.json` is corrupt, cleanup refuses to guess and leaves worktrees untouched until the file is removed.

## Project customization

Put gitignore-style patterns in `.worktreeinclude` at the repo root for ignored files (such as `.env` or local secrets) that should be copied into new worktrees. Only files ignored by `.gitignore` and inside the repo are copied.

Add an optional `.worktree-setup.sh` (macOS/Linux) or `.worktree-setup.ps1` (Windows) in the repo root to initialize new worktrees. The script runs inside the new worktree with `WORKTREE_PATH`, `WORKTREE_NAME`, `WORKTREE_SLOT`, `PORT_BASE`, and `REPO_ROOT`.

If `.gitignore` hides directories that contain their own `.git` repos and no `.worktree-setup.{sh,ps1}` exists, auto-isolation stays off so agents do not land in a checkout missing those repos. Add a setup script to create nested worktrees when you want isolation in that layout.
