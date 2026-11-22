# Synthetic momentum example

Everything here is synthetic: no market data, no real instrument, no real cost figure.

Files:

| file | role |
|---|---|
| `generate_data.py` | seeded generator of 1-minute bars (documented in its docstring), with or without a planted effect; also generates the synthetic prior ledger |
| `costs_example.json` | the single cost source for the fictitious `EXAMPLE` future (all numbers invented; sources point to `example.invalid`) |
| `rule.py` | the frozen rule: decision at the close of bar `L-1`, entry `open[L]`, exit `close[L-1+H]`, grid `L in {15,30,60}` x `H in {30,60}`, one selection per fold |
| `recompute.py` | the validator-style recomputation from raw files |
| `run_example.py` | the orchestrator (power -> seal -> data -> canary -> null -> ledger -> Holm -> verdict) |

## The generator

Per minute `r ~ N(0, 2 bps)`; bar open = previous close x `exp(N(0, 0.3 bps))` (first bar of a day: an overnight gap
`N(0, 10 bps)`); close = open x `exp(r)`. With a **planted effect** `e`, a drift totalling `e` bps is added over minutes
30-89 of each session in the direction of the first 30 minutes' return. With `e = 0` there is no link between morning
and afternoon. Same seed, same bars, bit for bit (`tests/test_example.py`).

## Run

```bash
python examples/synthetic_momentum/run_example.py [--world no_effect|planted_effect|both] [--out DIR]
```

Output per world in `out/<world>/`: `manifest.json` (plan hash, seed, versions, data hash, output hashes),
`bars.csv`, `trades.csv`, `null_draws.npy`, `ledger.csv`, `results.json` (schema `research_results_v1`),
`VERDICT.md` / `verdict.json`. At the top level: `plan.md`, `plan.md.seal.json`, `power_before_data.json`,
`prior_ledger.csv`.

## Reading the result

- The plan states the effect sought (5 bps gross per trade), the power against the cumulative threshold and the MDE at
  80 % *before any bar exists*.
- `results.json` holds both canary z-values, the two p-values with their null size, attribution (the static
  exposure explains almost none of the P&L), the cost book hash and `holdout_accessed: false`.
- In the planted world the primary p is the smallest a 1 999-draw null can give (1/2000). That is a property of the
  construction (a strong planted effect), not a claim about real markets.
- The verdict role is played by `prereg_validation.verdict.decide` on recomputed facts. In real work this is the
  `validator` agent, in a fresh context.

## Caveats

The synthetic world is far simpler than any market: independent returns, one clean effect, no regime change. The
example shows that the machinery rejects noise and finds a planted effect, nothing more.
