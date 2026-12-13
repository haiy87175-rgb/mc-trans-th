import math
import unittest
import numpy as np
import foot_handover as h
import support_evidence as b


class TimingTests(unittest.TestCase):
    def test_short_glitch(self):
        self.assertEqual(h.event_start("raw", 50, 10, 2, 6), 6)
        self.assertEqual(h.event_start("confirm3", 50, 10, 2, 6), 64)

    def test_long_glitch(self):
        self.assertEqual(h.event_start("confirm3", 50, 10, 8, 6), 10)

    def test_exact_contact(self):
        for d in h.DELAYS:
            self.assertLess(h.simulate("oracle", d, 0, 0, 2)["peak_drop_mm"], 1e-9)

    def test_grid_and_time_step(self):
        differences = []
        for args in h.product(h.POLICIES, h.DELAYS, h.LAGS, h.WIDTHS, h.ONSETS):
            coarse = h.simulate(*args)
            fine = h.simulate(*args, dt_ms=0.5)
            differences.append(abs(coarse["peak_drop_mm"] - fine["peak_drop_mm"]))
        self.assertEqual(len(differences), 504)
        self.assertLess(max(differences), 0.5)
        print("Max drop delta (mm)", max(differences))

    def test_trace(self):
        points = []
        result = h.simulate("clock", 50, 10, 2, 6, trace=points)
        self.assertEqual(len(points), 500)
        self.assertAlmostEqual(max(p[1] for p in points), result["peak_drop_mm"])


class PlateTests(unittest.TestCase):
    def test_preload(self):
        row, pre = b.run(4, math.inf, 0.001)
        self.assertAlmostEqual(row["static_total_N"], 117.72, places=1)
        self.assertIsNone(row["failure_ms"])
        self.assertEqual(len(pre), 200)

    def test_divergence(self):
        for dt in (0.001, 0.0005):
            ref, intact = b.run(4, math.inf, dt)
            row, damaged = b.run(4, 30, dt)
            np.testing.assert_array_equal(intact, damaged)
            self.assertGreaterEqual(row["failure_ms"], 200)
            self.assertGreater(row["post_peak_drop_mm"], ref["post_peak_drop_mm"] + 5)

    def test_plate_signal(self):
        points = []
        row, _ = b.run(4, 30, 0.001, trace=points)
        self.assertEqual(len(points), 650)
        self.assertAlmostEqual(
            max(x[2] for x in points[200:]), row["post_peak_drop_mm"], places=3
        )
