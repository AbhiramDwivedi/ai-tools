# run-explainer

An agent skill that ends a run with an explainer a human can act on: what the agent did, what
it split or moved, which decisions and assumptions it made, what it needs from you, and where
each side note came from.

## The problem

Coding agents report back in a dialect of their own. "I split `a` into `b` and `c`, assumed
`y`, and btw you should be aware of `z`." The reader was not watching the run, so each clause
raises a question the report skips. What does `c` hold? Was `y` checked or guessed? And `z`:
did the agent read it in this code, or is it a general warning it recalled from training?

Every agent does this, whatever the vendor, so the skill is plain instructions with no tool
calls, and it works with any agent that can read a `SKILL.md`.

## What it produces

A visual page and a short Markdown explainer with the same seven sections, in this order:

1. **Needs from you**, sorted into blocking, before merge, and when convenient. Always present,
   even when the answer is "nothing".
2. **What happened**, in a few sentences, plus a **change map** whenever files or modules were
   split, merged, moved, renamed, or deleted.
3. **Decisions**, each with the rejected alternative, the reason, and the cost to undo.
4. **Assumptions**, each with what breaks if it is wrong and how to check it.
5. **Side notes**, each with its source, why it matters for this work, and the action.
6. **Not done or not verified.**
7. **Evidence**: the commands run and their results.

A status line on top says whether the work is done, where it lives (branch, PR, or commit),
and where the page is.

Every decision, assumption, and side note carries a **source tag**: `seen` (read in a file
during the run), `ran` (command output), `told` (the user said so), `inferred` (reasoned from
facts you can check), `recalled` (general knowledge, not checked here), or `agent says` (a
subagent's or another agent's report). The tags are the core of the skill: they make the agent
say whether `z` came from the code in front of it or from memory. The agent may only claim
`seen` or `ran` when it can point to the tool call, and may only cite a line number that tool
output showed.

For every run that changed files or made a choice, the agent fills in
[`references/template.html`](references/template.html): a single HTML file with no scripts
and no network requests, which follows your light or dark setting and opens in any browser.
It saves the page under `~/.agents/explainers/`, outside the repo, and links it from the status
line. Where it can't write a file you can open, it uses the host's artifact or canvas if there
is one. The Markdown version always goes in the agent's final message, capped so it reads in
about a minute, with the overflow on the page.

The skill has a second mode. Paste another agent's summary, transcript, or PR description and
ask what it means, and you get the same structure back, plus an eighth section of questions
you can send to that agent about every claim it did not back up.

See [`references/example.md`](references/example.md) for a raw report rebuilt with the skill.

## Quick start

```sh
npx skills add AbhiramDwivedi/ai-tools --skill run-explainer
```

Or clone the repo and run `./install.sh` (macOS, Linux) or `.\install.ps1` (Windows).

Run `/run-explainer` in Claude Code or Antigravity, `$run-explainer` in Codex, or ask in plain
words:

```text
Explain this run: what you did, what you assumed, and what you need from me.
```

```text
Decode this summary from my other agent and tell me what I should check: <paste>
```

### Run it at the end of every run

Skills trigger by request or by description match, so an agent may skip this one at the end
of a run unless told. To make it routine, add a line to the agent's standing instructions
(`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, or a Cursor rule):

```markdown
When you finish a task that changed files, end your final message with a run explainer,
following the run-explainer skill.
```

## Prior art

I looked at existing explainer and handoff skills before writing this one (read December 16,
2026). Each solves part of the problem.

| Project | What it does well | What it leaves out for this problem |
|---|---|---|
| [visual-explainer](https://github.com/nicobailon/visual-explainer) (nicobailon, v0.16) | Rich HTML pages from a shared kit of styles and custom elements, across several agents. `/diff-review` gives a verdict, a file map, a risk table, and a fix-or-leave choice per risk, and cites `file:line` for every claim. `/generate-visual-plan` marks unconfirmed claims `evidence="guess"`, and `/fact-check` verifies a page against the code. Readers answer questions in the page and paste the reply back. | It explains a diff, a plan, or a project from the outside, and `/diff-review` says not to invent a rationale. Nothing asks the agent that did the work to report its own decisions, assumptions, and side notes, or to say whether a remark came from the code or from memory. It needs its kit, and libraries load from a CDN. |
| [plannotator-visual-explainer](https://tessl.io/registry/skills/github/backnotprop/plannotator/plannotator-visual-explainer) (backnotprop) | Fixed structures for plans (with open questions and an owner for each) and for PR explainers (TL;DR, file tour, risk map, where to focus). | Tied to the Plannotator tool and theme, and delegates general pages to visual-explainer. Covers plans and PRs, not an end-of-run report. |
| [task-handoff-summaries](https://ribrewguy.github.io/agent-skills/skills/task-handoff-summaries/) (ribrewguy) | Fixed fields that are never dropped, a rule that every field is verifiable or marked unverified, and implementation status kept apart from blocked steps. | Text only. No dedicated fields for decisions, assumptions, or asks of the human, and its fields lean toward governance gates. |
| [Antigravity walkthroughs](https://www.antigravity.google/docs/walkthrough) (Google) | A `walkthrough.md` written after each verified task: summary, changes by file, what was tested, and validation output. | Built into one product. Covers what changed and how it was checked, but not decisions, assumptions, or where side notes came from. |

`run-explainer` borrows the citation habit and the "mark the guess" idea from visual-explainer,
the "every field verifiable or marked unverified" rule from task-handoff-summaries, and the
evidence section from Antigravity's walkthroughs. What it adds is a report written by the agent
that did the work, with the human's part first, a source tag on every claim, and four questions
every side note must answer. If you already use visual-explainer, the two fit together: run
`/diff-review` on the branch for the code, and read the run explainer for why it looks that way.

## Design choices

- **A page and a message.** The page is the visual, with room for every item. The Markdown
  explainer goes in the agent's final message, where the reader already is, so the skill still
  works in a terminal, a CI log, or a PR description when nobody opens the page.
- **No dependencies in the page.** No Mermaid, no fonts, no scripts. The change map is CSS grid
  in the page and an ASCII diagram in Markdown, which aligns in any font and survives copy and
  paste. The cost is plainer diagrams than visual-explainer draws.
- **Six source tags, not a free-form "source" field.** A fixed set is easy to scan and hard to
  fudge. `recalled` exists so the agent can admit a side note came from general knowledge
  instead of passing it off as something it saw.
- **Named `run-explainer`, not `visual-explainer`.** The popular visual-explainer skill
  installs under that folder name, and two skills with one name would overwrite each other in
  `~/.claude/skills/` and the other agents' skill folders.

*This skill was drafted with AI assistance.*
