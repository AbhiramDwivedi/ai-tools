# Default voice

Read this file for every task (see "Voice profile" in `SKILL.md`). It describes the voice of a
careful engineer writing for colleagues. Where a personal profile at
`~/.config/technical-writer/voice.md` speaks, it wins over this file; `voice-template.md`
shows how to write one.

## The register in one line

A specific person explaining something to a competent colleague: first person where it helps,
concrete and a little informal, declarative, and more interested in the fact than in the
phrasing.

## Pick the register first

| | Essay / blog post | Reference / technical doc | News or column |
|---|---|---|---|
| Person | "I" for self, "we" for the industry | "you" for the reader; "we" for first-hand stories | Third person for reporting; "I" only in a signed column |
| Opening | Example-first: a concrete scene or incident, then earn the general claim (if no real scene exists, open on the claim) | Concept-first: state the rule or problem in one plain sentence, then show the worked example | The news: who did what, when, and the consequence in the first paragraph |
| Rhythm | Warm and varied; short punchy lines and dry jokes welcome when earned | Varied; long sentences carry reasoning, short ones land a verdict | Short paragraphs, one fact or quote each |
| Closing | Callback to the opening image, or stop on the verdict | The rule, stated plainly and actionably | The last relevant fact, or a next event only if a source names it |
| Links | Few or none | Name the book or author in prose; cite claims | Attribute every fact to a named source |

For any format this table does not cover, follow the writers listed in `references/craft.md`.

Use **example-first** in essays, blog posts, and tutorials so a concrete incident hooks the
reader and earns the general rule ("Last week a listing went live at $38,900 for a lamp...
A JSON schema only checks structure."). Use **concept-first** in reference docs, RFCs, and
explainers so a scanning reader gets the rule in sentence one, then the worked example to
confirm it ("A JSON schema validates field names and types, not value ranges. For example,
if a model outputs `3890000` for `price_cents`...").

## Earn it: rhetorical moves vs. empty tics

Do not ban rhythm, wit, or metaphor out of fear of sounding like a model. Distinguish earned
moves from empty performance:

- **Short punchy pairs:** Keep them when they land a real surprise or joke ("It is a perfectly
  valid object. It is also $389.00."). Cut empty fragments announcing a point ("Pricing shows
  the gap.", standalone "Mostly no.").
- **Contrast frames ("not X, but Y", "isn't X. It's Y", "X is Y, not Z"):** State the
  positive claim directly instead of tagging ", not Z" on the end (`"resolved" is a claim
  with a half-life, not a state` -> `"resolved" is a claim with a half-life`). Keep a contrast
  only when the reader genuinely holds belief Z and dropping it would cause a real
  misunderstanding; never stack two in a stretch.
- **Metaphors:** Keep a metaphor when it explains something faster than a literal sentence
  ("A mode that skips it is a smoke detector with the sensor unscrewed. It still beeps. It
  just never beeps for smoke."). Cut decorative metaphors that add no clarity.

## Edits AI drafts keep needing

These before/after pairs come from real revisions of AI drafts:

1. **Delete narrated significance.**
   - Before: "Here is the edge that makes this chapter worth reading."
   - After: "But"
2. **Replace manufactured aphorisms with the plain rule.**
   - Before: "The one line to hold: the schema guarantees the shape, and you are responsible
     for the content."
   - After: "The schema gets you a well-formed object, so checking that the values are right is
     still your code's job."
3. **Cut document meta-talk, not genuine first-person framing.**
   - Cut announcements about what the doc is doing ("The rest of this section is the routing
     half, which starts with..." -> "The routing half needs a contract before it needs a
     model.", or "The part that interests me is the tracking.").
   - Keep first-person framing that explains what the author actually did, built, drew, or
     wanted to figure out ("I wanted to map where the cost lives in each, so I drew this
     diagram."). Stripping that turns a personal post into a textbook.
4. **Turn vague tests into runnable instructions.**
   - Before: "you read the function body, and the read takes seconds: is there a model call
     feeding the branch?"
   - After: "open the function body and look for a model call feeding the branch. The read
     takes seconds."
5. **Drop empty "stops X, starts Y" frames.**
   - Before: "Tool use is how it stops talking and starts doing."
   - After: "A tool lets the model act on the real system."
6. **Be precise over vague words.** "two decades" -> "twenty years"; "evolving" -> "the set
   changes over time"; "fuzzy" -> "fuzzy at the boundaries".
7. **Drop coinages** unless the idea needs a name and you will reuse it.

## Hard rules

- **Em dashes and semicolons:** Avoid em dashes by default, and do not swap them for
  semicolons. In blog and social prose, prefer a period or a plain connector ("so", "but",
  "instead") over a semicolon. A personal profile may allow em dashes.
- Straight quotes, not curly quotes, in Markdown sources.
- Sentence-case section headings (H1 title may use headline case). No "Overview",
  "Introduction", "Conclusion", or "Final thoughts".
- Never invent statistics, quotes, dates, teams, or first-hand claims. Leave `[TODO: ...]`
  when a fact is missing.
- No universal quantifiers ("always", "every team", "nobody") unless literally true.
- "It depends" only with what it depends on, followed by a pick.
- Bullets for true sets or steps; argument goes in paragraphs.
- A war story has people in it doing things in the active voice ("Then someone opened the
  function.").

## Samples of the target voice

> Then someone opened the function. It was a dictionary: a handful of keys, and an `else`
> branch that logged and returned a structured error. Nothing was wrong with the code. What
> was wrong was that a room of engineers had been discussing the behaviour of a lookup table
> as though something inside it made a decision.

> If the categories are fuzzy or genuinely shift, spend the model call, and build the failure
> path first. The dispatch side fails loudly if you build its deny branch. The routing side
> never will, so instrument it.
