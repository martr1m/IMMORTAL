# BLOCKERS

## Local-only artifacts not in this cloud environment

The brief named Windows folders and archives that were not attached:

- Downloads containing IMMORTAL research packages
- Documents/Immortal-Research
- Operation 15 Days research
- Immortal-Breakthrough.zip
- Immortal-Opening-Study.zip
- Immortal-Research-Audit.zip
- Immortal-Future-Rules.zip
- Immortal-Review.zip

Also absent from every public branch:

- `lab/future/POLICY.md`
- `lab/future/REVIEW.md`
- `lab/future/gates.py`
- `research/register.jsonl`
- Existing dashboard implementation
- Private paper ledgers and original evidence packets

Work continued with the public repository, official websites, and free public market data.

## Data and platform limits

- No paid futures tick or Level 2 history. Order-flow mechanisms were not tested.
- Yahoo 5-minute history covers about 60 calendar days. Most intraday candidates have fewer than 100 trades.
- Yahoo continuous futures (`ES=F`, `MES=F`) are undocumented rolls. They are labeled proxies.
- TradingView login was not available. Pine scripts were written and checked offline. Chart-load verification remains a manual step.
- FRED CSV re-download failed in this environment after an earlier successful fetch. Treasury comparison for this run is incomplete.
- Lucid static official pages did not print a full checkout price table. Lucid dollar prices remain unverified.

## Policy blockers

- Do not buy an evaluation.
- Do not register H03.
- Do not merge to `main`.
- Do not deploy a dashboard to any server.
