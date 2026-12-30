import unittest
from decimal import Decimal

from PROP_SIMULATOR.simulate import money, payout_from_xfa, simulate_path
from PROP_SIMULATOR.configs import get_config


class PropTests(unittest.TestCase):
    def test_exact_drawdown_boundary_fails(self):
        # 50k start, floor 48k. A close of exactly 48000 must fail.
        path = [-2000.0]
        res = simulate_path(path, "topstep_50k_standard")
        self.assertTrue(res["failed"])
        self.assertEqual(res["fail_reason"], "max_loss")

    def test_one_cent_above_floor_survives(self):
        path = [-1999.99]
        res = simulate_path(path, "topstep_50k_standard")
        self.assertFalse(res["failed"])

    def test_eval_breach(self):
        res = simulate_path([-500, -500, -500, -600], "topstep_50k_standard")
        self.assertTrue(res["failed"])

    def test_ordinary_pass_two_days(self):
        res = simulate_path([1500, 1500], "topstep_50k_standard")
        self.assertTrue(res["passed"])
        self.assertFalse(res["failed"])

    def test_consistency_raises_target(self):
        # 2200 best day raises target to 4000; 2200+800=3000 is not enough
        res = simulate_path([2200, 800], "topstep_50k_standard")
        self.assertFalse(res["passed"])

    def test_payout_calculation(self):
        # 5 winning days of 200 => balance 1000; 50% = 500; cap 2000; split 90% => 450
        res = payout_from_xfa([200, 200, 200, 200, 200], "topstep_50k_standard")
        self.assertTrue(res["reached_payout"])
        self.assertAlmostEqual(res["gross_request"], 500.0)
        self.assertAlmostEqual(res["net_payout"], 450.0)

    def test_intraday_trailing_example(self):
        res = simulate_path([1000, -2500], "intraday_trail_example")
        # after +1000, peak 51000, floor 49000; -2500 -> 48500 fails
        self.assertTrue(res["failed"])

    def test_money_rounding(self):
        self.assertEqual(str(money("1.225")), "1.22")  # ROUND_HALF_EVEN
        self.assertEqual(money(10).as_tuple().exponent, -2)

    def test_config_versioned(self):
        cfg = get_config("topstep_50k_standard")
        self.assertEqual(cfg["max_loss"], 2000.0)
        self.assertEqual(cfg["profit_target"], 3000.0)


if __name__ == "__main__":
    unittest.main()
