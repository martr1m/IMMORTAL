"""Load Yahoo chart JSON into timezone-aware bars. Fail closed on bad rows."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class Bar:
    ts: int
    dt_ny: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


def load_yahoo_chart(path: str | Path) -> list[Bar]:
    raw = json.loads(Path(path).read_text())
    result = raw["chart"]["result"][0]
    ts = result.get("timestamp") or []
    q = result["indicators"]["quote"][0]
    bars: list[Bar] = []
    prev = None
    for i, t in enumerate(ts):
        o, h, l, c, v = q["open"][i], q["high"][i], q["low"][i], q["close"][i], q["volume"][i]
        if None in (o, h, l, c):
            continue
        o, h, l, c = float(o), float(h), float(l), float(c)
        v = 0.0 if v is None else float(v)
        if not (l <= min(o, c) <= max(o, c) <= h) or min(o, h, l, c) <= 0:
            raise ValueError(f"invalid OHLC at {t}")
        if prev is not None and t <= prev:
            raise ValueError("unordered or duplicate timestamp")
        dt = datetime.fromtimestamp(int(t), tz=timezone.utc).astimezone(NY)
        bars.append(Bar(int(t), dt, o, h, l, c, v))
        prev = t
    return bars


def rth_sessions(bars: list[Bar], start_hm=(9, 30), end_hm=(16, 0)) -> dict:
    sessions: dict = {}
    for b in bars:
        hm = (b.dt_ny.hour, b.dt_ny.minute)
        if hm < start_hm or hm >= end_hm:
            continue
        sessions.setdefault(b.dt_ny.date(), []).append(b)
    return sessions


def complete_sessions(sessions: dict, min_bars: int) -> dict:
    return {d: rows for d, rows in sessions.items() if len(rows) >= min_bars}
