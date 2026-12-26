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
