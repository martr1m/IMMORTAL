import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from BACKTEST_ENGINE.data_io import Bar
from INDICATORS.reference import confirmed_or_break, opening_range, session_vwap

NY = ZoneInfo("America/New_York")


def bar(i, o, h, l, c, v=100):
    total = 9 * 60 + 30 + 5 * i
    hh, mm = divmod(total, 60)
    dt = datetime(2026, 10, 5, hh, mm, tzinfo=NY)
    return Bar(int(dt.timestamp()), dt, o, h, l, c, v)


class IndicatorTests(unittest.TestCase):
    def test_vwap_uses_only_past_and_current(self):
        bars = [bar(0, 10, 11, 9, 10, 100), bar(1, 10, 12, 10, 11, 100)]
        v = session_vwap(bars)
        self.assertAlmostEqual(v[0], (11 + 9 + 10) / 3)
        # changing a future bar cannot affect v[0]
        bars2 = bars + [bar(2, 50, 50, 50, 50, 100)]
        v2 = session_vwap(bars2)
        self.assertAlmostEqual(v[0], v2[0])

    def test_or_confirmed_after_window(self):
        bars = [
            bar(0, 10, 10.5, 9.5, 10),
            bar(1, 10, 10.4, 9.6, 10.1),
            bar(2, 10.1, 10.3, 9.7, 10.0),
            bar(3, 10.0, 11.0, 10.0, 10.8),
        ]
        hi, lo = opening_range(bars, 3)
        self.assertEqual(hi, 10.5)
        self.assertEqual(confirmed_or_break(bars, 3), 3)

    def test_no_negative_offset_break(self):
        bars = [
            bar(0, 10, 10.2, 9.8, 10),
            bar(1, 10, 10.2, 9.8, 10),
            bar(2, 10, 10.2, 9.8, 10),
            bar(3, 10, 10.2, 9.8, 10),
        ]
        self.assertIsNone(confirmed_or_break(bars, 3))


if __name__ == "__main__":
    unittest.main()
