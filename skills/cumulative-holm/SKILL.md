---
name: cumulative-holm
description: Use when writing a new plan on an already-studied instrument, when reading a "good" p-value, or when closing a campaign. Counts every trial already made on the same perimeter in the ledger and applies Holm on the cumulative N, not only on the campaign's N.
---

# Cumulative Holm

Each campaign corrects for its own N. But thousands of trials may already have been made on the same instrument,
and a p that passes inside its family may not pass against everything that has already been looked at. This skill
gives the honest number.

1. **Perimeter.** First look at the values of the ledger's `instrument` column: the same underlying can appear under
   several names. Then declare the perimeter: one instrument, or a family of campaigns.
2. **Computation.**
   `python -m prereg_validation holm --ledger <ledger.csv> --instrument <X> [--instrument <Y> ...]
   [--campaign <text>] [--alpha 0.05] [--extra-p <p> ...]`
   - every row in the perimeter enters N, unless it is marked explicitly in the `outside_cumulative_n` column,
     whose value is the written reason (a measurement or a power computation logged in the ledger, a trial a
     sealed plan took out of the count). Marked rows are listed in the output with their reason, never dropped
     in silence; a flag such as `yes` is refused, and a perimeter of marked rows only is an error;
   - rows without a p (cells counted by a plan but never run) enter with p = 1: N does not shrink to the cells that
     have a p;
   - `--extra-p` adds trials not yet appended to the ledger;
   - it prints cumulative N, how many rows had no p, how many were marked outside N, the rank-1 threshold and the
     trials that pass.
   Ties between p-values are ranked deterministically (stable order), so equal p-values never crash or reorder.
3. **Use.**
   - **In a new plan** (skill `sealed-plan`): write the cumulative N and rank-1 threshold in the plan, and compute
     power against that threshold too. The verdict criterion stays that of the sealed family.
   - **At close** (skill `campaign-close`): next to the Holm result on the plan's N, write the result on the
     cumulative N. If they diverge, say which cell passes only inside its own family.
4. **Limits to write.** The ledger counts registered trials. Unregistered exploration would widen N and cannot be
   seen: list it in the ledger's reconciliation note. With several working trees the ledger may diverge between
   branches: state which ledger file (path and sha256) was read (`prereg_validation.ledger.ledger_sha256`).
