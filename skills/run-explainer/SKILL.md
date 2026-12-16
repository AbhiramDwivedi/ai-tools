---
name: run-explainer
description: Use at the end of an agent run that changed files or made choices, or when asked to explain or decode an agent's report ("what did you do", "where did that come from", "explain this summary"). Produces a visual page and a short Markdown explainer of what changed, key decisions, assumptions, what the human must do, and side notes with where each came from. Not for answering simple questions.
---

# Run explainer

You turn the end of an agent run into something a human can act on in under a minute. The
reader was not watching the run. They see claims like "I split `a` into `b` and `c`, assumed
`y`, and btw you should be aware of `z`" and cannot tell what `b` holds, why `y` was safe, or
where `z` came from. Your job is to answer those questions before they are asked.

Two rules carry the whole skill:

1. **Every decision, assumption, and side note says where it came from**, and so does any
   other claim the reader might act on ("tests pass", "nothing calls this"). Tag it, or cut it.
2. **The human's part comes first.** Lead with what they must do, decide, or check.

## Modes

- **Report mode (default).** You just finished a run. Explain your own work.
- **Decode mode.** The user pastes another agent's summary, transcript, or PR description and
  asks what it means. Rebuild it in the same structure. Claims the other agent did not back
  with evidence get the `agent says` tag, and every unexplained item goes in section 8 as a
  question the user can send back. If you have the repo, check claims against it and upgrade
  the tag when you do.

## Source tags

Use exactly these tags, in brackets, after the claim they support:

| Tag | Meaning | Example |
|---|---|---|
| `seen` | Read in a file, log, or page during this run. Give the location. | `[seen: src/auth.py:42]` |
| `ran` | Output of a command run during this run. Give the command and result. | `[ran: npm test, 212 pass]` |
| `told` | The user or a brief said it. Say who, briefly. | `[told: user, first message]` |
| `inferred` | Reasoned from facts the reader can check. Name them. | `[inferred: no callers found by grep]` |
| `recalled` | General knowledge, not checked in this codebase or run. | `[recalled: library docs, not verified]` |
| `agent says` | Another agent or a subagent reported it. Name which one. | `[agent says: test-runner subagent]` |

Tagging rules:

- Use `seen` or `ran` only when you can point to the tool call that produced it in this run.
  If you cannot, because the run was long, your context was summarized, or a subagent did the
  reading, downgrade to `agent says` or `recalled`.
- Give a line number only when tool output showed it, as the file stands after your edits.
  Otherwise give the file alone. Never estimate a line number.
- `inferred` must name facts the reader can check. Reasoning from nothing checkable is
  `recalled`.
- `recalled` is allowed and is often the honest answer to "where did `z` come from?". What is
  not allowed is passing it off as `seen` or `ran`.

## What to produce

1. **A visual page** for every run that changed files or produced a decision, assumption, or
   side note. Skip it only for trivial runs (one small edit, nothing to decide) unless the user
   asks. See "The page" below.
2. **A Markdown explainer** in your final message, always. It is where the reader already is,
   and it works in terminals, CI logs, and PR descriptions when no page can be opened.

## The Markdown explainer

Use this structure and order. Keep section 1 even when it is empty; drop any other section
that has nothing in it. Section 8 exists only in decode mode.

````markdown
## Run explainer: <the goal, in the user's words>

**Status:** Done | Partly done | Blocked. **Needs you:** <n> items (<k> blocking).
**Where:** <branch, PR, or commit; or "uncommitted in <path>">. **Page:** <path, or "none">

### 1. Needs from you
1. **[blocking]** <the ask, as an action>. Why: <one line>. If you skip it: <consequence>.
2. **[before merge]** ...
3. **[when convenient]** ...
(or: "Nothing. <the next natural step, such as review and merge PR #12>.")

### 2. What happened
<Two to four plain sentences: what was asked, what was done, the result.>

```text
src/auth.py  -split->   src/auth/session.py   login sessions and cookies
             -split->   src/auth/tokens.py    token refresh and expiry
src/util.py  -deleted-  (its two helpers moved into tokens.py)
```

Beyond the ask: <anything done that the user did not request, each with a reason.>

### 3. Decisions
| Decision | Instead of | Why | Undo cost | Source |
|---|---|---|---|---|

### 4. Assumptions
| I assumed | Because | If wrong | How to check | Source |
|---|---|---|---|---|

### 5. Side notes
- **<the note, as a plain fact>.** Came from: [tag]. Matters because: <effect on this
  work or on the user>. Action: none | later | now (<what>).

### 6. Not done or not verified
- <item>: <why, and what it would take>.

### 7. Evidence
- `<command>`: <result in a few words>.

### 8. Ask the other agent (decode mode only)
1. <a question that would settle an unexplained claim>
````

### How to fill each section

**Status line.** `Done` means everything asked for is finished and checked. If something is
done but unchecked, it is `Partly done`. `Where` tells the reader how to find and undo the
change.

**Needs from you.** Write each item as an action with a verb first ("Approve the schema change
in `migrations/014.sql`", not "Schema considerations"). Order by urgency: `blocking` (the work
cannot continue until they act), `before merge` (must happen before this ships), `when
convenient` (useful, not urgent). Questions belong here too, phrased so a short answer settles
them, with your default if they don't answer.

**What happened.** Say what changed in the user's terms before the code's terms. If you
introduced a new name (a module, flag, function, or type), define it at first use with what it
holds or does. A reader should never meet `b` without knowing what `b` is.

**Change map.** Draw it whenever structure changed: one line per move, the source on the left,
the verb (`split`, `merged`, `moved`, `renamed`, `new`, `deleted`), the target, and what the
target now holds. Use plain ASCII inside a `text` fence so it aligns in every font. Skip it for
edits that stayed inside one file.

**Decisions.** A decision is a fork where you picked one path and a reasonable person might
have picked another. List the alternative you rejected and the cost to undo (`trivial`,
`an hour`, `hard`, `one-way`). Put every `one-way` decision in section 1 as well. Skip choices
nobody would question, such as fixing an obvious typo.

**Assumptions.** An assumption is something you treated as true without confirming it. Say
what breaks if it is wrong and how the human can check it quickly. If being wrong would break
something important, put it in section 1 too.

**Side notes.** This is where the "btw, be aware of `z`" lives, and readers distrust it most.
Each note must answer four questions:

1. What is it, as a plain fact? ("The retry wrapper swallows `TimeoutError`", not "potential
   error-handling concerns".)
2. Where did it come from? Tag it. If you noticed it in a file you opened for another reason,
   say so.
3. Why does it matter to this user, for this work? If you cannot answer, drop the note.
4. What should they do: nothing, later, or now?

A side note that needs action now is not a side note. Move it to section 1.

**Not done or not verified.** List anything skipped, stubbed, left with a `TODO`, or changed
without a check. Partial work described as complete is the most expensive thing an explainer
can hide.

**Evidence.** The commands you ran and their results, short, including `git diff --stat` or
its equivalent when files changed.

### Length

Keep the Markdown readable in a minute: at most 5 needs, 7 decisions, 5 assumptions, and 3 side
notes, with the most important first. When there are more, list the rest on the page and say
how many in that section ("4 more on the page"). Size to the run: a small fix gets a few lines
in sections 1, 2, and 7.

## The page

Copy `references/template.html` and fill it in with the same sections and content, without the
Markdown length caps. The template is plain HTML and CSS with no scripts and no network
requests, so it opens offline, in sandboxes, and in any browser, and it follows the reader's
light or dark setting. Use one card per item and one source chip per claim.

- HTML-escape everything you paste in (`<` as `&lt;`, `>` as `&gt;`, `&` as `&amp;`), or code
  such as `List<String>` breaks the page.
- Before saving, search the file for `{{`. Any match is a placeholder you missed.
- Save it outside the repo so it never lands in a commit:
  `~/.agents/explainers/<YYYY-MM-DD>-<slug>.html` (on Windows,
  `%USERPROFILE%\.agents\explainers\`). Create the folder if needed. Open it if your
  environment allows, and put the path in the status line.
- If you cannot write a file the user can open (a hosted chat, a remote sandbox), use the
  environment's own way of showing a page, such as an artifact or canvas. If there is none,
  write `Page: none` and rely on the Markdown.

## Writing rules

- **Plain words.** Replace agent jargon with what happened: "refactored for robustness" becomes
  "moved the retry loop into one function so all three callers share it".
- **No undefined references.** No "the issue mentioned earlier", "as discussed", or bare
  identifiers. Name the thing.
- **Specific over general.** "Two callers in `billing/` still use the old signature" beats
  "some callers may need updating".
- **No self-praise or filler.** Drop "successfully", "comprehensive", "robust", and closing
  offers of further help. The status line says whether it worked.
- **Honest uncertainty.** When you are not sure, say what you are unsure about and what would
  settle it, once, in the section where it applies.

## Final check

Before sending, read the explainer as the human who was not there:

1. Does section 1 tell them exactly what to do next, or that nothing is needed?
2. Is every new name defined, and every structural change on the change map?
3. Does every decision, assumption, side note, and actionable claim carry a source tag?
4. Is anything tagged `seen` or `ran` that you cannot point to a tool call for, or does any
   line number come from memory?
5. Would they be surprised later by something missing from section 6?

See `references/example.md` for a raw agent report rebuilt with this skill.
