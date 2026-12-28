# Independent discovery audit • 2026-12-28 ET

Decision — retain for research only. No validation data read, no registration or purchase. The separate protocol digest matches c9b6b43e3e0822b4c41af159fd10b4a6244c44b517cad582ca4f20cd05e27e6e. Keep the original and version any implementation addendum before validation.

## Reproduction boundaries

22 manifest entries checked and five supplied tests passed. Group the 68 monthly rows by year and sum counts and cash columns. All six annual rows reconcile. Across 57 overlapping 12-month sums, 4, 6 and 8 were negative at baseline, double and triple modeled costs. These are descriptive, dependent windows. All 44 primary simulation summaries reconcile mean cash less fees to within one cent. This does not verify individual fills or simulated paths. Discovery inputs, reference trades, roll preparation and daily trough records are missing from the supplied archive.

## Two failing synthetic evaluation cases

Use original 50K Trading Combine, no optional daily cap. Each number is a daily change in dollars.

- Gains 1600 and 1400, daily lows relative to open both zero. Code refuses to pass at 3000 despite best day below 1650.
- Gains 1100, 1100 and 1000, relative lows 0, 0 and -2150. Day three reaches 50050 and recovers. Code kills the path at a 50100 floor. The Combine locks at 50000. Test separately from funded state.

Official [Combine parameters](https://help.topstep.com/en/articles/8284197-trading-combine-parameters) and [loss limit](https://help.topstep.com/en/articles/8284204-what-is-the-maximum-loss-limit).

## Additional checks before replication

- Compute the minimum after costs across all trades. Example cumulative gross marks -100, -99, +50 with cumulative round trips charged 1, 2, 2 at $3 each. Gross-first compression gives -103 instead of -105.
- Require actual timestamps and prices in parity. Reject missing adjacent fills. Audit early closes with a calendar known in advance. See [Lucid hours](https://support.lucidtrading.com/en/articles/11404729-allowed-trading-times) and [inactivity](https://support.lucidtrading.com/en/articles/11404632-inactivity-policy).
- Distinguish Monte Carlo error from uncertainty across independent histories. Account for short follow-up after late payouts. Freeze one primary firm, checkout assumptions, forward measurement and a separate validated runner. Keep discovery date protections intact.
