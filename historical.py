"""Fail-closed historical evidence checks. No fetching, filling or scoring."""
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from math import isfinite
from momentum import normalize, require, START, FIRST, END, DAY

VENUES = ("coinbase", "kraken")
PRODUCTS = ("BTC-USD", "ETH-USD")


def digest(rows):
    return sha256(json.dumps(rows, sort_keys=True, allow_nan=False,
                             separators=(",", ":")).encode()).hexdigest()


def daily(venue, product, rows, expected_hash, *, as_of, start=START, end=END):
    """Rows are [venue, product, UTC open seconds, low, high, open, close,
    volume, capture seconds]. Only final bars captured after the interval."""
    require(venue in VENUES and product in PRODUCTS, "market")
    require(type(rows) is list and digest(rows) == expected_hash, "snapshot digest")
    require(type(as_of) is int and end <= as_of < 253402300800, "invalid snapshot cutoff")
    bars = []
    for row in rows:
        require(type(row) is list and len(row) == 9 and row[:2] == [venue, product],
                "source mismatch")
        require(type(row[2]) is int and type(row[-1]) is int and row[2]+DAY <= row[-1] <= as_of,
                "unfinished or untimed")
        bars.append(row[2:8])
    return normalize(bars, start=start, end=end)


def rates(rows, expected_hash, calendar, *, as_of, start=START, end=END):
    """Calendar is an independently pinned ordered list of expected fixing dates.
    Rows are [DGS3MO, ISO observation date, percent, publication UTC, receipt UTC].
    """
    require(type(rows) is list and digest(rows) == expected_hash, "rate digest")
    require(type(start) is int and type(end) is int and start < end and
            start % DAY == end % DAY == 0, "bounds")
    require(type(as_of) is int and end <= as_of < 253402300800, "invalid snapshot cutoff")
    require(type(calendar) is list and calendar and all(type(d) is str for d in calendar)
            and calendar == sorted(set(calendar))
            and len(calendar) == len(rows), "missing or repeated fixing")
    for day, row in zip(calendar, rows):
        require(type(row) is list and len(row) == 5 and row[:2] == ["DGS3MO", day],
                "wrong fixing")
        d = date.fromisoformat(day)
        midnight = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())
        value, published, received = row[2:]
        require(day == d.isoformat() and start <= midnight < end and d.weekday() < 5
                and type(value) in (float, int) and isfinite(value)
                and type(published) is int and type(received) is int
                and midnight <= published <= received <= as_of, "invalid fixing")
    return rows


def panel(sources, pins, calendar, calendar_hash, *, as_of, start=START, end=END):
    """Caller must independently verify source provenance and freeze all pins."""
    keys = {(v, p) for v in VENUES for p in PRODUCTS}
    require(set(sources) == set(pins) == keys | {"DGS3MO"}, "incomplete panel")
    require(digest(calendar) == calendar_hash, "calendar changed")
    result = {}
    for k in sorted(keys):
        daily(*k, sources[k], pins[k], as_of=as_of, start=start, end=end)
        result[k] = len(sources[k])
    result["DGS3MO"] = len(rates(sources["DGS3MO"], pins["DGS3MO"], calendar,
                                  as_of=as_of, start=start, end=end))
    return result

# SHA256 of compact JSON sorted ISO dates with published Treasury 3 Mo par
# yields, cross-checked with nonblank DGS3MO for [START, END). Dates only.
CALENDAR_PIN = "6a37614358b11fd119de6120dfbaafab5c08bfbd4fcf31544845f131a1c9ae1b"


def audit_decisions(sources, pins, calendar, calendar_hash, *, as_of):
    """Audit fixed daily decisions only. No signal, trade or rate interpolation.

    Require a trusted calendar and independently pinned first-release observations.
    The most recent published fixing must have arrived strictly before use.
    """
    require(calendar_hash == CALENDAR_PIN, "unapproved fixing calendar")
    counts = panel(sources, pins, calendar, calendar_hash, as_of=as_of)
    fixings = sources["DGS3MO"]
    require(all(a[3] < b[3] for a, b in zip(fixings, fixings[1:])),
            "ambiguous release order")
    index = -1
    for t in range(FIRST, END, DAY):
        while index+1 < len(fixings) and fixings[index+1][3] < t:
            index += 1
        require(index >= 0, "unavailable release")
        _, day, _, published, received = fixings[index]
        observed = (date.fromisoformat(day)-date(1970, 1, 1)).days*DAY
        require(observed < t and t-observed <= 7*DAY and published <= received < t,
                "stale or delayed release")
        i = (t-START)//DAY
        for v in VENUES:
            for p in PRODUCTS:
                rows = sources[v, p]
                require(all(rows[j][-1] < t for j in (i-32, i-2)),
                        "late candle receipt")
    return counts
