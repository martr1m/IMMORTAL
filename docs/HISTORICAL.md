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
