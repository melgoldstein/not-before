"""Small histories, in memory and as real Git repositories."""
import base64
import hashlib
import subprocess
import zlib
from pathlib import Path

from not_before.archive import Archive, Issue
from not_before.history import Commit, clean_environment

DAY = 86400
T0 = 1_700_000_000                                             # 14 November 2023

PAPER = {day: bytes([day]) * 64 for day in range(1, 60)}       # a made-up SHA-512 for a file published on this day


def sri(day: int) -> str:
    return "sha512-" + base64.b64encode(PAPER[day]).decode()


def archive() -> Archive:
    return Archive([">npm daily"] + [f"1.0.{d} {T0 + d * DAY} {PAPER[d][:8].hex()}" for d in PAPER])


def commit(id: str, day: float, *parents: str, author: float | None = None) -> Commit:
    t = T0 + round(day * DAY)
    return Commit(id, parents, t if author is None else T0 + round(author * DAY), t)


def issue(day: int) -> Issue:
    return Issue(T0 + day * DAY, "npm daily", f"1.0.{day}")


def repository(folder: Path, commits: list[dict], kind: str = "sha1") -> Path:
    """Each commit: day, files {name: text}, optional parents (numbers), author (day), message."""
    out = []
    for i, c in enumerate(commits):
        t = T0 + round(c["day"] * DAY)
        a = T0 + round(c.get("author", c["day"]) * DAY)
        message = c.get("message", "").encode()
        out.append(b"commit refs/heads/main\nmark :%d\nauthor A <a@example.com> %d +0000\ncommitter A <a@example.com> %d +0000\ndata %d\n%s\n"
                   % (i + 1, a, t, len(message), message))
        for k, p in enumerate(c.get("parents", [i - 1] if i else [])):
            out.append(b"%s :%d\n" % (b"merge" if k else b"from", p + 1))
        for name, text in c.get("files", {}).items():
            data = text.encode()
            out.append(b"M 100644 inline %s\ndata %d\n%s\n" % (name.encode(), len(data), data))
    folder.mkdir(parents=True)
    env = clean_environment(folder.parent / "no-config")
    subprocess.run(["git", "init", "-q", "-b", "main", f"--object-format={kind}", "."], cwd=folder, env=env, check=True)
    subprocess.run(["git", "fast-import", "--quiet"], cwd=folder, env=env, input=b"".join(out), check=True)
    return folder


def write_object(folder: Path, kind: str, body: bytes) -> str:
    """Put an object into a repository by hand. Git itself would refuse some of them."""
    raw = f"{kind} {len(body)}\0".encode() + body
    id = hashlib.sha1(raw).hexdigest()
    file = folder / ".git" / "objects" / id[:2] / id[2:]
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(zlib.compress(raw))
    return id


def put_on_top(folder: Path, date: str, extra: bytes = b"", tree: str = "", authors: int = 1) -> str:
    """A commit on top of the last one, with any text as its date."""
    main = folder / ".git" / "refs" / "heads" / "main"
    parent = main.read_text().strip()
    if not tree:
        show = ["git", "rev-parse", parent + "^{tree}"]
        tree = subprocess.run(show, cwd=folder, env=clean_environment(folder / "no-config"), check=True, capture_output=True, text=True).stdout.strip()
    who = f"A <a@example.com> {date}"
    id = write_object(folder, "commit", (f"tree {tree}\nparent {parent}\n" + f"author {who}\n" * authors + f"committer {who}\n").encode() + extra + b"\nx\n")
    main.write_text(id + "\n")
    return id
