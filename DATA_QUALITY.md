# DATA_QUALITY

Retrieval date: 2026-12-28. Source: Yahoo Finance chart v8 public endpoint. License: personal/offline research use of the public chart feed; raw files are not committed.

Local snapshot bundle SHA256 (filenames + bytes): `476c5d78680121ced894760b26d295b9b24b6575d772bf8ae70212b037397924`

## Series used

| File | Instrument | Interval | Bars kept | First NY time | Last NY time | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| SPY_5m_60d.json | SPY ETF | 5m | 4565 | 2026-10-02 09:30 | 2026-12-28 12:28 | 4 null OHLC rows dropped; last session incomplete |
| QQQ_5m_60d.json | QQQ ETF | 5m | 4569 | 2026-10-02 09:30 | 2026-12-28 12:28 | proxy only |
| ESF_5m_60d.json | ES=F continuous | 5m | 13088 after RTH filter in quality script | 2026-10-18 18:10 | 2026-12-28 12:18 | continuous roll undocumented |
| MESF_5m_60d.json | MES=F continuous | 5m | similar | same window | same | continuous roll undocumented |
| SPY_1h_730d.json | SPY ETF | 60m | 5073 | 2024-01-31 09:30 | 2026-12-28 12:28 | 719 complete RTH sessions of 730 |
| SPY_1d_long.json | SPY ETF | 1d | 6786 | 2000-01-03 | 2026-12-24 | adjusted daily closes from Yahoo |

RTH completeness rule: 5-minute sessions need at least 70 bars; hourly sessions need at least 6 bars. Incomplete 2026-12-28 session was excluded from completed-trade scoring.

## Checks

- Timestamps converted from Unix UTC to America/New_York, including the November 2026 DST change.
- Duplicate or unordered timestamps raise an error.
- Invalid OHLC raises an error.
- Missing OHLC rows are skipped, not interpolated.
- Zero-volume bars exist and are retained; VWAP treats zero volume as weight 1 only inside the indicator helper, and this limitation is disclosed.
- No XRP/SOL data were accessed.
- No formal holdout was opened.

## What this data cannot show

- Individual MES/ES contract histories or official roll adjustments
- Bid/ask, queue position, or Level 2
- Signed order flow or volume delta
- True futures fills

SPY is a labeled cash-equity proxy. It does not reproduce ES execution.
