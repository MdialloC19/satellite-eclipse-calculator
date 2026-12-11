"""Focused numerical and boundary checks for the SP3 holdout experiment."""

import datetime as dt
import hashlib
import tempfile
import unittest
from pathlib import Path

from validate_sp3_interpolation import audit_file, interpolate, validation_cases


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

    def test_audit_reports_missing_duplicate_and_invalid_positions(self):
        header = ["#aP2003  9 22  0  0  0.00000000      96 ORBIT IGS00 HLM IGS",
                  "## 1237  86400.00000000   900.00000000 52904 0.0000000000000"]
        for problem in ("missing", "duplicate", "invalid", "zero_vector"):
            with self.subTest(problem=problem), tempfile.TemporaryDirectory() as folder:
                lines = header.copy()
                for index in range(96):
                    hour, minute = divmod(index * 15, 60)
                    lines.append(f"*  2003  9 22 {hour:2d} {minute:2d}  0.00000000")
                    for prn in (14, 16, 28):
                        if problem == "missing" and index == 11 and prn == 14:
                            continue
                        affected = index == 11 and prn == 14
                        x = "999999.999999" if problem == "invalid" and affected else "10000.000000"
                        y, z = "20000.000000", "30000.000000"
                        if problem == "zero_vector" and affected:
                            x, y, z = "0.000000", "0.000000", "0.000000"
                        position = f"P {prn:2d} {x} {y} {z} 0.000000"
                        lines.append(position)
                        if problem == "duplicate" and index == 11 and prn == 14:
                            lines.append(position)
                path = Path(folder) / "test.sp3"
                path.write_text("\n".join(lines) + "\n")
                source = {"gps_date": "2003-09-22",
                          "plaintext_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                with self.assertRaisesRegex(ValueError, "test.sp3 G14 2003-09-22 02:45:00"):
                    audit_file(path, source)


if __name__ == "__main__":
    unittest.main()
