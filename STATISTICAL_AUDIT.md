# STATISTICAL_AUDIT

Exploratory only. Freeze digest: `e732285c2a8fa037bd3316ccf1e7452cad14cac10b72f8ddc784123397e07b29`

## Qualification rule

A candidate needed all of the following:

- at least 100 completed nonoverlapping trades
- positive mean net after frozen costs
- positive mean net after doubled costs
- matched-control percentile at least 95

No candidate met that set.

## Results that reached 100 trades

**E07 last-hour momentum, SPY 1-hour proxy, development sample**

- 575 trades
- mean net −$5.51 per 1 MES-equivalent
- doubled-cost mean −$9.23
- bootstrap 95% interval about [−$9.46, −$1.32]
- disposition: reject

Independent reconstruction in `REPRODUCTION/independent_e07.py` matched n=575 and the same mean.

**E09 12-month daily time-series momentum, SPY daily**

- 6532 overlapping daily diagnostics
- mean net negative after the MES cost overlay
- overnight hold is incompatible with the day-trade prop rules studied
- disposition: reject

## Results with fewer than 100 trades

SPY and ES 5-minute development samples produced 28–45 trades per rule. Some means were positive. Bootstrap intervals for several of those means included zero or were wide. Sample size blocks qualification. Positive 40-trade averages are not evidence of an edge.

Exploratory 5-minute holdout slices had 9–12 trades each. They were opened only after development scoring and remain descriptive.

## Multiple testing

Ten frozen mechanisms were examined. Deflated Sharpe calculations on short samples are not used as a pass. The only large intraday sample failed on raw net expectancy.

## Null and no-edge checks

Synthetic prop Monte Carlo with zero-mean daily P&L produced low pass and payout rates and negative expected value versus never buying. That scenario is a software and economics check, not a market result.

## What would change the audit

A new frozen rule with at least 100 independent trades, positive net after doubled costs, and a predeclared control comparison, followed by a sealed holdout and forward paper observation. That work is not done.
