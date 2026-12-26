import json
import unittest
from datetime import date
from calendar_null import collect, controls
from synthetic import fixture
import momentum as m


class ReplayTests(unittest.TestCase):
    def test_grid(self):
        rows = [[i, 9, 11, 10, 10, 1] for i in (0, 1, 2)]
        for bad in [rows[:1]+rows[2:], rows[1:], rows[:-1], rows[::-1],
                    rows+[rows[-1]], [[0, 9, 11, 10, float("nan"), 1]]+rows[1:]]:
            with self.assertRaises(ValueError):
                m.normalize(bad, start=0, end=3, step=1)

    def test_unavailable_close(self):
        rows = fixture()["BTC"]
        i = m.OFFSET
        rows[i-2][4] = rows[i-32][4]*1.1
        rows[i-1][4] = rows[i][4] = 0.
        self.assertTrue(m.eligible(rows, i))
        rows[i-2][4] = rows[i-32][4]
        self.assertFalse(m.eligible(rows, i))

    def test_stops(self):
        bars = [[i, 95, 105, 100, 100, 1] for i in range(8)]
        self.assertEqual(m.exit_bar(bars, 0), (7,100,"time"))
        bars[1][1] = 85
        self.assertEqual(m.exit_bar(bars, 0), (1,92,"stop"))
        bars[1][3] = 89
        self.assertEqual(m.exit_bar(bars, 0), (1,89,"stop"))

    def test_benchmark(self):
        rates = fixture()["yields"]
        with self.assertRaises(ValueError):
            m.bills({})
        rates["20221231"] = 99
        with self.assertRaises(ValueError):
            m.bills(rates)
        with self.assertRaises(ValueError):
            json.loads('{"x":1,"x":2}', object_pairs_hook=m.unique_keys)

    def test_control_exhaustion(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            collect([lambda: (1,), lambda: (2,)])

    def test_rejected_inputs(self):
        data = fixture()
        for invalid in [[], [m.OFFSET]*100]:
            with self.assertRaises(ValueError):
                controls(data["BTC"], invalid, "BTC", 15, 20)
        with self.assertRaises(ValueError):
            m.book(data["BTC"], list(range(100)), 15)
        with self.assertRaises(ValueError):
            m.replay(data, -1)
        from unittest.mock import patch
        with patch.object(m, "schedule", return_value=list(range(99))):
            with self.assertRaisesRegex(ValueError, "count blocked before performance"):
                m.replay(data, 15)
        data["ETH"] = [[r[0],1,1,1,1,1] for r in data["ETH"]]
        with self.assertRaisesRegex(ValueError, "synthetic fixture only"):
            m.replay(data, 15)

    def test_synthetic_replay(self):
        report = m.replay(fixture(), 15, with_controls=True)
        for name in m.SYMBOLS:
            obj = report[name]
            self.assertGreaterEqual(obj["n"], 100)
            self.assertAlmostEqual(sum(f["net"] for f in obj["fills"])*100, obj["net_pct"])
            control = obj["controls"]
            self.assertEqual(control["trials"], 5000)
            self.assertEqual(control["bonferroni_sensitivity"], min(1., 20*control["mc_tail"]))
