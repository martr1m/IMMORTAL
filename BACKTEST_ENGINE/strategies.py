"""Frozen exploratory signal functions. No parameter search."""

from __future__ import annotations

from .data_io import Bar


def _or_levels(bars: list[Bar], minutes: int, bar_minutes: int = 5):
    n = max(1, minutes // bar_minutes)
    if len(bars) <= n + 1:
        return None
    window = bars[:n]
    return max(b.high for b in window), min(b.low for b in window), n - 1


def failed_orb(bars: list[Bar], context: dict):
    lv = _or_levels(bars, 15)
    if not lv:
        return None
    hi, lo, last = lv
    broke_up = broke_dn = False
    for i in range(last + 1, len(bars) - 1):
        b = bars[i]
        if b.high > hi:
            broke_up = True
        if b.low < lo:
            broke_dn = True
        if broke_up and b.close < hi:
            return {"side": -1, "signal_index": i, "stop": max(hi, b.high), "reason": "failed_orb_up"}
        if broke_dn and b.close > lo:
            return {"side": 1, "signal_index": i, "stop": min(lo, b.low), "reason": "failed_orb_dn"}
    return None


def orb_continuation(bars: list[Bar], context: dict):
    lv = _or_levels(bars, 15)
    if not lv:
        return None
    hi, lo, last = lv
    for i in range(last + 1, len(bars) - 1):
        b = bars[i]
        if b.close > hi:
            return {"side": 1, "signal_index": i, "stop": lo, "reason": "orb_up"}
        if b.close < lo:
            return {"side": -1, "signal_index": i, "stop": hi, "reason": "orb_dn"}
    return None


def ib_failure(bars: list[Bar], context: dict):
    lv = _or_levels(bars, 60)
    if not lv:
        return None
    hi, lo, last = lv
    broke_up = broke_dn = False
    for i in range(last + 1, len(bars) - 1):
        b = bars[i]
        if b.high > hi:
            broke_up = True
        if b.low < lo:
            broke_dn = True
        if broke_up and b.close < hi:
            return {"side": -1, "signal_index": i, "stop": max(hi, b.high), "reason": "ib_fail_up"}
        if broke_dn and b.close > lo:
            return {"side": 1, "signal_index": i, "stop": min(lo, b.low), "reason": "ib_fail_dn"}
    return None


def gap_fade(bars: list[Bar], context: dict):
    prev = context.get("prev_close")
    if prev is None or len(bars) < 3:
        return None
    gap = bars[0].open - prev
    if abs(gap) / prev < 0.0015:
        return None
    # wait for first 5-minute bar to confirm, fade the gap
    side = -1 if gap > 0 else 1
    stop = bars[0].high if side < 0 else bars[0].low
    return {"side": side, "signal_index": 0, "stop": stop, "reason": "gap_fade"}


def gap_continuation(bars: list[Bar], context: dict):
    prev = context.get("prev_close")
    if prev is None or len(bars) < 3:
        return None
    gap = bars[0].open - prev
    if abs(gap) / prev < 0.0015:
        return None
    side = 1 if gap > 0 else -1
    stop = bars[0].low if side > 0 else bars[0].high
    return {"side": side, "signal_index": 0, "stop": stop, "reason": "gap_cont"}


def vwap_fade(bars: list[Bar], context: dict):
    if len(bars) < 14:
        return None
    pv = vv = 0.0
    for i, b in enumerate(bars):
        typical = (b.high + b.low + b.close) / 3.0
        vol = b.volume if b.volume > 0 else 1.0
        pv += typical * vol
        vv += vol
        if (b.dt_ny.hour, b.dt_ny.minute) < (10, 30):
            continue
        vwap = pv / vv
        dev = (b.close - vwap) / vwap
        if abs(dev) >= 0.002 and i + 1 < len(bars):
            side = -1 if dev > 0 else 1
            stop = b.high if side < 0 else b.low
            return {"side": side, "signal_index": i, "stop": stop, "reason": "vwap_fade"}
    return None


def prior_day_break(bars: list[Bar], context: dict):
    ph, pl = context.get("prev_high"), context.get("prev_low")
    if ph is None or len(bars) < 3:
        return None
    for i, b in enumerate(bars[:-1]):
        if b.close > ph:
            return {"side": 1, "signal_index": i, "stop": pl, "reason": "pdh_break"}
        if b.close < pl:
            return {"side": -1, "signal_index": i, "stop": ph, "reason": "pdl_break"}
    return None


def last_hour_momentum(bars: list[Bar], context: dict):
    """Hourly-bar Gao-style: first RTH hour sign trades last hour. Needs 60m bars."""
    if len(bars) < 6:
        return None
    first = bars[0]
    # signal at close of first hour bar
    side = 1 if first.close >= first.open else -1
    # find bar at or after 15:00
    idx = None
    for i, b in enumerate(bars):
        if (b.dt_ny.hour, b.dt_ny.minute) >= (15, 0):
            idx = i - 1 if i > 0 else 0
            break
    if idx is None or idx + 1 >= len(bars):
        return None
    stop = first.low if side > 0 else first.high
    return {"side": side, "signal_index": idx, "stop": stop, "reason": "last_hour_mom"}


STRATEGIES_5M = {
    "E01_failed_orb": failed_orb,
    "E02_orb_continuation": orb_continuation,
    "E03_ib_failure": ib_failure,
    "E04_gap_fade": gap_fade,
    "E05_gap_continuation": gap_continuation,
    "E06_vwap_fade": vwap_fade,
    "E08_prior_day_break": prior_day_break,
}

STRATEGIES_1H = {
    "E07_last_hour_momentum": last_hour_momentum,
}
