# Run notes, stage 1 (executor, 2026-11-22)

Facts only; nothing here interprets a result.

## Issuer pages re-opened on the run day

The four issuer pages listed in plan Sec. 6 were fetched over https (HTTP 200). On each, the label "Expense Ratio: Fees as
stated in the prospectus" showed the same figure as the plan's table (VLUE 0.15 %, QUAL 0.15 %, MTUM 0.15 %, ITOT 0.03 %).
No difference; `costs_factor_etf.json` is the plan's file.

## Description pages (plan Sec. 11, decision clock), copied on 2026-11-22

- Momentum (`Data_Library/det_mom_factor.html`): "To be included in a portfolio for month t (formed at the end of month
  t-1), a stock must have a price for the end of month t-13 and a good return for t-2." and "We use six value-weight
  portfolios formed on size and prior (2-12) returns to construct Mom."
- Value (`Data_Library/f-f_factors.html`): "SMB and HML for July of year t to June of t+1 include all NYSE, AMEX, and
  NASDAQ stocks for which we have market equity data for December of t-1 and June of t, and (positive) book equity data
  for t-1."
- Profitability (`Data_Library/f-f_5_factors_2x3.html`): "SMB, HML, RMW, and CMA for July of year t to June of t+1 include
  all NYSE, AMEX, and NASDAQ stocks for which we have market equity data for December of t-1 and June of t, (positive)
  book equity data for t-1 (for SMB, HML, and RMW), ..."
- Monthly series on the pages: through September 2026 (value, momentum, five factors).
