<div align="center">

# agenfk-squad

[![Website](https://img.shields.io/badge/website-eduardopin.github.io%2Fagenfk--squad-0b6b50)](https://eduardopin.github.io/agenfk-squad/) [![GitHub stars](https://img.shields.io/github/stars/eduardopin/agenfk-squad?style=flat&label=stars)](https://github.com/eduardopin/agenfk-squad)

Website: https://eduardopin.github.io/agenfk-squad/

**Keep parallel Claude Code sessions within budget, independently reviewed, and moving through the default branch one at a time.**

A squad of Claude Code agents, and a watcher that keeps them honest, built on [AgenFK](https://github.com/cglab-public/agenfk).

<a href="https://eduardopin.github.io/agenfk-squad/"><img src="site/img/watcher-terminal.svg" width="660" alt="Example squad-watch hook output from a synthetic transcript at an artificial 550 thousand tokens of context"></a>

[See how the squad works](https://eduardopin.github.io/agenfk-squad/) · [Read the architecture](docs/architecture.md) · [Try the installer](#quickstart)

[![tests](https://github.com/eduardopin/agenfk-squad/actions/workflows/tests.yml/badge.svg)](https://github.com/eduardopin/agenfk-squad/actions/workflows/tests.yml)
[![License](https://img.shields.io/github/license/eduardopin/agenfk-squad)](LICENSE)

</div>

AgenFK gives an AI coding session a board, a flow and gates: no card, no edit; no
evidence, no next step. The squad adds what a single gated session still lacks
once you run several of them at the same time:

- **Roles with hard limits.** One agent per job, each with a fixed set of tools.
  The one that reviews cannot edit. The one that writes infrastructure stops at `plan`.
- **A watcher that measures instead of asking.** A hook reads every session's
  transcript once a minute and acts on the numbers: it orders a handoff before
  the context window fills, cuts a sub-session that loops, refuses a new
  dispatch when the orchestrator is already too heavy, and makes merges to the
  main branch take turns.
- **A way out of every refusal.** The watcher never just says no. Each denial
  tells the session where the work continues: here, in a fresh session, or with
  the owner.

It is a small thing: Markdown prompts, Python hooks with no dependencies
beyond the standard library, and one test suite. It is also an open question.
The rules here came from watching real sessions fail, and there are many
failures we have not seen yet. If you run AI agents in parallel, we want your
evidence and your rules. See [Contributing](#contributing).

## What is missing

The current system covers context handoffs, dispatch brakes, independent review and a local
merge queue; it does not yet wake sessions outside herdr, enforce worktree
ownership, run its hooks in other agent harnesses beyond the existing oh-my-pi
port, or coordinate two people on two machines.

Concrete ways in: bring a sanitized watcher failure, test the defaults with a
200k context window, add a tmux/Zellij/WezTerm/kitty adapter, port one rule to
another harness, or take a smaller item from the [roadmap](ROADMAP.md). Start
with [CONTRIBUTING.md](CONTRIBUTING.md); outside coding agents can use the
[external contributor protocol](docs/external-contributor-agent.md).

## The problem

Give a capable model a large task and permission to spawn sub-agents, and four
things go wrong, in this order.

1. **Context becomes the largest cost, and nobody is watching it.** A session
   at 600k tokens of context pays for those 600k again on every turn. It also
   reasons worse. The session itself is a poor judge of when to stop: it either
   stops far too early ("my context is getting high") or never.
2. **Orchestrators fan out without limit.** Sub-agents feel free to the session
   that spawns them. They are not.
3. **The author approves its own work.** A session that wrote the code, asked to
   review it, finds it correct. Asked again, it finds it correct again.
4. **Parallel sessions collide at the merge.** Each merge moves the main branch
   under the others. Every session then resolves the same conflict, and the
   resolution is stale by the time it is pushed.

The limits in this repository were set after one week in October 2026, on one
machine, running five projects:

| What was measured | Value |
|---|---|
| Context of the orchestrating sessions | 420k to 966k tokens |
| Sub-agents spawned | 249 |
| Share of all token consumption that went to sub-agents | 64% |
| Projects orchestrating at the same time, overnight | 5 |
| Times a single card was sent to review | 5 |

None of those sessions was misbehaving by its own lights. Each step was
reasonable. The squad exists because reasonable steps add up to that table.

## How it fits together

```mermaid
flowchart LR
    owner([Owner])

    subgraph agenfk["AgenFK"]
        direction TB
        board["Board<br/>cards and acceptance criteria"]
        flow["Flow<br/>steps and exit criteria"]
        gates["Gates<br/>gatekeeper, verify, evidence"]
        board --- flow --- gates
    end

    subgraph claude["Claude Code"]
        direction TB
        main["Main session<br/>(the orchestrator)"]
        subgraph squad["Squad agents (sub-sessions)"]
            direction LR
            plan["product<br/>github"]
            write["developer<br/>frontend<br/>infra"]
            check["tester<br/>verifier"]
            advise["finops, finance<br/>gtm, context"]
        end
        main -- "brief: card, branch,<br/>worktree, files" --> squad
        squad -- "evidence,<br/>return handoff" --> main
    end

    subgraph hooks["Hooks"]
        direction TB
        router["squad-router<br/>routes the request,<br/>flags owner rules"]
        watch["squad-watch<br/>measures, warns, denies"]
        switch["squad-switch<br/>fresh session + pickup"]
        turn["squad-turn<br/>merge queue"]
        decisions["squad-decisions<br/>project decisions at session start"]
    end

    owner -- prompt --> router --> main
    main -- "agenfk verify --evidence" --> gates
    write -- "agenfk gatekeeper" --> gates
    plan -- "creates cards" --> board
    watch -. "every tool call" .-> main
    watch -. "every tool call" .-> squad
    watch --> switch
    watch --> turn
    decisions -- "SessionStart: index" --> main
    switch -- "/clear, then pickup" --> main
```

Three layers, each doing one job:

| Layer | What it owns | What it refuses |
|---|---|---|
| **AgenFK** | The card, the flow, the evidence for each step | Editing without a card; advancing without evidence |
| **Squad agents** | One role each, with a fixed tool list | Approving your own code; merging, applying, deploying, publishing |
| **Watcher hooks** | The context budget, the dispatch limits, the merge queue | A dispatch from a session that is too heavy; a merge out of turn; a looping sub-session |

The flow that ties the layers together ships in
[`flows/squad-delivery.json`](flows/squad-delivery.json), in four steps
(TODO → IMPLEMENT → REVIEW → DONE): each step names the agent that owns it and
the evidence `agenfk verify` has to carry, and the card's risk level (R0, R1 or
R2) sets what REVIEW demands.
[docs/agenfk-integration.md](docs/agenfk-integration.md) has the full table.

## The agents

| Agent | Role | Writes? | Model |
|---|---|---|---|
| `product` | Says where the project really is, cuts the goal to the smallest usable increment, breaks it into cards | No (creates cards in TODO) | Sonnet |
| `github` | Maps who is in which worktree and branch, plans parallel fronts over disjoint files, proposes the merge train | Worktree claims only | Sonnet |
| `developer` | Turns exactly one card into code, on its own branch and worktree | Yes | Sonnet |
| `frontend` | Interface, components, design systems, motion, visual pieces, with a measured quality floor | Yes | inherit |
| `tester` | Regression and coverage cards, and in R2 the tests the verifier asks for | Test files only | Sonnet |
| `verifier` | Independent review in a clean context at REVIEW, scaled by risk level: adversarial cases on the diff (R1), up to three rounds and a cross-review by another model (R2). Returns `SHIP`, `FIX_FIRST` or `REJECT` | No | Sonnet |
| `infra` | Terraform, CI/CD, Dockerfiles. Stops at `plan` | Yes, never `apply` | inherit |
| `finops` | Prices a cloud design line by line; measures token spend per card and model, and CI minutes per job | No | Sonnet |
| `finance` | Unit economics, pricing, margin, break-even | No | inherit |
| `gtm` | Positioning, competitors, landing copy, outreach scripts | No (drafts only) | inherit |
| `context` | Measures context, burn and rereading per session; decides continue, compact, hand off or cut | Handoffs and card comments only | Sonnet |

Full catalogue with limits: [docs/agents.md](docs/agents.md).

## The watcher in one screen

`hooks/squad-watch.py` runs on seven Claude Code hook events and speaks to the
session in messages that start with `[squad-watch]`.

| It sees | It does |
|---|---|
| Main session at 80% of its window, or rereading itself for 60% of its spend above a floor that weighs how much it has already burned | `PROACTIVE HANDOFF`: the session writes a handoff and stops; the watcher clears the pane and a fresh session picks the work up |
| A sub-session repeating the same call, or past 180k of context | Denies the call; the sub-session returns a short handoff to its parent |
| An orchestrator at 800k of context, or with 60 sub-sessions, or a seventh session orchestrating at once, or a seventh reviewer on one card | `DISPATCH DENIED`, with the way forward spelled out |
| `agenfk verify` on a card that sits on a review step, with no reviewer dispatched on it since it entered | `REVIEW REQUIRED`: dispatch the verifier, then verify again with its verdict as the evidence |
| A merge to main while another session holds the turn | Denies it, queues the session, and wakes it with `MERGE TURN` |

Every threshold is an environment variable. The arithmetic, with worked
examples, is in [docs/watcher.md](docs/watcher.md).

A separate hook, `hooks/squad-decisions.py`, runs on `SessionStart`: it prints
the index of the project's active decisions (the standing rules the owner
settled), so a new session in any worktree starts knowing them. Details in
[docs/decisions.md](docs/decisions.md).

## Quickstart

You need Claude Code, Python 3.10 or newer, `git`, and AgenFK.

**On Windows**, one line in PowerShell does steps 2 and 3 below (clone, link,
register the hooks); what to have first, options, update and uninstall are in
[docs/installation.md](docs/installation.md#windows):

```powershell
irm https://raw.githubusercontent.com/eduardopin/agenfk-squad/main/get.ps1 | iex
```

On Linux, macOS and WSL, the stable installer command is:

```bash
curl -fsSL https://raw.githubusercontent.com/eduardopin/agenfk-squad/main/get.sh | sh
```

This command also requires `curl`, POSIX `sh`, and Bash. The project is
developed and run daily on Linux; macOS is untested. WSL behaves like Linux
when Claude Code runs inside WSL.

The command clones into `~/.local/share/agenfk-squad` by default, links the
agents, skills and hooks, and merges the hook manifest into Claude Code's
settings after making a backup. Run the same command again to update. For a
manual development clone instead:

```bash
# 1. AgenFK first: the squad assumes its CLI is on your PATH
#    https://github.com/cglab-public/agenfk#installation--setup

# 2. The squad
git clone https://github.com/eduardopin/agenfk-squad.git
cd agenfk-squad
./install.sh          # symlinks into ~/.claude; never overwrites a real file

# 3. Register the hooks in ~/.claude/settings.json
#    (snippet in docs/installation.md)

# 4. See what your sessions are costing right now
python3 skills/session-context/scripts/session_context.py --detail
```

`install.sh` links `CLAUDE.md` as your **global** Claude Code instructions. If
you already have a `~/.claude/CLAUDE.md`, the installer skips it and tells you;
merge the two by hand. Read [docs/installation.md](docs/installation.md) before
running it on a machine you care about.

Then open a project that has an AgenFK board and ask for something:

```
> start the export-to-CSV feature
[squad route] product -> `product` agent (real state of the repo, smallest increment, cards in AgenFK).
```

## Documentation

| Read this | To learn |
|---|---|
| [docs/concepts.md](docs/concepts.md) | The five principles and the evidence behind each |
| [docs/architecture.md](docs/architecture.md) | Hooks and events, state on disk, one card from start to finish |
| [docs/agents.md](docs/agents.md) | Each agent: role, tools, model, limits, when it is dispatched |
| [docs/watcher.md](docs/watcher.md) | The handoff arithmetic, the dispatch brake, the soft stop, the session switch, the merge queue |
| [docs/decisions.md](docs/decisions.md) | The project's decision store, `squad-decisions`, and the `SessionStart` hook that prints the index of active decisions at the start of every session |
| [docs/agenfk-integration.md](docs/agenfk-integration.md) | Flow step → agent → AgenFK command → evidence; how to activate the flow |
| [docs/configuration.md](docs/configuration.md) | Every `SQUAD_*` variable and its default |
| [docs/installation.md](docs/installation.md) | Requirements, what the installer links, the `settings.json` hooks, uninstalling, and the Windows section |
| [docs/external-contributor-agent.md](docs/external-contributor-agent.md) | Copy-paste onboarding protocol for external Claude Code and other coding agents |
| [ROADMAP.md](ROADMAP.md) | What is missing, and where help is most useful |

## Skills

| Skill | What it is |
|---|---|
| `pr-evidence` | Repository-template answers and current-head independent reviews/checks/threads; offline, no auto-post or merge |
| `ci-plan-evidence` | Complete current CI JSON plans, expected environments/checks and exact loss approval; no Terraform/cloud execution |
| `parallel-plan` | Iterative dependency waves with inherited parent constraints, blocked prerequisites and conservative file collisions; forecast only |
| `architect` | Plans a new app, stack or multi-front feature before it is built: contracts, a resource-to-PR table and optimistic/likely/conservative duration ranges computed from a task DAG (`scripts/plan.py`, `delivery_map.py`, `handoff.py`). It does not order dispatch: `parallel-plan` does that from the cards, and a `delivery_map.py` schedule is not a dispatch order |
| `engineering-evidence` | On-demand diagnosis, contract, source-to-sink security and bounded-cost telemetry checklists |
| `session-context` | Context indicators for Claude Code, Codex, pi and oh-my-pi sessions (`scripts/session_context.py`), the thresholds, and the protocol for switching tasks |
| `clear-pickup` | Writes a handoff file from ground truth (git state plus session state) before a context clear, and reloads it afterwards |
| `parallel-git` | One card = one branch = one worktree = one session; disjoint fronts; writer claims; merge train with squash and `rebase --onto` |
| `ci-cost` | Fewer CI minutes without loosening a gate: measure (billing API, per-job ceil, cancelled minutes), then cut in order of gain; PR mutation over the changed lines (`scripts/changed-ranges.mjs`, `scripts/mutation-since.sh`, Stryker) |
| `board-heartbeat` | A scheduled, read-only look at the board between sessions (`scripts/heartbeat.py`): stalled cards, PRs with no review, a merge turn held too long, idle worktrees, old handoffs; one line each with who acts, silent when nothing is stuck |
| `design-reference` | One design method: direction before code, a verifiable quality floor, the patterns that give away AI-generated UI, motion with rules |
| `journey-qa` | Agentic QA of a running product: personas drive the web app through Playwright, an observer checks business rules with independent oracles, every observation lands in a hash-chained evidence ledger; also reviews ADRs, Terraform plans and Kubernetes manifests (`scripts/jqa.mjs`, Node 20+) |
| `skill-trial` | Blind headless trials of a skill or hook change: N fresh `claude -p` sessions in a bubblewrap jail with a stub `gh`, no user hooks and no MCP, a check per trial, one PASS/FAIL/N/A table with cost and wall time (`scripts/trial.sh`, `scenarios/smoke`) |
| `skill-export` | Zips skills for a one-time admin upload to claude.ai (Team/Enterprise) and ChatGPT (Business/Enterprise), so people without GitHub or Claude Code get them: strict-YAML frontmatter, secrets refused, account ids, GUIDs and the e-mail domains and strings you list redacted (`scripts/export_skills.py`, Python 3.10, stdlib only) |
| `vendor/canvas-design`, `vendor/algorithmic-art` | Third-party skills by Anthropic, Apache-2.0, redistributed unmodified (see [NOTICE](NOTICE)) |

Evidence-tool adoption decisions, exclusions and limits:
[docs/bundle-adoption.md](docs/bundle-adoption.md). These are new generic
implementations, not a copy of private tooling or its history, except
`architect`, which is a port of the owner's own skill; its origin and what the
port changed are in [skills/architect/PROVENANCE.md](skills/architect/PROVENANCE.md).
Scripts use only Python's standard library and write stdout, except `journey-qa`,
whose scripts are dependency-free Node (Playwright is installed on demand by
`jqa setup`); each supports `--help`. The existing
installer discovers the new skill directories without a settings change.

```sh
for t in tests/test_pr_evidence.py tests/test_ci_plan_evidence.py tests/test_parallel_plan.py tests/test_bundle_contracts.py; do
  python3 -B "$t" || exit 1
done
```

Scenario fixtures are contract examples, not a live-model benchmark.

## Specialising for one project

A file in `<project>/.claude/agents/` with the **same name** replaces the squad
agent in that project. Most of the time you do not need one: write the rules in
the project's `CLAUDE.md` or `AGENTS.md`. Every squad agent reads those before
it acts, and they take precedence over this repository, as does the project's
AgenFK flow. A `DESIGN.md` at the root guides `frontend`.

## Status

This is the working setup of one person, published as it is. It runs daily on
Linux with Claude Code; macOS is untested. It also runs natively on Windows 10
and 11, with its own installer and CI job (see
[Windows](docs/installation.md#windows)). The automatic session switch depends on the
[herdr](docs/installation.md#optional-dependencies) pane manager, which
Windows does not have; without it the watcher still
orders the handoff and you type `/clear` and `/clear-pickup pickup` yourself.
The session report reads Codex, pi and oh-my-pi transcripts too. The Claude
Code hooks drive only that harness; oh-my-pi has its own port.
[ROADMAP.md](ROADMAP.md) lists what that leaves open.

## Contributing

**Using Claude Code or another coding agent from outside this organization?**
Use the [external contributor agent protocol](docs/external-contributor-agent.md)
as a copy-paste onboarding guide. It covers safe isolation, GitHub fork/PR setup,
validation, and approval before publishing company material.

**Community contributions are welcome.** You do not need write access or an
invitation to contribute: fork this public repository, make changes on your own
branch, and open a pull request (PR). Maintainers review and merge changes into
`main`.

We value evidence over speculative rules. Especially useful contributions are:

- A watcher failure you observed, with context metrics and the
  `[squad-watch]` output (remove sensitive data before posting).
- Measured improvements to thresholds, handoffs, parallel work or merge safety.
- Support for other agent harnesses (Codex, pi, Gemini CLI, OpenCode).
- Reproducible tests, fixes, documentation and examples.

See [the roadmap](ROADMAP.md) or [open issues](https://github.com/eduardopin/agenfk-squad/issues)
to find work. For non-trivial changes, open a
[proposal](https://github.com/eduardopin/agenfk-squad/issues/new/choose) first
so the approach can be discussed before implementation.

### Contribute in six steps

1. **Fork** this repository using GitHub's **Fork** button.
2. **Clone your fork**, add this repository as `upstream`, and create a
   descriptive branch:

   ```bash
   git clone https://github.com/YOUR_USERNAME/agenfk-squad.git
   cd agenfk-squad
   git remote add upstream https://github.com/eduardopin/agenfk-squad.git
   git switch -c fix/describe-the-change
   ```

3. **Make one focused change**, following
   [CONTRIBUTING.md](CONTRIBUTING.md). A hook change must include a regression
   test that fails without the fix. Do not include private transcripts, session
   IDs, customer names, credentials or machine-specific paths.
4. **Run the checks** before submitting:

   ```bash
   python3 tests/test_watch.py
   python3 -m py_compile hooks/*.py skills/session-context/scripts/session_context.py
   bash -n install.sh
   ```

   You do **not** need to run `install.sh` to develop or test this repository.
   It changes your local Claude Code setup; use the isolated test procedure
   in [CONTRIBUTING.md](CONTRIBUTING.md) if you want to test installation.

5. **Push your branch** to your fork and open a PR against
   `eduardopin/agenfk-squad:main`:

   ```bash
   git add .
   git commit -m "Fix: describe the behavior corrected"
   git push -u origin fix/describe-the-change
   ```

   Use the [Pull Requests page](https://github.com/eduardopin/agenfk-squad/compare)
   or the link GitHub shows after pushing. Complete the
   [PR template](.github/PULL_REQUEST_TEMPLATE.md), explaining the failure,
   the change and the test evidence.

6. **Respond to review and CI results.** GitHub Actions checks incoming PRs
   on Python 3.10, 3.12 and 3.14. Maintainers review the change; an approved,
   passing contribution can be merged by a maintainer. You never need direct
   write access to `main`.

**Project standards:** keep PRs small; provide evidence for behavioral changes;
prefer Python's standard library for hooks and scripts; document changes to
watcher messages, thresholds and environment variables. New agent roles need
evidence from two projects. The full requirements are in
[CONTRIBUTING.md](CONTRIBUTING.md).

**Safety and community:** follow the
[Code of Conduct](CODE_OF_CONDUCT.md). Report vulnerabilities privately using
[GitHub's vulnerability reporting](https://github.com/eduardopin/agenfk-squad/security/advisories/new),
not public issues. Every pull request must state that you agree to the
[Contributor License Agreement](CLA.md).

## License and credits

[Functional Source License 1.1, ALv2 Future License](LICENSE) (FSL-1.1-ALv2).
You may use, change and share the squad for anything except offering it, or
something substantially similar, as a commercial product or service that
competes with it. Two years after each version is published, that version
also becomes available under the Apache License 2.0. Releases up to and
including v0.1.0 remain under the ISC License.

The name "agenfk-squad" is not licensed with the code: a fork you publish
takes another name. See [TRADEMARKS.md](TRADEMARKS.md).

Third-party skills under `skills/vendor/` keep their own license; see
[NOTICE](NOTICE). AgenFK keeps its own ISC License.

AgenFK is developed by [CG/lab](https://github.com/cglab-public/agenfk). This
project is an independent companion to it, not part of it.
