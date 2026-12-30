"""Forge the dates of real histories by a rule, and count who notices.

    python bench/forgeries.py results/projects.jsonl.gz [results/forgeries.json]

Needs no network: the file holds dates, parents and evidence of every commit. Moving a date changes nothing else in a
commit, so moving the dates in memory gives the same answer as a repository that was really rewritten
(tests/test_real_git.py does both and compares).
"""
import datetime as dt
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from not_before.archive import Issue  # noqa: E402
from not_before.history import Commit  # noqa: E402
from not_before.proof import DAY, GRACE, prove  # noqa: E402

SIZES = (3, 7, 14, 30, 90, 180, 365, 1825)


def shift(times, days):
    """The whole project is older than it was."""
    return [t - days * DAY for t in times]


def stretch(times, days):
    """The project began earlier than it did; the last commit keeps its date."""
    first, last = min(times), max(times)
    k = (last - first + days * DAY) / max(1, last - first)
    return [round(last - (last - t) * k) for t in times]


def not_before(p, commits):
    return bool(prove(commits, p["papers"]).false)


def one_package(p, commits):
    """A small script: is the newest caniuse-lite (npm) or certifi (Python) in the lockfile younger than its commit?"""
    return any(c.id in p["single"] and c.commit_time + GRACE < p["single"][c.id] for c in commits)


def order(p, commits):
    """More than one day older, like all checks here."""
    time = {c.id: c.commit_time for c in commits}
    return any(q in time and c.commit_time + GRACE < time[q] for c in commits for q in c.parents)


def two_dates(p, commits):
    return any(abs(c.commit_time - c.author_time) > GRACE for c in commits)


def github(p, commits):
    """Asks GitHub since when the repository exists there."""
    return min(c.commit_time for c in commits) + GRACE < p["created"]


CHECKS = {"not-before": not_before, "the same with one package only": one_package, "older than its parent": order,
          "author and committer date differ": two_dates, "older than its page on GitHub": github}


def load(path):
    projects = []
    with gzip.open(path, "rt", encoding="ascii") as f:
        for line in f:
            p = json.loads(line)
            p["papers"] = {int(i): Issue(*x) for i, x in p["papers"].items()}
            p["single"] = {int(i): t for i, t in p["single"].items()}
            p["created"] = dt.datetime.fromisoformat(p["created"].replace("Z", "+00:00")).timestamp()
            projects.append(p)
    return projects


def commits(p, move=lambda times: times):
    both = move([c[0] for c in p["commits"]] + [c[1] for c in p["commits"]])
    n = len(p["commits"])
    return [Commit(i, tuple(c[2]), both[n + i], both[i]) for i, c in enumerate(p["commits"])]


def main(source, target=None):
    projects = load(source)
    n = len(projects)
    out = {"projects": n, "commits": sum(len(p["commits"]) for p in projects), "with evidence": sum(bool(p["papers"]) for p in projects)}
    honest = {name: [p["name"] for p in projects if check(p, commits(p))] for name, check in CHECKS.items()}
    out["false alarms"] = {k: len(v) for k, v in honest.items()}
    results = [prove(commits(p), p["papers"]) for p in projects]
    out["honest commits called false"] = sum(len(r.false) for r in results)
    out["honest commits with only an old author date"] = sum(len(r.old_author) for r in results)
    out["projects with such author dates"] = sum(bool(r.old_author) for r in results)
    print(f"{n} projects, {out['commits']} commits, {out['with evidence']} projects hold a known file\n")
    print(f"{'accused projects':34}{'honest':>8}" + "".join(f"{d:>6} d" for d in SIZES))
    for kind, forge in (("all dates back", shift), ("only the start back", stretch)):
        print(kind)
        for name, check in CHECKS.items():
            rows = [{p["name"] for p in projects if check(p, commits(p, lambda t: forge(t, d)))} for d in SIZES]
            out[f"{kind}: {name}"] = dict(zip(map(str, SIZES), map(len, rows)))
            out[f"{kind}: {name}, without those that were accused before"] = {str(d): len(r - set(honest[name])) for d, r in zip(SIZES, rows)}
            print(f"  {name:32}{len(honest[name]):>8}" + "".join(f"{len(r):>8}" for r in rows))
    if target:
        Path(target).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
