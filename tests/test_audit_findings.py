"""Failing regression tests. Copy into tests/ and run:
python -B -m unittest discover -s tests -p test_audit_findings.py -v
Synthetic responses only. No network."""
import io, json, tempfile, unittest
from pathlib import Path
from unittest import mock
import capture as c
import paper as p
import watch

BASE = 1_800_000_000_000


class Fake:
    def __init__(self):
        self.t, self.bid = BASE, 45000

    def open(self, req, timeout):
        s = self.t // 1000
        if "Depth" in req.full_url:
            book = {"bids": [[str(self.bid), "5", s]], "asks": [[str(self.bid + 1), "5", s]]}
            return io.BytesIO(json.dumps({"error": [], "result": {"XXBTZUSD": book}}).encode())
        day = s // 86400 * 86400
        rows = []
        for d in range(day - 40 * 86400, day + 1, 86400):
            x = 40000 + (d // 86400 % 1000) * 50
            rows.append([d, str(x), str(x + 9), str(x - 9), str(x), "0", "1", 5])
        key = "XETHZUSD" if "ETH" in req.full_url else "XXBTZUSD"
        return io.BytesIO(json.dumps({"error": [], "result": {key: rows, "last": day}}).encode())


class Findings(unittest.TestCase):
    def setUp(self):
        self.fake = Fake()
        for patch in (mock.patch.object(c, "now", lambda: self.fake.t),
                      mock.patch.object(c, "build_opener", lambda *a: self.fake)):
            patch.start()
            self.addCleanup(patch.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = c.connect(Path(self.tmp.name) / "x.db")
        self.addCleanup(self.db.close)
        p.initialize(self.db)

    def test_clean_monitor_run_logs_no_issues(self):
        for slot in range(5):
            self.fake.t = BASE + slot * 15000
            watch.request_slot(self.db, slot)
            self.fake.t += 10
            self.assertFalse(watch.pulse(self.db, slot, self.fake.t)["state"]["halt"])
        self.assertEqual(self.db.execute("SELECT * FROM issues").fetchall(), [])

    def cycle(self, t):
        for i, source in enumerate(("btc_daily", "eth_daily", "kraken_book")):
            self.fake.t = t + i * 2100
            c.collect(self.db, source)
        self.fake.t += 50
        return p.tick(self.db, self.fake.t)

    def test_gap_does_not_disable_the_stop(self):
        t0 = (BASE // 86400000 + 1) * 86400000 + 5000
        for k in range(3):
            row = self.cycle(t0 + k * 15000)
        self.assertNotEqual(row["state"]["qty"], "0")
        self.cycle(t0 + 85000)          # one gap over 30 s
        self.fake.bid = 20000           # price falls 55%
        for k in range(8, 12):
            row = self.cycle(t0 + k * 15000)
        self.assertEqual(row["state"]["qty"], "0", "position stranded after halt")


if __name__ == "__main__":
    unittest.main()
