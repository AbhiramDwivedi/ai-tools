# worktrees

Cross-agent git worktree plugin for Antigravity (`agy`), Claude Code, and Codex CLI. It combines two user-facing skills (`/worktree` and `/tidy`) with automatic lifecycle hooks, all backed by one Python standard-library helper (`scripts/worktrees.py`).

## How you use it

You do not need to run Python commands by hand. Invoke the bundled skills directly in your agent (`/` in Antigravity and Claude Code, `$` in Codex):

- `/worktree <name>` creates `<repo>/.worktrees/<name>` on branch `worktree-<name>`, copies ignored files listed in `.worktreeinclude`, allocates a locked 10-port slot (`PORT_BASE` to `PORT_BASE+9`) in `<git-common-dir>/ai-worktrees/slots.json`, and runs `.worktree-setup.ps1` (Windows) or `.worktree-setup.sh` (macOS/Linux) when present. Run `/worktree status` to inspect active worktrees and ports.
- `/tidy` runs the deterministic cleanup sweep first (fast-forwarding a behind default branch, removing clean merged worktrees, deleting merged local and safe remote branches, stopping orphaned processes) and then lets the agent inspect and resolve anything the script refused to delete (dirty files, locked worktrees, unmerged `worktree-*` branches, or file locks). Use `/tidy dry-run` to preview.

## Automatic lifecycle hooks

| Agent | Manifest | Hooks |
| --- | --- | --- |
| Antigravity (`agy`) | `plugin.json` | `hooks.json` (at plugin root) |
| Claude Code | `.claude-plugin/plugin.json` | `hooks/hooks.json` |
| Codex CLI | `.codex-plugin/plugin.json` | `hooks/codex-hooks.json` |

All three hook files call `scripts/hook_adapter.py`:

- `SessionStart` injects the current branch, worktree merge rules, and any nested-repo warning.
- `PreToolUse` isolates editing subagent spawns (`invoke_subagent`/`swarm` in `agy`, `Agent` in Claude Code) unless read-only or in a nested repo without a setup script.
- `PostToolUse` detects real `git merge` commands (ignoring `git merge-base`, `gh pr merge`, quoted text, and heredocs) and sweeps clean merged worktrees automatically.
- `Stop` blocks stopping once when inside a dirty managed worktree so the agent commits its work before handing off.

## Safety guarantees

Removal never passes `--force` to `git worktree remove` and never deletes dirty, locked, active, or unmerged branches. Merge detection covers normal merges (`git merge-base --is-ancestor`), squash merges (`git merge-tree --write-tree`), and rebases (`git cherry`). On Windows it enables `core.longpaths=true` and only falls back to `\\?\` directory deletion if git has already unregistered the worktree. Process cleanup matches whole path boundaries and slot ports while shielding the host agent (`claude`, `codex`, `agy`, `antigravity`) and all ancestors of the current process.

## Testing

```sh
python -m unittest discover -s plugins/worktrees/tests -v
```
