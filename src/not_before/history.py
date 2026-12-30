"""Read the history of a repository that nobody trusts yet.

Looking at a stranger's repository can start his programs: its .git/config may name a pager, a diff program or a file
watcher, and git runs them. So his config is never loaded. We make an empty repository of our own and let it borrow
his objects (objects/info/alternates). Git then works with our settings and his data.

He can also try to make the reading endless, to lead us to another computer, or to put words into an error message.
So there is a time limit, his paths are looked at before Git follows them, and Git's own messages are never passed on.

Two questions are asked:
    commits()   every commit with its parents and its two dates
    papers()    for every commit the newest known package file whose hash it added to a lockfile
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from .archive import Archive, Issue

LOCKFILES = ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "uv.lock", "poetry.lock",
             "pdm.lock", "pylock.toml", "Pipfile.lock", "requirements*.txt")
PIECE = 1 << 20            # read at most this many bytes of a line at once
SECONDS = 600              # git may take this long for one step; no project that we tried needed two minutes for all
_YEAR_9999 = 253402300799
_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?").fullmatch
_REF = re.compile(r"refs/[^\\:*?\"<>|\x00-\x20]+").fullmatch


class CannotRead(Exception):
    """The history cannot be read; the message says why."""


@dataclass(frozen=True)
class Commit:
    id: str
    parents: tuple[str, ...]
    author_time: int           # both dates are free text, written by whoever made the commit
    commit_time: int


def clean_environment(empty: Path) -> dict[str, str]:
    """An environment in which git reads no config: not ours, not the computer's. `empty` is a file that does not exist."""
    keep = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    return keep | {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(empty), "GIT_NO_REPLACE_OBJECTS": "1",
                   "GIT_TERMINAL_PROMPT": "0", "GIT_PAGER": "cat", "LC_ALL": "C"}


def find_git() -> str:
    """The full path of git. The bare name is not safe: Windows looks into the current folder first, and a stranger can put
    his own git.exe there. For the same reason relative folders in PATH do not count."""
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        program = Path(folder.strip('"'), "git.exe" if os.name == "nt" else "git")
        if program.is_absolute() and program.is_file():
            return str(program)
    raise CannotRead("the program git was not found")


def _stop(p: subprocess.Popen) -> None:
    """End git. On Windows it is often only a starter for the real program, which must end too."""
    if p.poll() is None and os.name == "nt":
        taskkill = Path(os.environ.get("SystemRoot", "C:/Windows"), "System32", "taskkill.exe")
        subprocess.run([str(taskkill), "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    p.kill()


def _time(text: str) -> int:
    """Seconds since 1970. For a missing number, or one that is too long, Git shows 1970, so that is what the commit says."""
    return min(int(text), _YEAR_9999) if text.isdigit() and len(text) < 19 else 0


def _local(path: str | bytes) -> str:
    """Refuse a path that would make this computer log in to another one: \\\\server\\share, /\\server\\share or \\??\\UNC\\server\\share.
    Git also reads paths in quotes, where every sign can be written as a number, and stops reading at a zero byte."""
    try:
        path = os.fsdecode(path)
    except UnicodeDecodeError:
        path = "\0"
    if re.search(r'["\x00-\x1f]', path):
        raise CannotRead("a path in the repository holds signs that do not belong there")
    if re.match(r"[\\/][\\/?]", path):
        raise CannotRead("the repository points to another computer")
    return path


def _check_borrowed(objects: Path) -> None:
    """A repository may borrow objects from another folder, and that one from the next. Git follows them all, so look first."""
    folders = {os.path.normpath(objects): None}                # each folder once, or a few repeated lines take for ever
    while todo := [f for f, seen in folders.items() if seen is None]:
        for folder in todo:
            folders[folder] = True
            f = Path(folder, "info", "alternates")
            size = f.stat().st_size if f.is_file() else 0
            lines = f.read_bytes().split(b"\n") if 0 < size < 50_000 else []      # not splitlines(): it cuts where Git does not
            if size >= 50_000 or len(folders) + len(lines) > 100:
                raise CannotRead("the repository borrows from too many other folders")
            for line in lines:
                if line and not line.startswith(b"#"):
                    folders.setdefault(os.path.normpath(Path(os.path.realpath(folder), _local(line))))


def _git_dir(path: Path) -> Path:
    """The folder with HEAD: of a clone, a bare repository, a worktree or a submodule."""
    dot = path / ".git"
    if dot.is_file():                                          # a worktree or submodule: "gitdir: somewhere"
        dot = path / _local(_word(dot).partition("gitdir:")[2].strip())
    for d in (dot, path):
        if (d / "HEAD").is_file():
            return d.resolve()
    raise CannotRead("no Git repository in this folder")


def _word(file: Path) -> str:
    """The text of a file that should hold one short line."""
    with file.open("rb") as f:
        return f.read(4096).decode("utf-8", "replace").strip()


def _shared(git_dir: Path) -> Path:
    """The folder with the objects. A worktree keeps them in the main repository."""
    f = git_dir / "commondir"
    return (git_dir / _local(_word(f))).resolve() if f.is_file() else git_dir


def _packed(file: Path, ref: str) -> str:
    """The commit of a branch in the list packed-refs, which can be very long."""
    if file.is_file():
        with file.open("rb") as lines:
            for line in lines:
                id, _, name = line.rstrip().partition(b" ")
                if name == ref.encode():
                    return id.decode("ascii", "replace")
    return ""


def _head(git_dir: Path) -> str:
    """The commit that is checked out. Read by hand, because `git rev-parse` would load the stranger's config."""
    text = _word(git_dir / "HEAD")
    for _ in range(5):                                         # HEAD names a branch, a branch names a commit
        if _ID(text):
            return text
        ref = text.removeprefix("ref:").strip()
        if not _REF(ref) or ".." in ref:
            break
        for f in (git_dir / ref, _shared(git_dir) / ref):
            if f.is_file():
                text = _word(f)
                break
        else:
            text = _packed(_shared(git_dir) / "packed-refs", ref)
    raise CannotRead("the current commit was not found; name one with --rev and its full id")


class Repo:
    """The stranger's objects behind our own config. Use it in a `with` block."""

    def __init__(self, path: str | os.PathLike, rev: str | None = None, seconds: float = SECONDS):
        self._git, self._seconds = find_git(), seconds
        self._from = _git_dir(Path(path))
        self.rev = rev or _head(self._from)
        if not _ID(self.rev):
            raise CannotRead("--rev needs the full id of a commit")
        self.shallow = False

    def __enter__(self) -> "Repo":
        self._tmp = tempfile.TemporaryDirectory(prefix="not-before-", ignore_cleanup_errors=True)
        own = Path(self._tmp.name)
        self._env = clean_environment(own / "no-config")
        self._dir = own / "own.git"
        objects = _shared(self._from) / "objects"
        _check_borrowed(objects)
        kind = "sha256" if len(self.rev) == 64 else "sha1"
        for _ in self._lines((self._git, "init", "-q", "--bare", "--template=", f"--object-format={kind}", str(self._dir))):
            pass
        (self._dir / "objects" / "info").mkdir(parents=True, exist_ok=True)
        (self._dir / "objects" / "info" / "alternates").write_bytes(objects.as_posix().encode() + b"\n")
        if (objects.parent / "shallow").is_file():             # it lists the first commits of this clone
            shutil.copyfile(objects.parent / "shallow", self._dir / "shallow")
        return self

    def __exit__(self, *exc) -> None:
        self._tmp.cleanup()

    def _command(self, *args: str) -> tuple[str, ...]:
        """Git with our settings. The commit-graph file is a copy of dates and parents that nobody checks, so it is not used."""
        return (self._git, "-c", "core.commitGraph=false", "-c", "core.longpaths=true", f"--git-dir={self._dir}", *args)

    def commits(self) -> list[Commit]:
        """All commits, parents before children.

        A commit can name the encoding of its text, and `git log` then converts all of it, also the lines with the dates.
        So it can show another date than the one that stands there. We read both and take the older one. rev-list says 0 if a
        commit has, for example, two authors. Then only the date in the log counts, so both tricks together hide a date
        (`git fsck` reports such a commit)."""
        done, seen, plain = [], set(), {}
        for line in self._lines(self._command("rev-list", "--timestamp", self.rev)):
            t, i = line.decode("ascii").split()
            plain[i] = _time(t)
        for line in self._lines(self._command("log", "--topo-order", "--reverse", "--format=%H %at %ct %P", self.rev)):
            i, a, c, parents = line.decode("ascii").strip("\n").split(" ", 3)
            c = Commit(i, tuple(parents.split()), _time(a), min(_time(c), plain.get(i) or _time(c)))
            if not seen.issuperset(c.parents):                 # Git leaves out a circle of commits without a word
                raise CannotRead("the history is damaged: a commit is its own ancestor or names a parent that is missing")
            seen.add(i)
            done.append(c)
        if not done:
            raise CannotRead("this id does not belong to a commit")
        cut = self._dir / "shallow"
        if cut.is_file():                                      # it may speak of another branch only
            with cut.open("rb") as lines:
                self.shallow = any(line.strip().decode("ascii", "replace") in seen for line in lines)
        return done

    def papers(self, archive: Archive) -> dict[str, Issue]:
        """For each commit the newest known file in the lines that it added.

        Only added lines are read: what a commit did not add, it got from its parents, and proof.py hands that on.
        A merge is compared with its first parent, or a line that only the merge wrote would be missed.
        --text shows files that the repository calls binary, so .gitattributes cannot hide a lockfile."""
        args = self._command("log", "--no-color", "--full-history", "--format=%x00%H", "-p", "-U0", "--diff-merges=first-parent", "--text",
                             "--no-ext-diff", "--no-textconv", "--no-renames", self.rev, "--", *(f":(glob)**/{f}" for f in LOCKFILES))
        newest: dict[str, Issue] = {}
        now = ""
        for line in self._lines(args, PIECE):
            first = line[:1]
            if first == b"\0":                                 # a line of a patch never starts with this sign
                now = line[1:].strip().decode("ascii")
            elif first == b"+":
                issue = archive.newest(line)
                if issue and (now not in newest or issue.time > newest[now].time):
                    newest[now] = issue
        return newest

    def _lines(self, args: tuple[str, ...], most: int = -1) -> Iterator[bytes]:
        """What git prints, line by line. Its error text may quote the stranger, so it is thrown away.
        A hostile lockfile can be one line of a gigabyte: with `most`, it comes in pieces that overlap by more than a hash."""
        late = threading.Event()
        with subprocess.Popen(args, env=self._env, cwd=self._tmp.name, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
            clock = threading.Timer(self._seconds, lambda: (late.set(), _stop(p)))
            clock.start()
            try:
                before = b""
                while piece := p.stdout.readline(most):
                    yield before + piece
                    before = b"" if piece.endswith(b"\n") else (before[:1] or piece[:1]) + piece[-200:]
                p.wait()
            finally:
                clock.cancel()
                _stop(p)                                       # also if we are stopped: git would go on alone
        if late.is_set():
            raise CannotRead(f"git was not ready after {self._seconds:g} seconds; --seconds gives it more time")
        if p.returncode:
            partial = any((_shared(self._from) / "objects" / "pack").glob("*.promisor"))
            raise CannotRead("this clone does not hold all files (a partial clone); make a full one" if partial else
                             "git cannot read this repository; it is damaged, incomplete or without this commit")
