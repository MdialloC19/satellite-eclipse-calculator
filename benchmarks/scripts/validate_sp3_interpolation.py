"""Audit the pinned IGS SP3 cohort and measure out-of-sample interpolation error.

Methods are fixed before looking at errors: local 4-point (cubic) and 8-point
(degree-7) Lagrange interpolation in SP3 IGS00 Cartesian coordinates. For each
PRN, every second point is withheld (30-minute retained cadence). A 60-minute
retained cadence is also tested as a sensitivity check. All days are joined
before window selection, so interior day boundaries are handled continuously.
Only withheld points bracketed by retained samples are evaluated; no
extrapolation is performed. SP3 times are GPS calendar times throughout.
"""

import argparse
import bisect
import csv
import datetime as dt
import hashlib
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "benchmarks/manifests/orbit-cohort-sources.json"
RESULTS = ROOT / "benchmarks/results"
PRNS = (14, 16, 28)
METHODS = (4, 8)
STRIDES = (2, 4)
EXPECTED_INTERVAL_SECONDS = 900
EXPECTED_EPOCHS_PER_DAY = 96
FIELDS = ("gps_date", "prn", "sample_interval_s", "interpolation_points",
          "gps_epoch", "error_m", "dx_m", "dy_m", "dz_m")


def fail(path, prn, epoch, problem):
    raise ValueError(f"{path.name} G{prn:02d} {epoch}: {problem}")


def parse_epoch(line):
    values = line[1:].split()
    if len(values) != 6:
        raise ValueError(f"Invalid SP3 epoch: {line.rstrip()}")
    year, month, day, hour, minute = map(int, values[:5])
    return dt.datetime(year, month, day, hour, minute) + dt.timedelta(seconds=float(values[5]))


def audit_file(path, source):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != source["plaintext_sha256"]:
        raise ValueError(f"{path.name}: SHA-256 differs from pinned manifest")
    lines = path.read_text(encoding="ascii").splitlines()
    header = lines[0].split()
    if len(header) < 9 or int(header[6]) != EXPECTED_EPOCHS_PER_DAY or header[8] != "IGS00":
        raise ValueError(f"{path.name}: unexpected epoch count or reference frame")
    interval = float(lines[1].split()[3])
    if interval != EXPECTED_INTERVAL_SECONDS:
        raise ValueError(f"{path.name}: unexpected sampling interval {interval}")
    day = dt.date.fromisoformat(source["gps_date"])
    epochs = []
    positions = {prn: [] for prn in PRNS}
    current = None
    seen = set()
    for line in lines:
        if line.startswith("* "):
            current = parse_epoch(line)
            if current.date() != day:
                raise ValueError(f"{path.name}: GPS epoch outside {day}: {current}")
            if epochs and (current - epochs[-1]).total_seconds() != interval:
                raise ValueError(f"{path.name} G14/G16/G28 {current}: repeated or missing GPS epoch")
            epochs.append(current)
            seen = set()
        elif line.startswith("P ") and current is not None:
            fields = line.split()
            prn = int(fields[1])
            if prn not in positions:
                continue
            if prn in seen:
                fail(path, prn, current, "duplicate position")
            seen.add(prn)
            xyz = tuple(float(value) for value in fields[2:5])
            if (len(xyz) != 3 or xyz == (0.0, 0.0, 0.0)
                    or any(not math.isfinite(value) or abs(value) >= 999999 for value in xyz)):
                fail(path, prn, current, "missing or invalid coordinate")
            positions[prn].append((current, xyz))
    if len(epochs) != EXPECTED_EPOCHS_PER_DAY:
        raise ValueError(f"{path.name}: expected 96 GPS epochs, got {len(epochs)}")
    for prn in PRNS:
        observed = [time for time, _ in positions[prn]]
        if observed != epochs:
            missing = next((epoch for epoch in epochs if epoch not in observed), None)
            fail(path, prn, missing, "missing position or wrong epoch order")
    return positions


def load_cohort():
    manifest = json.loads(MANIFEST.read_text())
    sources = manifest["sp3"]
    if [item["gps_date"] for item in sources] != manifest["dates_gps"]:
        raise ValueError("SP3 manifest dates differ from cohort dates")
    cohort = {prn: [] for prn in PRNS}
    counts = []
    for source in sources:
        path = ROOT / "benchmarks/fixtures" / source["file"]
        day_positions = audit_file(path, source)
        for prn in PRNS:
            if cohort[prn] and day_positions[prn]:
                first = day_positions[prn][0][0]
                previous = cohort[prn][-1][0]
                if (first - previous).total_seconds() != EXPECTED_INTERVAL_SECONDS:
                    fail(path, prn, first, "gap or repeated epoch across SP3 day boundary")
            cohort[prn].extend(day_positions[prn])
            counts.append({"file": path.name, "gps_date": source["gps_date"],
                           "prn": f"G{prn:02d}", "positions": len(day_positions[prn]),
                           "spacing_s": EXPECTED_INTERVAL_SECONDS, "status": "valid"})
    return cohort, counts


def interpolate(samples, target):
    """Local Cartesian Lagrange interpolation; positions and output are km."""
    offsets = [(time - target).total_seconds() / EXPECTED_INTERVAL_SECONDS for time, _ in samples]
    weights = []
    for index, value in enumerate(offsets):
        weight = 1.0
        for other, other_value in enumerate(offsets):
            if index != other:
                weight *= -other_value / (value - other_value)
        weights.append(weight)
    return tuple(math.fsum(weight * xyz[axis] for weight, (_, xyz) in zip(weights, samples))
                 for axis in range(3))


def validation_cases(points, stride, count):
    retained = points[::stride]
    times = [point[0] for point in retained]
    for index, (target, actual) in enumerate(points):
        if index % stride == 0:
            continue
        if not (times[0] < target < times[-1]):
            continue  # Final unbracketed points would require extrapolation.
        insertion = bisect.bisect_left(times, target)
        start = max(0, min(insertion - count // 2, len(retained) - count))
        yield target, actual, interpolate(retained[start:start + count], target)


def nearest_rank(values, percentile):
    ordered = sorted(values)
    return ordered[math.ceil(percentile * len(ordered)) - 1]


def stats(rows, field="error_m"):
    errors = [float(row[field]) for row in rows]
    return {"samples": len(errors), "median_m": statistics.median(errors),
            "mean_m": statistics.mean(errors),
            "rmse_m": math.sqrt(statistics.mean(value * value for value in errors)),
            "p95_m": nearest_rank(errors, 0.95), "maximum_m": max(errors)}


def calculate():
    cohort, audit = load_cohort()
    rows = []
    excluded = []
    for prn, points in cohort.items():
        for stride in STRIDES:
            retained = points[::stride]
            omitted = [point for index, point in enumerate(points)
                       if index % stride and point[0] > retained[-1][0]]
            excluded.append({"prn": f"G{prn:02d}", "sample_interval_s": stride * 900,
                             "unbracketed_final_points": len(omitted)})
            for count in METHODS:
                for target, actual, estimate in validation_cases(points, stride, count):
                    delta = tuple((estimate[axis] - actual[axis]) * 1000 for axis in range(3))
                    rows.append({"gps_date": target.date().isoformat(), "prn": f"G{prn:02d}",
                                 "sample_interval_s": stride * 900, "interpolation_points": count,
                                 "gps_epoch": target.isoformat(),
                                 "error_m": math.hypot(*delta), "dx_m": delta[0],
                                 "dy_m": delta[1], "dz_m": delta[2]})
    groups = []
    for stride in STRIDES:
        for count in METHODS:
            subset = [row for row in rows if row["sample_interval_s"] == stride * 900
                      and row["interpolation_points"] == count]
            groups.append({"sample_interval_s": stride * 900, "interpolation_points": count,
                           **stats(subset)})
    daily = []
    for stride in STRIDES:
        for count in METHODS:
            for prn in PRNS:
                for day in manifest_days():
                    subset = [row for row in rows if row["sample_interval_s"] == stride * 900
                              and row["interpolation_points"] == count
                              and row["prn"] == f"G{prn:02d}" and row["gps_date"] == day]
                    daily.append({"gps_date": day, "prn": f"G{prn:02d}",
                                  "sample_interval_s": stride * 900,
                                  "interpolation_points": count, **stats(subset)})
    paired = {}
    for row in rows:
        key = (row["sample_interval_s"], row["prn"], row["gps_epoch"])
        paired.setdefault(key, {})[row["interpolation_points"]] = row
    differences = []
    for (interval, prn, epoch), pair in sorted(paired.items()):
        if set(pair) != set(METHODS):
            raise ValueError(f"Missing method prediction for {prn} {epoch}")
        distance = math.hypot(*(pair[4][axis] - pair[8][axis]
                                for axis in ("dx_m", "dy_m", "dz_m")))
        differences.append({"gps_date": epoch[:10], "prn": prn,
                            "sample_interval_s": interval, "gps_epoch": epoch,
                            "method_difference_m": distance})
    method_difference = []
    for stride in STRIDES:
        subset = [row for row in differences if row["sample_interval_s"] == stride * 900]
        method_difference.append({"sample_interval_s": stride * 900,
                                  **stats(subset, "method_difference_m")})
    summary = {"question": "How accurately do fixed local polynomial methods reconstruct withheld IGS SP3 positions?",
               "scope": "IGS00 Cartesian positions; SP3 GPS time; three GPS PRNs over five days",
               "methods": {"interpolation_points": list(METHODS), "degree": [3, 7],
                           "retained_interval_s": [stride * 900 for stride in STRIDES],
                           "holdout": "all non-retained native SP3 points bracketed by retained points",
                           "window": "nearest local points, shifted at cohort endpoints; days concatenated",
                           "extrapolation": "excluded"},
               "input_audit": audit, "excluded": excluded, "results": groups,
               "daily_results": daily, "method_difference": method_difference,
               "limitations": ["Errors are holdout reconstruction errors, not independent truth-orbit uncertainty.",
                               "SP3 coordinates are 0.001 m quantized; neighbouring errors are correlated.",
                               "No eclipse-time accuracy is established by this interpolation experiment."]}
    return rows, differences, summary


def manifest_days():
    return json.loads(MANIFEST.read_text())["dates_gps"]


def csv_text(rows):
    import io
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, **{key: f"{row[key]:.6f}" for key in ("error_m", "dx_m", "dy_m", "dz_m")}})
    return stream.getvalue()


def difference_csv_text(rows):
    import io
    stream = io.StringIO()
    fields = ("gps_date", "prn", "sample_interval_s", "gps_epoch", "method_difference_m")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, "method_difference_m": f"{row['method_difference_m']:.6f}"})
    return stream.getvalue()


def svg_text(summary, subtitle="G14, G16, G28 · five GPS days · IGS00 · log scale in metres"):
    """Show holdout error by retained cadence and interpolation order (log axis)."""
    from html import escape

    left, span = 240, 560
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="470" viewBox="0 0 1040 470">',
        '<rect width="1040" height="470" fill="#f8fbfd"/>',
        '<text x="38" y="43" font-family="sans-serif" font-size="23" font-weight="700" fill="#17354b">SP3 interpolation: withheld-position error</text>',
        f'<text x="38" y="72" font-family="sans-serif" font-size="15" fill="#536779">{escape(subtitle)}</text>',
        '<rect x="37" y="88" width="14" height="14" fill="#167c83"/><text x="59" y="101" font-family="sans-serif" font-size="14">Median</text>',
        '<rect x="137" y="88" width="14" height="14" fill="#e28c31"/><text x="159" y="101" font-family="sans-serif" font-size="14">P95</text>',
    ]
    for power, label in enumerate(("1 m", "10 m", "100 m", "1 km", "10 km", "100 km")):
        x = left + span * power / 5
        lines += [f'<line x1="{x:.1f}" y1="115" x2="{x:.1f}" y2="407" stroke="#d5e0e7"/>',
                  f'<text x="{x:.1f}" y="429" text-anchor="middle" font-family="sans-serif" font-size="13" fill="#536779">{label}</text>']
    for index, result in enumerate(summary["results"]):
        y = 132 + index * 69
        cadence = result["sample_interval_s"] // 60
        points = result["interpolation_points"]
        lines.append(f'<text x="38" y="{y + 15}" font-family="sans-serif" font-size="16" fill="#17354b">{cadence} min · {points} points</text>')
        for offset, key, color, name in ((0, "median_m", "#167c83", "median"),
                                         (24, "p95_m", "#e28c31", "P95")):
            value = result[key]
            width = max(3, span * math.log10(max(1, value)) / 5)
            lines.append(f'<rect x="{left}" y="{y + offset}" width="{width:.1f}" height="16" rx="3" fill="{color}">'
                         f'<title>{escape(name)}: {value:.3f} m</title></rect>')
            lines.append(f'<text x="{left + span + 18}" y="{y + offset + 13}" font-family="sans-serif" font-size="14" fill="#17354b">{value:,.1f} m</text>')
    lines += ['<text x="38" y="460" font-family="sans-serif" font-size="12" fill="#536779">Error against withheld SP3 samples; not eclipse-time accuracy. Final unbracketed points excluded.</text>',
              '</svg>']
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare generated results with published artifacts")
    args = parser.parse_args()
    rows, differences, summary = calculate()
    generated = {"sp3-interpolation.csv": csv_text(rows),
                 "sp3-interpolation-method-difference.csv": difference_csv_text(differences),
                 "sp3-interpolation-summary.json": json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                 "sp3-interpolation.svg": svg_text(summary)}
    if args.check:
        for name, contents in generated.items():
            if (RESULTS / name).read_text() != contents:
                raise SystemExit(f"Published {name} differs; regenerate and review")
    else:
        RESULTS.mkdir(parents=True, exist_ok=True)
        for name, contents in generated.items():
            (RESULTS / name).write_text(contents)
    print(f"Audited {len(summary['input_audit'])} satellite-days; measured {len(rows)} withheld positions")
    for group in summary["results"]:
        print(f"{group['sample_interval_s']} s / {group['interpolation_points']} points: "
              f"median {group['median_m']:.3f} m, P95 {group['p95_m']:.3f} m, "
              f"max {group['maximum_m']:.3f} m ({group['samples']} points)")


if __name__ == "__main__":
    main()
