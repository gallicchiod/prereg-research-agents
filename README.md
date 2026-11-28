# prereg-research-agents — doing quantitative research with AI agents without fooling yourself

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24624347.svg)](https://doi.org/10.5281/zenodo.24624347)

Research on methods for running quantitative research with separated AI agents and pre-registered plans, carried out by Dennis Gallicchio, closed in November 2026.

**What was done.** This toolkit was extracted from a study, run up to November 2026, on a retail trader's chances in micro
futures. It turns the method that study ended up with into a small, generic Python package and a Claude Code plugin:
validation of sealed plans (sha256 and UTC time, checked at the start and the end of every run), null hypotheses
that repeat the whole selection inside every replica, simulation-based power, Holm correction over the cumulative
ledger of every trial ever made on a perimeter, an append-only ledger, costs from a single source file with a
repository scanner that fails closed, and a causality check that covers entry and exit prices, not only signals. The
plugin carries the workflow as 6 skills and 5 agents with separated contexts (a proposer that never sees results, an
executor that never sees the draft or the holdout, a validator that recomputes from raw files with its own code).
Two worked examples are included: one fully synthetic, one on public data downloaded at run time.

**Main conclusions.** In the study, the method mostly worked as a safety net rather than as prevention: in an
earlier agents' error log (16-18/09/2026, an earlier set of roles), 55 of 65 rows name the validation agent as the
finder; later errors of the numbered list (a null different from the sealed one, a canary changed by the executor
without an amendment, a sealed test that did not cover the faulty function) were caught after the fact, and for
the first of them (entry 41) the list does not say by whom. Other errors show that the procedure does not enforce itself (documents truncated by an
automatic edit, method choices made after seeing counts). According to the project's documents none of these errors
changed the conclusion of a trial, though some changed the status of a measurement. Several lines of the study were
closed because no test could reach sufficient power, instead of being run anyway. In the two examples here, the
synthetic one separates a planted effect from its absence (CONFIRMED against FALSIFIED), and the one on public factor
data was closed INVALID by its own canaries before the test window was opened. The toolkit does not find strategies; it
blocks some of the ways a researcher, human or agent, can fool themselves.

> **Related repository**
> [`retail-futures-edge-study`](https://github.com/gallicchiod/retail-futures-edge-study): the study this toolkit
> comes from: report, ledger of the trials, errata, code of the two phases (LSTM chain and staged pre-registered
> pipeline), no data.

Italian version: [`README.it.md`](README.it.md) (this English version is the reference).

## Quick start

```bash
git clone https://github.com/gallicchiod/prereg-research-agents && cd prereg-research-agents
python -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest -q                                      # 104 tests, no network
.venv/bin/python examples/synthetic_momentum/run_example.py       # whole method on synthetic data, a few seconds
claude --plugin-dir .                                              # load the skills and agents in Claude Code
```

The example ends with two verdicts, one per synthetic world: `no_effect: FALSIFIED` and `planted_effect: CONFIRMED`.

## What it is for

The idea: write the hypothesis, the null, the power and the cost source down and seal them *before* the data is
touched; run with a causal pipeline; correct for **every** trial ever made on the same perimeter; and let a
separate role recompute everything from raw files before a verdict is issued. The package checks a research pipeline
from the outside; the plugin gives AI agents the roles and checklists to follow that discipline.

## Where it comes from

The method was built, error after error, during the study linked above (micro futures on Nasdaq 100, S&P 500 and
gold at retail costs, closed in November 2026 without a net edge found). The study's own code stays with the study;
this repository is a generic rewrite of the validation layer and of the agent definitions, with every project path,
instrument and cost removed. The study's [report](https://github.com/gallicchiod/retail-futures-edge-study/blob/main/report/RESEARCH_REPORT.md) (sections 6 and 7) explains why each rule exists; this repository
only carries the rules.

## What it contains

### Python package `prereg_validation`

| module | what |
|---|---|
| `walkforward` | expanding / rolling walk-forward folds with embargo and purging of overlapping labels |
| `nulls` | seeded (`SeedSequence.spawn`) permutation / sign-flip nulls by block (session, day); `reselection_null` is built so that the **whole** selection + evaluation is repeated in every replica (the code checks that the selection function is called once per replica, not what it does); exact p with the +1 correction |
| `power` | simulation-based power, minimum detectable effect, required sample size |
| `holm` | Holm step-down, and **cumulative** Holm over a CSV ledger of all trials on a declared perimeter (rows never run count with p = 1; rows marked `outside_cumulative_n` leave N only with a written reason and are reported; ties handled deterministically) |
| `ledger` | append-only CSV ledger, one row per trial, schema validation, builder from `results.json` |
| `costs` | single-source cost book (JSON), reader that refuses out-of-band prices, repository scanner that fails closed on hand-written cost literals |
| `causality` | entry/exit price admissibility on a trade table vs a bar table, two-sided clairvoyant canary, parity check on prices **and** P&L |
| `seal` | sha256 seal of a plan with UTC time; verified at the start and at the end of a run; run manifest |
| `verdict` | vocabulary CONFIRMED / FALSIFIED / INCONCLUSIVE / INVALID and a deterministic decision table |

Command line: `python -m prereg_validation {seal,verify,holm,ledger-check,cost-check,causality-check}` (also
installed as `prereg-validation`).

### Claude Code plugin

| skills (`skills/`) | agents (`agents/`) |
|---|---|
| `sealed-plan`, `run-launch`, `causal-audit`, `cumulative-holm`, `campaign-close`, `stage-cycle` | `proposer`, `executor`, `validator`, `archivist`, `critical-reviewer` |

The three main roles have **separated contexts**: the proposer never sees results; the executor never sees the draft
proposal or the holdout; the validator recomputes from raw files with its own code, has a veto, and never proposes
the next test. The archivist keeps lineage and documentation append-only; the critical reviewer reads finished work
and reports defects with file and line, without a verdict on merit.

### The ledger

One row per trial, columns `trial_id, date, campaign, instrument, variant, params, seed, data_hash, metric, p_value,
status, source, outside_cumulative_n`. A trial that a plan counts but never runs has `status =
counted_not_executed` and an empty p, and enters the cumulative N with p = 1. The last column is normally empty; a
row leaves N only when it carries a written reason there (for instance a power computation logged in the ledger), and
the Holm output lists every such row. Ledgers written by version 0.1.0 lack the last column and are refused with a
migration hint (see `CHANGELOG.md`).

## Install

```bash
python -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest -q
```

Requires Python 3.10+, numpy 1.24+, pandas 2.0+ (pytest 7.4+ for the tests). The tests need no network.

### Installing the plugin

It was verified against Claude Code 2.1.294.

- **For one session**, from any directory: `claude --plugin-dir /path/to/this/repo`. Skills appear as
  `prereg-research-agents:<skill>` and agents as `prereg-research-agents:<agent>`.
- **Permanent install**: the repository also carries a marketplace manifest (`.claude-plugin/marketplace.json`).
  Add it with `claude plugin marketplace add <path-or-repo>` and then
  `claude plugin install prereg-research-agents@prereg-research-agents-marketplace`. (Check with
  `claude plugin --help` on your version.)
- **Validate** the manifests and components: `claude plugin validate . --strict`.

## A complete example, from the beginning to the verdict (no paid data)

`examples/synthetic_momentum/` runs the whole method on seeded synthetic 1-minute bars of one fictitious
instrument. One command, about ten seconds, no network:

```bash
python examples/synthetic_momentum/run_example.py          # writes examples/synthetic_momentum/out/
```

What happens, in this order (see `examples/synthetic_momentum/README.md` for the details):

1. **Costs.** `costs_example.json` is the only place where costs live (synthetic numbers, instrument `EXAMPLE`).
   The cost book is validated and the folder is scanned for hand-written cost literals; either failing stops the run.
2. **Power, before any data.** The generator is simulated under the effect the plan wants to detect, the
   re-selection null is built once, and power against the *cumulative* rank-1 Holm threshold is computed.
3. **Plan, sealed.** `out/plan.md` is rendered with those numbers and sealed (`plan.md.seal.json`).
4. **Data and run.** Only now are the bars generated (two worlds: with and without a planted effect). The run
   verifies the seal, registers the data hash, runs the **two-sided canary**, then the frozen rule (six variants, one
   selection per walk-forward fold) with the **null re-selecting inside each replica**.
5. **Causal check.** Every entry (`open[j+1]`) and exit price in `trades.csv` is checked against the bars.
6. **Independent recomputation.** `recompute.py` shares no code with the rule: it looks prices up by timestamp in the
   raw bars, recomputes costs from the cost book, and the two tables are compared on prices *and* P&L.
7. **Ledger and cumulative Holm.** The two declared p-values are appended to a ledger that already holds 20
   synthetic earlier trials (4 never run); Holm is applied on the cumulative N = 22.
8. **Verdict.** `out/<world>/VERDICT.md`: the world without effect is **FALSIFIED**, the world with the planted
   effect is **CONFIRMED** (reference run: primary p = 0.1460 vs 0.0005; the second is the smallest p a
   1 999-draw null can give). Both are tests in `tests/test_example.py`.

### Second example: a replication on public data, stopped by its canaries

`examples/french_factors/` applies the method to value, profitability and momentum factor returns of the Kenneth R.
French Data Library, net of factor-ETF fees, with a calibration window physically separated from the test window and
a power gate that stops the run before the test window is loaded if the declared effect cannot be detected. The data
is **downloaded at run time** (network needed the first time) and never bundled: `data/` and `out/` are git-ignored.
In the recorded run a size canary (the test's false-rejection rate) stopped the sealed test, a sealed amendment replaced it, and the size and planted
canaries failed again for two of the three factors, so the example closed as **INVALID**: an example of the stop
rules working, not of a finding. It is a replication, not a discovery, and not investment advice. See
`examples/french_factors/README.md`; its offline tests use a synthetic file layout.

## Design principles

1. Seal first, then look. A sealed file never changes; an edit makes the run INVALID.
2. Three roles with separated contexts; the validator has the last word and a veto.
3. Causal prices: a decision at the close of bar `j` fills at `close[j]` or `open[j+1]`, never `open[j]`.
4. The null repeats the whole selection in each replica, and preserves the exposure.
5. Correct for everything ever tried on the perimeter, including trials that were counted but never run; a row
   leaves the count only with a written reason, and is reported.
6. One cost source; a cost literal anywhere else fails the build.
7. Hard errors, never silent fallbacks.

### A pitfall worth knowing

A net-long strategy on a drifting asset beats a zero-centred sign-flip null by drift alone, even with no timing
skill. `nulls.exposure_neutral_mean` removes the static-exposure component, and a null that permutes positions (not
returns) preserves exposure. `tests/test_nulls.py::test_net_long_strategy_pitfall_documented` shows both.

## Limits: what it does NOT do

- It does **not find strategies**. It checks a measurement; it does not suggest what to measure.
- It is **not a backtester**: you bring your own pipeline; the toolkit checks it from the outside.
- It is **not a data source**: no market data ships with it. The first example is fully synthetic; the second
  downloads public data at run time and bundles none.
- It gives **no guarantee of profitability**. A CONFIRMED verdict means "this measurement survived these checks",
  not "this will make money". The verdict stays a research hypothesis.
- It does **not make the agents obey**. In the study the procedure did not enforce itself: most errors were caught
  afterwards by another role, not prevented. The separation of roles is a safety net, and it works only if the
  validator really recomputes from raw files.
- The cumulative correction is only as good as the ledger: exploration that was never registered widens the true N
  and cannot be seen.
- The statistical choices are **opinionated** (exact Monte-Carlo p, Holm over the cumulative record, power gate at
  60 %, canary thresholds 4 and 3). They are defaults you can disagree with, but disagreeing should be written in a
  sealed plan, not decided after seeing the numbers.
- The cost scanner is a set of regular expressions: it blocks a class of mistakes, it does not prove their absence.
- **Verdicts are stricter than in the study.** `verdict` returns INVALID below the power gate. In the study, trials run
  below 60 % power by the author's written order were judged INCONCLUSIVE (the MNQ system at 8 %); the toolkit does not
  reproduce that exception. Its ledger has its own columns: the study's ledger must be converted before use.

## Citation

See [`CITATION.cff`](CITATION.cff).

## Licence

Apache-2.0, see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).
