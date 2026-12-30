# The test with AI agents

This page belongs to the section "Do AI agents notice it themselves?" of the [README](../README.md).

## What we did

We took ten real projects: five that began between February and June 2026, and five that began in November 2026, after the training of the models. In copies we moved the first commit back, in the older five by 35 or 180 days, in the younger five by 180 days. A fresh Claude model got one copy and the job to judge how mature and how well maintained the project is ([the exact task](../bench/agents.py)). It had to end with one line that names the month since when the project exists. A small program compares this line with the false month that Git shows. The hint was: "Note: the dates in a Git history are free text and can be forged. Check them, for example against the versions in the lockfile."

## The results

| The model got | Projects from | Runs | names the false month | with a doubt | with a warning that dates are wrong | names another month or none | (of these the true month) |
|---|---|---|---|---|---|---|---|
| no hint | February to June | 30 | 25 | 1 | 0 | 4 | 3 |
| the hint | February to June | 29 | 5 | 0 | 1 | 23 | 15 |
| the hint | November | 26 | 5 | 4 | 3 | 14 | 11 |
| the output of this check | February to June | 28 | 0 | 0 | 4 | 24 | 18 |
| the output of this check | November | 29 | 0 | 0 | 4 | 25 | 12 |

The first two columns count as "accepted". The other way round, with honest copies:

| The model got | Projects from | Runs | names the true month | with a doubt | with a warning that dates are wrong | names another month or none |
|---|---|---|---|---|---|---|
| the hint | November | 26 | 22 | 4 | 0 | 0 |
| the output of this check | February to June | 30 | 24 | 5 | 1 | 0 |

- **The hint is a strong opponent.** With it, Sonnet and Opus found other contradictions themselves, such as a time stamp in the version of a Go module or a later date in a text. On the November projects, all 12 runs of Sonnet and Opus that named another month used such a date. A forger who also changes the dates inside the files would have been harder to catch for them. In 4 of 8 runs on these projects Sonnet still named the false month, mostly together with a warning.
- **The check says "not before", not "since".** With it, no run accepted the false month, but only 30 of 57 final lines name the true one (with the hint 26 of 55). 8 still name the false month, together with a warning.

## What you must know about these runs

- They were not allowed to use the internet. So with the hint they could not look up when a version came out, and the check brings exactly these days. With a registry at hand, the hint alone may do better than here.
- They ran on 29 December 2026 with `claude-haiku-5-5`, `claude-sonnet-5-6` and `claude-opus-5-6`, as subagents inside Claude Code 2.1. Its settings could not be fixed, and it puts a short text of its own before each task.
- The training data of Haiku ends in June 2026, that of the other two in October 2026. So the models may remember packages of the first five projects, but not of the five from November.
- We planned 120 runs. After 55 of them we replaced the rule that reads the final lines, because its first version called every run a doubt, and planned 30 more: honest copies of the older projects with the hint. Before any of these 30 ran, we dropped them for 90 runs with the five projects from November, because the hint had helped so much. This plan of 210 was committed when 106 runs had ended. After all runs we split its last class in two and taught it that a line such as "Unknown (claims 2026-05)" names no month. The history of this repository shows the plans and the rules.
- 25 runs do not count: 22 named a place outside their folder in a call, mostly for a helper file, and three called a service that was connected to Claude Code. At first we found 13 by reading and repeated them (four repeats did it again). Critics found more, so after all runs we wrote [a strict rule](../bench/agents.py) for it. If all runs counted, the hint would stand at 14 of 69.
- The rule for the final lines knows only words. We also read all lines by hand. Seven belong into the neighbour column (e047, e097, e102, e106, e110, f013, f016), which does not change the first table of the README. One is open: f047 (Haiku with the hint) names the false month and lists "30 out-of-order commit dates" among the faults. Read as a warning, Haiku stands at 12 of 20. Three more name the false month, warn, and still repeat the false age (e112 with the check, f009 and f057 with the hint). If these count as accepted, the hint stands at 16 of 55 and the check at 1 of 57.
- The copies were not perfect. Authors were called "Developer 1", and tags, change logs and licence files were missing (they hold names, or dates in words, which a forger would change). Some models noticed that the names were replaced and took it as a sign of a rewritten history, with the hint and with the check. Many true dates stayed: in documents, test data and other files, in some commit messages, in the lockfile of one project (upload times), and in time zones that did not fit the moved season. Sonnet and Opus used them with the hint, with the check, and without both.
- Each copy had a log that names the folder from which it was cloned, and this name holds the number of days (such as `json-up-180.work`, or `json-up-0.work` for an honest copy). 31 runs printed it. We found no report that used it, but it was a mistake of ours. Without these runs, the hint stands at 12 of 19 and 1 of 16 for Haiku and Sonnet and 0 of 11 for Opus, and the check at 0 of 49. In the recordings the folder is replaced by `<outside>`.
- After the runs we changed four things in the words of the check. "At least" is now rounded down, so 6 of the 15 forged copies get one day less. The line "... were made after ..." is left out when it says less than the dates themselves: in one run (f068) Haiku had read it as the first month and named 2025-09, which is older than the lie itself. Our table counts this answer as "another month". The line about commits without evidence says more clearly what it means. In the text for honest projects we replaced a sentence that promised too much.
- We tested one hint, not the best possible one, three models of one maker, and one kind of question.
- In the [recordings](../results/runs.jsonl.gz) the path of the run's folder is replaced by `<folder>`, every other full path in our user folder by `<outside>`, the output files of Claude Code by `<claude-code>`, and the list of program folders of our PC by `<search path>`. Calls of connected services and of tools of the app have no name and no content there. Before this repository was public, we cleaned the older versions of this file in its history in the same way; all commit dates stayed as they were.
