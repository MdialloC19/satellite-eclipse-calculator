"""Publish the retained-only Orekit SP3 comparison produced by the Java benchmark."""

import argparse
import csv
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "target/benchmark-sp3-orekit-comparison.csv"
RESULTS = ROOT / "benchmarks/results"
CSV_NAME = "sp3-orekit-interpolation-comparison.csv"
JSON_NAME = "sp3-orekit-interpolation-summary.json"


def metrics(values):
    ordered = sorted(values)
    return {"median_m": statistics.median(ordered),
            "p95_m": ordered[math.ceil(0.95 * len(ordered)) - 1],
            "maximum_m": ordered[-1]}


def summarize(source):
    with source.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 7152:
        raise ValueError(f"Expected 7152 comparisons, got {len(rows)}")
    keys = [(row["cohort"], row["prn"], row["sample_interval_s"],
             row["interpolation_points"], row["gps_epoch"]) for row in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate cohort/PRN/method/epoch key")
    summary = {
        "scope": "Position-only interpolation of withheld IGS SP3 epochs, not eclipse timing",
        "orekit_version": "11.3.3",
        "orekit_method": "SP3 propagator on retained-only points; CartesianDerivativesFilter.USE_P",
        "matched_method": "Orekit TimeStampedPVCoordinates.interpolate on exactly the Python window",
        "reference": "The original withheld SP3 position at the same GPS instant and in the same frame",
        "total_comparisons": len(rows),
        "results": [],
        "limitations": [
            "The two implementations use the same position-only polynomial model, so agreement is not an independent orbit truth test.",
            "The 2003 IGS00 and 2025 IGb20 cohorts are evaluated separately; no cross-frame position difference is computed.",
            "Python positions in the published CSV are rounded to one micrometre per component before this comparison.",
        ],
    }
    for cohort in ("2003", "2025"):
        for interval in (1800, 3600):
            for count in (4, 8):
                subset = [row for row in rows if row["cohort"] == cohort
                          and int(row["sample_interval_s"]) == interval
                          and int(row["interpolation_points"]) == count]
                expected = 717 if interval == 1800 else 1071
                if len(subset) != expected:
                    raise ValueError(f"Wrong sample count for {cohort}/{interval}/{count}")
                def values(field):
                    result = [float(row[field]) for row in subset]
                    if not all(math.isfinite(value) for value in result):
                        raise ValueError(f"Non-finite {field} in {cohort}/{interval}/{count}")
                    return result
                agreement = values("python_matched_difference_m")
                native_agreement = values("matched_native_difference_m")
                if max(agreement) >= 2e-6 or max(native_agreement) >= 2e-6:
                    raise ValueError(f"Orekit comparison exceeds 2 micrometres in {cohort}/{interval}/{count}")
                summary["results"].append({
                    "cohort": cohort, "sample_interval_s": interval,
                    "interpolation_points": count, "samples": len(subset),
                    "python_orekit_matched_difference_m": metrics(agreement),
                    "orekit_matched_native_difference_m": metrics(native_agreement),
                    "orekit_native_reconstruction_error_m": metrics(values("orekit_native_error_m")),
                })
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare generated and published artifacts")
    args = parser.parse_args()
    summary = summarize(INPUT)
    csv_contents = INPUT.read_bytes()
    json_contents = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if (RESULTS / CSV_NAME).read_bytes() != csv_contents:
            raise SystemExit("Published Orekit comparison CSV differs")
        if (RESULTS / JSON_NAME).read_text() != json_contents:
            raise SystemExit("Published Orekit comparison summary differs")
    else:
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / CSV_NAME).write_bytes(csv_contents)
        (RESULTS / JSON_NAME).write_text(json_contents)
    print(f"Compared {summary['total_comparisons']} withheld positions across two cohorts")
    for result in summary["results"]:
        print(f"{result['cohort']} / {result['sample_interval_s']} s / {result['interpolation_points']} points: "
              f"maximum Python–Orekit difference "
              f"{result['python_orekit_matched_difference_m']['maximum_m'] * 1e6:.3f} µm")


if __name__ == "__main__":
    main()
