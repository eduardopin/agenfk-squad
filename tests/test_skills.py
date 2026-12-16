#!/usr/bin/env python3
"""Every skill has a valid frontmatter, and frugal-orchestrator keeps its size and its safety rules.

Self-checking: the exit code is the verdict.

    python3 tests/test_skills.py

Every skills/<name>/SKILL.md (vendor included) opens with a frontmatter whose
`name` equals the directory and whose `description` is not empty.

frugal-orchestrator routes work between models, so a careless edit could make
it skip a gate. Its file stays within 5 KB, its description within 350 bytes,
and it keeps, word for word, each rule that protects the review:

- the cross-family reviewer comes in addition to the project's, never instead;
- a review is recorded with `agenfk review record` under whoever did it;
- effective risk is max(declared, diff floor, reviewer escalation);
- Medium findings become grouped cards, Critical and High block, three rounds at most;
- resume reruns only the review; a dirty builder timeout needs explicit recovery;
- the memory guard (one heavy suite, capped workers, no local LLM beside a build).
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")
FRUGAL = os.path.join(SKILLS, "frugal-orchestrator", "SKILL.md")
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
MAX_BYTES = 5 * 1024
MAX_DESCRIPTION = 350

# Each phrase carries one safety rule; losing one loosens a gate. Matched with
# whitespace collapsed, so rewrapping a paragraph does not break the test.
INVARIANTS = (
    "replaces the project reviewer",
    "Replace the project's reviewer with the cross-family one",
    "a model of another family than the author",
    "`agenfk review record` under the identity of whoever actually reviewed",
    "A comment does not close the review gate",
    "`max(declared, diff floor, reviewer escalation)`",
    "A reviewer raises it and never lowers it",
    "never `origin/main...HEAD`",
    "`git status --porcelain` is empty",
    "A reviewer timeout reruns only the review, on the same SHA",
    "A builder timeout with a dirty tree is not resumed blindly",
    "**Critical and High** block",
    "Three rounds at most",
    "**Medium, Low and Minor** become backlog cards grouped by cause, with no new round",
    "Opus for an R2 card",
    "Sonnet for R0 and R1",
    "`LOCAL_CI_TEST_CONCURRENCY=1`",
    "`--maxWorkers=2`",
    "Never start a local LLM server or a WarpGrid job while a build or a heavy suite runs",
    "routine file-by-file coding",
    "`VISUAL_VERIFIED`",
)


def frontmatter(text):
    m = FRONTMATTER.match(text)
    if not m:
        return None
    return {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in m.group(1).splitlines() if ":" in l)}


def skill_files():
    return sorted(glob.glob(os.path.join(SKILLS, "*", "SKILL.md"))
                  + glob.glob(os.path.join(SKILLS, "vendor", "*", "SKILL.md")))


def frugal_problems(text):
    """What is wrong with frugal-orchestrator's SKILL.md; empty when nothing is."""
    problems = []
    size = len(text.encode("utf-8"))
    if size > MAX_BYTES:
        problems.append(f"{size} bytes, over {MAX_BYTES}")
    fm = frontmatter(text)
    if fm is None:
        return problems + ["no frontmatter"]
    if fm.get("name") != "frugal-orchestrator":
        problems.append(f"name {fm.get('name')!r} is not frugal-orchestrator")
    desc = fm.get("description", "")
    if not desc:
        problems.append("empty description")
    elif len(desc.encode("utf-8")) > MAX_DESCRIPTION:
        problems.append(f"description {len(desc.encode('utf-8'))} bytes, over {MAX_DESCRIPTION}")
    flat = " ".join(text.split())
    problems += [f"missing safety rule: {p}" for p in INVARIANTS if p not in flat]
    return problems


def test_there_are_skills_to_check():
    names = {os.path.basename(os.path.dirname(p)) for p in skill_files()}
    assert "frugal-orchestrator" in names, names


def test_every_skill_frontmatter_has_its_directory_name_and_a_description():
    failures = []
    for path in skill_files():
        rel = os.path.relpath(path, ROOT)
        with open(path, encoding="utf-8") as fh:
            fm = frontmatter(fh.read())
        if fm is None:
            failures.append(f"{rel}: no frontmatter")
            continue
        if fm.get("name") != os.path.basename(os.path.dirname(path)):
            failures.append(f"{rel}: name {fm.get('name')!r} is not the directory name")
        if not fm.get("description"):
            failures.append(f"{rel}: empty description")
    assert not failures, "\n" + "\n".join(failures)


def test_frugal_orchestrator_keeps_size_and_safety_rules():
    with open(FRUGAL, encoding="utf-8") as fh:
        problems = frugal_problems(fh.read())
    assert problems == [], "\n" + "\n".join(problems)


def test_frugal_orchestrator_is_listed_in_the_readme():
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
        assert "| `frugal-orchestrator` |" in fh.read()


def test_the_checker_names_a_dropped_rule_an_oversize_file_and_a_long_description():
    with open(FRUGAL, encoding="utf-8") as fh:
        good = fh.read()
    dropped = good.replace("A comment does not close the review gate", "A comment is fine")
    assert frugal_problems(dropped) == ["missing safety rule: A comment does not close the review gate"], \
        frugal_problems(dropped)
    rewrapped = good.replace("A builder timeout with a dirty tree", "A builder timeout\nwith a dirty tree")
    assert frugal_problems(rewrapped) == [], frugal_problems(rewrapped)
    big = good + "x" * (MAX_BYTES - len(good.encode("utf-8")) + 1)
    assert frugal_problems(big) == [f"{MAX_BYTES + 1} bytes, over {MAX_BYTES}"], frugal_problems(big)
    long_desc = re.sub(r"^description: .*$", "description: " + "y" * (MAX_DESCRIPTION + 1), good, count=1, flags=re.M)
    assert frugal_problems(long_desc) == [f"description {MAX_DESCRIPTION + 1} bytes, over {MAX_DESCRIPTION}"], \
        frugal_problems(long_desc)
    assert frugal_problems("no frontmatter here") == ["no frontmatter"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok ", name)
