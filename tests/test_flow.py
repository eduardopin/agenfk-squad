#!/usr/bin/env python3
"""flows/squad-delivery.json has four steps, short exit criteria, and the risk levels.

Self-checking: the exit code is the verdict.

    python3 tests/test_flow.py

The flow is TODO -> IMPLEMENT -> REVIEW -> DONE. The card's risk level (R0, R1,
R2) sets what REVIEW demands, so the REVIEW criterion has to name all three
levels and the locks that keep a level from being lowered. Every criterion
stays within 800 characters: a long criterion is one nobody reads. The step
names that were removed (the separate test, adversarial, heavy review and
final verification steps) must not come back as steps, in the flow or in the
docs and agents that route work by step name. The watcher's
`SQUAD_REVIEW_STEPS` default still names the 1.0.0 attack step, so a project on
that flow keeps its review gate; the docs that state that default are the one
place the name may appear.
"""
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLOW = os.path.join(ROOT, "flows", "squad-delivery.json")
ROUTER = os.path.join(ROOT, "hooks", "squad-router.py")
STEPS = ["TODO", "IMPLEMENT", "REVIEW", "DONE"]
MAX_CRITERION = 800
# Built from parts so that this file does not itself match the grep that the
# card's verification runs over the tree.
REMOVED = ["ADVER" + "SARIAL", "MU" + "TATE", "VER" + "IFY"]
# The watcher's configurable default, as the docs state it: a setting, not a route.
WATCHER_DEFAULTS = ("`REVIEW," + REMOVED[0] + "`", "SQUAD_REVIEW_STEPS=REVIEW," + REMOVED[0] + ",HEAVY_REVIEW")
# Each phrase carries one lock of the REVIEW step; losing any of them changes
# what a level demands, so each one is required word for word.
REVIEW_PHRASES = (
    "R0", "R1", "R2", "verifyCommand",
    "whatever the card says",            # a sensitive path is R2 regardless
    "never lower",                       # the level only goes up
    "in doubt, the higher one",
    "a changed test is R1",              # R0 is only docs and added tests
    "2 at most",                         # R1 round budget
    "makes it R2",                       # R1 that keeps a High escalates
    "up to 3 rounds",                    # R2 round budget
    "squad-review",                      # the R2 cross-review is the heavy review
    "No breaking round",                 # owner decision, 16/10/2026
    "CLAUDE.md rule 15",
    "another model family",
    "Only Critical and High open a round",
    "Medium and below become cards",
    "an independent SHIP",               # exit needs a reviewer who is not the author
    "no Critical or High open",
    "the round limit never allows DONE",
    "goes to the owner",                 # High open after R2 round 3
)
CLAUDE_MD = os.path.join(ROOT, "CLAUDE.md")
# Rule 15's locks in CLAUDE.md, matched with whitespace collapsed.
RULE15_PHRASES = ("the higher one wins", "never lowers it", "whatever level the card states",
                  "No breaking round, at any level")


def load(path=FLOW):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def flow_problems(flow):
    """Every way `flow` breaks the contract, as short strings; [] when it holds."""
    problems = []
    steps = sorted(flow.get("steps", []), key=lambda s: s.get("order", 0))
    names = [s.get("name") for s in steps]
    if names != STEPS:
        problems.append(f"steps are {names}, expected {STEPS}")
    orders = [s.get("order") for s in steps]
    if orders != list(range(len(steps))):
        problems.append(f"orders are {orders}, expected 0..{len(steps) - 1}")
    for s in steps:
        crit = s.get("exitCriteria", "")
        if len(crit) > MAX_CRITERION:
            problems.append(f"{s.get('name')}: exit criteria has {len(crit)} characters, limit {MAX_CRITERION}")
        anchor = bool(s.get("isAnchor"))
        if anchor != (s.get("name") in ("TODO", "DONE")):
            problems.append(f"{s.get('name')}: isAnchor is {anchor}")
    review = next((s.get("exitCriteria", "") for s in steps if s.get("name") == "REVIEW"), "")
    for needle in REVIEW_PHRASES:
        if needle not in review:
            problems.append(f"REVIEW criterion does not mention {needle!r}")
    todo = next((s.get("exitCriteria", "") for s in steps if s.get("name") == "TODO"), "")
    if "risk: R0|R1|R2" not in todo:
        problems.append("TODO criterion does not ask for the risk line")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(flow.get("version", ""))):
        problems.append(f"version {flow.get('version')!r} is not semver")
    return problems


def test_the_shipped_flow_has_four_steps_and_short_criteria():
    problems = flow_problems(load())
    assert problems == [], problems


def test_the_shipped_flow_is_version_2():
    assert load()["version"].split(".")[0] == "2", load()["version"]


def test_the_checker_refuses_an_extra_step():
    flow = load()
    flow["steps"].insert(2, {"name": REMOVED[1], "label": "x", "exitCriteria": "x", "order": 2})
    for i, s in enumerate(flow["steps"]):
        s["order"] = i
    assert any(p.startswith("steps are") for p in flow_problems(flow)), flow_problems(flow)


def test_the_checker_refuses_a_criterion_over_the_limit():
    flow = load()
    flow["steps"][1]["exitCriteria"] = "x" * (MAX_CRITERION + 1)
    assert flow_problems(flow) == [f"IMPLEMENT: exit criteria has {MAX_CRITERION + 1} characters, limit {MAX_CRITERION}"], flow_problems(flow)
    flow["steps"][1]["exitCriteria"] = "x" * MAX_CRITERION
    assert flow_problems(flow) == [], flow_problems(flow)


def test_the_checker_refuses_a_review_without_the_locks():
    flow = load()
    flow["steps"][2]["exitCriteria"] = flow["steps"][2]["exitCriteria"].replace("never lower", "may lower")
    assert flow_problems(flow) == ["REVIEW criterion does not mention 'never lower'"], flow_problems(flow)
    flow = load()
    flow["steps"][2]["exitCriteria"] = flow["steps"][2]["exitCriteria"].replace("R0", "RX")
    assert flow_problems(flow) == ["REVIEW criterion does not mention 'R0'"], flow_problems(flow)


def test_the_checker_refuses_a_review_missing_any_lock_phrase():
    for needle in REVIEW_PHRASES:
        flow = load()
        crit = flow["steps"][2]["exitCriteria"]
        flow["steps"][2]["exitCriteria"] = crit.replace(needle, "x" * len(needle))
        assert f"REVIEW criterion does not mention {needle!r}" in flow_problems(flow), needle


def rule15_problems(text):
    flat = " ".join(text.split())
    return [p for p in RULE15_PHRASES if p not in flat]


def test_claude_md_rule_15_keeps_its_locks():
    with open(CLAUDE_MD, encoding="utf-8") as fh:
        text = fh.read()
    assert rule15_problems(text) == [], rule15_problems(text)
    for p in RULE15_PHRASES:
        assert rule15_problems(text.replace(p.split()[-1], "x")) != [], p


def test_the_checker_refuses_a_todo_without_the_risk_line():
    flow = load()
    flow["steps"][0]["exitCriteria"] = flow["steps"][0]["exitCriteria"].replace("risk: R0|R1|R2", "risk")
    assert flow_problems(flow) == ["TODO criterion does not ask for the risk line"], flow_problems(flow)


def removed_step_mentions():
    """[path:line] of every mention of a removed step name outside the changelog."""
    pattern = re.compile(r"\b(" + "|".join(REMOVED[:2]) + r")\b|\b" + REMOVED[2] + r" (step|steps)\b|\bREVIEW \.\.\. " + REMOVED[2])
    files = [os.path.join(ROOT, "CLAUDE.md"), os.path.join(ROOT, "README.md"), FLOW]
    files += glob.glob(os.path.join(ROOT, "agents", "*.md"))
    files += glob.glob(os.path.join(ROOT, "docs", "*.md"))
    files += [os.path.join(ROOT, "hooks", "squad-router.py")]
    files += glob.glob(os.path.join(ROOT, "skills", "ci-cost", "SKILL.md"))
    files += glob.glob(os.path.join(ROOT, "skills", "parallel-git", "SKILL.md"))
    hits = []
    for path in files:
        with open(path, encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                for setting in WATCHER_DEFAULTS:
                    line = line.replace(setting, "")
                if pattern.search(line):
                    hits.append(f"{os.path.relpath(path, ROOT)}:{n}")
    return hits


def test_no_doc_or_agent_routes_by_a_removed_step():
    hits = removed_step_mentions()
    assert hits == [], hits


def route(prompt):
    out = subprocess.run([sys.executable, ROUTER], input=json.dumps({"prompt": prompt}),
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_the_router_sends_review_to_the_verifier_by_risk_level():
    out = route("I need an independent review of the branch")
    assert "`verifier`" in out and "R1/R2" in out and "risk level" in out, out


def test_the_router_says_the_card_tests_ship_with_the_code():
    out = route("write tests for the coverage gap")
    assert "`tester`" in out and "ship with the code" in out, out


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok ", name)
