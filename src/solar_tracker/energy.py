"""Fixed panel vs tracker energy for one simulated clear day.

The tracker's panel normal comes from the simulated axis angles after each move,
so tracking error and the once-a-day DE setting are included. The fixed panel
faces the equator, perpendicular to the sun at solar noon, as in the experiment
(p. 134). Motor energy is the electrical energy of both axis drives from the
simulation (moves, holding is free because the worm gears self-lock).

Energy is the trapezoidal integral of power over the test window, as the paper
integrates the measured power curves.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import numpy as np

from .kinematics import fixed_panel_normal, panel_normal
from .pv import PanelSpec, SkyModel, panel_power, plane_of_array
from .simulation import DayResult, RunConfig, SiteConfig, simulate_day

J_PER_WH = 3600.0


@dataclass
class EnergyResult:
    day: datetime
    hours: np.ndarray
    fixed_w: np.ndarray
    tracker_w: np.ndarray
    ideal_w: np.ndarray  # panel always normal to the sun
    fixed_wh: float
    tracker_wh: float
    ideal_wh: float
    motor_wh: float
    sim: DayResult

    @property
    def net_wh(self) -> float:
        return self.tracker_wh - self.motor_wh

    @property
    def gross_gain(self) -> float:
        return self.tracker_wh / self.fixed_wh - 1.0

    @property
    def net_gain(self) -> float:
        return self.net_wh / self.fixed_wh - 1.0

    def summary(self) -> dict:
        return {
            "date": self.day.date().isoformat(),
            "fixed_wh": round(self.fixed_wh, 2),
            "tracker_generated_wh": round(self.tracker_wh, 2),
            "ideal_tracker_wh": round(self.ideal_wh, 2),
            "motor_wh": round(self.motor_wh, 3),
            "tracker_net_wh": round(self.net_wh, 2),
            "gross_gain_pct": round(100.0 * self.gross_gain, 2),
            "net_gain_pct": round(100.0 * self.net_gain, 2),
            "fixed_peak_w": round(float(self.fixed_w.max()), 2),
            "tracker_peak_w": round(float(self.tracker_w.max()), 2),
            "tracker_min_w": round(float(self.tracker_w.min()), 2),
        }


def _trapz_wh(hours: np.ndarray, watts: np.ndarray) -> float:
    return float(np.sum((watts[1:] + watts[:-1]) * np.diff(hours)) / 2.0)


def compare_day(day: datetime, site: SiteConfig = SiteConfig(), run: RunConfig = RunConfig(),
                sky: SkyModel = SkyModel(), spec: PanelSpec = PanelSpec()) -> EnergyResult:
    sim = simulate_day(day, site, run)
    n_doy = day.timetuple().tm_yday
    hours = np.asarray(sim.times)
    sun = np.asarray(sim.sun)
    zenith = np.degrees(np.arccos(np.clip(sun[:, 2], -1.0, 1.0)))
    dni, dhi = sky.irradiance(zenith, n_doy)

    def power(normals: np.ndarray) -> np.ndarray:
        poa = plane_of_array(normals, sun, dni, dhi, sky.albedo)
        return panel_power(poa, sky.ambient_c, spec)

    tracker_n = panel_normal(np.asarray(sim.cl), np.asarray(sim.de))
    fixed_n = np.broadcast_to(fixed_panel_normal(sim.noon_altitude), sun.shape)
    p_fixed, p_track, p_ideal = power(fixed_n), power(tracker_n), power(sun)
    return EnergyResult(
        day=day,
        hours=hours,
        fixed_w=p_fixed,
        tracker_w=p_track,
        ideal_w=p_ideal,
        fixed_wh=_trapz_wh(hours, p_fixed),
        tracker_wh=_trapz_wh(hours, p_track),
        ideal_wh=_trapz_wh(hours, p_ideal),
        motor_wh=sim.motor_energy_j / J_PER_WH,
        sim=sim,
    )
