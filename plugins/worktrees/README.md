# worktrees

Cross-agent git worktree plugin for Antigravity (`agy`), Claude Code, and Codex CLI. All three agents share one Python standard-library core (`scripts/worktrees.py`, `scripts/git_ops.py`) and one hook adapter (`scripts/hook_adapter.py`).

## What it does

Each managed worktree lives at `<repo>/.worktrees/<name>` on branch `worktree-<name>`. Creating one copies ignored files listed in `.worktreeinclude`, claims a locked 10-port slot (`PORT_BASE` to `PORT_BASE+9`) in `<git-common-dir>/ai-worktrees/slots.json`, and runs `.worktree-setup.ps1` (Windows) or `.worktree-setup.sh` (macOS/Linux) when present.

After a real `git merge`, the post-tool hook sweeps clean, unlocked, inactive worktrees whose branch is merged into the main checkout's `HEAD`. Merge detection handles normal merge commits, squash merges via `git merge-tree --write-tree`, and rebases via `git cherry`. Removal never passes `--force` to `git worktree remove`. On Windows it enables `core.longpaths=true` and only falls back to `\\?\` directory deletion if git has already unregistered the worktree.

Running `worktrees.py tidy` (with optional `--dry-run`) cleans merged worktrees, local branches, and safe remote branches, fast-forwards a behind default branch, stops orphaned worktree processes, and reports unmerged `worktree-*` branches without deleting them. Process cleanup matches whole path boundaries and slot ports while shielding the host agent (`claude`, `codex`, `agy`, `antigravity`) and all ancestors of the current process. When `.gitignore` hides nested `.git` repos and no `.worktree-setup.{ps1,sh}` exists, auto-isolation stays off.

## Agent hook layout

| Agent | Manifest | Hooks |
| --- | --- | --- |
| Antigravity (`agy`) | `plugin.json` | `hooks.json` (at plugin root) |
| Claude Code | `.claude-plugin/plugin.json` | `hooks/hooks.json` |
| Codex CLI | `.codex-plugin/plugin.json` | `hooks/codex-hooks.json` |

All three hook files invoke `scripts/hook_adapter.py --agent <agy|claude|codex> --event <session-start|pre-tool|post-tool|stop>`:

- `SessionStart` injects the current branch, worktree merge rules, and any nested-repo warning.
- `PreToolUse` isolates editing subagent spawns (`invoke_subagent`/`swarm` in `agy`, `Agent` in Claude Code) unless read-only or in a nested repo without a setup script.
- `PostToolUse` detects real `git merge` commands (ignoring `git merge-base`, `gh pr merge`, quoted text, and heredocs) and runs `clean-merged`.
- `Stop` blocks stopping once when inside a dirty managed worktree so the agent commits its work before handing off.

## CLI usage

```sh
python plugins/worktrees/scripts/worktrees.py create feat-x
python plugins/worktrees/scripts/worktrees.py status
python plugins/worktrees/scripts/worktrees.py clean-merged
python plugins/worktrees/scripts/worktrees.py tidy --dry-run
python plugins/worktrees/scripts/worktrees.py stop-procs .worktrees/feat-x --dry-run
python plugins/worktrees/scripts/worktrees.py check-nested
```

## Testing

```sh
python -m unittest discover -s plugins/worktrees/tests -v
```
