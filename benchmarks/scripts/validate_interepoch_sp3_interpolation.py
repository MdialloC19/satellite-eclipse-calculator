"""Measure 5-minute off-grid interpolation against a pinned ESA final SP3 orbit.

ESA supplies 5-minute positions. The experiment retains only its 15-, 30-, or
60-minute nodes, then predicts the 5- and 10-minute phases between native IGS
15-minute epochs. An ESA-to-ESA holdout measures reconstruction on that orbit.
IGS-to-ESA differences are reported separately because they also include
analysis-centre and reference-frame-realization differences.
"""

import argparse
import bisect
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import math
from pathlib import Path

from validate_recent_sp3_interpolation import MANIFEST as IGS_MANIFEST, load_cohort
from validate_sp3_interpolation import interpolate, parse_epoch, stats

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "benchmarks/manifests/esa-2025-5min-sources.json"
RESULTS = ROOT / "benchmarks/results"
FIELDS = ("gps_date", "prn", "retained_interval_s", "interpolation_points",
          "gps_epoch", "phase_s", "esa_holdout_error_m",
          "igs_esa_intermediate_difference_m", "igs_esa_prediction_difference_m")
NATIVE_FIELDS = ("gps_date", "prn", "gps_epoch", "igs_esa_native_difference_m")
STRIDES = (3, 6, 12)  # 5-minute ESA samples -> retained 15, 30, 60 minutes
POINT_COUNTS = (4, 8)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_esa_day(source, manifest):
    path = ROOT / "benchmarks/fixtures/esa-2025" / source["file"]
    compressed = path.read_bytes()
    if sha256(compressed) != source["compressed_sha256"]:
        raise ValueError(f"Compressed SHA-256 mismatch: {path.name}")
    plaintext = gzip.decompress(compressed)
    if sha256(plaintext) != source["plaintext_sha256"]:
        raise ValueError(f"Plaintext SHA-256 mismatch: {path.name}")
    lines = plaintext.decode("ascii").splitlines()
    header = lines[0].split()
    if (not lines[0].startswith("#dP") or int(header[6]) != 289
            or header[8] != manifest["frame_header"]):
        raise ValueError(f"Unexpected ESA version, epoch count, or frame: {path.name}")
    if float(lines[1].split()[3]) != manifest["epoch_interval_s"]:
        raise ValueError(f"Unexpected ESA sampling: {path.name}")
    if not any(line.startswith("%c") and "GPS" in line.split() for line in lines):
        raise ValueError(f"GPS time system missing: {path.name}")

    epochs = []
    positions = {prn: [] for prn in manifest["prns"]}
    seen = set()
    current = None
    for line in lines:
        if line.startswith("* "):
            current = parse_epoch(line)
            if epochs and (current - epochs[-1]).total_seconds() != 300:
                raise ValueError(f"Missing or duplicate ESA epoch: {path.name}")
            epochs.append(current)
            seen = set()
        elif line.startswith("P") and current is not None:
            prn = line[1:4]
            if prn not in positions:
                continue
            if prn in seen:
                raise ValueError(f"Duplicate ESA {prn} at {current}")
            seen.add(prn)
            xyz = tuple(float(value) for value in line[4:].split()[:3])
            if (len(xyz) != 3 or xyz == (0.0, 0.0, 0.0)
                    or any(not math.isfinite(value) or abs(value) >= 999999 for value in xyz)):
                raise ValueError(f"Invalid ESA {prn} position at {current}")
            positions[prn].append((current, xyz))

    day = dt.date.fromisoformat(source["gps_date"])
    if (len(epochs) != 289 or epochs[0] != dt.datetime.combine(day, dt.time())
            or epochs[-1] != epochs[0] + dt.timedelta(days=1)):
        raise ValueError(f"Unexpected ESA daily coverage: {path.name}")
    for prn, points in positions.items():
        if [time for time, _ in points] != epochs:
            raise ValueError(f"Missing or unordered ESA {prn} position: {path.name}")
    return positions


def load_esa(manifest):
    if [source["gps_date"] for source in manifest["sources"]] != manifest["dates_gps"]:
        raise ValueError("ESA source dates differ from manifest")
    cohort = {prn: [] for prn in manifest["prns"]}
    previous_endpoint = None
    overlaps = []
    for source in manifest["sources"]:
        daily = read_esa_day(source, manifest)
        for prn, points in daily.items():
            if previous_endpoint is not None:
                previous = previous_endpoint[prn]
                if previous[0] != points[0][0]:
                    raise ValueError(f"ESA day boundary missing for {prn}")
                gap_m = 1000 * math.dist(previous[1], points[0][1])
                if gap_m >= 0.1:
                    raise ValueError(f"ESA day boundary differs by {gap_m:.3f} m for {prn}")
                overlaps.append({"prn": prn, "gps_epoch": points[0][0].isoformat(),
                                 "daily_solution_difference_m": gap_m})
            cohort[prn].extend(points[:-1])  # Exclude duplicate next-day 00:00 epoch.
        previous_endpoint = {prn: points[-1] for prn, points in daily.items()}
    for prn, points in cohort.items():
        if len(points) != 1440:
            raise ValueError(f"Expected 1440 ESA epochs for {prn}")
        for left, right in zip(points, points[1:]):
            if (right[0] - left[0]).total_seconds() != 300:
                raise ValueError(f"ESA 5-minute gap for {prn}")
    return cohort, overlaps


def make_csv(rows, fields):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: f"{value:.6f}" if isinstance(value, float) else value
                         for key, value in row.items()})
    return stream.getvalue()


def calculate():
    manifest = json.loads(MANIFEST.read_text())
    esa, overlaps = load_esa(manifest)
    igs, _ = load_cohort(json.loads(IGS_MANIFEST.read_text()))
    if list(esa) != list(igs):
        raise ValueError("ESA and IGS PRNs differ")
    rows = []
    native = []
    for prn in esa:
        dense = esa[prn]
        original = igs[prn]
        if len(original) != 480 or [sample[0] for sample in dense[::3]] != [sample[0] for sample in original]:
            raise ValueError(f"ESA and IGS native epochs differ for {prn}")
        for (epoch, esa_xyz), (_, igs_xyz) in zip(dense[::3], original):
            native.append({"gps_date": epoch.date().isoformat(), "prn": prn,
                           "gps_epoch": epoch.isoformat(),
                           "igs_esa_native_difference_m": 1000 * math.dist(igs_xyz, esa_xyz)})
        for stride in STRIDES:
            esa_retained = dense[::stride]
            igs_retained = original[::stride // 3]
            if [sample[0] for sample in esa_retained] != [sample[0] for sample in igs_retained]:
                raise ValueError(f"ESA and IGS retained epochs differ for {prn}/{stride}")
            times = [sample[0] for sample in esa_retained]
            for count in POINT_COUNTS:
                for index, (epoch, truth) in enumerate(dense):
                    if index % 3 == 0 or not (times[0] < epoch < times[-1]):
                        continue  # Only 5- and 10-minute phases, never extrapolation.
                    insertion = bisect.bisect_left(times, epoch)
                    start = max(0, min(insertion - count // 2, len(times) - count))
                    esa_window = esa_retained[start:start + count]
                    igs_window = igs_retained[start:start + count]
                    if len(esa_window) != count or epoch in [sample[0] for sample in esa_window]:
                        raise ValueError(f"Target leaked into ESA window at {epoch}")
                    esa_prediction = interpolate(esa_window, epoch)
                    igs_prediction = interpolate(igs_window, epoch)
                    rows.append({
                        "gps_date": epoch.date().isoformat(), "prn": prn,
                        "retained_interval_s": stride * 300, "interpolation_points": count,
                        "gps_epoch": epoch.isoformat(), "phase_s": (index % 3) * 300,
                        "esa_holdout_error_m": 1000 * math.dist(esa_prediction, truth),
                        "igs_esa_intermediate_difference_m": 1000 * math.dist(igs_prediction, truth),
                        "igs_esa_prediction_difference_m": 1000 * math.dist(igs_prediction, esa_prediction),
                    })

    if len(native) != 1440 or len(rows) != 17196:
        raise ValueError(f"Unexpected sample count: {len(native)} native, {len(rows)} intermediate")
    groups = []
    for stride in STRIDES:
        for count in POINT_COUNTS:
            subset = [row for row in rows if row["retained_interval_s"] == stride * 300
                      and row["interpolation_points"] == count]
            expected = 3 * (480 // (stride // 3) - 1) * (2 * stride // 3)
            if len(subset) != expected or {row["phase_s"] for row in subset} != {300, 600}:
                raise ValueError(f"Wrong intermediate sample count for {stride}/{count}")
            groups.append({
                "retained_interval_s": stride * 300, "interpolation_points": count,
                "samples": len(subset),
                "esa_holdout_error_m": stats(subset, "esa_holdout_error_m"),
                "igs_esa_intermediate_difference_m": stats(subset, "igs_esa_intermediate_difference_m"),
                "igs_esa_prediction_difference_m": stats(subset, "igs_esa_prediction_difference_m"),
            })
    summary = {
        "question": "How does position-only interpolation behave at 5- and 10-minute phases between native 15-minute IGS SP3 epochs?",
        "source_manifest": "benchmarks/manifests/esa-2025-5min-sources.json",
        "dates_gps": manifest["dates_gps"], "prns": manifest["prns"],
        "frames": {"ESA": manifest["frame_header"], "IGS": "IGb20"},
        "method": "Local Cartesian Lagrange on positions only, same retained epochs and window selection for ESA and IGS",
        "target_phases_s": [300, 600],
        "total_native_comparisons": len(native), "total_intermediate_comparisons": len(rows),
        "esa_day_boundary_overlaps": overlaps,
        "igs_esa_native_difference_m": stats(native, "igs_esa_native_difference_m"),
        "results": groups,
        "limitations": [
            "ESA holdout measures interpolation on the ESA solution at 5-minute epochs, not the unknown true IGS trajectory between 15-minute nodes.",
            "The IGS-to-ESA difference combines interpolation, analysis-centre solution differences, and frame-realization effects; it is not pure interpolation error.",
            "ESA analysis-centre output contributes to IGS combinations and is not statistically independent of the IGS final product.",
            "ESA header says IGS20, IGS header says IGb20. No frame transform is applied; official IGS documentation states zero datum transformation parameters, but product residuals remain.",
            "No positions beyond the last retained epoch are extrapolated; no eclipse timing is assessed.",
        ],
    }
    return rows, native, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare recalculated results with published files")
    args = parser.parse_args()
    rows, native, summary = calculate()
    outputs = {
        "sp3-interepoch-2025.csv": make_csv(rows, FIELDS),
        "sp3-interepoch-native-2025.csv": make_csv(native, NATIVE_FIELDS),
        "sp3-interepoch-2025-summary.json": json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
    }
    if args.check:
        for name, contents in outputs.items():
            if (RESULTS / name).read_text() != contents:
                raise SystemExit(f"Published {name} differs; regenerate and review")
    else:
        RESULTS.mkdir(exist_ok=True)
        for name, contents in outputs.items():
            (RESULTS / name).write_text(contents)
    print(f"Audited {len(summary['dates_gps'])} ESA SP3 days; compared {len(native)} native and {len(rows)} off-grid positions")
    for result in summary["results"]:
        holdout = result["esa_holdout_error_m"]
        cross = result["igs_esa_intermediate_difference_m"]
        print(f"{result['retained_interval_s']} s / {result['interpolation_points']} points: "
              f"ESA holdout median {holdout['median_m']:.3f} m, P95 {holdout['p95_m']:.3f} m, "
              f"max {holdout['maximum_m']:.3f} m; IGS–ESA median {cross['median_m']:.3f} m")


if __name__ == "__main__":
    main()
