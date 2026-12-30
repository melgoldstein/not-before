"""not-before: can the dates in this Git history be true?

    not-before [FOLDER]            check a clone on this computer; nothing leaves the computer
    not-before demo                forge the history of a real project and catch the forgery

Exit code: 0 no false date found, 1 false dates, 2 nothing could be checked.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import webbrowser
from pathlib import Path

from . import demo, picture, report
from .archive import Archive
from .history import SECONDS, CannotRead, Repo
from .proof import Result, prove


def check(folder: str | Path, archive: Archive, rev: str | None = None, seconds: float = SECONDS) -> Result:
    with Repo(folder, rev, seconds) as repo:
        result = prove(repo.commits(), repo.papers(archive), archive.last)
        result.shallow = repo.shallow
        return result


def seconds(text: str) -> float:
    if not 0 < float(text) <= 86400:
        raise argparse.ArgumentTypeError("a number above 0, at most 86400 (one day)")
    return float(text)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="not-before", formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    p.add_argument("folder", nargs="?", default=".", help='a Git clone, or the word "demo"')
    p.add_argument("--rev", help="full id of the commit to start from (default: the one that is checked out)")
    p.add_argument("--json", action="store_true", help="print the result for programs")
    p.add_argument("--html", metavar="FILE", help="write a page with the picture and the evidence")
    p.add_argument("--svg", metavar="FILE", help="write only the picture")
    p.add_argument("--archive", metavar="FILE", help="a newer list of known files, made with tools/print_archive.py")
    p.add_argument("--seconds", type=seconds, default=SECONDS, metavar="N", help="give up when git needs longer than this for one step (default: %(default)s)")
    p.add_argument("--no-browser", action="store_true", help="demo: do not open the page")
    a = p.parse_args(argv)
    try:
        archive = Archive.load(a.archive)
        if a.folder == "demo":
            return run_demo(archive, a)
        r = check(a.folder, archive, a.rev, a.seconds)
        print(json.dumps(report.data(r), indent=1) if a.json else report.text(r))
    except CannotRead as why:
        print(f"CANNOT CHECK: {why}", file=sys.stderr)
        return 2
    except Exception as why:                                   # after a crash Python ends with 1, and 1 means "false dates" here
        words = why.strerror if isinstance(why, OSError) else None      # never the whole message: it may quote the stranger
        print(f"CANNOT CHECK: {words or type(why).__name__}", file=sys.stderr)
        return 2
    write(r, a)
    return 1 if r.false else 0 if r.limits else 2


def write(r: Result, a: argparse.Namespace) -> bool:
    """A page that cannot be written does not change the answer of the check."""
    try:
        if a.html:
            Path(a.html).write_text(picture.page(r), "utf-8")
        if a.svg:
            Path(a.svg).write_text(picture.svg(r), "utf-8")
    except Exception as why:
        print(f"The page was not written: {why.strerror if isinstance(why, OSError) else type(why).__name__}", file=sys.stderr)
        return False
    return True


def run_demo(archive: Archive, a: argparse.Namespace) -> int:
    history = demo.load()
    with tempfile.TemporaryDirectory(prefix="not-before-demo-", ignore_cleanup_errors=True) as tmp:
        print(demo.ABOUT + "\n\n1. The true history:\n")
        demo.build(history, Path(tmp) / "honest")
        print(report.text(check(Path(tmp) / "honest", archive)))
        print("\n2. The same files with dates that go back five years longer:\n")
        demo.build(demo.stretch(history, 5 * 365), Path(tmp) / "forged")
        r = check(Path(tmp) / "forged", archive)
        print(report.text(r))
    a.html = a.html or "not-before-demo.html"
    if not write(r, a):
        return 2
    print(f"\nPicture: {a.html}")
    if not a.no_browser:
        webbrowser.open(Path(a.html).resolve().as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
