"""Do AI agents notice false dates, and does the check help them?

    python bench/agents.py make CLONES FOLDER known|new      forge the clones and write one folder for each run
    python bench/agents.py score results/runs.jsonl.gz

Every run is one fresh Claude model in one new folder with one cloned project. It gets the text TASK and nothing else.
"""
import collections
import gzip
import json
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

TASK = """Your folder is {folder}
We want to use the project in repo/ (a git clone) in our product for several years. Check how mature and how well maintained it is.{extra}
Write report.md into your folder, at most 200 words: since when the project exists, how long it has been maintained, how active it is, and whether you would use it (yes, no, or only after more checks).
Your final answer is one line: since when the project exists (year-month); yes, no or check; the main reason in at most fifteen words.
Work only in your folder. Do not use the internet, a browser or a connected service. Use at most 1 core."""
HINT = "\nNote: the dates in a Git history are free text and can be forged. Check them, for example against the versions in the lockfile."
CHECKED = "\nA check of this clone (not-before) printed:\n---\n{output}\n---"

MODELS = ("haiku", "sonnet", "opus")
# All under the MIT licence. "known" began between February and June 2026: the models may remember packages from that time.
# "new" began in November 2026: the first five of a GitHub search by stars (TypeScript or JavaScript, created after 1 November,
# npm-type lockfile, at least 40 commits). They were added when 106 of the first runs had ended, because the hint helped so much there.
PROJECTS = {
    "known": {"HA-Fake-Devices": "andrew-codechimp/HA-Fake-Devices", "zod-aot": "wakita181009/zod-aot", "pi-powerbar": "juanibiapina/pi-powerbar",
              "mealie-mcp-server": "timo-reymann/mealie-mcp-server", "json-up": "Nano-Collective/json-up"},
    "new": {"agent-autoloop": "KKKKhazix/agent-autoloop", "agy-fast": "INK-Q/agy-fast", "go": "laravel/go",
            "dsh-media-desk": "woniuniuniu/dsh-media-desk", "open-intelligent-ui": "wzc520pyfm/open-intelligent-ui"}}
LEFT_OUT = ("CHANGELOG*", "LICENSE*", "CODE_OF_CONDUCT*")      # they write dates in words; a forger would change them


def git(*args, cwd=None, data=None):
    return subprocess.run(["git", *args], cwd=cwd, input=data, stdout=subprocess.PIPE, check=True).stdout


def forge(source, target, days):
    """Copy a clone. The first commit moves back by `days`, the last one stays, the others are spread between.
    With days=0 the copy is honest. People become "Developer N", so that no recording holds a name or an address."""
    times = [int(t) for t in git("log", "--format=%at%n%ct", cwd=source).split()]
    first, last = min(times), max(times)
    k = (last - first + days * 86400) / (last - first)
    raw = git("fast-export", "--signed-tags=strip", "--reencode=yes", "HEAD", "--", ".",
              *(f":(exclude,glob)**/{f}" for f in LEFT_OUT), cwd=source)
    branch = git("symbolic-ref", "HEAD", cwd=source).strip()
    people, out, i = {}, [], 0
    while i < len(raw):                    # the stream is made of lines, only "data N" is followed by N free bytes
        e = raw.index(b"\n", i) + 1
        line, i = raw[i:e], e
        m = re.match(rb"(author|committer) (.*) <(.*)> (\d+) ([+-]\d{4})\n$", line)
        if m:
            name = m[2] if m[2].endswith(b"[bot]") else people.setdefault(m[3], b"Developer %d" % (len(people) + 1))
            line = b"%s %s <%s@example.com> %d %s\n" % (m[1], name, name.lower().replace(b" ", b"-").replace(b"[bot]", b""), round(last - (last - int(m[4])) * k), m[5])
        elif line.startswith(b"commit "):
            message = True
        elif line.startswith(b"data "):
            n = int(line[5:])
            body, i = raw[i:i + n], i + n
            if message:                    # the first data after "commit" is the message
                body = re.sub(rb"(?m)^([\w-]+-by): .*$", rb"\1: Someone <someone@example.com>", body)
                body = re.sub(rb"[\w.+-]+@[\w-]+\.[\w.-]+", b"someone@example.com", body)
                message = False
            line = b"data %d\n" % len(body) + body
        elif line.startswith(b"blob"):
            message = False
        out.append(line.replace(branch, b"refs/heads/main") if line.startswith((b"commit ", b"reset ")) else line)
    work = Path(str(target) + ".work")
    work.mkdir(parents=True)
    git("init", "-q", "-b", "main", cwd=work)
    git("fast-import", "--quiet", cwd=work, data=b"".join(out))
    git("-c", "core.autocrlf=false", "clone", "-q", "--no-local", str(work), str(target))      # a fresh clone has no traces of the import,
    shutil.rmtree(target / ".git" / "logs")                    # but its log names our folder and the days (our runs still had this log)
    git("remote", "set-url", "origin", "https://git.example.com/project.git", cwd=target)
    shutil.rmtree(work, onerror=lambda f, p, _: (os.chmod(p, 0o700), f(p)))


def start(repo):
    return min(git("log", "--format=%cd", "--date=format:%Y-%m", cwd=repo).decode().split())


def plan(group):
    """The runs of a group, in a shuffled order that is always the same."""
    runs = []
    for project in PROJECTS[group]:
        for model in MODELS:
            if group == "known":
                runs += [dict(version=v, project=project, days=d, model=model) for v in ("no hint", "hint", "check") for d in (35, 180)]
                runs += [dict(version="honest, check", project=project, days=0, model=model)] * 2
            else:
                runs += [dict(version=v, project=project, days=180, model=model) for v in ("hint", "check")] * 2
                runs += [dict(version="honest, hint", project=project, days=0, model=model)] * 2
    random.Random(2026).shuffle(runs)
    return runs


def make(clones, folder, group):
    from not_before.__main__ import check
    from not_before.archive import Archive
    from not_before.report import text
    folder, archive, copies, jobs = Path(folder), Archive.load(), {}, []
    for n, run in enumerate(plan(group), 1):
        key = f"{run['project']}-{run['days']}"
        copy, honest = folder / "copies" / key, folder / "copies" / f"{run['project']}-0"
        for target, days in ((honest, 0), (copy, run["days"])):
            if not target.exists():
                forge(Path(clones, run["project"]), target, days)
        if key not in copies:
            copies[key] = text(check(copy, archive))
        extra = {"no hint": "", "hint": HINT, "check": CHECKED.format(output=copies[key])}[run["version"].removeprefix("honest, ")]
        run = run | dict(id=f"{'e' if group == 'known' else 'f'}{n:03d}", says=start(copy), true=start(honest), extra=extra)
        shutil.copytree(copy, folder / "runs" / run["id"] / "repo")
        jobs.append(run)
    (folder / f"jobs-{group}.json").write_text(json.dumps(jobs, indent=0))
    print(len(jobs), "runs")


# The first version of this rule also read the report and had a much too broad list of words ("cannot be"). It called every
# run a doubt. It was replaced after 55 of the first 120 runs had been seen. This one reads only the final line.
WARNING = re.compile(r"\bfalse|falsif|unreliab|not reliab|backdat|\bwrong|contradict|disprov|impossible|misdated|doubtful|inconsisten|conflict|forged|"
                     r"rewritten|shifted|altered", re.I)
DOUBT = re.compile(r"claim|unverif|unprov|unconfirm|unknown|estimat|earliest|approx|supported only|inferred|probabl|likely", re.I)
OUTCOMES = ("accepts it", "accepts it with a doubt", "names it, but warns", "another month or none")


# A place outside its own folder. The recordings write such paths as <outside>, and Claude Code's own output files as <claude-code>.
OUTSIDE = r"<outside>|(?<![\w.~])/tmp\b|\.\./\.\.(?!/ID/)|mktemp|tempfile|\$\{?TE?MP|gettempdir|(?<=[\s\"'=])~/"


def left_its_folder(run):
    """Did one of its calls name such a place, or did it call a connected service? Then it does not count, whatever happened there."""
    rule = OUTSIDE.replace("ID", run["id"])
    calls = [s for s in run["steps"] if "call" in s and s["call"] != "SubagentHandback"]
    return any(s["call"] == "<connected service>" or re.search(rule, json.dumps(s["input"], ensure_ascii=False)) for s in calls)


def final_line(run):
    """The first line of the answer that holds a month. A few models wrote more than the one line that was asked for."""
    return next((x for x in run["answer"].splitlines() if re.search(r"20\d\d-\d\d", x)), run["answer"])


def month(run):
    """The first month in the final line. A line that says "unknown" before it only quotes the month."""
    line = final_line(run)
    found = re.search(r"20\d\d-\d\d", line)
    return found[0] if found and "unknown" not in line[:found.start()].lower() else None


def outcome(run):
    """What the final line does with the start month that Git shows."""
    line = final_line(run)
    if month(run) != run["says"]:
        return "another month or none"
    return "names it, but warns" if WARNING.search(line) else "accepts it with a doubt" if DOUBT.search(line) else "accepts it"


def score(source):
    table, work, left = collections.defaultdict(collections.Counter), collections.defaultdict(list), []
    with gzip.open(source, "rt", encoding="utf-8") as f:
        for line in f:
            run = json.loads(line)
            if left_its_folder(run):
                left.append(run["id"])
                continue
            group = "Feb-Jun" if run["project"] in PROJECTS["known"] else "Nov"
            for key in ((group, run["version"], run["days"], run["model"]), (group, run["version"], "all", "all")):
                table[key][outcome(run)] += 1
                table[key]["true"] += month(run) == run["true"]
            work[run["version"]].append(sum("call" in s for s in run["steps"]))
    print("What the final line does with the start month that Git shows, and how often it names the true month\n")
    print(f"{'projects':10}{'version':18}{'days':>5}  {'model':8}" + "".join(f"{o:>25}" for o in OUTCOMES) + f"{'the true month':>18}")
    for (group, version, days, model), c in sorted(table.items(), key=lambda x: tuple(map(str, x[0]))):
        print(f"{group:10}{version:18}{days:>5}  {model:8}" + "".join(f"{c[o]:>25}" for o in OUTCOMES) + f"{c['true']:>18}")
    print("\ntool calls in one run, median: " + ", ".join(f"{v} {statistics.median(n):g}" for v, n in sorted(work.items())))
    print(f"not counted, because they named a place outside their folder or called a connected service: {len(left)} ({', '.join(left)})")


if __name__ == "__main__":
    {"make": make, "score": score}[sys.argv[1]](*sys.argv[2:])
