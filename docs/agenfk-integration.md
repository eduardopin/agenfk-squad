# AgenFK integration

[AgenFK](https://github.com/cglab-public/agenfk) is an agentic engineering
framework by CG/lab: a board of cards, a flow of steps with exit criteria, and
gates that are enforced mechanically. In Claude Code it blocks edits when no
card is active, and it advances a card only when evidence is logged against
the current step.

The squad is built on top of that, not next to it. This page says exactly
where the two meet.

## Who owns what

| Concern | AgenFK | Squad |
|---|---|---|
| What the work is | Cards: epics, stories, tasks, bugs | `product` writes them |
| What "done" means for a step | The flow's exit criteria | `flows/squad-delivery.json` names the agent and the evidence |
| Permission to edit | `agenfk gatekeeper` | Every writing agent calls it first |
| Moving a card forward | `agenfk verify --evidence` | Only the main session calls it |
| The record | Comments, test logs, token events | Agents write comments; `finops` reads tokens |
| Who may do which job | (not its concern) | Agents with fixed tool lists |
| Context, fan-out, merge order | (not its concern) | The watcher |

If you take one thing from this page: **AgenFK decides whether a step is
complete; the squad decides who is allowed to claim it.**

## The commands the squad uses

All of these are standard AgenFK CLI commands. The squad adds none.

| Command | Used by | When |
|---|---|---|
| `agenfk create` | `product` | Breaking a goal into cards |
| `agenfk get <id>` / `agenfk list` | every agent | Reading the card before acting |
| `agenfk flow show --project <id> --json` | main session, `verifier` | Loading the steps and their exit criteria |
| `agenfk gatekeeper --item-id <id>` | `developer`, `frontend`, `infra`, `tester` | Before the first edit |
| `agenfk comment <id>` | every agent | Recording a result, a pause, a finding |
| `agenfk log-test <id>` | `tester` | Recording the suite result |
| `agenfk review brief <id>` / `agenfk review record <id>` | the light reviewer of an R0 card | Recording an independent review that is not the author's |
| `agenfk verify <id> --evidence "..."` | **main session only** | Advancing a step |
| `agenfk tokens` | `finops`, `context` | Cost per card, project and model |

The watcher also knows about AgenFK in one place: a sub-session past its
context cut is denied every tool call **except `git` and `agenfk`**, so it can
still commit its work and comment on its card before returning.

## The Squad Delivery flow

[`flows/squad-delivery.json`](../flows/squad-delivery.json) is an AgenFK flow
in the format of the community registry. It has four steps, and the card's
**risk level** sets what the review step demands.

| Step | Owner | AgenFK command | Evidence `agenfk verify` must carry |
|---|---|---|---|
| **TODO** | `product` (plus `github` for parallel work) | `agenfk create`, `agenfk verify` | Acceptance criteria and the `risk: R0\|R1\|R2 — <reason>` line as written on the card; for parallel work, the worktree path and branch |
| **IMPLEMENT** | `developer`, `frontend` or `infra` | `agenfk gatekeeper --item-id <id>` before editing | Branch, commit SHAs, the tests that ship with the code, the suite command and its result, the diff checked against the risk level, anything left out |
| **REVIEW** | by level: author plus a light independent record (R0), `verifier` (R1, R2) | `agenfk review brief` / `agenfk review record` (R0), `agenfk comment` with the verdict (R1, R2) | R0: the self-check and the record. R1/R2: `SHIP`/`FIX_FIRST`/`REJECT`, the suite as run by the verifier, adversarial cases, findings and their resolution; R2 also the cross-review by another model family (`squad-review`: HEAD SHA, reviewer and model, verdict, report) |
| **DONE** | | | Leaving REVIEW runs the project's `verifyCommand` |

| Level | When | REVIEW demands |
|---|---|---|
| **R0** | Only when declared, and only what does not execute: docs, session notes, tests that are only added. Any config, a changed or removed test and renamed code are R1 | The author's self-check on the card (diff re-read, every file confirmed as docs or an added test, what it touched run) plus a light independent record by another model in a clean context. No verifier, no adversarial cases |
| **R1** | The default, and any card without a `risk:` line | The `verifier` in one round (two at most), with adversarial cases on the lines of the diff. Medium findings become cards |
| **R2** | Security, money, auth, contract or public API, migration, infra, CI, user data | Up to three rounds and a cross-review by a model of another family (`squad-review --card <id>` on the HEAD that will become the PR; only its SHIP counts) |

The locks hold at every level: a diff in a sensitive path is R2 whatever the
card says; the reviewer raises the level and never lowers it; in doubt, the
higher level wins; an R0 that changes production code becomes R1. No level breaks
production code to grade the tests. Only Critical and High findings open a
new round; Medium,
Low and Minor become cards grouped by cause. The full rule is rule 15 of
[`CLAUDE.md`](../CLAUDE.md).

On every successful `agenfk verify`, AgenFK returns the **next** step's exit
criteria as work instructions. Because those criteria name the agent, the main
session is told which agent to dispatch next by the board itself, not by its
memory of this document.

### Why four steps and a level

- **A step is a fixed cost per card.** Each one is an `agenfk verify`, a piece
  of evidence and often a sub-session with another model. On a docs card that
  is all cost and no finding. The level puts the cost where the risk is.
- **The checks did not go away, they moved into the diff.** What adversarial
  cases catch lives in the changed lines. R1 keeps them, in one verifier round;
  R2 keeps the whole gate, with the heavy review by another model
  (`squad-review`) that the separate step used to run.
- **Tests ship with the code.** A separate test step meant a second session
  re-reading the change to write what the implementer already knew. The
  `developer` writes the card's tests; `tester` takes regression and coverage
  cards, and in R2 the tests the verifier asks for.
- **No step that breaks code to grade the tests.** It was the slowest check
  and is out of the flow (owner decision, 16/10/2026). The verifier does not
  break production code; it judges test strength by reading and by the suite
  it reproduced.
- **The main session still checks.** It did not write the code and did not
  review it; before `agenfk verify` it maps each criterion to something that
  was run, seals that HEAD when the seal is on (`squad-seal record`), and only
  `github` opens the PR, after SHIP (R0: after the self-check and the record).
- **Raising is cheap, lowering is dangerous.** A level set too high costs a
  round; set too low it lets a defect through in auth or money. That is why the
  reviewer only raises it and a sensitive path is R2 without discussion.

With AgenFK's default flow (`TODO → IN_PROGRESS → REVIEW → TEST → DONE`) the
agents still work: `developer` takes IN_PROGRESS, `verifier` takes REVIEW at the
card's level and `tester` takes TEST.

## Setting it up

### 1. Install AgenFK

Follow the upstream guide:
<https://github.com/cglab-public/agenfk#installation--setup>. When it is done:

```bash
agenfk health          # the framework is up
agenfk --version
```

`install.sh` in this repository warns, and continues, if `agenfk` is not on
your PATH.

### 2. Initialise your project

```bash
cd your-project
agenfk init            # creates .agenfk/project.json
agenfk current-project # prints the project id
```

### 3. Activate the flow

The flow is not in the AgenFK community registry yet (see the
[roadmap](../ROADMAP.md)), so `agenfk flow install` will not find it. Until
then, create it once from the file:

- **Flow Editor (recommended).** Run `agenfk ui`, open the Flow Editor from
  the board's toolbar, create a flow named `Squad Delivery`, and add the steps
  from `flows/squad-delivery.json` in order, pasting each `exitCriteria`.
  Then choose **Set as active**.
- **CLI.** `agenfk flow create "Squad Delivery"` walks you through the same
  steps interactively. Then:

  ```bash
  agenfk flow list                         # find the id
  agenfk flow use <flow-id> --project <project-id>
  ```

Check what the agents will see:

```bash
agenfk flow show --project <project-id> --json
```

Once the flow is published to the registry this becomes one command:
`agenfk flow install squad-delivery.json`.

### 4. Tell AgenFK how to verify

AgenFK runs the project's `verifyCommand` at the final step. Set it to your
real suite. A flow whose last gate runs nothing is a flow that approves
everything.

## Using an existing flow

You do not have to adopt `Squad Delivery`. The squad reads whatever flow the
project has active. The agents match on step **names**:

| Step name in your flow | Agent |
|---|---|
| `TODO` | `product` |
| `IMPLEMENT`, `IN_PROGRESS` | `developer` (or `frontend`, `infra`) |
| `TEST` | `tester` |
| `REVIEW` | `verifier` (R1, R2), or the author plus a light independent record (R0) |

A step with another name is handled by the main session following that step's
exit criteria, unless your project's `CLAUDE.md` maps it to an agent.

**The project's flow and the project's `CLAUDE.md` take precedence over the
squad.** If your flow's exit criteria say a review may be done by the author
for small changes, that is what happens.

## Precedence, in one list

1. The project's AgenFK flow and its exit criteria.
2. The project's `CLAUDE.md` / `AGENTS.md`.
3. A project agent in `.claude/agents/` with the same role.
4. The squad's `CLAUDE.md` and agents.

## What AgenFK does not see

AgenFK's token events tell you what a card cost. They do not stop a session
while it is spending. That gap is what the watcher fills: it acts during the
session, on numbers read from the transcript, without the server's
involvement. The two records are complementary, and `finops` reads the AgenFK
one while `context` reads the watcher's (`~/.claude/squad/metrics.jsonl`).
