---
name: worktree
description: Create, inspect, and work inside isolated git worktrees. Use when the user runs /worktree, asks to spin up a worktree for a feature or parallel agent, wants to check worktree status and port slots, or needs help setting up .worktreeinclude or .worktree-setup scripts.
---

# Worktree

Create and manage isolated git worktrees so parallel or relay work stays off the main checkout and does not collide on dev-server ports. This skill uses [worktrees.py](../../scripts/worktrees.py) for the deterministic git and slot work, then steps in with judgment when setup scripts, nested repos, or merge steps need attention.

## Locating the helper script

Run [worktrees.py](../../scripts/worktrees.py) relative to this skill's folder (two levels up in `scripts/worktrees.py`). Use `python` (or `py -3` on Windows if `python` points to the Microsoft Store alias).

## Creating a worktree (`/worktree <name>`)

1. If the user named a feature or task, pick a short lowercase slug `<name>` (letters, digits, hyphens).
2. Run:
   ```sh
   python <plugin-root>/scripts/worktrees.py create <name> [--from <ref>]
   ```
   This creates `<repo>/.worktrees/<name>` on branch `worktree-<name>`, copies ignored files listed in `.worktreeinclude`, allocates a locked 10-port slot (`PORT_BASE` to `PORT_BASE+9`) in `<git-common-dir>/ai-worktrees/slots.json`, and runs `.worktree-setup.ps1` (Windows) or `.worktree-setup.sh` (macOS/Linux) if present.
3. Read the output and notes:
   - Report the worktree path, branch name, slot, and port range.
   - If `.worktree-setup.{ps1,sh}` failed, inspect the error, diagnose why it failed in the new worktree, and help fix it rather than leaving a half-initialized checkout.
4. When working inside `.worktrees/<name>`, commit your changes on `worktree-<name>` with a clear message before finishing. Uncommitted work stays behind in the worktree and never reaches the main session. Do not push unless asked.

## Checking status (`/worktree status` or no arguments)

Run `python <plugin-root>/scripts/worktrees.py status` and summarize each worktree's branch, dirty file count, lock state, and assigned port range.

## Merging back

From the main checkout, review `worktree-<name>` before merging:

- Use `git merge --ff-only worktree-<name>` for a relay leg.
- Use a normal `git merge worktree-<name>` otherwise.

After `git merge`, the post-tool hook automatically removes clean, unlocked, merged worktrees. If anything stays behind, run `/tidy`.

## Project setup helpers

If the user asks to share gitignored files (like `.env`) across worktrees, add patterns to `.worktreeinclude` at the repo root. Only files ignored by `.gitignore` and inside the repo are copied.

If `worktrees.py check-nested` reports ignored nested `.git` repos without a setup script, auto-isolation stays off so agents do not land in a checkout missing those repos. Offer to create `.worktree-setup.sh` or `.worktree-setup.ps1` (which receives `WORKTREE_PATH`, `WORKTREE_NAME`, `WORKTREE_SLOT`, `PORT_BASE`, and `REPO_ROOT`) if the user wants isolation in that layout.
