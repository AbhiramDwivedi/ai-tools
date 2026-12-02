---
name: split-work
description: How to size and split work across subagents so no single agent grows huge. Use before starting any subagent or teammate for multi-step work, when planning parallel builders, when a subagent's report starts with "CHECKPOINT:", or when asked whether agents are sized well or why a session burns tokens.
---

# Split work across agents

Decide how work is split before starting any subagent. Keep each agent small enough to finish cleanly in one focused pass rather than letting a single conversation accumulate hundreds of thousands of tokens.

## Why size drives cost

Every turn an agent takes re-sends its entire context. Cost grows with the square of conversation length. A long session that reads dozens of files and loops on fixes spends most of the budget.

Two habits cut that cost. End agents before their context grows large, and make each fresh agent cheap to start so handing off costs little.

## Choose the shape

1. **One agent** fits a job with one goal that touches a few files and can be described in a short paragraph.
2. **Parallel agents** fit independent jobs that edit different files. Check the file lists before starting them. Two agents editing the same file will collide.
3. **A relay** fits a large job whose parts touch the same files. One fresh agent finishes one phase, commits, and writes a handoff note. The next fresh agent starts from that note. Run the legs one after another.

A job is too big for one agent when it has more than about three separate items, when it spans the largest or busiest files, or when its scope is open-ended ("fix whatever you find"). Split it into phases before starting anything.

## Write a brief that is cheap to start from

Most of a fresh agent's cost is orientation. A precise brief replaces exploration. Include each of these:

- The goal in one or two sentences, and what done means.
- The exact files, functions, and line ranges to read first. Name what it should not read.
- The commands that check the work, such as the test command and linter, and how to keep their output short.
- The boundary: what is out of scope, and what to do if the job turns out bigger than described.
- Where to write the handoff note if it has to stop early. A file in the repo, such as `docs/handoff/<phase>.md`, keeps your own context small.
- The model choice, matched to the job rather than inherited blindly.

Do not paste large file contents or long history into a brief. Point to files and line ranges instead.

## Pick the model

Choose a model for each subagent from its job, not from the main session's model.

- Use a stronger model for judgment: architecture, debugging, code review, and tricky edits.
- Use a faster, cheaper model for mechanical, search, bulk, or fully specified work. A brief precise enough to follow step by step usually needs no more.

Leaving the model unset inherits the parent session's model, which is often the most expensive one available. Set the model explicitly when the agent tool supports it.

## Handle a CHECKPOINT report

A final report that starts with `CHECKPOINT:` means the agent stopped on purpose with work left. Do not resume that agent, because it would carry its full context forward. Do this instead:

1. Read only the report and the handoff note. Do not re-read the files yourself.
2. Decide whether the remaining work is one phase or several. Split it again if needed.
3. Start a fresh agent whose brief is the handoff note's read list and numbered remaining items, plus your boundary and test commands.

## A good handoff note

- What is done and verified, with commit IDs and real test counts.
- What is left, as a numbered list. Each item names the files and functions it touches.
- Traps found along the way, such as a misleading name or a test that only passes in isolation.
- The read list: which files and line ranges the next agent should read first, and nothing more.

## Keep the main thread thin

Your own context is re-sent on every turn too. Ask agents for conclusions, not file dumps. Read their reports, not their transcripts. Avoid reading whole files yourself when an agent is already working in them.
