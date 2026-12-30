"""The way around this check, done with the real npm: every invented year gets a lockfile that was made for its day.

    python bench/bypass.py        needs npm and the network; prints what the check says about the forgery
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from not_before.__main__ import check  # noqa: E402
from not_before.archive import Archive  # noqa: E402
from not_before.report import text  # noqa: E402

PACKAGE = '{"name":"x","version":"1.0.0","devDependencies":{"vite":"*","eslint":"*","typescript":"*","@babel/core":"*"}}'
NPM = [shutil.which("npm") or "npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund"]

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    for name, before in (("careless", False), ("careful", True)):
        repo = Path(tmp, name)
        repo.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
        for day in ("2022-03-01", "2024-06-01"):
            (repo / "package.json").write_text(PACKAGE)
            (repo / "package-lock.json").unlink(missing_ok=True)
            subprocess.run(NPM + ([f"--before={day}"] if before else []), cwd=repo, check=True, stdout=subprocess.DEVNULL)
            (repo / "day.txt").write_text(day)
            when = f"{day}T12:00:00+0000"
            env = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True, env=env, capture_output=True)
            subprocess.run(["git", "-c", "user.name=A", "-c", "user.email=a@example.com", "commit", "-qm", "x"], cwd=repo, check=True, env=env)
        print(f"--- {name} forger ({'npm install --before DAY' if before else 'npm install'})\n{text(check(repo, Archive.load()))}\n")
