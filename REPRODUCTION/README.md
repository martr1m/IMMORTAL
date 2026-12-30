# Reproduction

From the repository root, with Python 3.12 and the local files in `data/raw/`:

```
python -B REPRODUCTION/run_all.py
```

Raw Yahoo and FRED downloads are not committed. Re-download instructions:

- Yahoo chart v8, symbols SPY, QQQ, ES=F, MES=F, intervals 5m/60m/1d.
- FRED DGS3MO CSV from `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS3MO`.

Public data can be revised. Hashes of the local snapshot used in this run are recorded in `DATA_QUALITY.md` after download.

`independent_e07.py` rebuilds the only n>=100 intraday candidate without importing the strategy module.
