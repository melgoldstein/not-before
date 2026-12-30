"""Print the newspaper archive: publication time and hashes of all versions of the packages in PAPERS.

    python tools/print_archive.py src/not_before/archive.txt.gz

Asks only the public registries (registry.npmjs.org, pypi.org), without an account. Runs for a few minutes.
"""
from __future__ import annotations

import base64
import concurrent.futures
import datetime as dt
import gzip
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

PAPERS = {
    "npm": """@babel/core @babel/parser @babel/types @swc/core @types/node @types/react @typescript-eslint/parser acorn baseline-browser-mapping
        browserslist caniuse-lite core-js debug electron-to-chromium enhanced-resolve es-abstract esbuild eslint glob jest lru-cache
        minimatch nanoid next node-releases postcss prettier react rollup semver terser tslib typescript undici-types
        update-browserslist-db vite vitest webpack ws zod""".split(),
    "pypi": """aiohttp attrs black boto3 botocore certifi charset-normalizer click coverage cryptography filelock fsspec google-api-python-client
        google-auth hypothesis idna jinja2 mypy numpy packaging pandas pip platformdirs pydantic pydantic-core pygments pyright pytest
        regex requests rich ruff setuptools sphinx sqlalchemy typing-extensions tzdata urllib3 virtualenv wheel""".split(),
}


def ask(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "print_archive"})
    for wait in (2, 10, 30, 0):
        try:
            with urllib.request.urlopen(request, timeout=90) as f:
                return json.load(f)
        except OSError:
            if not wait:
                raise
            time.sleep(wait)
    raise AssertionError


def seconds(text: str) -> int:
    return int(dt.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp())


OLD_STYLE_UNTIL = seconds("2020-01-01T00:00:00+00:00")      # younger lockfiles write SHA-512 and no SHA-1


def npm(name: str) -> list[tuple[int, str, list[str]]]:
    """Without test versions ("-" in the name): npm has very many, and they almost never stand in a lockfile."""
    answer = ask("https://registry.npmjs.org/" + urllib.parse.quote(name, safe="@"))
    out = []
    for version, about in answer["versions"].items():
        when, dist = answer["time"].get(version), about.get("dist", {})
        if not when or "-" in version:
            continue
        hashes = {dist.get("shasum", "")[:16]} if seconds(when) < OLD_STYLE_UNTIL else set()
        for h in (dist.get("integrity") or "").split():
            hashes.add(base64.b64decode(h.partition("-")[2])[:8].hex())
        out.append((seconds(when), version, sorted(h for h in hashes if len(h) == 16)))
    return out


def pypi(name: str) -> list[tuple[int, str, list[str]]]:
    """Lockfiles of Python list all files of a version, so two files for each day of upload are enough.
    More files can follow months later (for a new Python): they are a newer issue of the same version."""
    answer = ask(f"https://pypi.org/pypi/{name}/json")
    out = []
    for version, files in answer["releases"].items():
        days: dict[int, list[tuple[bool, int, str]]] = {}
        for f in files:
            when = seconds(f["upload_time_iso_8601"])
            days.setdefault(when // 86400, []).append((f["packagetype"] != "sdist", when, f["digests"]["sha256"][:16]))
        for group in days.values():
            out += [(when, version, [h]) for _, when, h in sorted(group)[:2]]
    return out


def main(target: str) -> None:
    jobs = [(kind, name) for kind, names in PAPERS.items() for name in names]
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda job: (npm if job[0] == "npm" else pypi)(job[1]), jobs))
    lines = [f"# publication times from registry.npmjs.org and pypi.org, asked on {dt.date.today()}"]
    for (kind, name), issues in zip(jobs, answers):
        lines.append(f">{kind} {name}")
        lines += [f"{version.replace(' ', '_')} {when} {' '.join(hashes)}" for when, version, hashes in sorted(issues) if hashes]
    data = gzip.compress(("\n".join(lines) + "\n").encode("ascii"), 9, mtime=0)
    Path(target).write_bytes(data)
    versions = sum(len({version for _, version, hashes in issues if hashes}) for issues in answers)
    print(f"{len(jobs)} packages, {versions} versions, {len(lines) - len(jobs) - 1} entries, {len(data) / 1e6:.2f} MB")


if __name__ == "__main__":
    main(sys.argv[1])
