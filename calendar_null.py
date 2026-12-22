"""Conditional null for momentum. Uniform feasible slots within each year."""
from bisect import bisect_left
from datetime import datetime, timezone
from math import prod
from random import Random
from statistics import median
from research_guard import validate_controls


def sampler(pool, n, seed):
    """Count possible suffixes, then draw an exact uniform integer rank."""
    if n == 0:
        return lambda: ()
    m = len(pool)
    if n < 0 or n > m:
        raise ValueError("impossible count")
    nxt = [bisect_left(pool, t+8) for t in pool]
    ways = [[1]+[0]*n for _ in range(m+1)]
    for i in reversed(range(m)):
        for k in range(1, n+1):
            ways[i][k] = ways[i+1][k] + ways[nxt[i]][k-1]
    if ways[0][n] == 0:
        raise ValueError("empty support")
    rng = Random(seed)

    def draw():
        rank = rng.randrange(ways[0][n])
        i = 0
        chosen = []
        while len(chosen) < n:
            skip = ways[i+1][n-len(chosen)]
            if rank < skip:
                i += 1
            else:
                rank -= skip
                chosen.append(pool[i])
                i = nxt[i]
        return tuple(chosen)
    return draw


def collect(groups):
    samples = []
    for _ in range(250000):
        row = sum((draw() for draw in groups), ())
        if all(b-a >= 8 for a,b in zip(row, row[1:])):
            samples.append(row)
            if len(samples) == 5000:
                return samples
    raise ValueError("incomplete control population")


def controls(data, slots, symbol, bp, family, *, own_only=False):
    from momentum import OFFSET, eligible, exit_bar, require
    require(symbol in ("BTC", "ETH") and type(bp) in (int, float) and 0 <= bp < 10000, "market or cost")
    require(all(type(i) is int for i in slots) and all(b-a >= 8 for a,b in zip(slots,slots[1:])),
            "overlapping observation dates")
    require(type(family) is int and family >= 1, "family size")
    from momentum import schedule, SYMBOLS
    require(isinstance(data,dict) and all(s in data for s in SYMBOLS),"both markets required")
    rows=data[symbol]
    require(len(data["BTC"])==len(data["ETH"]) and
            all(a[0]==b[0] for a,b in zip(data["BTC"],data["ETH"])), "misaligned dates")
    require(list(slots)==schedule(data),"observed calendar mismatch")
    conditions=(symbol,) if own_only else SYMBOLS
    pool = [i for i in range(OFFSET,len(rows)-7) if all(eligible(data[s],i) for s in conditions)]
    years = {i:datetime.fromtimestamp(rows[i][0],timezone.utc).year for i in pool}
    require(len(slots) >= 100 and set(slots) <= set(pool), "ineligible observed dates")
    groups = []
    for y in sorted(set(years.values())):
        count = sum(years[i] == y for i in slots)
        groups.append(sampler([i for i in pool if years[i] == y], count,
                              20261224 + y*2 + int(symbol == "ETH")))
    samples = collect(groups)
    k = bp/10000
    factors = {}
    for i in pool:
        move = exit_bar(rows,i)[1]/rows[i][3]-1
        factors[i] = 1 + .01*(move-k*(2+move))/(.08+2*k)

    def score(indices):
        return 100*(prod(factors[i] for i in indices)-1)

    observed = score(slots)
    values = [score(s) for s in samples]
    wins = validate_controls(observed,samples,values,set(pool),len(slots),8)
    p = (5001-wins)/5001
    return dict(condition="own trend only" if own_only else "joint trend timing",trials=len(values), beaten=wins, ties=values.count(observed),
                median_pct=median(values), mc_tail=p, family=family,
                bonferroni_sensitivity=min(1.,family*p))
