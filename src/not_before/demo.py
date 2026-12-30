"""A real history that can be built with any dates.

demo.json.gz holds the commits of json-up, a real project that began in February 2026: their dates, their parents and
the lines with known hashes that they added to the lockfile. Names, messages and all other files are left out.
tools/make_demo.py made it.
"""
from __future__ import annotations

import gzip
import json
import subprocess
from importlib import resources
from pathlib import Path

from .history import CannotRead, clean_environment, find_git
from .proof import DAY

ABOUT = "json-up is a real project. This demo builds its history twice: with the true dates, and with forged ones."

# a history is a list of (time, parent numbers, added lockfile lines)
History = list[tuple[int, list[int], list[str]]]


def load() -> History:
    with resources.files(__package__).joinpath("demo.json.gz").open("rb") as f, gzip.open(f, "rt", encoding="ascii") as g:
        return [tuple(c) for c in json.load(g)]


def stretch(history: History, days: float) -> History:
    """The forgery: the last commit keeps its date, the first one moves back by `days`, the others are spread between."""
    times = [c[0] for c in history]
    first, last = min(times), max(times)
    k = (last - first + days * DAY) / max(1, last - first)
    return [(round(last - (last - t) * k), parents, lines) for t, parents, lines in history]


def build(history: History, folder: Path) -> None:
    """Write a Git repository with these dates. Git believes everything that it is told."""
    out = []
    locks: list[list[str]] = []                                # the lockfile of every commit: its parents' lines and its own
    for i, (time, parents, lines) in enumerate(history):
        out.append(f"commit refs/heads/main\nmark :{i + 1}\nauthor A <a@example.com> {time} +0000\n"
                   f"committer A <a@example.com> {time} +0000\ndata 0\n")
        out += [f"{'merge' if k else 'from'} :{p + 1}\n" for k, p in enumerate(parents)]
        locks.append(list(dict.fromkeys([line for p in parents for line in locks[p]] + lines)))
        if lines or len(parents) > 1:
            text = "".join(line + "\n" for line in locks[i])
            out.append(f"M 100644 inline pnpm-lock.yaml\ndata {len(text)}\n{text}\n")
    folder.mkdir(parents=True)
    env = clean_environment(folder / "no-config")
    for args, data in ((["init", "-q", "-b", "main", "."], b""), (["fast-import", "--quiet"], "".join(out).encode("ascii"))):
        r = subprocess.run([find_git(), *args], cwd=folder, env=env, input=data, capture_output=True)
        if r.returncode:
            raise CannotRead("git could not build the demo")
