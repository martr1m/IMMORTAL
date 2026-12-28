# Exploratory freeze | 2026-12-28

This freeze applies only to the separate futures-exploratory workspace.
It does not register H03, open any formal holdout, or change Coinbase protocol.

## Frozen before directional scoring

- Universe: SPY and QQQ 5-minute RTH bars as labeled ETF proxies; ES=F / NQ=F / MES=F / MNQ=F continuous Yahoo series as labeled continuous-futures proxies. Daily SPY/QQQ/ES=F for swing diagnostics only.
- Interval: Yahoo 5-minute last ~60 calendar days; 60-minute last ~730 days; daily from 2000 where available.
- Execution: signal on confirmed bar close; fill next bar open; flatten by 15:55 America/New_York on day-trade rules.
- Costs (MES overlay on proxy points): $1.22 round-turn fees (TopstepX schedule 2026-09-30) + 1 tick ($1.25) slippage per side. Doubled-cost stress doubles fees and slippage.
- Seed: 20261228
- Minimum qualification evidence: 100 completed nonoverlapping trades. Below that, results are descriptive only.
- Holdout: last 20% of complete sessions, opened only after development scoring.
- Rejection: net expectancy <= 0 after costs, or doubled-cost net <= 0, or failure to beat matched random controls at the frozen percentile, or sample < 100.

## Mechanisms frozen for exploratory tests

1. E01 Failed 15-minute opening-range breakout fade
2. E02 15-minute opening-range continuation
3. E03 Initial Balance (60-minute) failure fade
4. E04 Overnight gap fade (inventory correction)
5. E05 Overnight gap continuation
6. E06 Session VWAP fade after 10:30 ET
7. E07 First-hour / last-hour momentum (Gao-style, hourly proxy)
8. E08 Prior-day high/low break continuation
9. E09 12-month daily time-series momentum (swing diagnostic; overnight hold)
10. E10 Cross-index: QQQ overnight return sign trades SPY RTH

Order-flow, Level 2, and news-direction systems are excluded: required data are unavailable and must not be fabricated from OHLC.

No parameter search is authorized after this freeze.
