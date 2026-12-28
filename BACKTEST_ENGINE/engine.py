"""Next-bar-open execution, gap-aware stops, no lookahead."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Callable, Iterable

from .costs import CostModel
from .data_io import Bar


@dataclass
class Trade:
    strategy: str
    session: str
    side: int
    entry_ts: int
    exit_ts: int
    entry: float
    exit: float
    reason_entry: str
    reason_exit: str
    gross_points: float
    cost_dollars: float
    net_dollars: float
    mfe_points: float
    mae_points: float

    def to_dict(self) -> dict:
        return asdict(self)


def _fill_stop(side: int, stop: float, bar: Bar) -> float | None:
    if side > 0:
        if bar.open <= stop:
            return bar.open
        if bar.low <= stop:
            return stop
    else:
        if bar.open >= stop:
            return bar.open
        if bar.high >= stop:
            return stop
    return None


def simulate_session_trades(
    strategy: str,
    sessions: dict,
    signal_fn: Callable,
    costs: CostModel,
    doubled: bool = False,
    spy_to_mes_points: float = 10.0,
) -> list[Trade]:
    """signal_fn(session_bars, context) -> dict or None.

    Required keys: side (+1/-1), signal_index, stop, reason.
    Optional: target.
    Entry is the next bar open after signal_index. No same-bar fill.
    """
    trades: list[Trade] = []
    dates = sorted(sessions)
    context = {"prev_close": None, "prev_high": None, "prev_low": None}
    rt_cost = costs.round_trip_dollars(doubled=doubled)
    for d in dates:
        bars: list[Bar] = sessions[d]
        sig = signal_fn(bars, context)
        context = {
            "prev_close": bars[-1].close,
            "prev_high": max(b.high for b in bars),
            "prev_low": min(b.low for b in bars),
            "prev_open": bars[0].open,
        }
        if not sig:
            continue
        i = int(sig["signal_index"])
        if i < 0 or i + 1 >= len(bars):
            continue
        side = int(sig["side"])
        entry_bar = bars[i + 1]
        entry = entry_bar.open
        stop = float(sig["stop"])
        target = sig.get("target")
        exit_px = None
        exit_ts = None
        reason_exit = "session_flatten"
        mfe = 0.0
        mae = 0.0
        for j in range(i + 1, len(bars)):
            bar = bars[j]
            if side > 0:
                mfe = max(mfe, bar.high - entry)
                mae = min(mae, bar.low - entry)
            else:
                mfe = max(mfe, entry - bar.low)
                mae = min(mae, entry - bar.high)
            hit = _fill_stop(side, stop, bar)
            if hit is not None:
                exit_px = hit
                exit_ts = bar.ts
                reason_exit = "stop"
                break
            if target is not None:
                tgt = float(target)
                if side > 0 and bar.high >= tgt:
                    exit_px = tgt if bar.open < tgt else bar.open
                    exit_ts = bar.ts
                    reason_exit = "target"
                    break
                if side < 0 and bar.low <= tgt:
                    exit_px = tgt if bar.open > tgt else bar.open
                    exit_ts = bar.ts
                    reason_exit = "target"
                    break
            # flatten on last RTH bar close
            if j == len(bars) - 1 or (bar.dt_ny.hour, bar.dt_ny.minute) >= (15, 55):
                exit_px = bar.close
                exit_ts = bar.ts
                reason_exit = "session_flatten"
                break
        if exit_px is None:
            continue
        gross_points = side * (exit_px - entry)
        # Convert proxy points to MES dollars. SPY ~ 1/10 SPX, MES $5/SPX point.
        mes_points = gross_points * spy_to_mes_points
        gross_dollars = mes_points * costs.dollars_per_point
        net = gross_dollars - rt_cost
        trades.append(
            Trade(
                strategy=strategy,
                session=str(d),
                side=side,
                entry_ts=entry_bar.ts,
                exit_ts=int(exit_ts),
                entry=entry,
                exit=float(exit_px),
                reason_entry=str(sig["reason"]),
                reason_exit=reason_exit,
                gross_points=gross_points,
                cost_dollars=rt_cost,
                net_dollars=net,
                mfe_points=mfe,
                mae_points=mae,
            )
        )
    return trades


def summarize(trades: Iterable[Trade]) -> dict:
    rows = list(trades)
    n = len(rows)
    if n == 0:
        return {"n": 0}
    nets = [t.net_dollars for t in rows]
    wins = [x for x in nets if x > 0]
    losses = [x for x in nets if x <= 0]
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for x in nets:
        equity += x
        peak = max(peak, equity)
        max_dd = min(max_dd, equity - peak)
    mean = sum(nets) / n
    var = sum((x - mean) ** 2 for x in nets) / (n - 1) if n > 1 else 0.0
    return {
        "n": n,
        "win_rate": len(wins) / n,
        "mean_net": mean,
        "sum_net": sum(nets),
        "mean_winner": (sum(wins) / len(wins)) if wins else 0.0,
        "mean_loser": (sum(losses) / len(losses)) if losses else 0.0,
        "profit_factor": (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else None,
        "max_drawdown": max_dd,
        "std": var ** 0.5,
        "sharpe_trade": (mean / (var ** 0.5)) if var > 0 else None,
    }
