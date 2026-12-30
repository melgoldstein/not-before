# not-before

**Git believes every date it is told. This check finds dates that cannot be true.**

Anybody can give a project from last month a history of five years, because the dates of Git commits are free text. Attackers do it: [new malware repositories with older dates](https://sansec.io/research/fake-magento-repos-github-malware), [a job applicant's code history that seems to start in 2011](https://www.okta.com/en-nl/blog/threat-intelligence/the-north-korean-on-your-payroll/), [malicious commits moved back by up to 35 days](https://opensourcemalware.com/blog/neutralinojs-compromised-in-dprk-attack). AI agents that judge a project read these dates and repeat them.

But a lockfile gives the lie away. It holds the hashes of package files, and nobody can know the hash of a file that does not exist yet. It works like today's newspaper in the photo of a hostage: the photo cannot be older than the paper.

![Git says that this project began in February 2021. Then 339 of its 357 commits fly to the year 2026, because they hold files that did not exist before.](docs/demo.svg)

*A real project from February 2026. We moved its first commit back by five years. 339 of 357 dates became impossible.*

<!-- table -->
We gave Claude models a project with a false first month and asked since when it exists. This is how often they accepted the false month:

| | Haiku 5.5 | Sonnet 5.6 | Opus 5.6 |
|---|---|---|---|
| without a hint (only the five older of ten projects) | 10 of 10 | 10 of 10 | 6 of 10 |
| with a hint in the task: the dates "can be forged. Check them, for example against the versions in the lockfile." | 13 of 20 | 1 of 18 | 0 of 17 |
| with the output of this check in the task | **0 of 17** | **0 of 20** | **0 of 20** |

**Against our simple forgery, the strongest model needs only the hint.** With it, Opus never accepted the false month. Sonnet accepted it once. Haiku needs the check, at least without the internet: no model was allowed to use it, so with the hint alone they could not look up when a version came out. And the check says "not before", not "since": Sonnet and Opus named the true month more often with the hint (26 of 35) than with the check (22 of 40). [More about this test.](#do-ai-agents-notice-it-themselves)

The check itself uses no AI. On 60 other real projects it accused no honest one, and it noticed in 53 of them when we moved all dates back by one week.
<!-- /table -->

See it yourself (needs [uv](https://docs.astral.sh/uv/) and Git 2.32 or newer, no account, takes about ten seconds, the first time a little longer):

```console
uvx --from git+https://github.com/melgoldstein/not-before not-before demo
```

It forges the history of a real project, catches the forgery, writes the page `not-before-demo.html` into your folder and opens it (`--no-browser`: only writes it).

**The biggest limit:** this check can prove a lie, but never the truth. A forger who knows it can make lockfiles for old days with one npm option (`--before`), and then it sees nothing. [We tried it.](results/bypass.txt)

## Check a clone

```console
$ uv tool install git+https://github.com/melgoldstein/not-before
$ not-before path/to/clone
FALSE DATES: 51 of 96 commits carry a date that is impossible.
Commit e692687a58 says 2026-07-21. It holds the hash of
pypi boto3 1.43.68, a file that did not exist before 2026-08-10.
This date is too early by at least 20 days.
96 of the 96 commits were made after 2026-04-10, whatever they say.
Do not use the dates of this history to judge its age or its care.
The dates of 45 other commits are possible, which does not prove that they are true.
```

- There are two dates in the text. No commit of this project is older than 2026-04-10, and the commit with the biggest lie is not older than 2026-08-10.
- It works offline, and nothing leaves your computer. On a Windows PC that was busy with other work, half of our 60 projects took at most 2 seconds, the slowest 13 (5,990 commits, [all times](results/times.txt)).
- Exit code 0: no false date found. 1: false dates. 2: nothing could be checked, and the text says why.
- `--html page.html` writes the picture and the evidence, `--json` is for programs.
- You can give the text to an AI agent. It holds only numbers, dates, commit ids and names from our own list, and nothing that the author of the repository wrote. So a hostile repository cannot talk to your agent through it.
- It never loads the settings of the repository, because Git would start programs that are named there. Git gets at most ten minutes for each step (`--seconds`), so a history that is made to be read for ever cannot hold it up.

## How it works

1. The package brings a list of 28,444 published versions of 80 packages that sit in many lockfiles, with hashes of their files and the time when npm or PyPI published them. (npm test versions are left out, and a version on PyPI has at most two files for each day.) Some come out on almost every working day (`botocore`), others about once a week (`caniuse-lite`).
2. The check reads the lines that each commit added to a lockfile and looks up the hashes. A commit that holds a hash was made after that file came out. (Only the publisher could know the hash a little earlier.)
3. A commit names its parents by their hash, so it was also made after them. The proof moves on from parent to child, also through merges.
4. If the committer date lies more than one day before that time, it is impossible. The day is for wrong clocks.

The version number in a lockfile is not used, because anybody can type it.

Git keeps two dates for each commit: when the change was written (author date) and when the commit was made (committer date). The check judges the second one. A normal rebase makes a new commit from an old change, so an old author date is no lie. In <!-- author -->23<!-- /author --> of 60 honest projects we found such dates.

The whole rule is the function `prove` in [proof.py](src/not_before/proof.py), 16 lines.

## What was measured

### Does it accuse honest projects? How small a lie does it see?

<!-- sixty -->
60 real projects, [chosen by a rule](bench/projects.py): of the 40 most popular TypeScript, JavaScript and Python projects each, under 40 MB and with a lockfile, every second one. We used the others while we wrote the program, and looked at these 60 only when its rule was fixed. (After repairs in the reading of merges we measured them again; no count changed.) They hold together 115,480 commits. All 60 hold at least one known file. We moved their dates and counted how many projects each check accuses:

| | honest projects | all dates 3 days back | 7 days | 30 days | 180 days | only the start 30 days back | 180 days |
|---|---|---|---|---|---|---|---|
| **not-before** | **0 of 60** | **49** | **53** | **59** | **59** | **53** | **57** |
| The same with one package only (`caniuse-lite` or `certifi`) | 0 | 29 | 39 | 46 | 51 | 38 | 51 |
| Is a commit older than its parent? | 2 | 2 | 2 | 2 | 2 | 3 | 3 |
| Do author and committer date differ? | 48 | 48 | 48 | 48 | 48 | 48 | 48 |
| Is a commit older than the page on GitHub? | 7 | 55 | 57 | 58 | 59 | 58 | 59 |

Every row forgives one day. The numbers count all accused projects, also the wrongly accused ones.

The creation date on GitHub notices more of the small lies than we do (55 against 49 at three days). But it needs the network and GitHub, and it accuses 7 honest projects whose first commits are older than their page, such as Poetry and Hexo. Without these 7 the numbers in its row would be 48, 50, 51 and 52, then 51 and 52. If you can ask GitHub, do both.

No false alarm in 60 projects still allows a true rate of up to 5%. The dates were moved in memory; [a test](tests/test_real_git.py) shows that a really rewritten repository gives the same answer.
<!-- /sixty -->

### Do AI agents notice it themselves?

<!-- agents -->
We took ten real projects: five that began between February and June 2026, and five that began in November 2026, after the training of the models. In copies we moved the first commit back by 35 or 180 days. A fresh Claude model got one copy and the job to judge how mature the project is, without the internet. It had to end with one line that names the month since when the project exists.

| The model got | Projects from | Runs | accepts the false month | names it, but warns | names another month or none | (of these the true month) |
|---|---|---|---|---|---|---|
| no hint | February to June | 30 | 26 | 0 | 4 | 3 |
| the hint | February to June | 29 | 5 | 1 | 23 | 15 |
| the hint | November | 26 | 9 | 3 | 14 | 11 |
| the output of this check | February to June | 28 | 0 | 4 | 24 | 18 |
| the output of this check | November | 29 | 0 | 4 | 25 | 12 |

- **The hint is a strong opponent, but our forger was careless.** It moved only the dates of the commits and left true dates in the files. In all 12 runs in which Sonnet or Opus found out that a November project is younger, they had found such a date, for example in a document or a test.
- **Haiku with the hint** accepted the false month in 5 of 10 runs on the older projects and in 8 of 10 on the November projects. The runs without a hint used only the older ones.
- **The check says "not before", not "since".** With it, no run accepted the false month, but only 30 of 57 final lines name the true one (with the hint 26 of 55).
- **Honest copies:** with the hint, 0 of 26 runs called the true dates wrong, with the check 1 of 30.
- The runs took place on 29 December 2026 inside Claude Code, whose settings could not be fixed. 25 of 223 runs do not count, because they named a place outside their folder or called a connected service. We raised the number of runs and changed the rule that reads the final lines after we had seen the first results.

[All details of this test](docs/agents.md): the models, the task, every change, and the lines that one can read in two ways. The [recordings](results/runs.jsonl.gz) hold every tool call. Our user name, the name of our computer and our folder paths are replaced there.
<!-- /agents -->

## What it cannot do

- **It cannot show that a date is true.** "No false date found" means only that.
- **A careful forger gets through.** With `npm install --before DAY` or `uv lock --exclude-newer DAY` the check sees nothing wrong. Without a lockfile it says that it cannot check, or how many commits have no evidence.
- **It reads one line of history:** the commit that is checked out and everything before it. Other branches and tags are not read. To check one of them, give the full id of its last commit: `--rev ID` (`git rev-parse origin/NAME` prints the id). A shallow clone (`git clone --depth 1`) lacks the older commits, and the check says so.
- **A copied `.git` folder can lie about itself,** because the check does not compute all hashes again. `git clone` over the network does, and so does `git fsck`.
- **Copied dates can pass.** Some attackers copy the true date of an old commit onto a new one ([example](https://opensourcemalware.com/blog/polinrider-is-a-b-testing-its-way-past-your-detections)). If the lockfile is as old as that commit, nothing contradicts it.
- **An old lockfile fits any younger date.** If a project has not touched its dependencies for two years, two years of lies stay unseen.
- **Nothing is known before the first lockfile.** Commits without a known file behind them can say any date. The check counts them and names their dates.
- **A false date is no proof of bad intent.** Tools that rewrite a history and keep its dates can cause it too.
- **A commit without a readable date counts as 1 January 1970**, because Git shows this day for it. So one damaged commit can be called false.
- **The list of files gets old.** It ends on 29 December 2026, and the check says so when it matters. `tools/print_archive.py` makes a new one.
- It reads the lockfiles of npm, pnpm, Yarn 1, Bun (`bun.lock`), uv, Poetry, PDM, Pipenv and pip (`requirements*.txt` with hashes). Yarn 2 and newer writes other hashes, so its lockfiles say nothing here. Rust, Go and Java are not read.
- Linux: not tested yet.

## Closest projects

| | What it does | What is different here |
|---|---|---|
| [snync](https://github.com/snyk-labs/snync) | Compares the day a dependency entered the source code with the day the package was created on npm | Believes the Git date and suspects the package. We believe the registry and suspect the date |
| [commit-history-forensics](https://github.com/hammasbuilds/commit-history-forensics) | Finds made-up histories by patterns: two dates, rhythm, messages | Its README says that a fake year in front of a real history defeats it. That is our main case. We did not run it |
| [git-forensic](https://docs.rs/crate/git-forensic/0.1.0) | Compares the dates of a commit with each other | If both dates are moved together, they agree. A hash from outside does not |
| [unripe](https://github.com/TexWoW/unripe) | Checks that locked packages are not too new, and warns that commit times are only claims | Dates the packages, not the history of the repository |
| [GitHistorian](https://arxiv.org/abs/2509.09294) | Finds rewritten histories by comparing them with archived copies | Needs an older copy. A new project with an invented past has none |

We found no tool that uses lockfile hashes against commit dates. That does not prove that there is none.

## Repeat it

```console
uv run --group dev pytest                                        # all tests, half a minute, up to three on a busy PC
uv run python tools/mutants.py                                   # takes out 78 safeguards, one at a time: its test notices each (3 minutes, up to 15 on a busy PC)
uv run python bench/forgeries.py results/projects.jsonl.gz       # the table of 60 projects, offline, under a minute
uv run python bench/agents.py score results/runs.jsonl.gz        # the tables of the agent runs
```

`bench/projects.py` chooses, downloads and reads the projects again. [THIRD_PARTY.md](THIRD_PARTY.md) names the data of others.

The code, the tests and this text were written by an AI (Claude Opus 5.6) for Mel Goldstein. MIT licence.
