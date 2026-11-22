---
name: run-launch
description: Use BEFORE launching any run (measurement, sweep, training, backtest, campaign). Pre-launch checklist - four questions, parallel sessions, sealed plan, cost check first, short run before the long one, detached launch, annotation of models and effort.
---

# Launching a run

Every point exists because skipping it once produced a wrong number. If a point does not apply, write why in the
run log.

1. **Four questions, written in the log before launch.** Which config does it use? What does it overwrite (list the
   files)? Was the verdict I rely on given on THESE files, or did something rewrite them since? If a gate flagged
   something, did I verify by regenerating rather than deducing?
2. **Parallel sessions.** `git status` and recent mtimes in the run's working tree. A changed file you did not touch
   means someone else is working there: stop and ask; do not checkout or stash their files.
3. **Sealed plan.** The run executes a plan that is already sealed (file and sha256 recorded):
   `python -m prereg_validation verify <plan>`. Same cells, same data, same nulls, same N. A cell outside the plan
   is not run.
4. **Costs.** If the run uses costs, the cost check runs first and fails closed:
   `python -m prereg_validation cost-check --book <cost book> --repo <repo root> --allowlist <allow-list>`.
   Non-zero exit = the run does not start. New files must be tracked or at least visible to git (the scanner reads
   tracked and untracked-not-ignored files). The book's sha256 goes in the log and in the report.
5. **Money on prices.** If the measure is in money, the break-even threshold is computed on the amplitude the side
   really captures, not on the nominal width of a barrier. Print both for one horizon and require the same order of
   magnitude before launching.
6. **Short before long.** First a measurement of an hour or two at most (one seed, one window, gross) that could
   already falsify. The long run starts only if the short one does not close the question, with estimated duration
   and cost written down and the owner's go.
7. **Launch detached from the editor**, with the job runner of your platform (for example
   `systemd-run --user --collect --unit <name> ...` on Linux). Not `nohup`/`setsid` inside the editor's process
   group. Always use the project interpreter explicitly, never a bare `python`.
8. **While it runs:** no commits in the run's working tree (a commit in the middle of a chain of steps breaks
   bit-for-bit repeat checks). One monitor with a filter that catches both the end and failures; then wait for the
   notification instead of re-reading the log.
9. **Note for the final report** the model and effort of the session and of each subagent, and the plan usage read at
   the start.
