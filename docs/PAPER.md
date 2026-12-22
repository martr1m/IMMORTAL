# Observation journal and paper diagnostics

Python 3.12, standard library. Only public GETs to fixed sources. No execution endpoints, credentials or brokerage clients. Never publish the local databases, raw data, reports, configuration, messages or fees. Follow each provider's permissions before enabling collection. Use one process per database and respect aggregate per-host limits across all devices. Keep private files outside the checkout.

## Offline verification

```sh
python -B -m unittest discover -s tests -v
python -B publication.py
```

## Optional local sampling

Use a protected local folder for files. The following commands illustrate bounded runs. The first starts network reads. The second checks integrity and reports source health without network access.

```sh
python -B capture.py ../observations.sqlite --sources kraken_book kraken_trades kraken_candles fed ecb exchange cpi calendar oi --cycles 3
python -B capture.py ../observations.sqlite --verify
```

Add sec only with a compliant declared user agent including contact, entered at the local prompt and sent only to the SEC. The calendar is a forward schedule. Never interpret scheduled time as announcement time. SEC, Fed, ECB, BLS and exchange incident items are untrusted content. Do not follow feed links automatically or render embedded HTML. Rate limits can change. The local reader spaces Kraken calls by at least two seconds within a shared database, limits bursts, caps body size, blocks redirects, imposes socket timeouts and persists cooldowns including on HTTP 429. There are no immediate retries. Re-run the same command for a new bounded batch after checking health. No service is installed.

Each fetch journals source, URL, start, local UTC receipt after read, status and raw SHA256. Unique raw bodies and event versions are separate. Each new version has a semantic hash, parent and availability timestamp. Identical observations reuse stored versions. Events with unknown publication stay unknown. A schedule, closed candle, public position report or quote without publication time can be viewed only after receipt. News with unknown publication is excluded. Call capture.asof within a decision-time read snapshot and require strictly prior availability. Do not use later bulk downloads to manufacture earlier news knowledge. Revisions and observed outages do not prove completeness. Check recorded raw hashes and the local clock. Checksums do not authenticate senders. Poll gaps, possible trade ID gaps, feed errors, revisions and delays are evidence flags. This sampler cannot recover messages between polls, guarantee book continuity or reconstruct order queues.

## Diagnostic simulation

```sh
python -B paper.py ../diagnostic.sqlite --init
python -B paper.py ../diagnostic.sqlite --cycles 5
python -B paper.py ../diagnostic.sqlite
```

Initialize once, then run with cycles. Omit cycles to verify and inspect state. A new session may start flat at any time. Interruptions beyond 30 seconds after the first tick latch a halt. Keep the device awake throughout the run. The first quote at entry is restricted to the first minute of a UTC day. The rule checks the existing two-asset lagged momentum condition only. All outputs are diagnostic. A different observation venue, asynchronous polls, simulated execution and risk halts make this a separate operational exercise. No news strategy is enabled.

The simulator reserves eight days, targets a seven-day exit and observes the 8% stop only at valid polls. Fills require a different later quote at least one second after the intent. It crosses the spread, clips at top size, rounds down to simulated lots, applies 90 bp fee and 5 bp slippage per side with another 100 bp on stopped sales. No maker fills. These are conservative research inputs, not a venue fee claim. An entry remainder is cancelled. An exit remainder needs another intent. Missed exits, gaps, delisting, downtime and stale quotes can leave holdings stranded.

Size is limited by 1% planned stop risk and 25% maximum exposure. Reject excessive gap sizing. A 2% UTC daily or 8% peak loss, data outage, stale input, invalid state or kill switch blocks activity. Create a sibling file named diagnostic.STOP to latch the kill switch on the next check. A manual kill or broken state freezes everything. A risk or feed halt latches entry blocking and continues reduce-only monitoring on fresh quotes until flat. Pending buys are cancelled. No recovery fill can be assumed before a later valid quote. Do not count unmarked inventory as liquidated. Stop and investigate before starting any separate run. Missing or inconsistent journal state raises an exception. Never delete or reset a journal to clear a halt. SQLite transactions and chain checks protect a single intact local store, with no protection against malicious replacement of the entire store. No timer runs after the command returns.

## Provider references

* [Kraken public API limits](https://support.kraken.com/articles/206548367-what-are-the-api-rate-limits-), [data API](https://docs.kraken.com/api/docs/rest-api/get-ohlc-data/), [fees](https://www.kraken.com/pro/fees) and [terms](https://www.kraken.com/legal/global-terms). Only Kraken public spot snapshots are enabled for the simulator. The order book contains level timestamps, not an authoritative publication clock.
* [Coinbase terms](https://www.coinbase.com/legal/market_data) and [limits](https://docs.cdp.coinbase.com/exchange/rest-api/rate-limits). Coinbase market adapters including derivatives factors are parser-only pending permissions. Do not enable them by changing URLs.
* [SEC fair access](https://www.sec.gov/about/developer-resources), [Fed feeds](https://www.federalreserve.gov/feeds/feeds.htm), [ECB feeds](https://www.ecb.europa.eu/rss/press.html), [Coinbase Exchange incidents](https://status.exchange.coinbase.com/), [BLS release calendar](https://www.bls.gov/schedule/news_release/), [CFTC weekly futures reports](https://publicreporting.cftc.gov/Commitments-of-Traders/Legacy-Futures-Only/6dca-aqww). Weekly open interest has no claim to intraday freshness. Inspect each source's actual output before reliance.

## Diagnostic revision 2

Use a new journal. A simulation can run up to 86,400 polls. At least 12.1 seconds between polls allows 60,000 cycles to cover seven days. Only the first UTC minute can request daily inputs for a flat entry. A missed decision is never backfilled. A restarted journal with a long gap cannot enter again but can manage existing risk. The simulator uses a fresh REST response and bounds the request and receipt age to 30 seconds. A changed level is not required. The separate flat observer retains its stricter frozen age test. The host throttle does not infer gaps. Check actual receipt cadence, transport and slot boundaries separately.

The cost-based allocation cannot exceed 12.5% even at zero fees. The 25% cap is a defensive ceiling. A resting protective stop is only an offline scenario using the first triggering bar, adverse opening gap, size limit and extra slippage. Missing bars or unavailable depth cannot establish a sale. No orders are placed and no venue protection exists. Do not treat a simulation halt as a successful exit.
