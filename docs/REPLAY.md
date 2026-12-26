# Offline momentum replay

The replay function and CLI accept only the exact bundled synthetic fixture.
Unclocked external inputs are blocked before counting or scoring. See HISTORICAL.md.

Python 3.12 standard library. Run from the project root in a fresh directory using a new filename for each output.

```sh
python -B -m unittest discover -s tests -v
python -B synthetic.py > fictional.json
python -B momentum.py fictional.json --bp 15 --controls --family 20 > example.json
```

The generator produces fictional values and a deliberate year-end pause to exercise the count and sampling gates. No profitability inference. No network or broker access. No market data included. Treat both JSON outputs as local scratch files. Never commit them. Use UTF-8 or UTF-16 with BOM.

## Input contract

Supply one JSON object with BTC and ETH arrays and a yields object. Use ascending rows of [UTC bucket open in integer Unix seconds, low, high, open, close, volume]. Use daily UTC candles from 2022-11-01 inclusive through 2026-12-12 exclusive. The historical study used Coinbase Exchange USD candles. Before 2026 aggregate four consecutive six-hour candles per UTC day using min low, max high, first open, last close and sum volume. From 2026 use daily bars. Check source gaps before aggregation. Never fill missing data. The simulator enforces both endpoints and every daily timestamp. Use only permitted, independently validated inputs.

Yields map canonical YYYY-MM-DD observation days to annual percentage numbers for DGS3MO. Use the last available observation strictly before each roll, at most seven calendar days old. Begin January 1 2023, simple actual/365 for each 91-day term including the final shorter stub, compound the factors. This proxy assumes the fixing was available by roll time. It does not establish original release timestamps or attainable Treasury prices. Idle cash earns zero.

## What to challenge

* On each UTC open i from January 1 2023, both assets must have close[i−2] strictly greater than close[i−32]. A full day separates the last close from the modeled entry. There are no historical receipt clocks. A lag alone cannot verify information availability.
* Simulate separate, correlated long-only books with normalized initial wealth 1. No portfolio pooling. Reserve eight calendar days on entry regardless of stops. Exit at open i+7 unless a low on days i through i+6 touches 92% of entry. Then assume a sale at the lower of that level and the day's open. Only the stop bucket is known. This can be optimistic in jumps. Ignore later signals until i+8. No forced terminal close.
* Notional equals wealth times min(25%, 1% / (8% + 2k)). Here k is bp/10000 applied to quote notional on both legs. The scenarios are 0, 10, 15, 30, 95 and 190 bp per leg. The 95 bp reference includes assumed 90 bp taker charges plus 5 bp friction. None is an executable quote. Full fills, no queue model, no passive fill assumption, no depth, price rounding, tax or overhead. A stop gap can exceed planned risk.
* Report gross_pct as the arithmetic mean percentage price change on deployed capital. net_pct compounds normalized account wealth. dd_pct uses daily closes while invested and realized sale values on exit days. Intraday peaks and troughs can be missed. Buy and hold uses the first evaluation open and last close at full or same initial commitment. Daily Sharpe uses zero risk-free and square root of 365. Equal initial size does not imply equal realized volatility.
* --controls conditions on BOTH trends, calendar year counts and eight-day spacing. This tests first-eligible timing conditional on joint eligibility. --legacy-own reproduces the historical own-trend comparison, testing incremental timing beyond the traded asset alone. Neither establishes a tradable signal. Both condition on realized calendars. Uniform feasible schedules are drawn independently per year using suffix counts. Reject cross-year overlaps. Require 5,000 distinct complete schedules within 250,000 attempts and nonconstant results. Fail on any duplicate accepted schedule. Frequencies, thresholds and sampling restrictions cannot be loosened after observing outcomes.
* Strict wins exclude ties. The one-sided Monte Carlo tail is (5001 − wins) / 5001. Report the raw result and min(1, family × tail). The default 20-case sensitivity is illustrative. Historical selection, shared assets and additional uncounted searches prevent interpreting it as a complete correction. Set a prospective family before analysis.
* This code reproduces the central daily replay and year-matched timing diagnostic. It offers no formal pass, deployment service, future data access, live signal or historical ledger. Use replay() for validation. Lower-level arithmetic helpers assume vetted inputs. Cross-check calendar provenance and time alignment independently. Keep frozen_probes.py solely as the documented historical negative example.
