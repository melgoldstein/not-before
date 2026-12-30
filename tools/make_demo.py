"""Make src/not_before/demo.json.gz from a clone of json-up (https://github.com/Nano-Collective/json-up, MIT licence).

    python tools/make_demo.py CLONE

Keeps only: commit times, parents, and the added lockfile lines that hold a known hash. No names, no messages.
"""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from not_before.archive import Archive  # noqa: E402
from not_before.history import Repo  # noqa: E402

archive = Archive.load()
lines: dict[str, list[str]] = {}


class Listening(Archive):
    """Hands every question on to the real archive and keeps the lines that it knew."""
    def __init__(self):
        pass

    def newest(self, line):
        issue = archive.newest(line)
        if issue:
            lines.setdefault(repo.now, []).append(line[1:].decode("ascii").rstrip())
        return issue


class Speaking(Repo):
    """Says which commit it is reading."""
    now = ""

    def _lines(self, *args):
        for line in super()._lines(*args):
            if line[:1] == b"\0":
                self.now = line[1:].strip().decode("ascii")
            yield line


with Speaking(sys.argv[1]) as repo:
    commits = repo.commits()
    repo.papers(Listening())
number = {c.id: i for i, c in enumerate(commits)}
history = [[c.commit_time, [number[p] for p in c.parents], lines.get(c.id, [])] for c in commits]
target = Path(__file__).parents[1] / "src" / "not_before" / "demo.json.gz"
target.write_bytes(gzip.compress(json.dumps(history, separators=(",", ":")).encode("ascii"), 9, mtime=0))
print(len(history), "commits,", len(lines), "with evidence,", target.stat().st_size, "bytes")
