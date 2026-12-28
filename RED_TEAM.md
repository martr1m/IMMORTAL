# RED_TEAM

## Attacks on the work

1. **Selection bias.** Ten rules were scored. Even a lucky 40-trade winner would be suspect. The register keeps every disposition.
2. **Proxy error.** SPY 5-minute bars are not MES. A positive SPY result could vanish on futures.
3. **Lookahead.** Same-bar fills and incomplete-session filters can leak. The engine fills next open and drops the incomplete last session from completed scoring.
4. **Cost understatement.** One tick per side may be light around the open. Doubled costs were applied. E07 still failed.
5. **Control mismatch.** The random control used session buy-hold nets, not time-matched entries. That control is weak. It was not used to qualify any short-sample rule.
6. **Prop Monte Carlo IID assumption.** Real daily P&L is dependent. The no-edge result is a warning, not a calibrated pass rate.
7. **Pine not loaded in TradingView.** Offline review cannot prove the charting platform’s session engine.
8. **Missing local policy files.** Formal gates could not be re-read from `lab/future/*`.

## What survived

Software tests for next-bar fills, gap stops, exact drawdown, payout arithmetic, and E07 independent reconstruction.

## What did not survive

Any claim that a profitable futures strategy has been found.
