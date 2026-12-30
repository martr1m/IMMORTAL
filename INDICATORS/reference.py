"""Python reference for IMMORTAL EDGE levels. Confirmed bars only."""

from __future__ import annotations

from BACKTEST_ENGINE.data_io import Bar


def session_vwap(bars: list[Bar]) -> list[float]:
    pv = vv = 0.0
    out = []
    for b in bars:
        typical = (b.high + b.low + b.close) / 3.0
        vol = b.volume if b.volume > 0 else 1.0
        pv += typical * vol
        vv += vol
        out.append(pv / vv)
    return out


def opening_range(bars: list[Bar], n: int = 3) -> tuple[float, float] | None:
    if len(bars) < n:
        return None
    w = bars[:n]
    return max(b.high for b in w), min(b.low for b in w)


def initial_balance(bars: list[Bar], n: int = 12) -> tuple[float, float] | None:
    return opening_range(bars, n)


def confirmed_or_break(bars: list[Bar], n: int = 3) -> int | None:
    lv = opening_range(bars, n)
    if not lv:
        return None
    hi, lo = lv
    for i in range(n, len(bars)):
        if bars[i].close > hi:
            return i
        if bars[i].close < lo:
            return i
    return None
