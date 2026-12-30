"""From dated files to a statement about every commit.

Two facts are enough:

1. A commit that holds the hash of a package file was made after that file was published.
2. A commit names its parents by their hash, so it was made after them.

So every commit has an earliest possible time: the newest of its own evidence and of the earliest possible times of
its parents. One pass from old to new finds it. If the committer date of a commit lies before that time, the date is
impossible. Nobody has to be asked, and no opinion is involved.

This works in one direction only. It can show that a date is false. It can never show that a date is true: who takes
care that all his hashes are old enough leaves no trace here.
"""
from __future__ import annotations

from dataclasses import dataclass

from .archive import Issue
from .history import Commit

DAY = 86400
GRACE = DAY                # clocks may be wrong by up to one day before a date is called false


@dataclass(frozen=True)
class Limit:
    """Why a commit cannot be older."""
    issue: Issue
    commit: str            # the commit that brought this file in: the commit itself or one of its ancestors


@dataclass
class Result:
    commits: list[Commit]              # parents before children
    papers: dict[str, Issue]           # the newest known file that a commit itself brought in
    limits: dict[str, Limit]           # the limit of a commit; without an entry nothing is known about it
    false: list[Commit]                # the committer date is impossible
    old_author: list[Commit]           # only the author date is impossible; a rebase or cherry-pick does that every day
    known_until: int = 0               # the archive knows no file that is younger than this
    shallow: bool = False              # the clone holds only the last commits

    def lie(self, c: Commit) -> int:
        """By how many seconds the committer date is too early, at least."""
        limit = self.limits.get(c.id)
        gap = limit.issue.time - c.commit_time if limit else 0
        return gap if gap > GRACE else 0

    def earliest(self, c: Commit) -> int:
        """The claimed time if it is possible, else the earliest possible time."""
        return c.commit_time + self.lie(c)

    @property
    def unknown(self) -> list[Commit]:
        return [c for c in self.commits if c.id not in self.limits]


def prove(commits: list[Commit], papers: dict[str, Issue], known_until: int = 0) -> Result:
    limits: dict[str, Limit] = {}
    result = Result(commits, papers, limits, [], [], known_until)
    for c in commits:
        best = Limit(papers[c.id], c.id) if c.id in papers else None
        for p in c.parents:
            above = limits.get(p)
            if above and (best is None or above.issue.time > best.issue.time):
                best = above
        if best:
            limits[c.id] = best
            if c.commit_time + GRACE < best.issue.time:
                result.false.append(c)
            elif c.author_time + GRACE < best.issue.time:
                result.old_author.append(c)
    return result
