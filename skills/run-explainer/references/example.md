# Worked example

A made-up run, shown twice: the report an agent typically writes, then the same run as a
run explainer. The code base and every name in it are invented for illustration.

## The raw report

```text
Done! I've refactored the notification service for better maintainability.

- Split notifier.py into dispatcher.py and channels.py
- Added a NotificationPolicy abstraction to centralize routing logic
- Updated tests accordingly; all tests passing
- Assumed SMS is only used for 2FA based on current usage patterns
- Removed the legacy webhook path since it appears unused

Note: you may want to be aware that the rate limiter uses a fixed window,
which could cause burst issues under load.

Let me know if you'd like any further changes!
```

A reader has questions the report does not answer. What lives in `channels.py`? What is a
`NotificationPolicy`? Which tests ran? Where did "only used for 2FA" come from? Is anything
still calling the webhook path? And the rate limiter: did the agent read it, or is that a
general warning about fixed windows?

## The run explainer

````markdown
## Run explainer: split notifier.py so each channel is easier to change

**Status:** Done. **Needs you:** 2 items (0 blocking).
**Where:** branch `split-notifier`, 3 commits, not pushed. **Page:** ~/.agents/explainers/2026-12-16-split-notifier.html

### 1. Needs from you
1. **[before merge]** Confirm nothing outside this repo posts to `/hooks/notify`. I deleted
   that endpoint. Why: I could only check this repo. If you skip it: an external caller gets
   404s after deploy.
2. **[when convenient]** Tell me whether SMS should stay limited to 2FA codes. I wrote that
   rule into `NotificationPolicy` because it matches today's behavior. If you don't answer, it
   stays.

### 2. What happened
You asked to make the notification code easier to change one channel at a time. I split the
600-line `notifier.py` into a dispatcher and per-channel senders, moved routing rules into one
class, and deleted an endpoint that nothing in this repo calls.

```text
notifier.py  -split->   dispatcher.py   picks channels for each message, retries failures
             -split->   channels.py     one sender class each for email, SMS, push
(none)       -new->     policy.py       NotificationPolicy: the routing rules (who gets what, how)
routes.py    -edited-   /hooks/notify removed
```

Beyond the ask: deleting `/hooks/notify` (see item 1).

### 3. Decisions
| Decision | Instead of | Why | Undo cost | Source |
|---|---|---|---|---|
| Routing rules in one `NotificationPolicy` class | Keep `if` chains in each sender | Rules were copied in three places and had drifted | an hour | [seen: notifier.py, three copies of the routing block] |
| Delete `/hooks/notify` | Leave it and mark deprecated | No callers in this repo, no hits in the access logs checked in under `ops/` | one-way once deployed | [ran: rg "hooks/notify", 0 hits] [seen: ops/access-2026-11.log] |

### 4. Assumptions
| I assumed | Because | If wrong | How to check | Source |
|---|---|---|---|---|
| SMS only ever sends 2FA codes | Every SMS call site passes a `TwoFactorCode` | A future non-2FA SMS goes to email until someone adds a rule to `NotificationPolicy` | Ask the product owner, or search other services for SMS sends | [inferred: 3 of 3 call sites pass TwoFactorCode] |

### 5. Side notes
- **The rate limiter counts requests in fixed one-minute windows.** Came from: [seen:
  ratelimit.py:17], read while tracing the dispatcher. Matters because: up to twice the limit
  can pass across a window boundary, and the new dispatcher retries faster than the old code.
  Action: later (consider a sliding window if providers start rejecting bursts).

### 6. Not done or not verified
- Push notifications: tests use a stub, so the real push provider was not exercised.

### 7. Evidence
- `pytest tests/notify`: 48 passed.
- `rg "hooks/notify"`: no matches outside the deleted route.
- `git diff --stat main`: 5 files changed, 412 insertions, 398 deletions.
````

## What changed between the two

- The riskiest change (a deleted endpoint) moved from the fifth bullet to the first line.
- "Split into `dispatcher.py` and `channels.py`" became a change map that says what each file
  holds, and the new class got a definition.
- "All tests passing" became the command and the count.
- "Assumed ... based on current usage patterns" became a counted inference with a way to check.
- The rate limiter note gained a source and a reason it affects this change, which turned a
  general warning into a specific one.
