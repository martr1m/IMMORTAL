from decimal import Decimal, localcontext
from unittest import TestCase

from lab.crosscheck import verify


class ForwardReconciliation(TestCase):
    def setUp(self):
        self.row = dict(ask="100", bid="110", qty="2", fee="0.02",
                        slip="0.01", net="7.404", entry_ms=10, exit_ms=20)

    def test_ledger(self):
        # Entry 202 + 4.04. Exit 217.80 less 4.356.
        with localcontext() as ctx:
            ctx.prec = 3
            self.assertEqual(verify([self.row], Decimal("10007.404")), Decimal("10007.404"))
        self.assertEqual(verify([], "10000"), 10000)
        with self.assertRaises(ValueError):
            verify([self.row], "10007.405")

    def test_sequential(self):
        other = dict(self.row, entry_ms=20, exit_ms=30)
        self.assertEqual(verify([self.row, other], "10014.808"), Decimal("10014.808"))
        for start in (10, 19, 30, True):
            with self.assertRaises(ValueError):
                verify([self.row, dict(other, entry_ms=start)], "10014.808")

    def test_budget(self):
        bound = dict(self.row, bid="100", qty="25", fee="0", slip="0", net="0")
        self.assertEqual(verify([bound], "10000"), 10000)
        with self.assertRaisesRegex(ValueError, "allocation"):
            verify([dict(bound, fee="0.0001", net="-0.5")], "9999.5")
        with self.assertRaisesRegex(ValueError, "allocation"):
            verify([dict(bound, bid="80", net="-500"),
                    dict(bound, entry_ms=21, exit_ms=31)], "9500")

    def test_bad_inputs(self):
        for change in [dict(net="7.405"), dict(qty=2), dict(fee="NaN"), dict(qty="0"),
                       dict(slip="-0.01"), dict(slip="1"), dict(bid="1e999")]:
            with self.assertRaises(ValueError):
                verify([dict(self.row, **change)], "10007.404")
        del self.row["fee"]
        with self.assertRaises(ValueError):
            verify([self.row], "10007.404")
