# technical-writer

An agent skill that writes and edits technical prose (blog posts, essays, reference docs, news pieces, READMEs) so it reads like a sharp engineer wrote it.

Most "humanizer" prompts ban words like "delve" and strip em dashes. That fails for two reasons. First, heavy chatbot users spot machine prose with near-perfect accuracy (299 out of 300 in Russell et al. 2025) by judging the whole piece (no point of view, nothing specific, uniform smoothness), not single words. Second, newer models already dropped em dashes and moved on to new tics like "this matters", "looking ahead", and "can help you" (Graphite, October 2026).

`technical-writer` fixes the thinking first and the wording second. It combines Zinsser's *On Writing Well*, Google developer documentation style, *Clarity*, research on AI-prose tells, and an optional personal voice profile that stays outside the repo.

## Quick start

```sh
npx skills add AbhiramDwivedi/ai-tools --skill technical-writer
```

Add `-g` to install globally across projects, or `--agent <name>` to target one tool (such as `claude-code` or `cursor`). To install every skill and plugin in this repo as symlinks (including Antigravity), clone the repo and run `./install.sh` on macOS/Linux or `.\install.ps1` on Windows. Any agent without a skills loader can read [`SKILL.md`](SKILL.md) directly.

Invoke it in Claude Code or Antigravity with `/technical-writer`, in Codex with `$technical-writer`, or ask your agent to write, edit, or review prose:

```text
Draft a 600-word engineering post from these notes about why we moved off Redis Streams.
```

```text
Revise draft.md with technical-writer. Keep my examples, cut the filler, and flag any claim that needs a source.
```

```text
Review README.md with technical-writer. List substance problems first, then tells, with suggested rewrites.
```

## Example 1: Revising an AI draft without inventing facts

Here is [`tests/sample-ai.md`](tests/sample-ai.md) (161 words of typical model output) run through `technical-writer`.

**Before (`tests/sample-ai.md`):**

```markdown
# Unlocking The Power Of Structured Outputs

In today's fast-moving landscape of AI engineering, structured outputs play a pivotal role in building robust applications. Let's dive in.

Structured outputs aren't just a convenience. They're a fundamental shift in how we think about reliability. By constraining the model to a schema, teams can seamlessly integrate LLMs into existing pipelines, ensuring consistency across the board. This highlights the importance of thoughtful design.

The result? Fewer bugs, faster iteration, and happier developers. It's not about the model — it's about the contract.

- **Reliability:** Schemas guarantee a valid shape every time.
- **Speed:** Teams ship faster with fewer parsing errors.
- **Clarity:** Everyone knows what to expect from the model.

Ultimately, structured outputs serve as a testament to how far the field has come. The one thing to remember: the schema is only the beginning.

Why structured outputs matter for dependable systems. This matters because looking ahead, schemas can help you avoid one of the most common failures.
```

**After (revised by `technical-writer`):**

```markdown
# What structured outputs buy you

Constraining an LLM to a JSON schema forces the response into the fields and types your code expects. That removes most JSON-parsing failures when you wire a model into an existing pipeline, so downstream code can read the response without defensive regexes or retry loops.

A schema only checks structure. It rejects a missing field or a string where an integer belongs, yet it passes a syntactically valid object whose values are wrong. [TODO: add one concrete example from your system where a schema-valid response still caused a bug, plus the check you added in code.]

Use a schema to define the interface between the model and your pipeline, then validate the values in application code before acting on them.
```

**Hand-back notes returned with the draft:**
- Needs facts from the author: `[TODO: add one concrete example...]` (cut "fewer bugs, faster iteration, and happier developers" and "one of the most common failures" because the draft had no numbers or incidents behind them).
- Main edits: stripped throat-clearing and signposting, replaced the bold-led bullet stack with prose, removed contrast frames and current-model stock phrases ("why X matters", "looking ahead", "can help you"), and ended on the concrete rule.

Notice what did *not* happen: the skill refused to invent a fake outage or benchmark to make the paragraph sound concrete. Where a real fact is missing, it leaves a `[TODO: ...]` marker for the author.

## Example 2: Line-by-line edits across real failure modes

Most humanizers only swap vocabulary. `technical-writer` targets the structural habits editors keep fixing by hand (pulled from [`references/voice.md`](references/voice.md), [`references/ai-tells.md`](references/ai-tells.md), and [`references/craft.md`](references/craft.md)):

| Habit | Before (AI draft) | After (`technical-writer`) |
|---|---|---|
| Contrast reflex | `The promise is about shape, not truth.` | `The promise only covers structure. A schema makes the model fill the right fields with the right types; it cannot check whether the values are correct.` |
| Performed short pairs | `It is a perfectly valid object. It is also $389.00.` | `That object parses and validates, yet 38900 is $389.00.` |
| Manufactured aphorism | `The model may propose, your tool disposes.` | `Let the model propose the price; let your code decide whether it ships.` |
| Trailing `-ing` analysis | `We rebuilt the cache, highlighting the importance of observability.` | `We rebuilt the cache, and the outage showed we had no alerts on eviction rate.` |
| Current-model frames | `Why rate limits matter: looking ahead, backoff can help you avoid one of the most common failures.` | `Add exponential backoff to every client call, or a single retry storm will take the API down.` |
| Fake suspense + signposting | `The result? A 40% latency drop. Here's why that matters.` | `Latency dropped 40% because the worker stopped opening a new TLS connection per request.` |
| Figurative fluff | `Neither failure announces itself; it quietly overpays on every event.` | `Both mistakes are hard to spot from outside, and each one costs more on every event.` |
| Verdict on open work | `The migration has no owner and nobody has agreed on a rollback plan.` | `The platform and data teams still have to agree who runs the migration and how to roll it back; we propose settling both at Thursday's review.` |

## Example 3: Review-only mode

Ask for a review instead of a rewrite and the skill returns each quote paired with the problem and a suggested rewrite, leading with substance before surface tells:

```text
1. [Substance - missing owner and action]
   Quote: "The auth migration has no clear owner and has been stalled for weeks."
   Problem: Reads as a verdict on another team and gives the reader nothing to act on.
   Suggested rewrite: "Platform and security still have to agree who owns the auth
   migration; we propose settling ownership at Thursday's review."

2. [Substance - generic claim]
   Quote: "Many teams see significant gains after adopting connection pooling."
   Problem: No team, workload, or number.
   Suggested rewrite: Cut the sentence, or replace with your own measurement
   ("[TODO: p95 latency before/after pooling]").

3. [Tell - contrast framing + narrated significance]
   Quote: "Here's the thing: caching isn't about speed. It's about survival."
   Problem: Signposting plus a negative-parallelism frame.
   Suggested rewrite: "Caching keeps read traffic from saturating the primary database
   during peak load."
```

## What sets it apart

Three-pass revision separates thinking from polish. Pass A (substance) cuts 15 to 30 percent of padding, replaces generic claims with specifics, gives the strongest objection its own paragraph, defines every term and ID before first use, and reorders paragraphs so each one sets up the next. Pass B (tells) runs the bundled stdlib Python linter (`scripts/tells.py`) and rewrites flagged sentences instead of swapping tokens. Pass C (voice and ear) applies the before/after edits from the voice profile and favors literal phrasing.

The skill adapts to the register you need (essay/blog post, reference/technical doc, or news/column), setting person, pacing, and how the piece opens and closes. For formats outside those three (release notes, postmortems, READMEs), it draws on the model writers listed in [`references/craft.md`](references/craft.md).

Two guardrails hold on every task. Missing numbers, quotes, or incidents become `[TODO: ...]` markers listed at hand-back (if TODOs would outnumber facts, the skill interviews you first). For AI disclosure, it adds a short italic line when your profile, you, or the publication ask for one, and offers one otherwise. Disclosure never lowers the bar for the prose.

When rules conflict, truth and accuracy win first, followed by your explicit instructions, target house style, your personal voice profile, the default voice, model writers, and then Google style (reference docs) or Zinsser (essays).

## Make it sound like you

The skill works out of the box with the default voice in [`references/voice.md`](references/voice.md). To make it sound like you, create a personal profile at `~/.config/technical-writer/voice.md` (on Windows, `%USERPROFILE%\.config\technical-writer\voice.md`) starting from [`references/voice-template.md`](references/voice-template.md).

Because the file lives outside the skill directory, updating or reinstalling never overwrites it. Where your profile speaks, it overrides the default; anything you leave out falls back to `references/voice.md`.

## What's inside

| Path | Purpose |
|---|---|
| [`SKILL.md`](SKILL.md) | Core workflow and three revision passes |
| [`references/voice.md`](references/voice.md) | Default voice, register table, plus before/after edits |
| [`references/voice-template.md`](references/voice-template.md) | Outline for creating your own `~/.config/technical-writer/voice.md` |
| [`references/ai-tells.md`](references/ai-tells.md) | Research-backed catalog of AI-prose tells and fixes that backfire |
| [`references/craft.md`](references/craft.md) | Condensed Zinsser, Google style, *Clarity*, and model writers |
| [`scripts/tells.py`](scripts/tells.py) | Standalone stdlib Python linter used in Pass B (zero hits is necessary, not sufficient) |
| [`tests/`](tests/) | Unit tests (`test_tells.py`) and fixtures (`sample-ai.md`, `sample-human.md`) |

*Drafted with AI assistance and reviewed by the author.*
