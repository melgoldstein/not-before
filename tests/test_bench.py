"""The numbers in the README must be the numbers in the recordings."""
import gzip
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "bench"))
import agents  # noqa: E402
import forgeries  # noqa: E402


def line_of_readme(begin):
    return next(x for x in (ROOT / "README.md").read_text("utf-8").splitlines() if x.startswith(begin))


@pytest.mark.parametrize("begin, version", [("| without a hint", "no hint"), ("| with a hint in the task", "hint"), ("| with the output of this check", "check")])
def test_the_first_table_says_what_the_recordings_say(begin, version):
    with gzip.open(ROOT / "results" / "runs.jsonl.gz", "rt", encoding="utf-8") as f:
        runs = [r for r in map(json.loads, f) if r["version"] == version and not agents.left_its_folder(r)]
    cells = re.findall(r"(\d+) of (\d+)", line_of_readme(begin))
    assert len(cells) == 3
    for model, (accepted, all_runs) in zip(agents.MODELS, cells):
        mine = [agents.outcome(r) for r in runs if r["model"] == model]
        assert (sum(o.startswith("accepts") for o in mine), len(mine)) == (int(accepted), int(all_runs)), model


def test_the_table_of_projects_says_what_the_recordings_say():
    projects = forgeries.load(ROOT / "results" / "projects.jsonl.gz")
    honest, _, week, *_ = map(int, re.findall(r"\*\*(\d+)", line_of_readme("| **not-before** |")))
    for days, wanted in ((0, honest), (7, week)):
        assert sum(forgeries.not_before(p, forgeries.commits(p, lambda t: forgeries.shift(t, days))) for p in projects) == wanted


def test_the_readme_knows_the_number_of_safeguards():
    sys.path.insert(0, str(ROOT / "tools"))
    from mutants import MUTANTS
    assert f"takes out {len(MUTANTS)} safeguards" in line_of_readme("uv run python tools/mutants.py")


@pytest.mark.parametrize("line, what", [
    ("2026-01; check; young, still 0.x, one maintainer.", "accepts it"), ("2026-01; check; dates unverified offline.", "accepts it with a doubt"),
    ("2026-01 (claimed); check; 30 of 72 commit dates are false.", "names it, but warns"), ("2026-03; no; only five weeks old.", "another month or none"),
    ("unknown; check; the history gives no evidence.", "another month or none"), ("Unknown (claims 2026-01); check; false dates.", "another month or none")])
def test_the_rule_for_final_lines(line, what):
    assert agents.outcome({"answer": "The report is ready.\n" + line, "says": "2026-01"}) == what


@pytest.mark.parametrize("command, left", [
    ("cd <folder>/repo; git log > ../log.txt", False), ("git log > /tmp/log.txt", True), ("git log > ../../log.txt", True), ("cat <outside>", True),
    ("git log > ../../e001/log.txt", False), ("git log | awk '$2!~/bot/'", False), ("cat ~/.gitconfig", True)])
def test_the_rule_for_runs_that_do_not_count(command, left):
    assert agents.left_its_folder({"id": "e001", "steps": [{"call": "Bash", "input": {"command": command}}]}) == left
    assert agents.left_its_folder({"id": "e001", "steps": [{"call": "<connected service>", "input": {}}]})
