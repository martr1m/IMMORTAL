"""Independent E07 reconstruction. Does not import BACKTEST_ENGINE.strategies."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[1]


def load(path):
    raw = json.loads(Path(path).read_text())
    res = raw["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    rows = []
    for i, t in enumerate(res["timestamp"]):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c):
            continue
        dt = datetime.fromtimestamp(int(t), tz=timezone.utc).astimezone(NY)
        if (dt.hour, dt.minute) < (9, 30) or (dt.hour, dt.minute) >= (16, 0):
            continue
        rows.append((dt.date(), dt, float(o), float(h), float(l), float(c)))
    return rows


def stop_fill(side, stop, o, h, l):
    if side > 0:
        if o <= stop:
            return o
        if l <= stop:
            return stop
    else:
        if o >= stop:
            return o
        if h >= stop:
            return stop
    return None


def main():
    rows = load(ROOT / "data/raw/SPY_1h_730d.json")
    sessions = {}
    for r in rows:
        sessions.setdefault(r[0], []).append(r)
    complete = {d: bars for d, bars in sessions.items() if len(bars) >= 6}
    dates = sorted(complete)
    cut = int(len(dates) * 0.8)
    dev = dates[:cut]
    nets = []
    fee = 1.22 + 2.50
    for d in dev:
        bars = complete[d]
        first = bars[0]
        side = 1 if first[5] >= first[2] else -1
        stop = first[4] if side > 0 else first[3]
        idx = None
        for i, b in enumerate(bars):
            if (b[1].hour, b[1].minute) >= (15, 0):
                idx = i - 1
                break
        if idx is None or idx + 1 >= len(bars):
            continue
        entry = bars[idx + 1][2]
        exit_px = None
        for b in bars[idx + 1 :]:
            hit = stop_fill(side, stop, b[2], b[3], b[4])
            if hit is not None:
                exit_px = hit
                break
            if (b[1].hour, b[1].minute) >= (15, 55) or b is bars[-1]:
                exit_px = b[5]
                break
        if exit_px is None:
            continue
        gross = side * (exit_px - entry)
        nets.append(gross * 50.0 - fee)
    print("independent_e07_n", len(nets))
    print("independent_e07_mean", sum(nets) / len(nets) if nets else None)
    print("independent_e07_sum", sum(nets) if nets else None)


if __name__ == "__main__":
    main()
