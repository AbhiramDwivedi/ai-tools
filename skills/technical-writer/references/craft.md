# Craft: the rules worth keeping, and the writers worth copying

This file condenses two books and a style guide (Zinsser, Google developer docs style, and
*Clarity*), then lists writers whose technical prose reads as human and sharp. Read it when
drafting from scratch or when a piece is a format the voice profile does not cover. For
architecture docs, RFCs, diagrams, and status reports, also read `references/design-docs.md`.

## Zinsser (*On Writing Well*), applied to technical writing

- **Clarity.** Know what you think before you write. If you cannot state the point in two
  sentences, you are not ready to draft.
- **Simplicity.** Use the short word over the long one, the verb over the noun, the active
  voice over the passive.
- **Brevity.** Cut every word that does no work. Most first drafts can lose a fifth to a third
  without losing a fact.
- **Humanity.** Write as a person to a person. Use "I" when you mean yourself. Your opinions
  and doubts are the part only you can supply.
- **Unity.** Pick one person, one register, and one reader, and keep them. Change tense only
  where time changes (a fact now, a plan later).
- **Lead and ending.** The first sentence pulls the reader into the second. Stop when you have
  made the point; do not summarize what the reader just read.

## Google developer documentation style

- Second person ("you") for instructions. Active voice.
- Present tense for what exists (code, current behavior, decisions already made). Use "will"
  for what is proposed and not yet built ("The service retries 3 times" vs. "The new service
  will retry 3 times").
- Sentence case for section headings. Headings state what the section covers, not a teaser.
- Condition before instruction: "To rebuild the index, run...", not "Run... to rebuild the
  index."
- Lists for steps and parallel items; prose for argument.
- Code, commands, file names, and values in code font. Show runnable examples.
- Numerals for numbers with units ("3 retries", "200 ms").
- Skip "simply", "just", "easy", and "obviously" in instructions. What is easy for you is the
  reader's blocker.

When Google style and the voice profile conflict in an essay, voice wins. In reference docs
and how-to steps, Google style wins.

## *Clarity*: making the logic visible

These rules cover the joins between sentences and paragraphs, which a draft can get wrong even
when every individual sentence is clean.

- **Make sentence links clear when the reader might guess wrong.** Use "because", "so", "but",
  or "although" where the logical jump is not obvious. Do not force a connector into every
  pair of sentences when the sequence already carries the link.
- **Chain paragraphs.** Each paragraph follows from the one before and sets up the next. Cover
  the page below a paragraph and try to predict the next one; if you cannot, reorder until you
  can.
- **Give the strongest objection its own paragraph.** State it as well as someone who holds it
  would, then answer it. Tucked into a throwaway clause, an objection reads as dodged.
- **Name who did it.** "The migration was rolled back" hides the team that decided. Write
  "the platform team rolled back the migration", or mark `[TODO]` if you do not know who.
- **Reorder before cutting.** First drafts often put the conclusion last or bury the claim.
  Move paragraphs into order before trimming them.

## Writers to learn from (copy the moves, not the sentences)

- **Martin Fowler.** Starts from a concrete situation seen on real projects. Names the idea,
  defines it plainly, then shows where it breaks. Uses "I" freely and admits uncertainty.
- **Julia Evans.** Curiosity shows on the page. Real commands, real output, small surprising
  details. Never pretends to know more than the post shows.
- **Dan Luu.** Blunt claims backed by data and links. Comfortable saying a common belief is
  wrong. Little ornament.
- **Paul Graham.** Plain words, short sentences, one argument pursued to its end.
- **Simon Willison.** Writes up what was actually done, links everything, and states plainly
  when an LLM helped and how.
- **Joel Spolsky / Charity Majors.** Opinionated, funny where it fits, stories from the job,
  named villains (practices, not people).

The common thread: a specific person who did a specific thing and has a view about it.

## When the voice profile runs out

When a task needs a format the voice profile does not cover, copy the moves below. The
profile's hard rules (no invented facts, sentence-case headings) still apply.

| Kind of piece | Writers to copy | The moves |
|---|---|---|
| News report | Reuters, AP wire style; Jonathan Corbet (LWN.net) for tech analysis | News in the first sentence. Every fact attributed to a named source ("said" for people, "found" or "reported" for studies). Short paragraphs, no judging adjectives. Headlines are sentence case, a full sentence with a verb. For a study, state who made it, sample size, and limits. Numbers follow publication style. |
| Column or opinion | Paul Ford, Charity Majors, John Gruber | One argument in the opening paragraphs, personal stake stated once, concrete evidence, clear verdict. Humor welcome where it lands. |
| Essay or blog post | Martin Fowler, Paul Graham, Julia Evans, Dan Luu | Open on a concrete example or scene, earn the general rule after the example, follow one idea to its end, stop. |
| Reference doc or explainer | Fowler's long-form articles, Julia Evans, Stripe API docs | State the rule or concept in one plain sentence first, then give the worked example. State limits and failure cases. |
| README, how-to, tutorial | Google developer style, Diátaxis | State what kind of doc it is (tutorial, how-to, reference, or explanation) and do not mix them. Numbered steps start with a verb; show expected output. |
| Release notes, changelog | Simon Willison, Keep a Changelog | What changed, who it affects, what to do. Link the issue. No "exciting". |
