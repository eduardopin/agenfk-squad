# Changelog

All notable changes to this project are recorded here. The project follows
[Semantic Versioning](https://semver.org/); the flow in
`flows/squad-delivery.json` carries its own `version`.

## Unreleased

### Changed

- **Squad Delivery flow 2.0.0: four steps and a risk level per card.** The
  flow goes from eight steps (TODO, IMPLEMENT, TEST, REVIEW, ADVERSARIAL,
  HEAVY_REVIEW, VERIFY, DONE) to four: TODO → IMPLEMENT → REVIEW → DONE. Each
  step carries a role (backlog, coding, review, closing) and an exit criterion
  of at most 800 characters. Every card now states `risk: R0|R1|R2 — <reason>`
  (no line means R1), and the level sets what REVIEW demands:
  - R0, only what does not execute (docs, tests that are only added): the
    author's self-check plus a light independent record
    (`agenfk review brief` → `agenfk review record`); no verifier.
  - R1, the default: the `verifier` in one round (two at most), with
    adversarial cases on the lines of the diff.
  - R2 (auth, money, secrets, migrations, infra, CI, public contracts, user
    data): up to three rounds and a cross-review by a model of another family
    (`squad-review`, what the HEAVY_REVIEW step ran).

  The locks hold at every level: a sensitive path in the diff is R2 whatever
  the card says, the reviewer raises the level and never lowers it, and in
  doubt the higher level wins. Only Critical and High findings open a new
  round; Medium, Low and Minor become cards grouped by cause. REVIEW is left
  only on an independent SHIP with no Critical or High open; the round limit
  never allows DONE. No level breaks production code to grade the tests (the
  owner decision of 16/10/2026 stands).
- The card's tests ship with the code, from `developer`. `tester` takes
  regression and coverage cards, and in R2 the tests the verifier asks for.
- `CLAUDE.md` gains rule 15 (risk level, locks, the cross-review of R2 and the
  seal); rules 4 and 5 follow the level. The agents, the docs, the router
  hints, `ci-cost` and `parallel-git` say "the gate of the card's risk level",
  and none of them routes by the removed steps.
- The watcher's `SQUAD_REVIEW_STEPS` default is unchanged (`REVIEW` plus the
  1.0.0 attack step), so a project still on the 1.0.0 flow keeps its gate.

### Added

- `tests/test_flow.py`: the flow has the four steps, criteria within 800
  characters and every lock phrase of REVIEW; no doc or agent routes by a
  removed step; the router hints match.

### Upgrading

A project on the 1.0.0 flow has cards that may sit in a removed step. Move
each of them back to REVIEW (or IMPLEMENT, if it never reached review) before
switching the project to the 2.0.0 flow, and add the `risk:` line to the
cards still open.

## 0.1.0

First public release: the eleven agents, the watcher, router, switch and
merge-queue hooks, the skills, `install.sh` and `get.sh`, and the Squad
Delivery flow 1.0.0 in eight steps.
