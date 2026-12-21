import unittest
import frozen_probes
from research_guard import validate_controls, check_time


class TestGuard(unittest.TestCase):
    def test_stub_artifact(self):
        summary, _ = frozen_probes.controls([], [], [1], 1, 1)
        self.assertEqual((summary["unique"], summary["wins"]), (1, 5000))

    def test_times(self):
        check_time(1, 2, 2, 3, 3)
        for args in [(1, 3, 2, 4, 4), (1, 1, 2, 4, 3), (2, 1, 2, 3, 3)]:
            with self.assertRaises(ValueError):
                check_time(*args)

    def test_population(self):
        rows = [range(i, i+200, 2) for i in range(5000)]
        pool = set(range(5200))
        returns = list(range(5000))
        self.assertEqual(validate_controls(4750, rows, returns, pool, 100, 2), 4750)
        for bad, values in [(rows, [1]*5000), (rows, returns[:-1]),
                            (rows, [float("nan")]+returns[1:]),
                            ([rows[1]]+rows[1:], returns),
                            ([range(100)]+rows[1:], returns)]:
            with self.assertRaises(ValueError):
                validate_controls(0, bad, values, pool, 100, 2)
        with self.assertRaises(ValueError):
            validate_controls(0, rows, returns, pool, 99, 2)
