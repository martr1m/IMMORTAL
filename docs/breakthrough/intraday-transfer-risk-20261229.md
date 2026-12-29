# Intraday evidence and transfer risk | December 29, 2026 ET

## Decision

No advancement. A favorable average under an assumed return distribution can coexist with a low frequency of early withdrawals. No new historical data, strategy registration, orders or validation runs.

## Evidence

- [Bank of Canada working paper, Table IX](https://www.bankofcanada.ca/wp-content/uploads/2021/10/swp2021-48.pdf) reports annualized average pre-European-fix EUR results of 8.88% gross and 2.02% with the full indicative spread adjustment over 1999–2019. The inventory explanation is plausible. The result does not identify modern futures fills. [ECB reference framework](https://www.ecb.europa.eu/stats/pdf/exchange/Frameworkfortheeuroforeignexchangereferencerates.en.pdf) separates determination and publication. Differences in clock conventions matter.
- [New York Fed follow-up](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/) reports near-zero average drift in 2021–2025 for a previously attractive US equity futures window. Do not rely on old averages persisting.
- [Smales on Treasury auctions](https://doi.org/10.1111/acfi.12635) finds immediate effects in note futures. A regression coefficient during a price adjustment does not establish a fill after the release.

## Synthetic cross-check

Two market proxies, five stress cases each, 10,000 paths per case with shared random draws. The same evaluation and withdrawal engine was used throughout. An independent scalar implementation matched evaluation status, first payment index and personal fees on all 100,000 scenario-path records. Three deterministic fixtures covered flat performance, a known successful path and contact with the loss floor.

Under optimistic full transfer, the currency proxy produced a first modeled withdrawal on 16.02% of attempts over the modeled lifecycle and 0.78% within 20 sessions. Even a zero gross drift control produced some withdrawals. These are consequences of assumed Gaussian paths, simulated intraday lows, fees and account rules. Neither a forecast nor independent historical confirmation. Correlation with the existing research candidate remains unknown.
