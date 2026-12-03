# technical-writer

An agent skill that writes and reviews technical prose (blog posts, essays, reference docs, news pieces, READMEs) so it reads like a sharp engineer wrote it.

Readers who use chatbots often spot machine text with near-perfect accuracy, and they judge the whole piece (no point of view, nothing specific, uniform smoothness) rather than single words. Replacing "delve" and stripping em dashes leaves an empty draft intact. This skill fixes the thinking first and the wording second, combining Zinsser's *On Writing Well*, Google developer documentation style, *Clarity*, research on AI-prose tells, and an optional personal voice profile.

## Quick start

Install the skill with the `skills` CLI:

```sh
npx skills add AbhiramDwivedi/ai-tools --skill technical-writer
```

Add `-g` to install globally across projects, or `--agent <name>` to target one tool (for example `claude-code` or `cursor`).

To install every skill and plugin in this repo as symlinks (including Antigravity), clone the repo and run `./install.sh` on macOS/Linux or `.\install.ps1` on Windows. Any agent without a skills loader can read [`SKILL.md`](SKILL.md) directly.

Invoke it in Claude Code or Antigravity with `/technical-writer`, in Codex with `$technical-writer`, or by asking your agent to write, edit, or review prose:

```text
Draft a 600-word engineering post from these notes about why we moved off Redis Streams.
```

```text
Revise draft.md with technical-writer. Keep my examples, cut the filler, and flag any claim that needs a source.
```

```text
Review README.md with technical-writer. List substance problems first, then mechanical tells, with suggested rewrites.
```

## Before and after

Both snippets below come from [`tests/sample-ai.md`](tests/sample-ai.md) and [`tests/sample-human.md`](tests/sample-human.md) and cover the same topic: structured outputs and JSON schemas.

Typical model draft (`tests/sample-ai.md`):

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

Rewritten with the skill's rules (`tests/sample-human.md`):

```markdown
# What a schema does not check

Last week a listing went live at $38,900 for a lamp. The model had returned a perfectly well-formed object, and our schema passed it, because the schema only knew that `price_cents` was an integer.

That is the whole contract. A JSON schema makes the model fill the right fields with the right types. It cannot tell you whether the values make sense, and nothing in the response will warn you when they don't.

So we added a second check in code: prices outside three times the category median go to a review queue instead of the storefront. It caught four bad listings in the first two days, all of them off by a factor of a hundred because the model had mixed up cents and dollars. I would not ship structured output to production without a check like that, and I'd write it before the prompt.
```

A synonym-swapper would leave the first draft's structure untouched and still say nothing concrete. The rewrite drops the template, opens on a specific failure, states the contract in plain English, shows the fix, and stops when the point is made.

## How it fixes common tells

The skill targets both deep structural habits and surface tics cataloged in [`references/ai-tells.md`](references/ai-tells.md), [`references/voice.md`](references/voice.md), and [`references/craft.md`](references/craft.md).

| Tell | What models write | How this skill handles it |
|---|---|---|
| No position or vague claims | `Many teams see significant gains across various tools.` | Names the team and number, or marks `[TODO: ...]` if missing. Takes a side and explains why. |
| Template skeleton | Claim, example, list of three, caveats section, closing rule. | Reorders and cuts so the structure follows the argument instead of a fixed outline. |
| Contrast framing | `It's not about the model — it's about the contract.` | States the positive claim directly. Allows at most one earned contrast per piece. |
| Narrated significance | `Here's the thing:`, `Let's dive in.`, `The one thing to remember:` | Deletes the throat-clearing and opens on the point. |
| Trailing `-ing` analysis | `...into existing pipelines, ensuring consistency across the board.` | Cuts the participle clause or turns it into a sentence with a real subject and verb. |
| Current-model frames | `Why X matters`, `looking ahead`, `can help you`, `one of the most` | Rewrites headings and claims to state the concrete consequence instead of announcing importance. |
| Fake suspense and closers | `The result? Fewer bugs.` / `Ultimately, it serves as a testament...` | Writes the sentence straight and ends on the rule, next step, or callback with no moral. |
| Verdict framing on open work | `Nobody has agreed on a rollback plan.` | States what is in place, what is still open, and the step that settles it. |

## How it works

Before drafting, the skill settles four things: the claim (in one or two sentences), the reader, the register (essay/blog, reference/docs, or news/column), and the facts on hand. Every draft then goes through three revision passes:

1. Pass A (substance) cuts padding (typically 15 to 30 percent), replaces generic claims with specifics, gives the strongest objection its own paragraph, checks that every term and ID is defined before use, and reorders paragraphs so each one sets up the next.
2. Pass B (tells) runs `scripts/tells.py` and rewrites sentences that trigger mechanical tells instead of swapping single words.
3. Pass C (voice and ear) applies the before/after edits in the voice profile, smooths stumbles, and favors literal phrasing over decoration.

Two guardrails apply on every task. First, the skill never invents a fact, number, quote, or incident to make prose sound concrete; missing specifics become `[TODO: ...]` markers listed at hand-back. Second, it handles AI disclosure openly: it adds a one-line italic disclosure when your profile, you, or the publication ask for one, and offers one otherwise.

When rules conflict, truth and accuracy win first, followed by your explicit instructions for the piece, target house style, your personal voice profile, the default voice, model writers in `references/craft.md`, and then Google developer docs style (for reference docs) or Zinsser (for everything else).

## Make it sound like you

The skill works out of the box with the default voice in [`references/voice.md`](references/voice.md). To make it write like you, create a personal profile at `~/.config/technical-writer/voice.md` (on Windows, `%USERPROFILE%\.config\technical-writer\voice.md`) using [`references/voice-template.md`](references/voice-template.md) as a starting point.

The file lives outside the skill directory, so updating or reinstalling the skill never overwrites it. Where your profile speaks, it overrides the default; anything you leave out falls back to `references/voice.md`.

## The linter

[`scripts/tells.py`](scripts/tells.py) checks Markdown or plain text for mechanical tells using only the Python standard library. It skips code blocks, inline code, URLs, and YAML front matter.

```sh
python scripts/tells.py draft.md
cat draft.md | python scripts/tells.py -
python scripts/tells.py --json draft.md
```

Running it on the two test fixtures shows what it catches:

```text
$ python scripts/tells.py tests/sample-ai.md tests/sample-human.md
== tests/sample-ai.md
   161 words, 15 sentences; sentence length mean 10.2, sd 4.5, variation 0.44 (47% <=8 words, 0% >=30)
   per 1k words: em dash 6.2, semicolon 0.0, colon 6.2, triads 6.2; bullets 3 (3 bold-led)
   ! Em dashes present. Unless your style allows them, rewrite each sentence.
   ! Most bullets open with a bold label. Consider prose, or plain bullets.
   [7] AI-favoured word (landscape, pivotal, robust, seamlessly, thoughtful, testament, dependable)
   [2] inflated role (play a pivotal role, fundamental shift)
   [2] 'matters' frame (Why structured outputs matter, This matters)
   [1] signposting (Let's dive)
   [1] negative parallelism (aren't just a convenience. They're / It's not about the model — it's)
   [1] trailing -ing analysis (, ensuring)
   [1] fake suspense (The result? F)
   [1] narrated significance (The one thing to remember)
   [1] forecast/next-step frame (looking ahead)
   [1] helpfulness pitch (can help you)
   ...
== tests/sample-human.md
   150 words, 8 sentences; sentence length mean 18.2, sd 7.3, variation 0.4 (12% <=8 words, 0% >=30)
   per 1k words: em dash 0.0, semicolon 0.0, colon 6.7, triads 0.0; bullets 0 (0 bold-led)
   no mechanical tells found (that is necessary, not sufficient)
```

A clean run does not make a draft good, because a regex cannot see a missing point of view, structural sameness, or invented facts. The skill's revision passes cover those.

## What's inside

| Path | Purpose |
|---|---|
| [`SKILL.md`](SKILL.md) | Core workflow and three revision passes |
| [`references/voice.md`](references/voice.md) | Default voice, register table, plus before/after edits |
| [`references/voice-template.md`](references/voice-template.md) | Outline for creating your own `~/.config/technical-writer/voice.md` |
| [`references/ai-tells.md`](references/ai-tells.md) | Research-backed catalog of AI-prose tells and fixes that backfire |
| [`references/craft.md`](references/craft.md) | Condensed Zinsser, Google style, *Clarity*, and model writers |
| [`scripts/tells.py`](scripts/tells.py) | Standalone stdlib Python linter for mechanical tells |
| [`tests/`](tests/) | Unit tests (`test_tells.py`) and fixtures (`sample-ai.md`, `sample-human.md`) |

*Drafted with AI assistance and reviewed by the author.*
