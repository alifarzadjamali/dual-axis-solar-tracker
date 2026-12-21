"""Run every model, save the numbers to results/ and the figures to docs/figures/.

    uv run python scripts/run_simulation.py

All README numbers come from results/*.json written by this script.
"""

from __future__ import annotations

import json
import platform
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from solar_tracker import __version__, mechanics, reported  # noqa: E402
from solar_tracker.controller import CL_GAINS, DE_GAINS, AxisServo  # noqa: E402
from solar_tracker.energy import compare_day  # noqa: E402
from solar_tracker.motor import AxisDrive, GearmotorParams  # noqa: E402
from solar_tracker.simulation import RunConfig  # noqa: E402
from solar_tracker.solar_position import (  # noqa: E402
    TEHRAN_LATITUDE,
    TEHRAN_LONGITUDE,
    TEHRAN_UTC_OFFSET,
    compare,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIGURES = ROOT / "docs" / "figures"
YEAR = 2023
DAYS = {
    "march_equinox": datetime(YEAR, 3, 21),
    "june_solstice": datetime(YEAR, 6, 21),
    "september_equinox": datetime(YEAR, 9, 23),
    "december_solstice": datetime(YEAR, 12, 21),
}

# Validated default categorical slots, in fixed order; text inks.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 130, "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 2.0, "legend.frameon": False,
})


def save(fig, name: str) -> None:
    fig.savefig(FIGURES / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def r(x, n=3):
    return round(float(x), n)


# ---------------------------------------------------------------- results


def drive_results() -> dict:
    s = mechanics.size_drive()
    m = GearmotorParams()
    return {
        "drive_sizing": {k: r(v, 4) for k, v in asdict(s).items()},
        "shaft": {
            "torsion_only_min_diameter_mm_eq4_torque": r(1000 * mechanics.shaft_min_diameter(13.5), 2),
            "torsion_only_min_diameter_mm_45nm": r(1000 * mechanics.shaft_min_diameter(45.0), 2),
            "implied_bending_nm_for_12mm": r(mechanics.implied_bending(0.012, 13.5), 2),
            "capacity_ratio_15mm_vs_12mm": r(
                mechanics.shaft_capacity(0.015) / mechanics.shaft_capacity(0.012), 3),
            "yield_strength_mpa_assumed": mechanics.AISI1020_YIELD / 1e6,
        },
        "worm_example_lead3deg_mu005": {
            "forward_efficiency": r(mechanics.worm_efficiency(3.0, 0.05), 3),
            "backdrive_efficiency": r(mechanics.backdrive_efficiency(3.0, 0.05), 3),
            "self_locking": mechanics.is_self_locking(3.0, 0.05),
        },
        "gearmotor_fit": {
            "k_nm_per_a": r(m.k, 3), "resistance_ohm": r(m.resistance, 3),
            "friction_torque_nm": r(m.friction_torque, 3), "stall_torque_nm": r(m.stall_torque, 2),
        },
    }


def step_responses() -> dict:
    out, traces = {}, {}
    for name, gains in (("CL", CL_GAINS), ("DE", DE_GAINS)):
        for target in (0.25, 5.0):
            servo = AxisServo(AxisDrive(load_torque=lambda a: -45.0 * np.sin(np.radians(a))), gains)
            res = servo.move_to(target, record=True)
            out[f"{name}_{target}deg"] = {
                "reached": res.reached, "duration_s": r(res.duration_s, 2),
                "final_error_deg": r(res.final_error_axis_deg, 4),
                "overshoot_deg": r(res.overshoot_axis_deg, 4), "energy_j": r(res.energy_j, 2),
            }
            traces[(name, target)] = res
    return out, traces


def daily_results() -> tuple[dict, dict]:
    out, runs = {}, {}
    for key, day in DAYS.items():
        s = compare_day(day)
        e = compare_day(day, run=RunConfig(mode="exact"))
        runs[key] = (s, e)
        out[key] = {
            "simplified_eq13": {**s.summary(), **s.sim.summary()},
            "exact_eq12_every_ts": {**e.summary(), **e.sim.summary()},
        }
    return out, runs


def annual_sweep() -> dict:
    rows = []
    d = datetime(YEAR, 1, 1)
    while d.year == YEAR:
        s = compare_day(d, run=RunConfig(period_s=300.0))
        rows.append({
            "date": d.date().isoformat(), "net_gain_pct": r(100 * s.net_gain, 2),
            "max_error_deg": r(max(s.sim.error_deg), 3), "motor_wh": r(s.motor_wh, 3),
        })
        d += timedelta(days=7)
    gains = [x["net_gain_pct"] for x in rows]
    return {"period_s": 300.0, "rows": rows, "net_gain_pct_min": min(gains), "net_gain_pct_max": max(gains)}


# ---------------------------------------------------------------- figures


def fig_block_diagram() -> None:
    fig, ax = plt.subplots(figsize=(8.6, 3.0))
    ax.set_axis_off()
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 36)

    def box(x, y, w, h, text, fc="#f3f7fd"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    fc=fc, ec=BLUE, lw=1.2))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", color=INK, fontsize=8)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="->", color=INK2, lw=1.1))

    for i, label in enumerate(["Date", "Latitude", "Longitude", "Clock (RTC)"]):
        box(1, 29 - i * 8, 12, 4.5, label, fc="white")
        arrow(13.8, 31.2 - i * 8, 17.5, 18.5)
    box(18, 9, 17, 19, "NOAA sun position\n\nCL target = -omega\nDE target =\n90 - alpha_noon\n(eqs. 5-13)")
    for y, axis, gains in ((26, "CL", CL_GAINS), (6, "DE", DE_GAINS)):
        arrow(35.8, 18.5, 41.5, y + 2.2)
        ax.add_patch(plt.Circle((43, y + 2.2), 1.3, fc="white", ec=INK2, lw=1))
        ax.text(41.4, y + 4.6, "+", color=INK2, fontsize=8)
        ax.text(43.6, y - 0.5, "-", color=INK2, fontsize=9)
        arrow(44.3, y + 2.2, 48, y + 2.2)
        box(48, y, 11, 4.5, f"PI\nKp={gains[0]:g}, Ki={gains[1]:g}")
        arrow(59.8, y + 2.2, 63, y + 2.2)
        box(63, y, 12, 4.5, "L298N +\nDC gearmotor")
        arrow(75.8, y + 2.2, 79, y + 2.2)
        box(79, y, 9, 4.5, "Worm\n1:50")
        arrow(88.8, y + 2.2, 95, y + 2.2)
        ax.text(95.5, y + 2.2, f"{axis}\nangle", va="center", color=INK, fontsize=8)
        fb = y - 2.4 if axis == "CL" else y - 2.4
        ax.plot([93, 93, 43, 43], [y + 2.2, fb, fb, y + 0.9], color=INK2, lw=1)
        ax.text(68, fb + 0.6, "encoder", color=INK2, fontsize=7, ha="center")
    ax.set_title("Control structure per axis (after Fig. 4 of the paper; redrawn)", color=INK, fontsize=9,
                 loc="left")
    save(fig, "block_diagram.png")


def fig_power(runs: dict, results: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.4), sharey=True)
    panels = ((axes[0], "march_equinox", "21 March"), (axes[1], "december_solstice", "21 December"))
    for ax, key, title in panels:
        s = runs[key][0]
        ax.plot(s.hours, s.fixed_w, color=BLUE)
        ax.plot(s.hours, s.tracker_w, color=ORANGE)
        ax.text(s.hours[-1] + 0.08, s.fixed_w[-1], "fixed", color=INK, va="center", fontsize=8)
        ax.text(s.hours[-1] + 0.08, s.tracker_w[-1], "tracker", color=INK, va="center", fontsize=8)
        g = results[key]["simplified_eq13"]["net_gain_pct"]
        ax.set_title(f"{title}: net gain {g:.1f}%", loc="left", color=INK, fontsize=9)
        ax.set_xlabel("Local clock time (h)")
        ax.set_xlim(9, 16.2)
        ax.set_ylim(0, 62)
    axes[0].set_ylabel("Panel power (W)")
    fig.suptitle("Simulated clear-sky power, Tehran, ZT-60 panel, 09:00-15:30 (simulation, not measured)",
                 x=0.01, ha="left", color=INK, fontsize=9)
    fig.tight_layout()
    save(fig, "power_simulated.png")


def fig_pointing_error(runs: dict) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    labels = {"march_equinox": "21 Mar", "june_solstice": "21 Jun", "december_solstice": "21 Dec"}
    for (key, label), color in zip(labels.items(), (BLUE, ORANGE, AQUA), strict=True):
        s = runs[key][0]
        ax.plot(s.hours, s.sim.error_deg, color=color)
        nudge = {"june_solstice": -0.35, "december_solstice": 0.35}.get(key, 0.0)
        ax.text(s.hours[-1] + 0.08, s.sim.error_deg[-1] + nudge, label, color=INK, va="center", fontsize=8)
    ax.set_xlim(9, 16.1)
    ax.set_xlabel("Local clock time (h)")
    ax.set_ylabel("Pointing error (deg)")
    ax.set_title("Simplified law (eq. 13): DE set once a day, CL at 15 deg/h (simulation)",
                 loc="left", color=INK, fontsize=9)
    fig.tight_layout()
    save(fig, "pointing_error.png")


def fig_step(traces: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.0), sharex=True)
    res = traces[("CL", 5.0)]
    axes[0].plot(res.trace_t, res.trace_angle, color=BLUE)
    axes[0].axhline(5.0, color=INK2, lw=1, ls="--")
    axes[0].set_ylabel("Axis angle (deg)")
    axes[0].set_title("CL axis, step to 5 deg", loc="left", color=INK, fontsize=9)
    axes[1].plot(res.trace_t, res.trace_voltage, color=BLUE)
    axes[1].set_ylabel("PI output (V)")
    axes[1].set_ylim(0, 15)
    axes[1].set_title("Motor voltage: saturated until the last count", loc="left", color=INK, fontsize=9)
    for ax in axes:
        ax.set_xlabel("Time (s)")
    fig.suptitle("PI step response, paper gains, 45 N m gravity load (simulation; DE trace is identical)",
                 x=0.01, ha="left", color=INK, fontsize=9)
    fig.tight_layout()
    save(fig, "step_response.png")


def fig_annual(sweep: dict) -> None:
    days = [date.fromisoformat(x["date"]) for x in sweep["rows"]]
    fig, axes = plt.subplots(2, 1, figsize=(6.8, 4.6), sharex=True)
    axes[0].plot(days, [x["net_gain_pct"] for x in sweep["rows"]], color=BLUE)
    axes[0].set_ylabel("Net gain (%)")
    axes[0].set_title("Clear-sky net energy gain over the fixed panel, 09:00-15:30 (simulation)",
                      loc="left", color=INK, fontsize=9)
    axes[1].plot(days, [x["max_error_deg"] for x in sweep["rows"]], color=ORANGE)
    axes[1].set_ylabel("Max pointing error (deg)")
    axes[1].set_title("Largest pointing error of the simplified law each day",
                      loc="left", color=INK, fontsize=9)
    fig.autofmt_xdate()
    fig.tight_layout()
    save(fig, "annual.png")


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    meta = {
        "run_date": date.today().isoformat(), "package_version": __version__,
        "python": platform.python_version(), "numpy": np.__version__,
        "site": {"latitude": TEHRAN_LATITUDE, "longitude": TEHRAN_LONGITUDE, "utc_offset": TEHRAN_UTC_OFFSET},
        "run_config": asdict(RunConfig()),
    }
    drive = drive_results()
    steps, traces = step_responses()
    daily, runs = daily_results()
    sweep = annual_sweep()
    solar = {k: {kk: r(vv, 4) if isinstance(vv, float) else vv for kk, vv in
                 compare(d, TEHRAN_LATITUDE, TEHRAN_LONGITUDE, TEHRAN_UTC_OFFSET).items()}
             for k, d in DAYS.items()}
    pub = {"table2_j": asdict(reported.TABLE2), "text_values": asdict(reported.TEXT),
           "recomputed": {k: r(v, 3) for k, v in reported.recompute().items()},
           "table2_net_equals_generated_minus_motor": reported.table2_is_consistent()}

    (RESULTS / "simulation.json").write_text(json.dumps(
        {"meta": meta, "mechanics": drive, "pi_step_response": steps, "paper_eqs_vs_noaa": solar,
         "daily": daily}, indent=2))
    (RESULTS / "annual_sweep.json").write_text(json.dumps({"meta": meta, **sweep}, indent=2))
    (RESULTS / "published.json").write_text(json.dumps(pub, indent=2))

    fig_block_diagram()
    fig_power(runs, daily)
    fig_pointing_error(runs)
    fig_step(traces)
    fig_annual(sweep)
    print(json.dumps({k: v["simplified_eq13"] for k, v in daily.items()}, indent=1))
    print("annual net gain range:", sweep["net_gain_pct_min"], sweep["net_gain_pct_max"])


if __name__ == "__main__":
    main()
