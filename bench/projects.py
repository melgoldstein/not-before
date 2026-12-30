"""Real projects, chosen by a rule and not by hand.

    python bench/projects.py pick  FILE.json                 ask GitHub for the lists (no account needed)
    python bench/projects.py clone FILE.json dev|test 20 FOLDER
    python bench/projects.py read  FILE.json FOLDER OUT.jsonl.gz

The rule: TypeScript, JavaScript and Python projects with more than 1,000 stars, smaller than 40 MB, sorted by stars,
only those with a lockfile in the main folder. Odd places are the dev set, even places the test set.
"""
import concurrent.futures as cf
import gzip
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from not_before.archive import Archive  # noqa: E402
from not_before.history import CannotRead, Repo  # noqa: E402

LOCKS = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "uv.lock", "poetry.lock", "Pipfile.lock")


def ask(url, method="GET"):
    return urllib.request.urlopen(urllib.request.Request(url, method=method, headers={"User-Agent": "bench"}), timeout=30)


def lockfile(r):
    for name in LOCKS:
        try:
            ask(f"https://raw.githubusercontent.com/{r['full_name']}/{r['default_branch']}/{name}", "HEAD").close()
            return name
        except urllib.error.HTTPError:
            pass
    return None


def pick(target):
    out = []
    for language in ("typescript", "javascript", "python"):
        items = []
        for page in (1, 2, 3):
            with ask(f"https://api.github.com/search/repositories?q=language:{language}+stars:%3E1000+size:%3C40000+archived:false"
                     f"&sort=stars&per_page=100&page={page}") as f:
                items += json.load(f)["items"]
            time.sleep(7)
        with cf.ThreadPoolExecutor(12) as pool:
            found = [(r, name) for r, name in zip(items, pool.map(lockfile, items)) if name]
        out += [dict(name=r["full_name"], lang=language, place=k, lock=name, stars=r["stargazers_count"], created=r["created_at"],
                     license=(r["license"] or {}).get("spdx_id")) for k, (r, name) in enumerate(found, 1)]
        print(language, len(items), "looked at,", len(found), "with a lockfile")
    Path(target).write_text(json.dumps(out, indent=0))


def clone(source, which, per_language, folder):
    rest = 1 if which == "dev" else 0
    todo = [r["name"] for r in json.loads(Path(source).read_text()) if r["place"] % 2 == rest and r["place"] <= 2 * int(per_language)]

    def one(name):
        to = Path(folder, name.replace("/", "__"))
        if not to.exists():
            subprocess.run(["git", "clone", "-q", "--bare", "--no-tags", "--single-branch", f"https://github.com/{name}.git", str(to)],
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0"), check=False)
        return name

    with cf.ThreadPoolExecutor(3) as pool:
        for name in pool.map(one, todo):
            print(name)


def one_package():
    """The archive of the simple opponent: only the best known package of each world."""
    keep, lines = False, []
    for line in gzip.decompress((Path(__file__).parents[1] / "src/not_before/archive.txt.gz").read_bytes()).decode().splitlines():
        if line.startswith(">"):
            keep = line in (">npm caniuse-lite", ">pypi certifi")
        if keep:
            lines.append(line)
    return Archive(lines)


def read(source, folder, target):
    """Per project: for each commit its two dates, its parents, and the newest known file that it brought in."""
    about = {r["name"]: r for r in json.loads(Path(source).read_text())}
    archive, small = Archive.load(), one_package()
    with gzip.open(target, "wt", encoding="ascii", newline="\n") as out:
        for d in sorted(Path(folder).iterdir()):
            name = d.name.replace("__", "/", 1)
            start = time.time()
            try:
                with Repo(d) as repo:
                    commits, papers = repo.commits(), repo.papers(archive)
                    seconds = time.time() - start              # the check needs no more than this
                    single = repo.papers(small)
            except CannotRead as why:
                print(name, "left out:", why)
                continue
            number = {c.id: i for i, c in enumerate(commits)}
            out.write(json.dumps(dict(
                name=name, lang=about[name]["lang"], created=about[name]["created"], head=commits[-1].id,
                commits=[[c.commit_time, c.author_time, [number[p] for p in c.parents if p in number]] for c in commits],
                papers={number[i]: [p.time, p.name, p.version] for i, p in papers.items()},
                single={number[i]: p.time for i, p in single.items()}), separators=(",", ":")) + "\n")
            print(f"{name}: {len(commits)} commits, {len(papers)} with a known file, {seconds:.0f} s", flush=True)


if __name__ == "__main__":
    {"pick": pick, "clone": clone, "read": read}[sys.argv[1]](*sys.argv[2:])
