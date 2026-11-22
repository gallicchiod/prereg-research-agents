---
name: causal-audit
description: Use before publishing a number, issuing a verdict, or launching a run with new signal, feature or execution code. Checks that no decision uses data that did not exist at the moment of action, above all entry and exit prices.
---

# Causal audit

A historical replay must behave like live trading: no decision uses a datum that did not exist when the decision was
taken. This covers features, signals, filters, calendars, normalisations and, most often forgotten, the **entry and
exit prices**. Verify each point on the code and the data (file and line); do not infer. Write the result in the
report, point by point.

1. **Decision clock.** For every rule: at which bar and time is the decision born? Every feature has a timestamp
   at or before that time. Search for `shift(-n)`, centred windows, `rolling` without a closed side, joins on the
   whole day, and resamples that label a bar with its end but use it from its start.
2. **Entry and exit prices.** If the decision is born at the close of bar `j`, the first admissible price is
   `close[j]` or `open[j+1]`, never `open[j]`. The one exception is a limit level declared before (a limit order at a
   threshold computed at the signal). The same holds for exits, stops, contract rolls and the price used in costs.
   Tool: `python -m prereg_validation causality-check --trades trades.csv --bars bars.csv`
   (library: `prereg_validation.causality.check_trade_prices`).
3. **External data and calendars.** Use the time at which the datum was *known* (publication time), not the date it
   refers to. For periodic releases take the later of the scheduled time and the actual publication.
4. **Estimates and normalisations.** Fits, scalers, thresholds, quantiles and feature selection use only the
   training data of that fold; no full-sample statistics; no training window that touches the test block (purge
   overlapping labels, leave an embargo: `prereg_validation.walkforward`).
5. **Two-sided canary, before the verdict.** `prereg_validation.causality.clairvoyant_canary`: an oracle that only
   uses the past must NOT cash in (|z| < 4); an oracle that peeks one bar ahead MUST (z > 3). If the second fails the
   measurement is blind and a "clean" result is worthless. If the first fails the pipeline leaks the future.
6. **Causal replay.** Before publishing a number, replay with the causal entry; if the total changes, the number is
   not published. A parity check that does not compare prices and P&L is not a parity check
   (`prereg_validation.causality.parity_check`); a fixed point (two paths, same number) proves reproducibility, not
   causality.
7. **Tests.** Causality tests cover execution, not only signals. New code has at least one test that plants a
   look-ahead and watches it fail.

Outcome: "causal" only if all seven points are verified. Otherwise list what is missing; the run does not start or
the number does not come out.
