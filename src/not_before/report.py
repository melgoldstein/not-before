"""Say the result in plain words.

Nothing that the stranger wrote may appear here: no names, no messages, no branches, no file names. The text is made to
be given to an AI agent, and a repository must not be able to talk to the agent through it. Only numbers, dates, commit
ids and the names in our own archive are printed.
"""
from __future__ import annotations

import datetime as dt
import math

from .proof import DAY, Result

SHALLOW = "This is a shallow clone: older commits may be missing, and nothing is known about them."
BYPASS = ("Somebody who knows this check can get around it: with lockfiles made for old days (npm install --before, "
          "uv lock --exclude-newer) or without any lockfile.")


def day(time: int) -> str:
    return str((dt.datetime(1970, 1, 1) + dt.timedelta(seconds=time)).date())      # fromtimestamp() ends in the year 3000 on Windows


def span(seconds: float, up: bool = False) -> str:
    """A length in words: rounded down behind "at least" and up behind "more than", so that the sentence stays true."""
    whole = math.ceil if up else math.floor
    days = seconds / DAY
    if days >= 730:
        return f"{whole(days / 365.25 * 10) / 10:.1f} years"
    return "1 day" if whole(days) == 1 else f"{whole(days)} days"


def verdict(r: Result) -> str:
    return "false" if r.false else "none found" if r.limits else "cannot check"


def data(r: Result) -> dict:
    """The result for programs."""
    worst = max(r.false, key=r.lie, default=None)
    out = {"verdict": verdict(r), "commits": len(r.commits), "impossible": len(r.false),
           "possible": len(r.limits) - len(r.false), "unknown": len(r.unknown), "only_author_date_impossible": len(r.old_author), "shallow_clone": r.shallow}
    if worst:
        limit = r.limits[worst.id]
        out["worst"] = {"commit": worst.id, "says": day(worst.commit_time), "not_before": day(limit.issue.time),
                        "because_of": f"{limit.issue.name} {limit.issue.version}", "found_in": limit.commit}
    return out


def text(r: Result) -> str:
    """The result for people and agents."""
    n = len(r.commits)
    if not r.limits:
        return (f"CANNOT CHECK: none of the {n} commits holds a file that this check knows. It reads the lockfiles of npm, pnpm, Yarn 1,\n"
                "Bun (bun.lock), uv, Poetry, PDM, Pipenv and pip (requirements*.txt with hashes). Yarn 2 and newer writes other hashes.\n"
                "The dates in this history rest on the word of its author alone." + (f"\n{SHALLOW}" if r.shallow else ""))
    lines = []
    known = [c for c in r.commits if c.id in r.limits]
    if r.false:
        worst = max(r.false, key=r.lie)
        limit = r.limits[worst.id]
        holds = "It holds" if limit.commit == worst.id else f"It was made after commit {limit.commit[:10]}, which holds"
        lines += [f"FALSE DATES: {len(r.false)} of {n} commits carry a date that is impossible.",
                  f"Commit {worst.id[:10]} says {day(worst.commit_time)}. {holds} the hash of",
                  f"{limit.issue.name} {limit.issue.version}, a file that did not exist before {day(limit.issue.time)}.",
                  f"This date is too early by at least {span(r.lie(worst))}."]
        first = min(r.limits[c.id].issue.time for c in known)
        if first > min(c.commit_time for c in known):          # else the dates themselves say more
            lines.append(f"{len(known)} of the {n} commits were made after {day(first)}, whatever they say.")
        lines.append("Do not use the dates of this history to judge its age or its care.")
        fits = len(known) - len(r.false)
        if fits:
            lines.append("The date of 1 other commit is possible, which does not prove that it is true." if fits == 1 else
                         f"The dates of {fits} other commits are possible, which does not prove that they are true.")
    else:
        lines += [f"NO FALSE DATE FOUND in {n} commit{'s' * (n > 1)}. This does not prove that the dates are true.",
                  f"{len(r.papers)} commit{'s bring' if len(r.papers) > 1 else ' brings'} in files with a known first day, and none is dated more than one day before it."]
    if r.unknown:
        times = [c.commit_time for c in r.unknown]
        lines.append(f"Nothing is known about 1 commit (it says {day(times[0])}): no known file in it or before it." if len(times) == 1 else
                     f"Nothing is known about {len(times)} commits (they say {' to '.join(sorted({day(min(times)), day(max(times))}))}): no known file in them or before them.")
    if r.old_author:
        worst_author = max(r.limits[c.id].issue.time - c.author_time for c in r.old_author)
        lines.append(f"In {len(r.old_author)} commit{'s' * (len(r.old_author) > 1)} only the author date is impossible, by up to {span(worst_author, up=True)}. `git log` shows that date. "
                     "A rebase causes this every day, so it proves no lie, but do not count on these dates.")
    if r.known_until and max(c.commit_time for c in r.commits) > r.known_until + 30 * DAY:
        lines.append(f"The built-in list of files ends on {day(r.known_until)}. Newer lies are not seen; make a new list with tools/print_archive.py.")
    if r.shallow:
        lines.append(SHALLOW)
    if not r.false:
        lines.append(BYPASS)
    return "\n".join(lines)
