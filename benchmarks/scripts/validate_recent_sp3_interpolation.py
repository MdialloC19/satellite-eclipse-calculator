"""Reproduce the 2025 IGS-final SP3 holdout benchmark without changing the 2003 cohort."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path

from validate_sp3_interpolation import (
    difference_csv_text, parse_epoch, stats, svg_text, validation_cases,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "benchmarks/manifests/recent-sp3-sources.json"
RESULTS = ROOT / "benchmarks/results"
FIELDS = ("gps_date", "prn", "sample_interval_s", "interpolation_points",
          "gps_epoch", "error_m", "dx_m", "dy_m", "dz_m")
METHODS = (4, 8)
STRIDES = (2, 4)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def audit_file(path, source, frame, prns):
    compressed = path.read_bytes()
    if sha256(compressed) != source["compressed_sha256"]:
        raise ValueError(f"{path.name}: compressed SHA-256 differs from manifest")
    plaintext = gzip.decompress(compressed)
    if sha256(plaintext) != source["plaintext_sha256"]:
        raise ValueError(f"{path.name}: plaintext SHA-256 differs from manifest")
    lines = plaintext.decode("ascii").splitlines()
    header = lines[0].split()
    if (not lines[0].startswith("#cP") or len(header) < 9 or
            int(header[6]) != 96 or header[8] != frame):
        raise ValueError(f"{path.name}: unexpected SP3 version, epoch count or frame")
    if float(lines[1].split()[3]) != 900:
        raise ValueError(f"{path.name}: expected 900-second sampling")
    if not any(line.startswith("%c") and "GPS" in line.split() for line in lines):
        raise ValueError(f"{path.name}: GPS time system not declared")
    epochs = []
    positions = {prn: [] for prn in prns}
    current = None
    seen = set()
    for line in lines:
        if line.startswith("* "):
            current = parse_epoch(line)
            if current.date().isoformat() != source["gps_date"]:
                raise ValueError(f"{path.name}: epoch outside expected GPS day")
            if epochs and (current - epochs[-1]).total_seconds() != 900:
                raise ValueError(f"{path.name}: missing or duplicate epoch")
            epochs.append(current)
            seen = set()
        elif line.startswith("P") and current is not None:
            prn = line[1:4]
            if prn not in positions:
                continue
            if prn in seen:
                raise ValueError(f"{path.name}: duplicate {prn} at {current}")
            seen.add(prn)
            values = line[4:].split()
            if len(values) < 4:
                raise ValueError(f"{path.name}: incomplete position for {prn}")
            xyz = tuple(float(value) for value in values[:3])
            if (xyz == (0.0, 0.0, 0.0) or
                    any(not math.isfinite(value) or abs(value) >= 999999 for value in xyz)):
                raise ValueError(f"{path.name}: invalid position for {prn} at {current}")
            positions[prn].append((current, xyz))
    if len(epochs) != 96:
        raise ValueError(f"{path.name}: expected 96 epochs, got {len(epochs)}")
    for prn in prns:
        if [epoch for epoch, _ in positions[prn]] != epochs:
            raise ValueError(f"{path.name}: missing or unordered {prn} position")
    return positions


def load_cohort(manifest):
    sources = manifest["sources"]
    if [entry["gps_date"] for entry in sources] != manifest["dates_gps"]:
        raise ValueError("Manifest dates and sources differ")
    prns = tuple(manifest["prns"])
    cohort = {prn: [] for prn in prns}
    audit = []
    for source in sources:
        path = ROOT / "benchmarks/fixtures/recent-2025" / source["file"]
        positions = audit_file(path, source, manifest["reference_frame"], prns)
        for prn in prns:
            if cohort[prn] and (positions[prn][0][0] - cohort[prn][-1][0]).total_seconds() != 900:
                raise ValueError(f"{path.name}: gap across day boundary for {prn}")
            cohort[prn].extend(positions[prn])
            audit.append({"gps_date": source["gps_date"], "prn": prn,
                          "positions": len(positions[prn]), "spacing_s": 900,
                          "frame": manifest["reference_frame"], "status": "valid"})
    return cohort, audit


def csv_text(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, **{key: f"{row[key]:.6f}" for key in
                                 ("error_m", "dx_m", "dy_m", "dz_m")}})
    return stream.getvalue()


def calculate():
    manifest = json.loads(MANIFEST.read_text())
    cohort, audit = load_cohort(manifest)
    rows = []
    excluded = []
    for prn, points in cohort.items():
        for stride in STRIDES:
            retained = points[::stride]
            excluded.append({"prn": prn, "sample_interval_s": stride * 900,
                             "unbracketed_final_points": sum(
                                 index % stride != 0 and epoch > retained[-1][0]
                                 for index, (epoch, _) in enumerate(points))})
            for count in METHODS:
                for epoch, actual, estimate in validation_cases(points, stride, count):
                    delta = tuple(1000 * (estimate[axis] - actual[axis]) for axis in range(3))
                    rows.append({"gps_date": epoch.date().isoformat(), "prn": prn,
                                 "sample_interval_s": stride * 900,
                                 "interpolation_points": count,
                                 "gps_epoch": epoch.isoformat(), "error_m": math.hypot(*delta),
                                 "dx_m": delta[0], "dy_m": delta[1], "dz_m": delta[2]})
    groups = []
    daily = []
    for stride in STRIDES:
        for count in METHODS:
            subset = [row for row in rows if row["sample_interval_s"] == stride * 900
                      and row["interpolation_points"] == count]
            groups.append({"sample_interval_s": stride * 900,
                           "interpolation_points": count, **stats(subset)})
            for prn in manifest["prns"]:
                for date in manifest["dates_gps"]:
                    day = [row for row in subset if row["prn"] == prn and row["gps_date"] == date]
                    daily.append({"gps_date": date, "prn": prn,
                                  "sample_interval_s": stride * 900,
                                  "interpolation_points": count, **stats(day)})
    paired = {}
    for row in rows:
        key = (row["sample_interval_s"], row["prn"], row["gps_epoch"])
        paired.setdefault(key, {})[row["interpolation_points"]] = row
    differences = []
    for (interval, prn, epoch), pair in sorted(paired.items()):
        if set(pair) != set(METHODS):
            raise ValueError(f"Missing paired prediction at {prn} {epoch}")
        distance = math.hypot(*(pair[4][axis] - pair[8][axis]
                                for axis in ("dx_m", "dy_m", "dz_m")))
        differences.append({"gps_date": epoch[:10], "prn": prn,
                            "sample_interval_s": interval, "gps_epoch": epoch,
                            "method_difference_m": distance})
    summary = {"question": "How accurately do fixed local methods reconstruct withheld 2025 IGS SP3 positions?",
               "cohort": "2025-09-22 through 2025-09-26, GPS time",
               "source_manifest": "benchmarks/manifests/recent-sp3-sources.json",
               "frame": manifest["reference_frame"], "prns": manifest["prns"],
               "methods": {"interpolation_points": list(METHODS), "degree": [3, 7],
                           "retained_interval_s": [stride * 900 for stride in STRIDES],
                           "holdout": "non-retained native SP3 epochs bracketed by retained samples",
                           "days": "concatenated per PRN", "extrapolation": "excluded"},
               "input_audit": audit, "excluded": excluded, "results": groups,
               "daily_results": daily,
               "limitations": ["PRN labels need not identify the same spacecraft in 2003 and 2025.",
                               "This measures reconstruction at withheld SP3 epochs, not orbit truth uncertainty.",
                               "The frame differs from the 2003 cohort; no eclipse-time accuracy is established."]}
    return rows, differences, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare generated and published artifacts")
    args = parser.parse_args()
    rows, differences, summary = calculate()
    generated = {
        "recent-sp3-interpolation.csv": csv_text(rows),
        "recent-sp3-interpolation-method-difference.csv": difference_csv_text(differences),
        "recent-sp3-interpolation-summary.json": json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        "recent-sp3-interpolation.svg": svg_text(
            summary, "G14, G16, G28 · 22–26 Sep 2025 · IGb20 · log scale in metres"),
    }
    if args.check:
        for name, contents in generated.items():
            if (RESULTS / name).read_text() != contents:
                raise SystemExit(f"Published {name} differs; regenerate and review")
    else:
        RESULTS.mkdir(exist_ok=True)
        for name, contents in generated.items():
            (RESULTS / name).write_text(contents)
    print(f"Audited {len(summary['input_audit'])} satellite-days; measured {len(rows)} withheld positions")
    for result in summary["results"]:
        print(f"{result['sample_interval_s']} s / {result['interpolation_points']} points: "
              f"median {result['median_m']:.3f} m, P95 {result['p95_m']:.3f} m, "
              f"max {result['maximum_m']:.3f} m ({result['samples']} points)")


if __name__ == "__main__":
    main()
