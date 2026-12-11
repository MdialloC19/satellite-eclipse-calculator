"""Diagnose the service's umbra geometry against native CSPICE on one trajectory.

The satellite SPK is built from Orekit states, so agreement tests event geometry,
time conversion, interpolation and window handling, not TLE orbit accuracy.
Run the Java export first. Kernel files live under target/ and are verified
against benchmarks/manifests/spice-kernels-2003.json before they are loaded.
"""

import csv
import hashlib
import json
from pathlib import Path
import statistics

import numpy as np
import spiceypy as spice
from spiceypy.utils.support_types import SPICEDOUBLE_CELL


ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "target"
MANIFEST = ROOT / "benchmarks/manifests/spice-kernels-2003.json"
STATES = TARGET / "spice-reference-inputs-G16-2003-09-22-to-24.csv"
OREKIT_EVENTS = TARGET / "spice-orekit-events-G16-2003-09-22-to-24.csv"
SERVICE_EVENTS = TARGET / "spice-service-events-G16-2003-09-22-to-24.csv"
RESULT = ROOT / "benchmarks/results/spice-shadow-pilot-G16-2003-09-22-to-24.json"
SATELLITE_ID = -27663
CADENCES = (60, 30, 15)
SEARCH_STEPS = (60.0, 30.0, 15.0, 7.5)
SUBWINDOWS = {
    "no_eclipse": ("2003-09-22T01:00:00", "2003-09-22T10:00:00"),
    "multiple_eclipses": ("2003-09-22T10:00:00", "2003-09-23T13:00:00"),
    "clipped_start": ("2003-09-22T00:00:00", "2003-09-22T01:00:00"),
    "clipped_end": ("2003-09-23T22:00:00", "2003-09-24T00:00:00"),
}


def load_kernels():
    """Reject altered inputs and load the fixed time, body and frame data."""
    manifest = json.loads(MANIFEST.read_text())
    fixture = ROOT / manifest["pilot"]["tle_fixture"]
    if hashlib.sha256(fixture.read_bytes()).hexdigest() != manifest["pilot"]["tle_fixture_sha256"]:
        raise ValueError(f"TLE fixture SHA-256 mismatch: {fixture}")
    for entry in manifest["kernels"]:
        path = TARGET / "spice-kernels" / entry["file"]
        data = path.read_bytes()
        if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError(f"Kernel size or SHA-256 mismatch: {path}")
        spice.furnsh(str(path))
    if spice.tkvrsn("TOOLKIT") != manifest["toolkit"]:
        raise ValueError("CSPICE version differs from the pinned version")
    if f"spiceypy=={spice.__version__}" != manifest["python_binding"]:
        raise ValueError("SpiceyPy version differs from the pinned version")
    if f"numpy=={np.__version__}" != manifest["numpy"]:
        raise ValueError("NumPy version differs from the pinned version")
    spice.pdpool("BODY399_RADII", [manifest["geometry"]["earth_equatorial_radius_km"]] * 2 +
                 [manifest["geometry"]["earth_equatorial_radius_km"] *
                  (1 - manifest["geometry"]["earth_flattening"])])
    spice.pdpool("BODY10_RADII", [manifest["geometry"]["sun_radius_km"]] * 3)
    return manifest


def read_states():
    """Convert the common Orekit state grid from UTC to SPICE ephemeris time."""
    with STATES.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 34561:
        raise ValueError("Expected two full days at five-second spacing")
    epochs = np.array([spice.str2et(row["utc"]) for row in rows])
    if np.max(np.abs(np.diff(epochs) - 5.0)) > 1e-4:
        raise ValueError("The Orekit state grid is not uniformly spaced at five seconds")
    states = {}
    for body in ("sat", "sun"):
        columns = [f"{body}_{component}" for component in
                   ("x_km", "y_km", "z_km", "vx_km_s", "vy_km_s", "vz_km_s")]
        states[body] = np.array([[float(row[column]) for column in columns] for row in rows])
    roundtrip_errors = [abs(spice.str2et(spice.et2utc(float(epoch), "ISOC", 6)) - epoch)
                        for epoch in epochs[::12]]
    if max(roundtrip_errors) > 1e-5:
        raise ValueError("UTC/ET roundtrip exceeds ten microseconds")
    return rows, epochs, states, max(roundtrip_errors)


def write_spk(path, epochs, states, cadence, include_sun=True):
    """Package the shared trajectory as a SPK; this creates no independent orbit."""
    indexes = np.arange(0, len(epochs), cadence // 5)
    if indexes[-1] != len(epochs) - 1:
        raise ValueError("SPK cadence does not divide the selected day")
    path.unlink(missing_ok=True)
    handle = spice.spkopn(str(path), "OREKIT_SHADOW_REFERENCE", 0)
    try:
        bodies = (("sat", SATELLITE_ID), ("sun", 10)) if include_sun else (("sat", SATELLITE_ID),)
        for body, code in bodies:
            spice.spkw09(handle, code, 399, "J2000", epochs[0], epochs[-1],
                         f"OREKIT_{body.upper()}_{cadence}S", 7, len(indexes),
                         states[body][indexes], epochs[indexes])
    finally:
        spice.spkcls(handle)


def position_error(epochs, reference, body_code, cadence):
    """Measure only numerical SPK interpolation error against the 5 s grid."""
    errors = []
    exported = []
    for i, epoch in enumerate(epochs):
        actual = spice.spkpos(str(body_code), float(epoch), "J2000", "NONE", "EARTH")[0]
        error = float(np.linalg.norm((actual - reference[i, :3]) * 1000.0))
        errors.append(error)
        if i % (cadence // 5) == 0:
            exported.append(error)
    return {"max_m": max(errors), "p95_m": float(np.percentile(errors, 95)),
            "max_at_exported_epochs_m": max(exported)}


def earth_orientation_error(rows, epochs, equatorial_radius_km):
    """Quantify the Earth-frame mismatch that could shift the shadow boundary."""
    errors = []
    for row, epoch in zip(rows, epochs):
        spice_matrix = spice.pxform("ITRF93", "J2000", float(epoch))
        orekit_matrix = np.array([[float(row[f"itrf_{axis}_{coord}"]) for axis in "xyz"]
                                  for coord in "xyz"])
        # Frobenius norm is stable for the sub-microradian differences here.
        angle = np.linalg.norm(spice_matrix - orekit_matrix, "fro") / np.sqrt(2.0)
        errors.append(float(angle * equatorial_radius_km * 1000.0))
    return {"max_surface_displacement_m": max(errors),
            "median_surface_displacement_m": statistics.median(errors)}


def solar_ephemeris_difference(epochs, orekit_sun):
    """Isolate the solar-source change in the secondary DE440s experiment."""
    # One-minute samples are enough to characterize this slowly varying source difference.
    errors = []
    for i in range(0, len(epochs), 12):
        de440s = spice.spkpos("SUN", float(epochs[i]), "J2000", "NONE", "EARTH")[0]
        errors.append(float(np.linalg.norm((de440s - orekit_sun[i, :3]) * 1000.0)))
    return {"sample_step_s": 60, "max_m": max(errors),
            "p95_m": float(np.percentile(errors, 95))}


def search_events(start, end, step):
    """Ask CSPICE Geometry Finder for full Earth occultation of the Sun."""
    confinement = SPICEDOUBLE_CELL(2)
    spice.wninsd(float(start), float(end), confinement)
    result = spice.gfoclt("FULL", "EARTH", "ELLIPSOID", "ITRF93",
                          "SUN", "ELLIPSOID", "IAU_SUN", "NONE",
                          str(SATELLITE_ID), step, confinement)
    events = []
    for i in range(spice.wncard(result)):
        entry, exit_ = spice.wnfetd(result, i)
        for kind, epoch in (("entry", entry), ("exit", exit_)):
            clipped = bool(abs(epoch - start) < 1e-5 or abs(epoch - end) < 1e-5)
            events.append({"kind": kind, "utc": spice.et2utc(epoch, "ISOC", 6),
                           "et": epoch, "clipped": clipped})
    return events


def physical_contacts(events):
    """Exclude artificial window limits from physical contact statistics."""
    return [event for event in events if not event["clipped"]]


def pair_differences(reference, candidate):
    """Pair contacts by event type and time order before comparing epochs."""
    first = physical_contacts(reference)
    second = physical_contacts(candidate)
    if len(first) != len(second) or [e["kind"] for e in first] != [e["kind"] for e in second]:
        raise ValueError("Physical eclipse contacts differ in count or order")
    return [round(b["et"] - a["et"], 9) for a, b in zip(first, second)]


def check_subwindows(full_events, orekit, start, end):
    """Exercise no-event, multi-event and clipped-window behavior."""
    checked = {}
    for name, (start_utc, end_utc) in SUBWINDOWS.items():
        lower, upper = spice.str2et(start_utc), spice.str2et(end_utc)
        if lower < start or upper > end:
            raise ValueError(f"Subwindow outside pilot: {name}")
        events = search_events(lower, upper, 15.0)
        expected = [event for event in physical_contacts(full_events)
                    if lower < event["et"] < upper]
        actual = physical_contacts(events)
        if len(expected) != len(actual) or [e["kind"] for e in expected] != [e["kind"] for e in actual]:
            raise ValueError(f"Full-window contacts disagree with subwindow: {name}")
        shifts = [abs(a["et"] - b["et"]) for a, b in zip(expected, actual)]
        if shifts and max(shifts) > 1e-5:
            raise ValueError(f"Subwindow changed a physical contact: {name}")
        orekit_in_window = [event for event in orekit if lower < event["et"] < upper]
        if [e["kind"] for e in orekit_in_window] != [e["kind"] for e in actual]:
            raise ValueError(f"Orekit physical contacts disagree with subwindow: {name}")
        checked[name] = {"window_utc": [start_utc + "Z", end_utc + "Z"],
                         "interval_count": len(events) // 2,
                         "physical_contact_count": len(actual),
                         "clipped_endpoint_count": sum(event["clipped"] for event in events),
                         "max_contact_shift_vs_full_window_s": max(shifts, default=0.0),
                         "events": events}
    expected_shape = {"no_eclipse": (0, 0), "multiple_eclipses": (6, 0),
                      "clipped_start": (1, 1), "clipped_end": (1, 1)}
    for name, (contacts, clipped) in expected_shape.items():
        case = checked[name]
        if (case["physical_contact_count"], case["clipped_endpoint_count"]) != (contacts, clipped):
            raise ValueError(f"Subwindow did not exercise the intended case: {name}")
    return checked


def main():
    manifest = load_kernels()
    rows, epochs, states, roundtrip_error = read_states()
    report = {"status": "pilot_geometry_comparison_not_final_validation",
              "toolkit": manifest["toolkit"], "spiceypy": spice.__version__,
              "numpy": np.__version__,
              "pilot": manifest["pilot"], "spk_type": 9, "spk_degree": 7,
              "state_input_sha256": hashlib.sha256(STATES.read_bytes()).hexdigest(),
              "orekit_event_input_sha256": hashlib.sha256(OREKIT_EVENTS.read_bytes()).hexdigest(),
              "service_event_input_sha256": hashlib.sha256(SERVICE_EVENTS.read_bytes()).hexdigest(),
              "max_utc_et_roundtrip_s": roundtrip_error,
              "earth_frame_mismatch": earth_orientation_error(
                  rows, epochs, manifest["geometry"]["earth_equatorial_radius_km"]),
              "cadences": {}, "search_step_convergence": {}}
    for cadence in CADENCES:
        path = TARGET / f"orekit-geometry-{cadence}s.bsp"
        write_spk(path, epochs, states, cadence)
        spice.furnsh(str(path))
        try:
            report["cadences"][str(cadence)] = {
                "satellite_position": position_error(epochs, states["sat"], SATELLITE_ID, cadence),
                "sun_position": position_error(epochs, states["sun"], 10, cadence),
                "events_at_15s_search_step": search_events(epochs[0], epochs[-1], 15.0),
            }
            if cadence == 15:
                report["search_step_convergence"] = {
                    str(step): search_events(epochs[0], epochs[-1], step)
                    for step in SEARCH_STEPS
                }
        finally:
            spice.unload(str(path))
    fine = report["cadences"]["15"]["events_at_15s_search_step"]
    report["spk_cadence_30_to_15_contact_shift_s"] = pair_differences(
        report["cadences"]["30"]["events_at_15s_search_step"], fine)
    report["gf_step_15_to_7_5_contact_shift_s"] = pair_differences(
        report["search_step_convergence"]["15.0"],
        report["search_step_convergence"]["7.5"])
    with OREKIT_EVENTS.open(newline="") as handle:
        orekit = [{"kind": row["kind"], "et": spice.str2et(row["utc"])}
                  for row in csv.DictReader(handle)]
    contacts = physical_contacts(fine)
    if len(orekit) != len(contacts) or [e["kind"] for e in orekit] != [e["kind"] for e in contacts]:
        raise ValueError("Orekit and SPICE physical contact counts/order differ")
    report["spice_minus_orekit_contacts_s"] = [
        {"kind": a["kind"], "orekit_utc": spice.et2utc(a["et"], "ISOC", 6),
         "spice_utc": b["utc"], "signed_difference_s": round(b["et"] - a["et"], 9)}
        for a, b in zip(orekit, contacts)
    ]
    with SERVICE_EVENTS.open(newline="") as handle:
        service_events = [{"kind": row["kind"], "utc": row["utc"],
                           "et": spice.str2et(row["utc"]),
                           "clipped": row["clipped"] == "true"}
                          for row in csv.DictReader(handle)]
    service_contacts = physical_contacts(service_events)
    if len(service_events) != len(fine) or [e["kind"] for e in service_events] != [e["kind"] for e in fine]:
        raise ValueError("Service and SPICE interval counts/order differ")
    if [e["kind"] for e in service_contacts] != [e["kind"] for e in contacts]:
        raise ValueError("Service and SPICE physical contact counts/order differ")
    report["service_minus_spice_contacts_s"] = [
        {"kind": a["kind"], "service_utc": a["utc"], "spice_utc": b["utc"],
         "signed_difference_s": round(a["et"] - b["et"], 9)}
        for a, b in zip(service_contacts, contacts)
    ]
    fine_path = TARGET / "orekit-geometry-15s.bsp"
    spice.furnsh(str(fine_path))
    try:
        report["subwindows"] = check_subwindows(fine, orekit, epochs[0], epochs[-1])
    finally:
        spice.unload(str(fine_path))
    report["summary"] = {
        "physical_contact_count": len(contacts),
        "service_interval_count": len(service_events) // 2,
        "max_abs_service_minus_spice_contact_s": max(
            abs(c["signed_difference_s"]) for c in report["service_minus_spice_contacts_s"]),
        "max_abs_spice_minus_orekit_contact_s": max(
            abs(c["signed_difference_s"]) for c in report["spice_minus_orekit_contacts_s"]),
        "max_abs_30_to_15_spk_contact_shift_s": max(
            map(abs, report["spk_cadence_30_to_15_contact_shift_s"])),
        "max_abs_15_to_7_5_search_step_contact_shift_s": max(
            map(abs, report["gf_step_15_to_7_5_contact_shift_s"])),
    }
    service_deltas = [abs(c["signed_difference_s"])
                      for c in report["service_minus_spice_contacts_s"]]
    report["summary"]["p95_abs_service_minus_spice_contact_s"] = float(
        np.percentile(service_deltas, 95))
    report["pilot_thresholds"] = {
        "fine_setting_shift_under_0_25_s": (
            report["summary"]["max_abs_30_to_15_spk_contact_shift_s"] < 0.25 and
            report["summary"]["max_abs_15_to_7_5_search_step_contact_shift_s"] < 0.25),
        "p95_contact_error_at_most_2_s": report["summary"][
            "p95_abs_service_minus_spice_contact_s"] <= 2.0,
        "maximum_contact_error_at_most_5_s": report["summary"][
            "max_abs_service_minus_spice_contact_s"] <= 5.0,
        "zero_missed_physical_contacts": len(service_contacts) == len(contacts),
    }
    if not all(report["pilot_thresholds"].values()):
        raise ValueError("The G16 pilot failed a pre-registered geometric threshold")
    solar_path = TARGET / "orekit-satellite-15s-solar-de440s.bsp"
    write_spk(solar_path, epochs, states, 15, include_sun=False)
    spice.furnsh(str(solar_path))
    try:
        solar_events = search_events(epochs[0], epochs[-1], 15.0)
        solar_shifts = pair_differences(fine, solar_events)
        report["de440s_solar_sensitivity"] = {
            "source": "NAIF de440s.bsp, SUN relative to EARTH (399)",
            "solar_position_difference_vs_orekit": solar_ephemeris_difference(epochs, states["sun"]),
            "events": solar_events,
            "contact_shift_vs_orekit_sun_s": solar_shifts,
            "max_abs_contact_shift_s": max(map(abs, solar_shifts)),
        }
    finally:
        spice.unload(str(solar_path))
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Wrote {RESULT.relative_to(ROOT)}")
    print("SPICE minus Orekit physical contacts (s):",
          [c["signed_difference_s"] for c in report["spice_minus_orekit_contacts_s"]])
    print("15 s SPK maximum position error (m):",
          report["cadences"]["15"]["satellite_position"]["max_m"])
    print("ITRF93 versus Orekit ITRF surface displacement (m):",
          report["earth_frame_mismatch"]["max_surface_displacement_m"])


if __name__ == "__main__":
    try:
        main()
    finally:
        spice.kclear()
