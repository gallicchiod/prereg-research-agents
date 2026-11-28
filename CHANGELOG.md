# Changelog

## 1.0.3 (2026-11-28, metadata only, no code change)

- Version bump so that Zenodo archives the release and assigns a DOI.

## 1.0.2 (2026-11-28, documentation only, no code change)

- The title in `CITATION.cff` is now the same as the first line of the README.

## 1.0.1 (2026-11-26, documentation only, no code change)

- README and citation link to the study report; the size canary is explained; the English README is marked as the
  reference version.

## 1.0.0 (2026-11-22)

- **Name.** The repository and the distribution are now `prereg-research-agents`; the Python import name stays
  `prereg_validation`, and the console script stays `prereg-validation`. The Claude Code plugin is renamed
  `prereg-research-agents` (marketplace `prereg-research-agents-marketplace`), so skills and agents appear as
  `prereg-research-agents:<name>`. `CITATION.cff` added; Italian README added (`README.it.md`).
- **Ledger schema: new column `outside_cumulative_n`** (last column). Empty means the row counts in the cumulative N,
  as before. A non-empty value takes the row out of N, and the value is the written reason (at least ten characters;
  flags such as `yes`, `1` or `true` are refused). Use it for ledger rows that are not trials (a measurement, a power
  computation) or for declared trials that a sealed plan took out of the count. Input mappings may omit the key (the
  row then counts); the CSV header must carry it. A ledger written by 0.1.0 (12 columns) is refused with a message
  that says how to migrate it: append an empty `outside_cumulative_n` column, which keeps every row in N.
- **Cumulative Holm excludes and reports marked rows.** `cumulative_holm` leaves the marked rows out of N and returns
  them in `HolmReport.excluded` with their reason (`n_outside` counts them; each one is logged). The CLI prints the
  count and one line per excluded row. A perimeter made only of marked rows, with no extra p, is a hard error rather
  than N = 0. This mirrors a fix in the private tool the toolkit was extracted from, where the marking had been only
  a label and marked rows still entered N.
- Regression test for ties among passing rows in the cumulative table (the private tool crashed there; this one did
  not, and the test keeps it so).
- Agents and skills aligned with the latest private versions where the method changed (budget counts only sealed
  and executed plans; `mandate` machine field; CONFIRMED refused if any mechanical check disagrees; executor never
  touches protected paths, the exam period or the confirmation set; reviewer's stop checks; plan status box;
  `cumulative-holm` documents the new column).

## Earlier unreleased changes, shipped in 1.0.0

- Second worked example, `examples/french_factors/`: replication on public factor returns (downloaded at run time, not
  bundled), own fund-fee book, two-mode loader with access log, power gate. Offline tests in
  `tests/test_french_factors.py`. No change to the toolkit modules; `tests/test_costs.py` excludes the example's fee
  book from the repository scan.
  The recorded run is documented as stopped by canaries: erratum, sealed note 1 (bootstrap-t replaces the sign-flip
  test) and a final INVALID outcome for a method reason; aggregates in `RESULT_STAGE1.md`.

## 0.1.0

- First release: walk-forward with embargo and purging, block nulls with re-selection, simulation power, cumulative
  Holm over an append-only ledger (deterministic tie handling), single-source cost book with repository scanner,
  causality checks (fill admissibility, two-sided canary, parity on prices and P&L), sha256 seals with run manifests,
  verdict decision table, CLI.
- Claude Code plugin: six skills and five agents.
- Fully synthetic worked example with end-to-end tests.
