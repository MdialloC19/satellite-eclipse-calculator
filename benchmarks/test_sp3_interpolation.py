"""Focused numerical and boundary checks for the SP3 holdout experiment."""

import datetime as dt
import unittest

from validate_sp3_interpolation import interpolate, validation_cases


class Sp3InterpolationTests(unittest.TestCase):
    def test_local_polynomials_reconstruct_known_curves(self):
        origin = dt.datetime(2003, 9, 22)
        for count, degree in ((4, 3), (8, 7)):
            polynomial = lambda x: 26500 + sum((x / 8) ** power for power in range(1, degree + 1))
            samples = [(origin + dt.timedelta(seconds=1800 * index),
                        (polynomial(index), 0.5 * polynomial(index), -polynomial(index)))
                       for index in range(count)]
            target = origin + dt.timedelta(seconds=900)
            expected = polynomial(0.5)
            actual = interpolate(samples, target)
            for value, reference in zip(actual, (expected, 0.5 * expected, -expected)):
                self.assertAlmostEqual(value, reference, places=8)

    def test_day_boundary_is_used_but_final_point_is_not_extrapolated(self):
        origin = dt.datetime(2003, 9, 22)
        points = [(origin + dt.timedelta(seconds=900 * index),
                   (float(index), 0.0, 0.0)) for index in range(192)]
        cases = list(validation_cases(points, stride=2, count=4))
        times = [case[0] for case in cases]
        self.assertIn(origin + dt.timedelta(seconds=900 * 95), times)
        self.assertNotIn(origin + dt.timedelta(seconds=900 * 191), times)
        self.assertEqual(len(cases), 95)
        self.assertAlmostEqual(cases[47][2][0], 95.0)


if __name__ == "__main__":
    unittest.main()
