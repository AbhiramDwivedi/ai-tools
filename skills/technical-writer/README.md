# technical-writer

An agent skill that writes, edits, and reviews technical prose (blog posts, essays, reference docs, news pieces, READMEs) so it reads like a sharp engineer wrote it.

Most "humanizer" prompts ban words like "delve" and strip em dashes. That fails for two reasons. First, heavy chatbot users spot machine prose with near-perfect accuracy (299 out of 300 in Russell et al. 2025) by judging the whole piece (no point of view, nothing specific, uniform smoothness), not single words. Second, newer models already dropped em dashes and picked up new tics like "this matters", "looking ahead", and "can help you" (Graphite, October 2026).

`technical-writer` fixes the thinking and facts first, and the wording second. It combines Zinsser's *On Writing Well*, Google developer documentation style, *Clarity*, AI-prose research, and an optional personal voice profile that lives outside the repo.

## Quick start

```sh
npx skills add AbhiramDwivedi/ai-tools --skill technical-writer
```

Add `-g` to install globally across projects, or `--agent <name>` to target one tool (such as `claude-code` or `cursor`). To install every skill and plugin in this repo as symlinks (including Antigravity), clone the repo and run `./install.sh` on macOS/Linux or `.\install.ps1` on Windows. Any agent without a skills loader can read [`SKILL.md`](SKILL.md) directly.

Invoke it in Claude Code or Antigravity with `/technical-writer`, in Codex with `$technical-writer`, or ask your agent to write, edit, or review prose:

```text
Draft a 500-word engineering post from these notes about why we moved off Redis Streams.
```

```text
Revise draft.md with technical-writer. Keep my examples, cut the filler, and flag any claim that needs a source.
```

```text
Review README.md with technical-writer. List substance problems first, then tells, with suggested rewrites.
```

## Example 1: Rough author notes to a sharp post

Give the skill messy notes with real facts, and it builds a direct, opinionated piece instead of a generic essay skeleton:

**Input notes:**

```text
- lamp listed for $38,900 last week in prod
- llm returned valid json, passed our schema because price_cents is just an int
- schema only checks fields/types, not whether numbers make sense
- added code check: anything > 3x category median goes to review queue
- caught 4 bad listings in first 2 days, all 100x off (model mixed up cents and dollars)
- point: don't ship structured output without app-level validation, write the check before the prompt
```

**Output (from [`tests/sample-human.md`](tests/sample-human.md)):**

```markdown
# What a schema does not check

Last week a listing went live at $38,900 for a lamp. The model had returned a perfectly well-formed object, and our schema passed it, because the schema only knew that `price_cents` was an integer.

That is the whole contract. A JSON schema makes the model fill the right fields with the right types. It cannot tell you whether the values make sense, and nothing in the response will warn you when they don't.

So we added a second check in code: prices outside three times the category median go to a review queue instead of the storefront. It caught four bad listings in the first two days, all of them off by a factor of a hundred because the model had mixed up cents and dollars. I would not ship structured output to production without a check like that, and I'd write it before the prompt.
```

**What if the draft has no facts?** If you pass an empty AI draft like [`tests/sample-ai.md`](tests/sample-ai.md) ("fewer bugs, faster iteration, and happier developers"), the skill refuses to invent a fake outage or benchmark. It strips the fluff, marks `[TODO: ...]` where real specifics are missing, and interviews you for 3 to 5 concrete facts before drafting when placeholders would outnumber facts.

## Example 2: Line-by-line edits

`technical-writer` targets the structural habits editors keep fixing by hand, while keeping earned wit and punchy lines intact:

| Habit | Before (AI draft) | After (`technical-writer`) |
|---|---|---|
| Narrated significance | `Here is the edge that makes this chapter worth reading.` | `But` |
| Empty contrast frame | `It's not about speed. It's about survival.` | `Caching keeps read traffic from saturating the primary database during peak load.` |
| Manufactured antithesis | `Tool use is how it stops talking and starts doing.` | `A tool lets the model act on the real system.` |
| Trailing `-ing` analysis | `We rebuilt the cache, highlighting the importance of observability.` | `We rebuilt the cache, and the outage showed we had no alerts on eviction rate.` |
| Current-model frames | `Why rate limits matter: looking ahead, backoff can help you avoid one of the most common failures.` | `Add exponential backoff to every client call, or a single retry storm will take the API down.` |
| Self-narration | `The rest of this section is the routing half, which starts with...` | `The routing half needs a contract before it needs a model.` |
| Fake suspense | `The result? A 40% latency drop.` | `Latency dropped 40% because the worker stopped opening a new TLS connection per request.` |
| Manufactured closer | `The one line to hold: the schema guarantees the shape, and you are responsible for the content.` | `The schema gets you a well-formed object; checking that it is also correct is your code's job.` |

## Example 3: Review-only mode

Ask for a review instead of a rewrite and the skill returns each quote paired with the problem and a suggested rewrite, leading with substance before surface tells:

```text
1. [Substance - generic claim]
   Quote: "Many teams see significant gains after adopting connection pooling."
   Problem: No team, workload, or number.
   Suggested rewrite: Cut the sentence, or replace with your own measurement
   ("[TODO: p95 latency before/after pooling]").

2. [Substance - missing owner and action in a status doc]
   Quote: "The auth migration has no clear owner and has been stalled for weeks."
   Problem: Reads as a verdict and gives the reader nothing to act on.
   Suggested rewrite: "Ownership of the auth migration is still open; [TODO:
   name the teams involved and the review date that settles it]."

3. [Tell - signposting + contrast frame]
   Quote: "Here's the thing: caching isn't about speed. It's about survival."
   Problem: Signposting plus an empty negative-parallelism frame.
   Suggested rewrite: "Caching keeps read traffic from saturating the primary
   database during peak load."
```

## What sets it apart

Fact extraction comes first. Before drafting, the skill pulls out the concrete names, numbers, errors, and point of view from your material. Missing specifics become `[TODO: ...]` markers rather than invented anecdotes, and if TODOs would outnumber facts, the skill asks 3 to 5 sharp questions first.

Three-pass revision separates thinking from polish. Pass A (substance) reorders the argument, cuts 15 to 30 percent of padding, replaces generic claims with specifics, gives the strongest objection its own paragraph, and breaks up the predictable AI essay skeleton. Pass B (tells) runs the bundled stdlib Python linter (`scripts/tells.py`) and rewrites flagged sentences rather than swapping tokens. Pass C (voice and ear) checks against the voice profile while keeping earned wit, metaphors, and punchy lines.

The skill loads only what the task needs. Essays, reference docs, and news pieces use the core voice and craft rules; architecture docs, RFCs, and status reports load [`references/design-docs.md`](references/design-docs.md) for C4 Mermaid diagrams, coined-ID rules, and open-item framing.

AI disclosure stays honest. The skill adds a short italic line when your profile, you, or the publication ask for one, and offers one otherwise. Disclosure never lowers the bar for the prose.

## Make it sound like you

The skill works out of the box with the default voice in [`references/voice.md`](references/voice.md). To match your own voice, create `~/.config/technical-writer/voice.md` (on Windows, `%USERPROFILE%\.config\technical-writer\voice.md`) starting from [`references/voice-template.md`](references/voice-template.md).

Because the file lives outside the skill directory, updating or reinstalling never overwrites it. Where your profile speaks, it overrides the default; anything you leave out falls back to `references/voice.md`.

## What's inside

| Path | Purpose |
|---|---|
| [`SKILL.md`](SKILL.md) | Fact-first workflow, three revision passes, and rule precedence |
| [`references/voice.md`](references/voice.md) | Default voice, register table, "earn it" rules, and real before/after edits |
| [`references/voice-template.md`](references/voice-template.md) | Outline for creating your own `~/.config/technical-writer/voice.md` |
| [`references/craft.md`](references/craft.md) | Condensed Zinsser, Google style, *Clarity*, and model writers |
| [`references/design-docs.md`](references/design-docs.md) | Optional rules for architecture docs, RFCs, diagrams, and status reports |
| [`references/ai-tells.md`](references/ai-tells.md) | Research-backed catalog of AI-prose tells and fixes that backfire |
| [`scripts/tells.py`](scripts/tells.py) | Standalone stdlib Python linter used in Pass B (zero hits is necessary, not sufficient) |
| [`tests/`](tests/) | Unit tests (`test_tells.py`) and fixtures (`sample-ai.md`, `sample-human.md`) |

*Drafted with AI assistance and reviewed by the author.*
