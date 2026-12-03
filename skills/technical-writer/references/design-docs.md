# Design docs, RFCs, and status reports

Load this file for architecture docs, RFCs, design reviews, and cross-team status reports.
Blog posts, essays, and tutorials do not need these rules.

## Define before use

A page never uses a term before it defines it. That covers acronyms, product names, and IDs
or labels the page coins for itself, such as steps S1 to S9 or open questions Q1 to Q12. It
applies to headings, diagrams, and tables as much as to prose. A run-order diagram that names
S1 to S9 comes after the section that says what they are, because a reader who meets "S4 -> S7"
cold has nothing to hang it on.

- Spell out an acronym on first use ("point of sale (POS)"). If readers take the page in
  pieces (cards, findings, FAQ answers), gloss it again in each piece.
- When a page coins IDs, say once near the top what each kind of ID stands for.
- Put a list that many items cite (open questions, risks) at the end of the page, and note near
  the top that it is there.
- Never cite an ID bare. Add a few words saying what it is so the reader does not have to
  scroll: "Q4, which region holds the backup bucket", not "Q4".

## Open items: the fact and the way forward

Status reports, reviews, and plans often describe unfinished work that belongs to another team
or vendor. State what is in place, what is still open, and how it gets closed.

"The migration has no owner" and "nobody has agreed on a rollback plan" read as verdicts on
the people involved and give the reader nothing to act on. Frame the open item as something to
settle, with the step that settles it: "The platform and data teams still have to agree who
runs the migration; we propose settling it at Thursday's review." Keep every fact and every
risk; only the framing changes. If you do not know who owns the decision or when it will be
settled, mark `[TODO: owner and decision date]` instead of inventing a team or meeting.

## Diagrams

Good software needs documentation for humans, and part of it is easier to draw than to write.

- **When a diagram earns its place.** Draw one for structure, flow, or sequence that prose
  could carry only with a paragraph of cross-references. A diagram never repeats what the
  prose beside it already says.
- **C4 levels for architecture docs.** Start with a context diagram (the system, its users,
  external systems). Add a container diagram for deployable units and how they talk. Draw a
  component diagram only where module internals affect the reader's decision. Use a sequence
  diagram for protocols or multi-step flows.
- **Mermaid in Markdown by default.** GitHub renders it and it diffs as text in review.
  Mermaid's `C4Context` and `C4Container` types are marked experimental and have known GitHub
  rendering bugs (mermaid-js/mermaid#7358, checked October 2026), so use `flowchart` with
  C4-style labels (name, `[type]`, one-line responsibility) and `sequenceDiagram` for flows.
- **Rules for every diagram.** Label every box and arrow, and make each arrow say what flows
  ("orders, JSON over HTTPS"). Keep it to about 12 nodes. One diagram answers one question;
  give each a one-line caption saying what it shows.
- **Keep it true.** Derive the diagram from code or config, not memory, and name the source
  files in the caption or in a `%%` comment.

```mermaid
flowchart LR
  %% Source: docker-compose.yml, api/routes.py
  user["Reader<br/>[person]<br/>Browses and searches posts"]
  web["Web app<br/>[container: Next.js]<br/>Renders pages"]
  api["API<br/>[container: FastAPI]<br/>Serves posts and search"]
  db[("Posts DB<br/>[container: Postgres]<br/>Stores posts")]
  user -->|"page requests, HTTPS"| web
  web -->|"post and search queries, JSON"| api
  api -->|"SQL reads"| db
```

*Containers of a small blog: what runs and what each part sends to the next.*

## Tables

A table earns its place when the reader needs to compare items side by side, or see the whole
set at once, and nothing else on the page does that. A summary table whose columns repeat the
prose below it is padding. Fold the one or two columns that add new information (an owner, a
duration) into the items and drop the table.
