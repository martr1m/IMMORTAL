# Independent v2 replay review • December 28, 2026 ET

Discovery-only review. Gate A remains closed. No orders or changes to the formal register.

- All 18 manifest entries match. The addendum and prior protocol hashes agree. Eight test scenarios pass using the v1 dependency from the prior packet and redirected file paths.
- Independently reconciled 1,141 trade P&Ls and 40 daily cost and size columns across 1,461 sessions using supplied trade excursions. Raw signal and fill provenance remains outside the replay bundle.
- Reran the supplied simulation. All 44 summary rows, 38 paired comparisons, crossover JSON and input JSON reproduced byte for byte.
- In both primary buffer scenarios more than 60% of simulated attempts lost money. Positive mean cash after fees is compatible with a negative median. Horizons reach 252 evaluation plus 252 funded sessions. Estimates are conditional on selected discovery data.

## Before validation

1. Supply a separate frozen validation runner with synthetic dry runs. Keep discovery guards. A non-adjacent fill is currently counted but omitted from the parity boolean. Require a hard rejection and test a missing minute.
2. Five exits used a final observed close. Reconcile a pre-known exchange calendar and actual execution times across both gates. Preserve the discovery record.
3. Treat a fifth Lucid payout as a terminal simulated transition. 293 of 10,000 primary modeled paths subsequently breached in simulation. These are not valid post-transition survival observations. Separate censoring from failure. See [Lucid policy](https://support.lucidtrading.com/en/articles/12945796-lucidflex-payouts).
4. Resolve the exact 55% equality boundary prospectively. Compare [Combine parameters](https://help.topstep.com/en/articles/8284197-trading-combine-parameters) with [Topstep Learning](https://help.topstep.com/en/articles/8284101-topstep-learning). Freeze primary fee evidence and the decision interval before any replication.
