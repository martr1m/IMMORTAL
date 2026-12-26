"""Offline, long-only two-market momentum research. No order interface."""
from datetime import date
from math import isfinite
from statistics import fmean, stdev
from pathlib import Path
import argparse
import json

DAY = 86400
START = 1667260800
FIRST = 1672531200
END = 1797033600
OFFSET = (FIRST - START) // DAY
SYMBOLS = ("BTC", "ETH")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def normalize(raw, *, start=START, end=END, step=DAY):
    """Ascending half-open grid. Rows contain open UTC seconds, low, high, open, close, volume."""
    require(all(type(t) is int for t in (start, end, step)) and step > 0
            and start < end and start % step == end % step == 0, "bad bounds")
    rows = []
    for i, row in enumerate(raw):
        require(isinstance(row, (list, tuple)) and len(row) == 6, "invalid row")
        t, low, high, opening, close, volume = row
        require(type(t) is int and t == start + i * step and t < end, "missing or shifted bar")
        require(all(type(v) in (int, float) and isfinite(v) for v in row[1:])
                and 0 < low <= min(opening, close) <= max(opening, close) <= high
                and volume > 0, "bad OHLCV")
        rows.append(tuple(row))
    require(len(rows) * step == end - start, "incomplete interval")
    return rows


def eligible(rows, i):
    """Order at open i. Leave one full day after the last input close."""
    return rows[i-2][4] > rows[i-32][4]


def schedule(data):
    slots = []
    for i in range(OFFSET, len(data["BTC"])-7):
        if (not slots or i >= slots[-1]+8) and all(eligible(data[s], i) for s in SYMBOLS):
            slots.append(i)
    return slots


def exit_bar(rows, i):
    stop = .92 * rows[i][3]
    for j in range(i, i+7):
        if rows[j][1] <= stop:
            return j, min(stop, rows[j][3]), "stop"
    return i+7, rows[i+7][3], "time"


def metrics(path):
    daily = [b/a-1 for a, b in zip(path, path[1:])]
    peak = path[0]
    dd = 0.
    for v in path:
        peak = max(peak, v)
        dd = max(dd, 1-v/peak)
    vol = stdev(daily) * 365**.5
    return dict(net_pct=100*(path[-1]/path[0]-1), dd_pct=100*dd, vol_pct=100*vol,
                sharpe_zero=365*fmean(daily)/vol if vol else None)


def book(rows, slots, bp):
    require(type(bp) in (float, int) and 0 <= bp < 10000, "cost in basis points")
    require(len(slots) >= 100 and all(type(i) is int and OFFSET <= i < len(rows)-7 for i in slots)
            and all(b-a >= 8 for a,b in zip(slots, slots[1:])), "count or overlapping trades")
    k = bp / 10000
    fraction = min(.25, .01/(.08+2*k))
    wealth = 1.
    marks = [wealth] * (len(rows)-OFFSET+1)
    fills = []
    cursor = OFFSET
    for i in slots:
        for j in range(cursor, i):
            marks[j-OFFSET+1] = wealth
        buy = rows[i][3]
        stake = wealth * fraction
        qty = stake / buy
        cash = wealth - stake*(1+k)
        end, sell, reason = exit_bar(rows, i)
        for j in range(i, end):
            marks[j-OFFSET+1] = cash + qty*rows[j][4]
        gross = qty*(sell-buy)
        cost = qty*(buy+sell)*k
        wealth = cash + qty*sell*(1-k)
        marks[end-OFFSET+1] = wealth
        cursor = end+1
        fills.append(dict(entry=rows[i][0], exit_bar=rows[end][0], price=buy, sell=sell,
                          notional=stake, gross=gross, cost=cost, net=gross-cost,
                          equity=wealth, reason=reason, move=sell/buy-1))
    for j in range(cursor, len(rows)):
        marks[j-OFFSET+1] = wealth
    require(abs(1+sum(t["net"] for t in fills)-wealth) < 1e-9, "cash mismatch")
    result = metrics(marks)
    result.update(n=len(fills), fills=fills, gross_pct=100*fmean(t["move"] for t in fills),
                  hurdle_pct=300*fmean(t["cost"]/t["notional"] for t in fills))
    for label, weight in [("same_initial", fraction), ("full", 1/(1+k))]:
        units = weight/rows[OFFSET][3]
        path = [1.] + [1-weight*(1+k)+units*r[4] for r in rows[OFFSET:]]
        path[-1] -= units*rows[-1][4]*k
        result[label] = metrics(path)
    return result


def bills(fixings):
    """Input is a mapping of ISO observation days to annual yields in percent."""
    rates = {}
    for key, rate in fixings.items():
        require(type(rate) in (float, int) and isfinite(rate) and -100 < rate < 100, "yield")
        observation = date.fromisoformat(key)
        require(observation.isoformat() == key, "noncanonical yield date")
        rates[(observation-date(1970,1,1)).days * DAY] = rate
    factor = 1.
    for t in range(FIRST, END, 91*DAY):
        prior = max((d for d in rates if d < t), default=None)
        require(prior is not None and t-prior <= 7*DAY, "missing bill fixing")
        factor *= 1 + min(91, (END-t)//DAY)*rates[prior]/36500
    return 100*(factor-1)


def replay(raw, bp, *, with_controls=False, family=20, legacy_own=False):
    # Bare OHLCV has no decision clocks. Only the bundled demonstration may run.
    from synthetic import fixture
    require(json.dumps(raw, sort_keys=True, allow_nan=False) ==
            json.dumps(fixture(), sort_keys=True, allow_nan=False),
            "historical scoring blocked: synthetic fixture only")
    data = {s: normalize(raw[s]) for s in SYMBOLS}
    slots = schedule(data)
    require(len(slots) >= 100, "count blocked before performance")
    output = {"bills_pct": bills(raw["yields"])}
    for s in SYMBOLS:
        output[s] = book(data[s], slots, bp)
        if with_controls:
            from calendar_null import controls
            output[s]["controls"] = controls(data, slots, s, bp, family, own_only=legacy_own)
    return output


def unique_keys(items):
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON key")
    return obj


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--bp", type=float, required=True)
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--legacy-own",action="store_true")
    parser.add_argument("--family", type=int, default=20)
    args = parser.parse_args()
    raw = json.loads(args.input.read_bytes(), object_pairs_hook=unique_keys)
    print(json.dumps(replay(raw, args.bp, with_controls=args.controls or args.legacy_own, family=args.family, legacy_own=args.legacy_own),
                     allow_nan=False))
