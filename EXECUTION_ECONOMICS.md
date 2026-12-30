# EXECUTION_ECONOMICS

## MES contract

- CME: $5 × S&P 500, tick 0.25 = $1.25.
- TopstepX schedule dated 2026-09-30: MES round turn $1.22 ($0.50 commission + $0.70 exchange + $0.02 NFA).

## Frozen research cost

- Fees $1.22 round turn
- Slippage assumption: 1 tick per side = $2.50
- Baseline round-trip friction: $3.72
- Doubled-cost stress: $7.44

This is a conservative research overlay, not a measured fill study.

## Proxy conversion

SPY point changes were scaled by 10 to approximate S&P points, then by $5 for one MES. That conversion ignores basis, roll, and futures session hours.

## Stops

A stop is not a guaranteed price. If the next bar opens through the stop, the engine fills at the open.

## Practical implication

A one-MES day-trade rule must overcome about $3.72 plus any extra delay. Several small-sample rules showed average gross moves that looked interesting and still cannot be trusted. E07 failed even before any claim of robustness.
