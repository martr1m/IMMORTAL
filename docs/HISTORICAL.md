# Offline input audit

Use historical.panel(sources, pins, calendar, calendar_hash, as_of=cutoff).
The default UTC grid includes November 1, 2022 through December 11, 2026.
December 12 is the exclusive boundary used by momentum.normalize.
The result contains counts only. Run python -B -m unittest discover -s tests.

Provide exactly four series keyed by (venue, product) tuples and one keyed by
"DGS3MO". Use ascending lists as described in historical.py. Times are UTC
integer seconds. Venue is coinbase or kraken. Product is BTC-USD or ETH-USD.
Retain the raw source, pair mapping and retrieval metadata outside Git.
Supply separate SHA256 pins for all five normalized lists and an independent
calendar hash. Use historical.digest on the original frozen inputs. A hash
computed from the file under review cannot establish its provenance.
Labels cannot detect misattributed raw data. Do not regenerate expected
dates from received rows. Missing evidence blocks use.

Require complete UTC days with positive volume. Validate any subdaily grid
before aggregating. Do not splice venues, substitute stale prices or fill gaps.
Use an independently verified release calendar for Treasury observations,
excluding nonpublication days. Never substitute bank discount rates.
The snapshot cutoff is a bound on retrieval, not proof of historical visibility.
daily returns normalized bars without capture clocks. Keep the original rows.
Any future decision requires both publication and actual receipt before that
decision. A backfilled archive alone cannot prove this.

## Interpretation of existing replay

The replay credits zero interest to idle cash. A separate yield sensitivity
cannot replace the rolling benchmark. The arithmetic gross hurdle in percent
is three times the mean of modeled round-trip costs divided by each entry
notional, multiplied by 100. It includes the exit price effect on costs.
The stop model assumes a fill at the worse of the stop or bar open and
can miss additional slippage. Venue, cost and execution assumptions in a
different diagnostic simulation must be assessed separately. No strategy,
data access, endpoint, or scoring change is included here.

## Separate decision audit

Use audit_decisions with the same arguments and default window. This requires
a frozen, independent release calendar, ordered first-release vintages, and
actual receipts for both lagged signal inputs strictly before each UTC decision.
A published fixing received too late blocks the decision even if an older
rate was available. Nonpublication days do not create new observations.
The seven-day maximum age is a safety bound, never a way to infer dates.
This verifies internal consistency only. Never use the vintage menu as
observation timestamps or self-certify the release calendar from received data.
The public replay remains fixture-only even on audit success.

The policy control count is 5000. At least 4750 strict wins are required.
Ties do not win. The separate plus-one Monte Carlo tail at 4750 wins
is 251/5001, slightly above 0.05. No threshold change is implied.

The decision audit pins 1,027 fixing dates independently of caller inputs.
Reproduce the date pin with digest(sorted(dates)) using ISO dates with a
published 3 Mo value in the US Treasury daily par yield curve for this grid.
Compare with nonblank FRED DGS3MO dates. This pins no yields or intraday
release times. A different window requires a separate reviewed contract.
