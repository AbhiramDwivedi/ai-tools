# technical-writer

An agent skill that writes, edits, and reviews technical prose (blog posts, essays, reference docs, news pieces, READMEs) so it reads like an engineer wrote it.

Most "humanizer" prompts ban words like "delve" and strip em dashes. Token bans miss what readers notice: in Russell et al. (2025), heavy chatbot users caught 299 out of 300 articles by judging the whole piece (point of view, specifics, and uniform smoothness). Newer models have also dropped em dashes on their own and picked up new tics like "this matters", "looking ahead", and "can help you" (Graphite, October 2026).

`technical-writer` fixes the thinking and facts first, and the wording second. It draws on Zinsser's *On Writing Well*, Google developer documentation style, *Clarity*, and AI-prose research, with an optional personal voice profile stored outside the repo.

![Before and after comparison showing technical-writer cutting a 122-word Opus 5.5 paragraph down to 56 words and flagging missing metrics with a TODO](../../assets/technical-writer-before-after.svg)

## Quick start

```sh
npx skills add AbhiramDwivedi/ai-tools --skill technical-writer
```

Add `-g` to install globally across projects, or `--agent <name>` to target one tool (such as `claude-code` or `cursor`). To install every skill and plugin in this repo as symlinks (including Antigravity), clone the repo and run `./install.sh` on macOS/Linux or `.\install.ps1` on Windows. Any agent without a skills loader can read [`SKILL.md`](SKILL.md) directly.

Run `/technical-writer` in Claude Code or Antigravity, `$technical-writer` in Codex, or ask your agent to write, edit, or review prose:

```text
Draft a 500-word engineering post from these notes about why we moved off Redis Streams.
```

```text
Revise draft.md with technical-writer. Keep my examples, cut the filler, and flag any claim that needs a source.
```

```text
Review README.md with technical-writer. List substance problems first, then tells, with suggested rewrites.
```

## Example 1: Rough notes to a finished post

Hand the skill rough notes with real facts, and it builds the post around the incident and the rule:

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

## Example 2: Cutting an LLM engineering paragraph in half

A 122-word Opus 5.5 engineering paragraph, cut to 56 words:

**Before:**

```text
Modern engineering teams are increasingly turning to localized vector caching layers to mitigate the round-trip latency penalties associated with external Large Language Model (LLM) APIs. By serializing frequently accessed embedding vectors directly into an in-memory Redis cluster adjacent to application pods, system architects can bypass redundant network hops during high-throughput inference cycles. This matters because distributed systems operating at scale are exceptionally vulnerable to tail-latency amplification. When a core service depends on multiple sequential LLM calls, even a minor variance in provider response time can cascade into thread pool exhaustion and downstream gateway timeouts. Implementing a localized caching strategy stabilizes the P99 latency baseline, ensuring predictable performance under peak production loads. Looking ahead, the convergence of edge computing and specialized neural hardware will fundamentally shift how we handle state management.
```

**After (56 words):**

```text
Storing frequently used embedding vectors in an in-memory Redis cluster next to your application pods avoids repeated round trips to external LLM APIs. When a service chains several LLM calls in sequence, a slow response from the provider can exhaust thread pools and trigger gateway timeouts. Caching embeddings locally keeps p99 latency steady under peak load [TODO: add measured p99 before/after or cache hit rate].
```

The causal chain (sequential LLM calls -> thread pool exhaustion -> gateway timeouts) stays intact. The generic opener, `"This matters because"`, the trailing `-ing` clause, and the `"Looking ahead"` closer are gone, and the missing measurement becomes a `[TODO]`.

## Example 3: Refusing to fabricate on empty copy

When given empty marketing copy, humanizers often invent benchmarks or details to make it sound concrete. `technical-writer` stops at the interview gate instead:

**Before:**

```text
Our latest software update serves as a testament to innovation. It is not just a tool, but a complete paradigm shift that empowers teams to unlock their true potential and seamlessly elevate productivity.
```

**After:**

```text
[TODO: State what the software update actually changes, what workflow it speeds up, and by how much. The original draft contains no verifiable claims.]
```

## Example 4: Single-sentence edits across real tells

These before/after pairs cover older AI clichés and newer model habits:

| Tell | Before (AI draft) | After (`technical-writer`) |
|---|---|---|
| Contrast frame (`not just X, it's Y`) | `This update is not just a patch for security vulnerabilities; it's a complete architectural evolution.` | `This update fixes [TODO: which security vulnerabilities] and changes the underlying architecture [TODO: name what changed].` |
| Contrast frame (`X is Y, not Z`) | `In incidents, "resolved" is a claim with a half-life, not a state.` | `In incidents, "resolved" is a claim with a half-life.` |
| Soft self-narration + slogan | `The part that interests me is the tracking. It's where things go stale, and stale is expensive.` | `Tracking is the hard part. Once that state goes stale, the router sends work to the wrong place.` |
| Current-model frames | `This matters because implementing a dependable caching layer can help you avoid unpredictable tail-latency spikes under peak production loads.` | `A local cache keeps p99 latency steady during peak load [TODO: add measured latency or load numbers].` |
| Trailing `-ing` tautology | `Consumers benefit from the flexibility to use mobile wallets at participating merchants, improving convenience.` | `Shoppers can pay with mobile wallets at participating stores.` |
| Copula avoidance | `The local hall serves as the polling place and boasts a car park.` | `The local hall is the polling place and has a car park.` |
| Synonym cycling | `The protagonist faces many challenges. The main character must overcome obstacles. The central figure eventually triumphs. The hero returns home.` | `The protagonist faces [TODO: name the specific obstacles], overcomes them, and returns home.` |
| Fake suspense + vague claim | `We offloaded state management to Redis. The result? A 40% reduction in latency and a significantly smoother user experience.` | `We moved state management to Redis. Latency dropped 40% [TODO: specify median or p99, and what changed for users].` |
| Manufactured antithesis | `Tool use is how it stops talking and starts doing.` | `A tool lets the model act on the real system.` |
| Narrated significance | `Here is the edge that makes this chapter worth reading.` | `But` |

## Example 5: Review-only mode

Ask for a review rather than a rewrite, and the skill lists substance problems before surface tells. Each item gives the quote, the problem, and a suggested fix:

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

## How it works

```mermaid
flowchart LR
    In["Notes or draft"] --> Extract["Extract facts & POV"]
    Extract --> Gate{"Enough facts?"}
    Gate -- No --> Ask["Ask 3-5 targeted questions"]
    Ask --> Extract
    Gate -- Yes --> Draft["Draft (flag gaps with TODO)"]
    Draft --> PassA["Pass A: Substance"]
    PassA --> PassB["Pass B: tells.py & rewrite"]
    PassB --> PassC["Pass C: Voice & ear"]
```

Before drafting, the skill extracts the concrete names, numbers, errors, and point of view from your material. It marks missing specifics with `[TODO: ...]` and never invents details to fill a gap. When TODOs would outnumber facts, the skill pauses and asks 3 to 5 targeted questions before writing a word.

Every draft goes through three revision passes so structural fixes happen before sentence polish:

1. Pass A (substance) reorders the argument, cuts 15 to 30 percent of padding, replaces generic claims with specifics, gives the strongest objection its own paragraph, and breaks up the default AI essay skeleton.
2. Pass B (tells) runs the bundled stdlib Python linter (`scripts/tells.py`) and rewrites flagged sentences from scratch instead of swapping single words.
3. Pass C (voice and ear) checks the draft against the voice profile while keeping earned wit, metaphors, and punchy lines.

Essays, reference docs, and news pieces load only the core voice and craft rules. When you write an architecture doc, RFC, or status report, the skill also loads [`references/design-docs.md`](references/design-docs.md) for C4 Mermaid diagrams, coined-ID rules, and open-item framing.

When your voice profile, prompt, or target publication asks for AI disclosure, the skill adds a one-line italic note. Otherwise it leaves disclosure out and mentions in the hand-back that it can add one, unless your profile opts out.

## Make it sound like you

By default, the skill uses [`references/voice.md`](references/voice.md). To match your own style, copy [`references/voice-template.md`](references/voice-template.md) to `~/.config/technical-writer/voice.md` (on Windows, `%USERPROFILE%\.config\technical-writer\voice.md`) and fill in your preferences. It lives outside the skill folder, so updates never touch it. Anything you set wins; the rest falls back to the default.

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
