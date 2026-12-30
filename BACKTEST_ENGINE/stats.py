"""Statistical diagnostics. Exploratory only."""

from __future__ import annotations

import math
import random
from typing import Sequence


def block_bootstrap_mean(xs: Sequence[float], block: int = 5, draws: int = 2000, seed: int = 20261228):
    rng = random.Random(seed)
    n = len(xs)
    if n == 0:
        return None
    means = []
    nblocks = math.ceil(n / block)
    for _ in range(draws):
        sample = []
        for _b in range(nblocks):
            start = rng.randrange(0, n)
            for k in range(block):
                sample.append(xs[(start + k) % n])
        sample = sample[:n]
        means.append(sum(sample) / n)
    means.sort()
    lo = means[int(0.025 * draws)]
    hi = means[int(0.975 * draws)]
    return {"mean": sum(xs) / n, "ci95": [lo, hi], "draws": draws, "block": block}


def deflated_sharpe(sr: float, n: int, n_trials: int, skew: float = 0.0, kurt: float = 3.0) -> float | None:
    """Bailey & Lopez de Prado (2014) DSR approximation. Returns probability SR>0 after deflation."""
    if n < 3 or sr is None:
        return None
    # expected max SR under n_trials independent nulls
    emc = 0.5772156649
    sr0 = math.sqrt(2 * math.log(max(n_trials, 1))) * (1 - emc) + emc * math.sqrt(2 * math.log(max(n_trials, 1)))
    # simpler Bailey approximation:
    sr0 = ((1 - emc) * _norm_ppf(1 - 1.0 / max(n_trials, 1)) + emc * _norm_ppf(1 - 1.0 / (max(n_trials, 1) * math.e)))
    denom = math.sqrt(max(1e-12, 1 - skew * sr + ((kurt - 1) / 4.0) * sr * sr))
    z = ((sr - sr0) * math.sqrt(n - 1)) / denom
    return _norm_cdf(z)


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_ppf(p: float) -> float:
    # Acklam approximation
    if p <= 0 or p >= 1:
        raise ValueError("p")
    a = [ -3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00 ]
    b = [ -5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01 ]
    c = [ -7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00 ]
    d = [ 7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00 ]
    plow = 0.02425
    phigh = 1 - plow
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > phigh:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5
    r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)


def matched_random_percentile(observed: float, universe: Sequence[float], n: int, draws: int = 2000, seed: int = 20261228):
    rng = random.Random(seed)
    if n <= 0 or len(universe) < n:
        return None
    wins = 0
    for _ in range(draws):
        pick = rng.sample(list(universe), n)
        if sum(pick) < observed - 1e-12:
            wins += 1
    return {"draws": draws, "strict_wins": wins, "percentile": 100.0 * wins / draws}
