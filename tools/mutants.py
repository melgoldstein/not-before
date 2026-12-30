"""Take one safeguard out at a time and see whether its test notices.

    python tools/mutants.py [WORD]     needs pytest; works on copies, not on this folder. WORD: only the lines that hold it
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parents[1]
MUTANTS = [                                        # what is missing, file, text, new text, the test that must fail
    ("parents are not used", "proof.py", "for p in c.parents:", "for p in ():", "children_cannot_be_older"),
    ("the author date is judged", "proof.py", "if c.commit_time + GRACE < best.issue.time:", "if c.author_time + GRACE < best.issue.time:", "old_author_date"),
    ("no clock error is forgiven for the author date", "proof.py", "elif c.author_time + GRACE < best.issue.time:", "elif c.author_time < best.issue.time:", "old_author_date"),
    ("no clock error is forgiven", "proof.py", "GRACE = DAY ", "GRACE = 0 ", "one_day_of_clock_error"),
    ("the picture moves dates inside the forgiven day", "proof.py", "gap if gap > GRACE else 0", "max(gap, 0)", "one_day_of_clock_error"),
    ("commits without evidence are not counted", "proof.py", "if c.id not in self.limits]", "if not c.parents]", "without_evidence"),
    ("the oldest file counts, not the newest", "archive.py", "issue.time > best.time", "issue.time < best.time", "newest_of_several"),
    ("a file published twice counts from its last day", "archive.py", "issue.time < old.time", "issue.time > old.time", "published_twice"),
    ("the age of the list is wrong", "archive.py", "max(self.last, issue.time)", "issue.time", "published_twice"),
    ("a part of a longer number counts as a hash", "archive.py", "(?<![0-9A-Za-z])", "", "part_of_a_longer_number"),
    ("old npm hashes are not read", "archive.py", "sha(?:512|1)-", "sha(?:512)-", "all_ways_to_write"),
    ("long hashes in hex are not read", "archive.py", "(?:[0-9a-f]{64})?", "", "all_ways_to_write"),
    ("the stranger's settings are used", "history.py", 'f"--git-dir={self._dir}"', 'f"--git-dir={self._from}"', "strangers_config"),
    ("a git.exe in the stranger's folder is started", "history.py", "program.is_absolute() and ", "", "only_the_git_from_the_path"),
    ("git runs in the stranger's folder", "history.py", "cwd=self._tmp.name, ", "", "only_the_git_from_the_path"),
    ("GIT_ variables of this computer are used", "history.py", ' if not k.upper().startswith("GIT_")', "", "settings_of_this_computer"),
    ("the user's settings are used", "history.py", '"GIT_CONFIG_GLOBAL": str(empty), ', "", "settings_of_this_computer"),
    ("the computer's settings are used", "history.py", '"GIT_CONFIG_NOSYSTEM": "1", ', "", "settings_of_this_computer"),
    ("the commit-graph file is believed", "history.py", '"-c", "core.commitGraph=false", ', "", "prepared_commit_graph"),
    ("a date with too many digits is believed", "history.py", " and len(text) < 19", "", "make_no_sense"),
    ("there is no time limit", "history.py", "clock.start()", "pass", "endless_reading"),
    ("an error of git counts as an answer", "history.py", "if p.returncode:", "if False:", "damaged_repository"),
    ("--rev may be any text", "history.py", "if not _ID(self.rev):", "if False:", "rev_takes_only"),
    ("paths to other computers are followed", "history.py", 'if re.match(r"[\\\\/][\\\\/?]", path):', "if False:", "send_us_to_another_place"),
    ("only paths with two equal slashes are refused", "history.py", 'if re.match(r"[\\\\/][\\\\/?]", path):', 'if path[:2] in ("//", "\\\\\\\\"):', "send_us_to_another_place"),
    ("quotes and zero bytes may hide a path", "history.py", "if re.search(r'[\"\\x00-\\x1f]', path):", "if False:", "send_us_to_another_place"),
    ("a path is cut where Git does not cut it", "history.py", 'f.read_bytes().split(b"\\n")', '[x.encode() for x in f.read_text("utf-8").splitlines()]', "borrowed_folder"),
    ("a circle in the history hides commits", "history.py", "if not seen.issuperset(c.parents):", "if False:", "circle_in_the_history"),
    ("the time limit can be switched off", "__main__.py", "if not 0 < float(text) <= 86400:", "if False:", "endless_reading"),
    ("a branch name may be any path", "history.py", 'if not _REF(ref) or ".." in ref:', "if False:", "send_us_to_another_place"),
    ("only the first borrowed folder is checked", "history.py", "folders.setdefault(os.path.normpath(Path(os.path.realpath(folder), _local(line))))", "_local(line)", "borrowed_folder"),
    ("a borrowed folder is visited again and again", "history.py", "folders.setdefault(os.path.normpath(Path(os.path.realpath(folder), _local(line))))",
     "folders[os.path.normpath(Path(folder, _local(line)))] = None", "borrowing_in_a_circle"),
    ("a borrowed path starts at the link, not at the real folder", "history.py", "Path(os.path.realpath(folder), _local(line))", "Path(folder, _local(line))", "real_folder"),
    ("there is no time limit by default", "history.py", "SECONDS = 600 ", "SECONDS = 10**9 ", "ten_minutes"),
    ("the pieces of a long line overlap too little", "history.py", "piece[-200:]", "piece[-100:]", "endless_line"),
    ("the end of the list is never told", "__main__.py", "repo.papers(archive), archive.last)", "repo.papers(archive))", "end_of_the_list"),
    ("the red squares stay where they are", "proof.py", "return c.commit_time + self.lie(c)", "return c.commit_time", "picture_and_the_table"),
    ("programs never hear of old author dates", "report.py", '"only_author_date_impossible": len(r.old_author)', '"only_author_date_impossible": 0', "old_author_date_alone"),
    ("the last hash of a commit counts, not the newest", "history.py", "if issue and (now not in newest or issue.time > newest[now].time):", "if issue:", "forged_repository_is_caught"),
    ("a worktree with its own branch is not understood", "history.py", "for f in (git_dir / ref, _shared(git_dir) / ref):", "for f in (git_dir / ref,):", "every_kind_of_clone"),
    ("thousands of borrowed folders are resolved", "history.py", "if size >= 50_000 or len(folders) + len(lines) > 100:", "if len(folders) > 100:", "borrowing_in_a_circle"),
    ("Windows cannot read a clone in a long path", "history.py", '"-c", "core.longpaths=true", ', "", "long_path"),
    ("a page that cannot be written changes the answer", "__main__.py", "except Exception as why:\n        print(f\"The page", "except KeyError as why:\n        print(f\"The page", "every_option"),
    ("a shallow clone without evidence looks like a whole one", "report.py", '(f"\\n{SHALLOW}" if r.shallow else "")', '""', "every_kind_of_clone"),
    ("a shallow clone looks like a whole one", "__main__.py", "result.shallow = repo.shallow", "pass", "every_kind_of_clone"),
    ("a whole history is called shallow because of another branch", "history.py", 'any(line.strip().decode("ascii", "replace") in seen for line in lines)', "True", "every_kind_of_clone"),
    ("a commit with two authors is dated 1970", "history.py", "plain.get(i) or _time(c)", "plain.get(i, 0)", "as_it_was_written"),
    ("a commit may name an encoding that hides its date", "history.py", "min(_time(c), plain.get(i) or _time(c))", "_time(c)", "as_it_was_written"),
    ("temporary folders stay", "history.py", "self._tmp.cleanup()", "pass", "left_behind"),
    ("git goes on when nobody reads any more", "history.py", "_stop(p)                                       # also", "pass  # also", "left_behind"),
    ("a file marked as binary is skipped", "history.py", '"--text",', "", "behind_attributes"),
    ("only lockfiles in the main folder are read", "history.py", ":(glob)**/{f}", ":(glob){f}", "in_any_folder"),
    ("a lockfile of Python is not read", "history.py", '"uv.lock", ', "", "kind_of_lockfile"),
    ("repositories with SHA-256 are not understood", "history.py", '"sha256" if len(self.rev) == 64 else "sha1"', '"sha1"', "kind_of_lockfile"),
    ("lines that only a merge wrote are missed", "history.py", '"--diff-merges=first-parent", ', "", "only_the_merge_wrote"),
    ("a hash on the cut of a long line is lost", "history.py", "(before[:1] or piece[:1]) + piece[-200:]", "piece[:1]", "endless_line"),
    ("an endless line is read at once", "history.py", "p.stdout.readline(most)", "p.stdout.readline()", "endless_line"),
    ("clones without old commits are not understood", "history.py", 'if (objects.parent / "shallow").is_file():', "if False:", "every_kind_of_clone"),
    ("children may come before parents", "history.py", '"--topo-order", "--reverse", ', "", "forged_repository_is_caught"),
    ("an old list of files is not mentioned", "report.py", "if r.known_until and", "if False and", "old_list_of_files"),
    ("'at least' is rounded up", "report.py", "whole = math.ceil if up else math.floor", "whole = round", "careful_side"),
    ("the first day is the wrong one", "report.py", "first = min(r.limits", "first = max(r.limits", "whole_text"),
    ("the text shows a small lie, not the biggest", "report.py", "max(r.false, key=r.lie)", "min(r.false, key=r.lie)", "whole_text"),
    ("programs get a small lie, not the biggest", "report.py", "max(r.false, key=r.lie, default=None)", "min(r.false, key=r.lie, default=None)", "whole_text"),
    ("the text says that a commit holds what its parent holds", "report.py", "if limit.commit == worst.id else", "if True else", "whole_text"),
    ("programs hear that nothing was found", "report.py", '"false" if r.false else', '"none found" if r.false else', "whole_text"),
    ("the text does not warn of these dates", "report.py", 'lines.append("Do not use the dates of this history to judge its age or its care.")', "pass", "whole_text"),
    ("a first day that says nothing is named", "report.py", "if first > min(c.commit_time for c in known):", "if True:", "says_more_than_the_dates"),
    ("the way around the check is not mentioned", "report.py", "lines.append(BYPASS)", "pass", "promises_nothing"),
    ("the text does not say that nothing is proven", "report.py", " This does not prove that the dates are true.", "", "promises_nothing"),
    ("commits without evidence are not mentioned", "report.py", "if r.unknown:", "if False:", "without_evidence"),
    ("--seconds is ignored", "__main__.py", "check(a.folder, archive, a.rev, a.seconds)", "check(a.folder, archive, a.rev)", "every_option"),
    ("--archive is ignored", "__main__.py", "Archive.load(a.archive)", "Archive.load()", "every_option"),
    ("--no-browser is ignored", "__main__.py", "if not a.no_browser:", "if True:", "every_option"),
    ("a crash ends with 1, which means 'false dates'", "__main__.py", "except Exception as why:                                   # after a crash", "except MemoryError as why:  # after a crash", "no_word_of_the_stranger"),
    ("an error message may quote the stranger", "__main__.py", "why.strerror if isinstance(why, OSError) else None", "str(why)", "no_word_of_the_stranger"),
    ("the picture calls a start impossible that nobody has judged", "picture.py", "if first.id in false else ", "if True else ", "the_picture_and_the_table"),
    ("the picture moves for people who do not want that", "picture.py", "@media (prefers-reduced-motion:reduce)", "@media (max-width:1px)", "exit_codes_and_files"),
]


def run_test(name: str, file: str = "", old: str = "", new: str = "") -> str:
    """The tests with this name on a copy of the project, with one text changed. Gives the last lines if one failed."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        copy = Path(tmp, "copy")
        shutil.copytree(HERE, copy, ignore=shutil.ignore_patterns(".git", ".venv", "results", "docs", "__pycache__", ".pytest_cache"))
        if file:
            path = copy / "src" / "not_before" / file
            code = path.read_text("utf-8")
            if code.count(old) != 1:
                sys.exit(f"the text to change stands {code.count(old)} times in {file}: {old}")
            path.write_text(code.replace(old, new), "utf-8")
        r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "-k", name], cwd=copy, capture_output=True, text=True,
                           env=dict(os.environ, PYTHONPATH=str(copy / "src")))
        if r.returncode not in (0, 1):                         # 1 means that a test failed; 5 that no test has this name
            sys.exit(f"pytest could not run {name}:\n{r.stdout[-500:]}{r.stderr[-500:]}")
        return r.stdout[-300:] if r.returncode else ""


def main(word: str = "") -> int:
    todo = [m for m in MUTANTS if word in " ".join(m)]
    if broken := run_test(" or ".join(sorted({m[4] for m in todo}))):
        sys.exit("the tests must pass before a safeguard is taken out:\n" + broken)
    survived = 0
    for missing, file, old, new, test in todo:
        noticed = bool(run_test(test, file, old, new))
        survived += not noticed
        print(f"{'noticed ' if noticed else 'SURVIVED'} {missing} ({test})", flush=True)
    print(f"\n{len(todo) - survived} of {len(todo)} removed safeguards were noticed by their test")
    return bool(survived)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
