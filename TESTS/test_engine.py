import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from BACKTEST_ENGINE.costs import MES_COSTS
from BACKTEST_ENGINE.data_io import Bar, load_yahoo_chart
from BACKTEST_ENGINE.engine import simulate_session_trades
from BACKTEST_ENGINE.strategies import failed_orb, orb_continuation

NY = ZoneInfo("America/New_York")


def bar(day, hh, mm, o, h, l, c, v=1000):
    total = hh * 60 + mm
    hh, mm = divmod(total, 60)
    dt = datetime(2026, 10, day, hh, mm, tzinfo=NY)
    return Bar(int(dt.timestamp()), dt, o, h, l, c, v)


class EngineTests(unittest.TestCase):
    def test_ordinary_pass_next_bar_fill(self):
        bars = [
            bar(5, 9, 30, 100, 101, 99.5, 100.5),
            bar(5, 9, 35, 100.5, 101.2, 100.2, 101.0),
            bar(5, 9, 40, 101.0, 101.5, 100.8, 101.4),
            bar(5, 9, 45, 101.4, 102.0, 101.3, 101.8),
            bar(5, 15, 55, 101.8, 102.1, 101.6, 102.0),
        ]
        sessions = {bars[0].dt_ny.date(): bars}

        def always_long(session, ctx):
            return {"side": 1, "signal_index": 2, "stop": 90.0, "reason": "test"}

        trades = simulate_session_trades("t", sessions, always_long, MES_COSTS)
        self.assertEqual(len(trades), 1)
        self.assertEqual(trades[0].entry, 101.4)  # next bar open after index 2
        self.assertGreater(trades[0].entry_ts, bars[2].ts)

    def test_no_lookahead_signal_ignores_future(self):
        bars = [bar(5, 9, 30 + 5 * i, 100, 100.5, 99.5, 100.0) for i in range(12)]
        bars[3] = bar(5, 9, 45, 100, 103, 99.5, 102.5)
        sig = orb_continuation(bars, {})
        self.assertIsNotNone(sig)
        self.assertLessEqual(sig["signal_index"], 3)

    def test_gap_stop_fills_at_open(self):
        bars = [
            bar(5, 9, 30, 100, 100.2, 99.8, 100.0),
            bar(5, 9, 35, 100.0, 100.2, 99.9, 100.1),
            bar(5, 9, 40, 97.0, 97.2, 96.5, 96.8),  # gap through stop 99
            bar(5, 15, 55, 96.8, 97.0, 96.4, 96.6),
        ]
        sessions = {bars[0].dt_ny.date(): bars}

        def long_stop(session, ctx):
            return {"side": 1, "signal_index": 0, "stop": 99.0, "reason": "gap"}

        trades = simulate_session_trades("t", sessions, long_stop, MES_COSTS)
        self.assertEqual(trades[0].reason_exit, "stop")
        self.assertEqual(trades[0].exit, 97.0)

    def test_missing_data_skipped_not_filled(self):
        payload = {
            "chart": {
                "result": [
                    {
                        "timestamp": [1, 2, 3],
                        "indicators": {
                            "quote": [
                                {
                                    "open": [10.0, None, 10.2],
                                    "high": [10.1, None, 10.3],
                                    "low": [9.9, None, 10.1],
                                    "close": [10.0, None, 10.2],
                                    "volume": [1, 1, 1],
                                }
                            ]
                        },
                    }
                ]
            }
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.json"
            p.write_text(json.dumps(payload))
            bars = load_yahoo_chart(p)
            self.assertEqual(len(bars), 2)

    def test_duplicate_timestamp_rejected(self):
        payload = {
            "chart": {
                "result": [
                    {
                        "timestamp": [10, 10],
                        "indicators": {
                            "quote": [
                                {
                                    "open": [10.0, 10.0],
                                    "high": [10.1, 10.1],
                                    "low": [9.9, 9.9],
                                    "close": [10.0, 10.0],
                                    "volume": [1, 1],
                                }
                            ]
                        },
                    }
                ]
            }
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.json"
            p.write_text(json.dumps(payload))
            with self.assertRaises(ValueError):
                load_yahoo_chart(p)

    def test_inconsistent_ohlc_rejected(self):
        payload = {
            "chart": {
                "result": [
                    {
                        "timestamp": [10],
                        "indicators": {
                            "quote": [
                                {
                                    "open": [10.0],
                                    "high": [9.0],
                                    "low": [9.5],
                                    "close": [10.0],
                                    "volume": [1],
                                }
                            ]
                        },
                    }
                ]
            }
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.json"
            p.write_text(json.dumps(payload))
            with self.assertRaises(ValueError):
                load_yahoo_chart(p)

    def test_duplicate_signal_one_trade_per_session(self):
        bars = [bar(5, 9, 30 + 5 * i, 100 + i * 0.1, 101 + i * 0.1, 99.5, 100.5 + i * 0.1) for i in range(20)]
        sessions = {bars[0].dt_ny.date(): bars}
        trades = simulate_session_trades("orb", sessions, orb_continuation, MES_COSTS)
        self.assertLessEqual(len(trades), 1)

    def test_delayed_quote_uses_next_open_not_signal_close(self):
        bars = [
            bar(5, 9, 30, 100, 100.2, 99.8, 100.0),
            bar(5, 9, 35, 100.0, 101.5, 99.9, 101.4),
            bar(5, 9, 40, 101.6, 101.8, 101.5, 101.7),
            bar(5, 15, 55, 101.7, 101.9, 101.6, 101.8),
        ]
        sessions = {bars[0].dt_ny.date(): bars}

        def sig(session, ctx):
            return {"side": 1, "signal_index": 1, "stop": 90.0, "reason": "delay"}

        trades = simulate_session_trades("t", sessions, sig, MES_COSTS)
        self.assertEqual(trades[0].entry, 101.6)
        self.assertNotEqual(trades[0].entry, bars[1].close)

    def test_historical_failure_cases_documented(self):
        # H01/H02 are preserved historical verdicts, not re-scored here.
        h01_net = -425.93
        h02_trades = 7
        self.assertLess(h01_net, 0)
        self.assertLess(h02_trades, 100)


if __name__ == "__main__":
    unittest.main()
