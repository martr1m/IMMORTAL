import unittest
import historical as h


class Historical(unittest.TestCase):
    def setUp(self):
        self.t = h.START
        self.calendar = ["2022-11-01", "2022-11-02"]
        self.data = {(v, p): [[v, p, t, 1, 4, 2, 3, 10, t+h.DAY+2]
                              for t in (self.t, self.t+h.DAY)]
                     for v in h.VENUES for p in h.PRODUCTS}
        self.data["DGS3MO"] = [["DGS3MO", d, 4.0, self.t+2*h.DAY, self.t+3*h.DAY]
                               for d in self.calendar]
        self.rows = self.data["coinbase", "BTC-USD"]

    def run_panel(self):
        return h.panel(self.data, {k: h.digest(v) for k, v in self.data.items()},
                       self.calendar, h.digest(self.calendar), as_of=self.t+4*h.DAY, end=self.t+2*h.DAY)

    def test_complete(self):
        self.assertEqual(list(self.run_panel().values()), [2]*5)

    def test_absent_venue(self):
        del self.data["kraken", "ETH-USD"]
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_alias(self):
        self.rows[1][0] = "kraken"
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_gap(self):
        self.rows.pop()
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_duplicate(self):
        self.rows[1] = self.rows[0]
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_utc_shift(self):
        self.rows[0][2] -= 3600
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_capture_before_close(self):
        self.rows[0][-1] = self.t+1
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_changed_snapshot(self):
        pin = h.digest(self.rows)
        self.rows[0][7] += 1
        with self.assertRaisesRegex(ValueError, "digest"):
            h.daily("coinbase", "BTC-USD", self.rows, pin, as_of=h.END)

    def test_rate_gap(self):
        self.data["DGS3MO"].pop()
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_discount_rate_substitution(self):
        self.data["DGS3MO"][0][0] = "DTB3"
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_early_receipt(self):
        self.data["DGS3MO"][0][-1] = self.t
        with self.assertRaises(ValueError):
            self.run_panel()


    def test_future_bar_capture(self):
        self.rows[0][-1] = self.t+5*h.DAY
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_future_rate_capture(self):
        self.data["DGS3MO"][0][-1] = self.t+5*h.DAY
        with self.assertRaises(ValueError):
            self.run_panel()

    def test_shortened_calendar_and_rates(self):
        fixed = h.digest(self.calendar)
        self.calendar.pop()
        self.data["DGS3MO"].pop()
        with self.assertRaisesRegex(ValueError, "calendar changed"):
            h.panel(self.data, {k: h.digest(v) for k, v in self.data.items()},
                    self.calendar, fixed, as_of=self.t+4*h.DAY, end=self.t+2*h.DAY)

    def test_milliseconds(self):
        self.rows[0][-1] *= 1000
        with self.assertRaises(ValueError):
            self.run_panel()


class DecisionClock(unittest.TestCase):
    def setUp(self):
        from datetime import datetime, timezone
        days = range(h.START, h.END, h.DAY)
        self.rows = {(v, p): [[v, p, t, 1, 4, 2, 3, 10, t+h.DAY+2] for t in days]
                     for v in h.VENUES for p in h.PRODUCTS}
        self.rates = []
        for t in days:
            d = datetime.fromtimestamp(t, timezone.utc).date()
            if d.weekday() < 5:
                self.rates.append(["DGS3MO", d.isoformat(), 3, t+3600, t+3601])
        self.rows["DGS3MO"] = self.rates

    def check(self):
        cal = [x[1] for x in self.rates]
        from unittest.mock import patch
        # Isolate timestamp tests from the fixed external calendar.
        with patch.object(h, "CALENDAR_PIN", h.digest(cal)):
            return h.audit_decisions(self.rows, {k: h.digest(v) for k,v in self.rows.items()},
                                     cal, h.digest(cal), as_of=h.END+h.DAY)

    def test_self_signed_weekly_calendar(self):
        self.rows["DGS3MO"] = self.rates[::5]
        cal = [r[1] for r in self.rows["DGS3MO"]]
        with self.assertRaisesRegex(ValueError, "unapproved fixing calendar"):
            h.audit_decisions(self.rows, {k: h.digest(v) for k,v in self.rows.items()},
                              cal, h.digest(cal), as_of=h.END+h.DAY)

    def test_daily_clock(self):
        self.assertEqual(self.check()["kraken","BTC-USD"],1502)

    def test_late_candle(self):
        self.rows["kraken","ETH-USD"][(h.FIRST-h.START)//h.DAY-2][-1] = h.FIRST
        with self.assertRaisesRegex(ValueError, "late candle"):
            self.check()

    def test_no_fallback_to_older_release(self):
        last = max(i for i,r in enumerate(self.rates) if r[3]<h.FIRST)
        self.rates[last][-1] = h.FIRST
        with self.assertRaisesRegex(ValueError, "delayed release"):
            self.check()

    def test_retrospective_capture(self):
        for row in self.rates:
            row[-1] = h.END
        with self.assertRaisesRegex(ValueError, "delayed release"):
            self.check()

    def test_sparse_series(self):
        del self.rates[1:]
        with self.assertRaisesRegex(ValueError, "stale"):
            self.check()

    def test_no_plain_replay(self):
        from momentum import replay
        from synthetic import fixture
        raw = fixture()
        raw["BTC"][0][-1] = 2
        with self.assertRaisesRegex(ValueError, "synthetic fixture only"):
            replay(raw,15)
