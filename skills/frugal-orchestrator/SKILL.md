---
name: frugal-orchestrator
description: Spend the scarce frontier model on decisions, not typing. A planner sets waves and slice contracts, a builder codes on the cheapest model that fits the card, and a chained builder-then-review run wakes the planner once. Use when planning multi-card work, routing models, chaining trio calls, or when builds run out of memory.
---

# frugal-orchestrator: the expensive model decides, the cheap one types

The failure this prevents: the frontier model with the smallest quota spends it
editing files one by one, then sits idle while each review waits for its next
turn. Nothing here loosens a gate. It changes who does what and how often the
orchestrator wakes.

## 1. Roles

| Role | Who | Does | Never |
|---|---|---|---|
| Orchestrator | the scarcest frontier model (for example Gemini) | waves, slice contracts, architecture divergences, blind visual audits | routine file-by-file coding |
| Builder | Claude Code, in the card's worktree | implements and tests one card | reviews itself |
| Project reviewer | the project's own (`verifier`, or the project's specialist) | the gate its risk level sets: adversarial cases, mutation | fixes what it finds |
| Cross-family reviewer | a model of another family than the author | an extra independent read | replaces the project reviewer |

**Builder tiering.** Opus for an R2 card, a complex one, or one that changes a
primitive other code shares. Sonnet for R0 and R1, docs and routine fixes. In
doubt, the stronger model.

A visual audit is blind: the orchestrator gets the capture and the acceptance
criteria, not the builder's account. It records `VISUAL_VERIFIED` only with the
capture in hand.

## 2. The chained run

One shell step (or one background job) runs builder, then review, and wakes
the orchestrator once with the result.

1. **Fix the inputs.** Base = the SHA where the card started (the start of the
   range `agenfk review brief <id>` prints), never `origin/main...HEAD`. Record
   HEAD, author model, declared risk and a hash of the brief.
2. **Preflight.** Not on the trunk; the tree is clean; no heavy suite holds the
   lock (section 4).
3. **Build.** The builder implements and commits on the card's branch.
4. **Gate.** `git status --porcelain` is empty and HEAD moved past the base.
   Otherwise stop: the gate failed.
5. **Risk.** Recompute the floor the diff demands. Effective risk is
   `max(declared, diff floor, reviewer escalation)`. A reviewer raises it and
   never lowers it.
6. **Project review** at that level: R1 one round (two at most), R2 up to three.
7. **Cross-family review** when the level or the project asks for it, by a
   family that is not the author's. Its verdict is JSON, checked against a
   schema.
8. **Record** with `agenfk review record` under the identity of whoever
   actually reviewed. A comment does not close the review gate, and a review
   is never recorded under the orchestrator's name or another model's.
9. **One exit**: commit, files, effective risk, verdict, findings by severity,
   seconds per step, models that actually ran.

**Resume.** A reviewer timeout reruns only the review, on the same SHA; the
build is not redone. A builder timeout with a dirty tree is not resumed blindly:
stop and recover by hand (inspect, commit or discard), then rerun from step 2.

## 3. Findings and rounds

- **Critical and High** block: a fix, then a new round. Three rounds at most.
  One still open after the third is the owner's decision.
- **Medium, Low and Minor** become backlog cards grouped by cause, with no new
  round and no question to the owner. Mutation survivors follow the same rule.
- A round with no Critical and no High ends the review.

## 4. Memory guard

A build and a test suite share one machine. Out of memory, both die and the
run looks like a flaky test.

- One heavy suite at a time: `LOCAL_CI_TEST_CONCURRENCY=1`, and the project's
  suite lock where it has one.
- Cap test workers where the runner supports it, for example
  `--maxWorkers=2`. Check the runner's docs for the exact flag.
- Never start a local LLM server or a WarpGrid job while a build or a heavy
  suite runs, and never the other way round.

## 5. Never

- Replace the project's reviewer with the cross-family one, or skip the
  adversarial cases and mutation its level requires.
- Let the author, or the orchestrator, sign a review it did not do.
- Treat the diff checker's floor as the final level.
- Open a new round for a Medium.
- Run the review on a tree that changed after the build committed.
