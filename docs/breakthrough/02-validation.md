# Evaluation boundary audit | 2026-12-28 ET

The archived evaluator passed 29 synthetic tests but allowed an exact 10% drawdown through a floating-point comparison. An isolated candidate correction blocked that case and passed 32 tests including three additional guards. The legacy ledger suite passed 18 tests separately. These are overlapping software checks, not observations of market performance.

This is documentation only. No production or frozen evaluation code was changed. Before any prospective integration verify the source version and repeat the boundary tests. A repeated random schedule can also inflate the apparent control count. Check schedule diversity separately from the number of draws.
