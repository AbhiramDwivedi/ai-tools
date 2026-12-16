# ai-tools

Skills and plugins I use with AI coding agents. Each skill is a folder with a `SKILL.md`, and
each plugin bundles shared Python scripts with manifests for Antigravity (`agy`), Claude Code,
and Codex CLI, so one copy serves all three.

## Skills

### technical-writer

Writes and edits technical prose (blog posts, essays, reference docs, news pieces, READMEs) so it
reads like a sharp engineer wrote it. Combines Zinsser, Google developer docs style, *Clarity*,
research on AI-prose tells, and an optional personal voice profile at
`~/.config/technical-writer/voice.md`, plus a standalone Python linter (`scripts/tells.py`) for
mechanical tells. See [`skills/technical-writer/README.md`](skills/technical-writer/README.md)
for before/after examples and custom voice setup.

### split-work

Sizes and splits multi-step work across subagents (one agent, parallel agents, or sequential
relays) so no single agent accumulates a huge context window. Covers writing cheap-to-start
briefs, matching model strength to the task, handling `CHECKPOINT:` reports, and writing concise
handoff notes. See [`skills/split-work/SKILL.md`](skills/split-work/SKILL.md).

### run-explainer

Ends an agent run with an explainer a human can act on: what the agent needs from you, what it
did (with a change map when files were split or moved), its decisions and assumptions, and side
notes, each tagged with where it came from (`seen`, `ran`, `told`, `inferred`, `recalled`). Also
decodes another agent's summary. Writes a single-file HTML page (no scripts, works offline) plus a
short Markdown version in the agent's final message. See
[`skills/run-explainer/README.md`](skills/run-explainer/README.md) for prior art and design notes.

## Plugins

### worktrees

Cross-agent git worktree plugin for Antigravity (`agy`), Claude Code, and Codex CLI, backed by
shared Python helpers in [`plugins/worktrees/`](plugins/worktrees/README.md).

- **`/worktree`** creates and manages isolated worktrees under `.worktrees/<name>` on
  `worktree-<name>` branches with locked 10-port slot allocation (`PORT_BASE` to `PORT_BASE+9`),
  `.worktreeinclude` copying, and `.worktree-setup.{sh,ps1}` support.
- **`/tidy`** runs safe deterministic cleanup (merged worktrees, local/remote branches, orphaned
  processes, stale default branch) and lets the agent inspect and resolve anything kept behind
  (dirty edits, locked checkouts, or unmerged `worktree-*` work).
- Lifecycle hooks automatically isolate editing subagents, sweep clean merged worktrees after
  `git merge` (handling merge commits, squash merges, and rebases), guard against stopping in a
  dirty worktree, and skip auto-isolation when ignored nested git repos lack a setup script.

## Install

Install a standalone skill (`technical-writer`, `split-work`, or `run-explainer`) with the `skills` CLI:

```sh
npx skills add AbhiramDwivedi/ai-tools --skill technical-writer
```

`npx skills` only installs standalone skill folders, so it does not install plugins like `worktrees`
(which bundle shared scripts and lifecycle hooks alongside their skills). To install everything from
a local clone:

macOS / Linux:

```sh
git clone https://github.com/AbhiramDwivedi/ai-tools.git
cd ai-tools && ./install.sh          # links for Claude/Codex, copies for Antigravity
```

Windows (PowerShell):

```powershell
git clone https://github.com/AbhiramDwivedi/ai-tools.git
cd ai-tools; .\install.ps1           # junctions for Claude/Codex, copies for Antigravity
```

Both scripts install standalone skills into `~/.claude/skills/`, `~/.codex/skills/` (or
`$CODEX_HOME/skills`), and `~/.gemini/config/skills/`, and install plugins into
`~/.gemini/config/plugins/`. Pass `--copy` (or `-Copy`) to copy into Claude Code and Codex as well.
Antigravity always receives real copies because its runtime skips directory junctions and symlinks,
so re-run the installer after `git pull` to pick up updates there.

For the `worktrees` plugin in Claude Code, load `./plugins/worktrees` with
`claude --plugin-dir ./plugins/worktrees` (or install via `/plugin`). For Codex CLI, load the plugin
and approve its hook via `/hooks`.

## Use

- Claude Code and Antigravity (`agy`): invoke skills with `/<skill-name>` (for example
  `/technical-writer` or `/worktree`), or let them trigger by description.
- Codex: invoke with `$<skill-name>`, mention the skill by name, or let it trigger by description.
- Any other agent: point it at the skill's `SKILL.md` and tell it to follow it.

## License

MIT for the code and the skill text. The short quotations in `references/voice.md` belong to
their authors and are quoted for illustration.

*This repository was drafted with AI assistance and reviewed by its author.*
