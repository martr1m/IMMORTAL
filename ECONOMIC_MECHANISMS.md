# ECONOMIC_MECHANISMS

Twenty-six mechanisms from the brief were screened. Parameter changes were not counted as new ideas.

## Stronger public literature, still not a retail futures proof

- Overnight inventory / overnight-versus-intraday return splits
- Intraday momentum from the first part of the session into the last part
- Time-series momentum at daily-to-monthly horizons
- Institutional rebalancing and closing-auction pressure

Several of those need overnight or auction access that the studied prop rules restrict.

## Tested here with free OHLC proxies

Failed opening-range breaks, opening-range continuation, Initial Balance failure, gap fade, gap continuation, VWAP fade, last-hour momentum, prior-day breaks, daily time-series momentum, and a simple cross-index overnight sign rule.

## Not tested

Opening-auction imbalance, liquidity sweeps with absorption, passive replenishment, aggressive exhaustion, anchored VWAP after verified events, news delay, earnings repricing, and breadth divergence. Those need imbalance feeds, Level 2, or event tapes that were not available. Candles were not used to invent them.

## Common rejection reasons

- No identifiable counterparty who must trade at a bad price
- Edge smaller than ordinary retail delay and MES friction
- Prop flatten rules remove the holding period the paper assumes
- Published magnitudes come from stocks or other samples, not MES
