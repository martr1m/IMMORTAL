"""Isolated reviewed historical functions. Synthetic stub replaces simulator."""
import random, statistics
from math import isfinite
STEP=900000

def simulate(rows, features, picks):
    return dict(n=len(picks), ret=0)

def normalize(raw):
    rows = []
    for r in raw:
        t = int(r[0])
        o, h, l, c, v = map(float, r[1:6])
        if (
            t % STEP
            or not all(map(isfinite, (o, h, l, c, v)))
            or not 0 < l <= min(o, c) <= max(o, c) <= h
            or v < 0
            or (rows and t <= rows[-1][0])
        ):
            raise ValueError("Malformed or unordered candle")
        rows.append([t, o, h, l, c, v])
    return rows

def controls(rows, features, pool, n, obs):
    rng = random.Random(20261214)
    seen = set()
    returns = []
    if not n:
        return None, returns
    for attempt in range(1, 250001):
        picks = tuple(sorted(rng.sample(pool, n)))
        result = simulate(rows, features, picks)
        if result["n"] != n:
            continue
        seen.add(picks)
        returns.append(result["ret"])
        if len(returns) == 5000:
            break
    wins = sum(r < obs - 1e-9 for r in returns)
    ties = sum(abs(r - obs) <= 1e-9 for r in returns)
    count = len(returns)
    return dict(
        trials=count,
        attempts=attempt,
        unique=len(seen),
        wins=wins,
        ties=ties,
        percentile=100 * wins / count if count else None,
        p=(count - wins + 1) / (count + 1) if count else None,
        median=statistics.median(returns) if count else None,
    ), returns
