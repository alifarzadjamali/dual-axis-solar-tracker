"""Compare tracking strategies over a year of hourly weather and save the numbers.

    uv run python scripts/run_annual.py            # write results/annual_strategies.json
    uv run python scripts/run_annual.py --check    # re-run and compare with the saved file
"""

from __future__ import annotations

import argparse
import json
import platform
from dataclasses import asdict, replace
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

from solar_tracker import __version__
from solar_tracker.annual import (
    Electronics,
    Strategy,
    YearConditions,
    best_fixed_tilt,
    fixed_panel_kwh,
    run_year,
    year_conditions,
)
from solar_tracker.clock import CRYSTAL_PPM, clock_pointing_error, days_between_syncs, drift_seconds
from solar_tracker.kinematics import axis_angles_exact, pointing_error
from solar_tracker.mounting import Mounting, calibrate
from solar_tracker.policies import CloudRule, WindRule
from solar_tracker.solar_position import (
    TEHRAN_LATITUDE,
    TEHRAN_LONGITUDE,
    TEHRAN_UTC_OFFSET,
    sun_noaa,
    sun_vector,
)
from solar_tracker.weather import load_weather

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "tehran_2023_hourly.csv"
OUT = ROOT / "results" / "annual_strategies.json"

PAPER = Strategy(window=(9.0, 15.5))
ALL_DAY = Strategy()
EXACT = Strategy(law="exact")
BANDED = replace(EXACT, dead_band_deg=1.0)
CLOUD = replace(BANDED, cloud=CloudRule())
WIND = replace(CLOUD, wind=WindRule())
SLEEP = replace(WIND, electronics=Electronics(day_w=0.5, night_w=0.05))
STRATEGIES = {
    "paper_law_paper_window": PAPER,
    "paper_law_all_day": ALL_DAY,
    "exact_all_day": EXACT,
    "exact_dead_band_1deg": BANDED,
    "plus_cloud_rule": CLOUD,
    "plus_wind_stow": WIND,
    "plus_night_sleep": SLEEP,
}


def evaluate(year: YearConditions, strategy: Strategy, fixed_kwh: float) -> dict:
    res = run_year(year, strategy)
    return {
        "generated_kwh": round(res.generated_kwh, 2),
        "motor_kwh": round(res.motor_kwh, 3),
        "standby_kwh": round(res.standby_kwh, 2),
        "net_kwh": round(res.net_kwh, 2),
        "net_gain_over_best_fixed_pct": round(100.0 * (res.net_kwh / fixed_kwh - 1.0), 2),
        "moves_per_day": round(res.moves / (len(year.clock) * year.step_min / 1440.0), 1),
        "tracking_hours": round(res.tracking_hours, 1),
        "mean_pointing_error_deg": round(res.mean_error_deg, 2),
    }


def calibration_example() -> dict:
    """Six sightings on one day with 0.3 deg noise, checked over another day."""
    def suns(day: datetime, hours) -> np.ndarray:
        return np.array([sun_vector(sun_noaa(day + timedelta(hours=float(h)), TEHRAN_LATITUDE,
                                             TEHRAN_LONGITUDE, TEHRAN_UTC_OFFSET)) for h in hours])

    true = Mounting.from_angles(yaw_deg=4.0, tilt_ns_deg=1.5, tilt_ew_deg=-2.0)
    seen = suns(datetime(2023, 3, 21), np.linspace(9.0, 15.0, 6))
    check = suns(datetime(2023, 6, 21), np.arange(8.0, 17.0, 0.25))
    a = true.axis_angles(seen)
    raw = axis_angles_exact(check)
    before = pointing_error(true.world_normal(raw.cl, raw.de), check).max()
    after = []
    for seed in range(200):
        rng = np.random.default_rng(seed)
        fit = calibrate(a.cl + rng.normal(0, 0.3, 6), a.de + rng.normal(0, 0.3, 6), seen)
        b = fit.axis_angles(check)
        after.append(pointing_error(true.world_normal(b.cl, b.de), check).max())
    return {
        "yaw_deg": 4.0, "tilt_ns_deg": 1.5, "tilt_ew_deg": -2.0, "sightings": 6,
        "sighting_noise_deg": 0.3, "trials": len(after),
        "max_error_uncorrected_deg": round(float(before), 2),
        "max_error_calibrated_median_deg": round(float(np.median(after)), 2),
        "max_error_calibrated_p95_deg": round(float(np.percentile(after, 95)), 2),
    }


def compute() -> dict:
    weather = load_weather(DATA)
    year = year_conditions(weather)
    tilt = best_fixed_tilt(year)
    fixed = fixed_panel_kwh(year, tilt)
    index = weather.clear_sky_index
    equinox = datetime(2023, 3, 21, 12)
    return {
        "weather": {
            "file": DATA.relative_to(ROOT).as_posix(),
            "ghi_kwh_m2": round(float(weather.ghi.sum()) / 1000.0, 1),
            "daylight_hours_below_index_0.3_pct": round(
                100.0 * float(np.mean(index[~np.isnan(index)] < 0.3)), 2),
            "hours_above_8_ms": int(np.count_nonzero(weather.wind_ms >= 8.0)),
        },
        "fixed": {
            "best_tilt_deg": tilt, "best_tilt_kwh": round(fixed, 2),
            "latitude_tilt_kwh": round(fixed_panel_kwh(year, TEHRAN_LATITUDE), 2),
            "horizontal_kwh": round(fixed_panel_kwh(year, 0.0), 2),
        },
        "strategies": {name: {"config": asdict(s), **evaluate(year, s, fixed)}
                       for name, s in STRATEGIES.items()},
        "dead_band_sweep": {str(b): evaluate(year, replace(EXACT, dead_band_deg=b), fixed)
                            for b in (0.0, 0.5, 1.0, 2.0, 5.0)},
        "cloud_threshold_sweep": {str(t): evaluate(year, replace(BANDED, cloud=CloudRule(t, t + 0.1)), fixed)
                                  for t in (0.2, 0.3, 0.4, 0.5, 0.6)},
        "clock": {
            "crystal_ppm": CRYSTAL_PPM,
            "drift_s_per_year": round(drift_seconds(365.0), 1),
            "error_after_one_year_deg": round(clock_pointing_error(equinox, drift_seconds(365.0)), 2),
            "days_between_syncs_for_0.5deg": round(days_between_syncs(0.5), 1),
        },
        "calibration": calibration_example(),
    }


def differences(saved, new, path: str = "") -> list[str]:
    """Values that differ by more than rounding and floating-point noise."""
    if isinstance(saved, dict) and isinstance(new, dict):
        if saved.keys() != new.keys():
            return [f"{path}: keys differ"]
        return [d for k in saved for d in differences(saved[k], new[k], f"{path}/{k}")]
    if isinstance(saved, list) and isinstance(new, list) and len(saved) == len(new):
        return [d for i, (a, b) in enumerate(zip(saved, new, strict=True))
                for d in differences(a, b, f"{path}/{i}")]
    numbers = all(isinstance(x, int | float) and not isinstance(x, bool) for x in (saved, new))
    same = abs(saved - new) <= max(0.011, 1e-3 * abs(saved)) if numbers else saved == new
    return [] if same else [f"{path}: saved {saved}, now {new}"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with the saved results, write nothing")
    args = parser.parse_args()
    # Round-trip through JSON so tuples and lists compare equal.
    results = json.loads(json.dumps(compute()))
    if args.check:
        saved = json.loads(OUT.read_text())
        saved.pop("meta")
        found = differences(saved, results)
        if found:
            raise SystemExit("results differ from the saved run:\n" + "\n".join(found))
        print("saved results reproduced")
        return
    meta = {"run_date": date.today().isoformat(), "package_version": __version__,
            "python": platform.python_version(), "numpy": np.__version__}
    OUT.write_text(json.dumps({"meta": meta, **results}, indent=2) + "\n")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
