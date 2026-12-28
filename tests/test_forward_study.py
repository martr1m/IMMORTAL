"""Synthetic, offline checks. No quotes leave or enter the test process."""
from decimal import Decimal
from unittest import TestCase

from lab import study


START = 480000
FIRST = START - 24
END = START + 365 * 48 - 24


def quote(h):
    if not FIRST <= h <= END:
        raise AssertionError("out of horizon")
    stamp = h * study.H
    # Alternating pressure sign, deterministic unrelated price cycle.
    slot = (h - FIRST) // 48
    bid = 10000 + ((h - FIRST) * 17 % 131)
    return dict(start_ms=stamp, server_ms=stamp, recv_ms=stamp + 70, seq=None,
                ask_ms=stamp, bid_ms=stamp, bid=str(bid), ask=str(bid + 1),
                bid_size="8" if slot % 2 == 0 else "4",
                ask_size="4" if slot % 2 == 0 else "8")


class ForwardStudy(TestCase):
    def test_fixed_screen(self):
        out = study.screen(quote, FIRST, END)
        self.assertEqual(out["last_exit_hour"], END)
        self.assertEqual(out["eligible"], 365)
        self.assertFalse(out["approved"] or out["formal"])
        for label, count in (("pressure", 183), ("absorption", 182)):
            row = out["books"][label]
            self.assertEqual(row["status"], "NO_GO", row.get("reason"))
            self.assertEqual(row["paired_quotes"], count)
            self.assertEqual(len(row["base"]["fills"]), count)
            self.assertLess(row["stress"]["equity"], row["base"]["equity"])
            self.assertEqual(row["gates"]["bills"], "UNKNOWN")
            null = row["controls"]
            self.assertEqual(null["trials"], 5000)
            self.assertEqual(null["tail"], (5001 - null["beaten"]) / 5001)
            self.assertEqual(len(null["digest"]), 64)
        self.assertNotEqual(*(b["controls"]["digest"] for b in out["books"].values()))

    def test_pressure_is_strictly_lagged(self):
        visits = []
        def tracked(h):
            visits.append(h)
            return quote(h)
        self.assertGreater(study.pressure(tracked, START), 0)
        self.assertEqual(visits, list(range(FIRST, START)))
        self.assertLess(study.pressure(quote, START + 48), 0)
        with self.assertRaisesRegex(ValueError, "wrong slot"):
            study.read(lambda h: quote(h + 1), FIRST)

    def test_no_interim_score(self):
        def limited(h):
            self.assertLess(h, END)
            return quote(h)
        for row in study.screen(limited, FIRST, END - 1)["books"].values():
            self.assertEqual(row["status"], "COLLECTING")
            self.assertNotIn("base", row)

    def test_gaps_block_both_directions(self):
        for gap in (FIRST, START + 3, END):
            outcome = study.screen(lambda h: None if h == gap else quote(h), FIRST, END)
            for row in outcome["books"].values():
                self.assertEqual(row["status"], "BLOCKED")
                self.assertNotIn("base", row)

    def test_no_support_no_score(self):
        with self.assertRaisesRegex(ValueError, "control support"):
            study.controls({START: ()}, (START,), Decimal("10000"))

    def test_insufficient_depth_never_shrinks_order(self):
        with self.assertRaises(ValueError):
            study.size(Decimal("10000"), Decimal("100"), Decimal("1"))

    def test_control_uses_intermediate_depth_veto(self):
        def thin(h):
            row = quote(h)
            if h == START + 12:
                row["bid_size"] = "0.00001"
            return row
        debit, _, available = study.pair(thin, START, 1)[:3]
        self.assertEqual(available, Decimal("0.00001"))
        with self.assertRaises(ValueError):
            study.size(study.CAP, debit, available)
