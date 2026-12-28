# IMMORTAL EDGE signals

Every plotted object uses information available at the current confirmed bar.

| Object | Meaning | When it is known |
| --- | --- | --- |
| Session VWAP | Volume-weighted typical price from the RTH open | After each confirmed RTH bar |
| Opening range high/low | High/low of the first 15 minutes | After the opening-range window ends |
| Initial Balance high/low | High/low of the first 60 minutes | After 10:30 ET |
| Prior RTH high/low | Previous regular session extremes | At the next session open |
| OR break markers | Close beyond the completed opening range | On the confirming close |

No order-flow, absorption, or volume-delta series is inferred from candles.

`IMMORTAL_STRATEGY.pine` encodes E07 only so the rejected rule can be inspected. Exploratory scoring found negative net expectancy after costs on the SPY hourly proxy. That is not a live strategy.
