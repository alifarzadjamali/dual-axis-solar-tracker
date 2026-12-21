"""Day-long simulation of the open-loop tracker (flowchart, Fig. 3).

Sequence for one day:

1. Start at the reference position (CL = 0, DE = 0, panel horizontal), where the
   previous day ended.
2. At T1, read the clock, set DE once to 90 deg minus the day's noon altitude
   (eq. 13b), then move CL to its target.
3. Every Ts, read the clock and move CL to -omega (eq. 13a in the eq. 11 frame).
4. At T2, return both axes to the reference position.

``mode="exact"`` instead moves both axes to the eq. 12 angles every Ts. Comparing
the two shows what the once-a-day DE update costs in pointing error and saves in
motor energy.

Sun angles come from the NOAA algorithm, as on the laboratory tracker.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np

from .controller import CL_GAINS, DE_GAINS, AxisServo
from .kinematics import axis_angles_exact, panel_normal, pointing_error
from .mechanics import MAIN_AXIS_TORQUE
from .motor import AxisDrive
from .solar_position import (
    TEHRAN_LATITUDE,
    TEHRAN_LONGITUDE,
    TEHRAN_UTC_OFFSET,
    clock_time_of_solar_noon,
    sun_noaa,
    sun_vector,
)


@dataclass(frozen=True)
class SiteConfig:
    latitude: float = TEHRAN_LATITUDE
    longitude: float = TEHRAN_LONGITUDE
    utc_offset: float = TEHRAN_UTC_OFFSET


@dataclass(frozen=True)
class RunConfig:
    start_hour: float = 9.0  # T1, local clock (paper: about 09:00)
    end_hour: float = 15.5  # T2, local clock (paper: about 15:30)
    period_s: float = 60.0  # Ts, tracking period (not given in the paper; assumed)
    mode: str = "simplified"  # "simplified" (eq. 13) or "exact" (eq. 12 every Ts)
    cl_gravity_torque: float = MAIN_AXIS_TORQUE  # N m at 90 deg CL; no counterweight
    de_gravity_torque: float = 0.0  # paper: DE centre of mass almost on the axis


@dataclass
class DayResult:
    day: datetime
    times: list = field(default_factory=list)  # local clock hours, one per Ts
    cl: list = field(default_factory=list)  # actual axis angles after each move
    de: list = field(default_factory=list)
    cl_target: list = field(default_factory=list)
    de_target: list = field(default_factory=list)
    sun: list = field(default_factory=list)  # sun vectors (eq. 10 frame)
    error_deg: list = field(default_factory=list)  # pointing error after each move
    cl_energy_j: float = 0.0
    de_energy_j: float = 0.0
    homing_energy_j: float = 0.0
    moves: int = 0
    max_move_s: float = 0.0
    noon_clock: datetime | None = None
    noon_altitude: float = 0.0
    end_cl: float = float("nan")  # axis angles after the return move
    end_de: float = float("nan")

    @property
    def motor_energy_j(self) -> float:
        return self.cl_energy_j + self.de_energy_j

    def summary(self) -> dict:
        err = np.asarray(self.error_deg)
        return {
            "date": self.day.date().isoformat(),
            "solar_noon_clock": self.noon_clock.strftime("%H:%M:%S") if self.noon_clock else None,
            "noon_altitude_deg": round(self.noon_altitude, 3),
            "samples": len(self.times),
            "moves": self.moves,
            "pointing_error_mean_deg": round(float(err.mean()), 4),
            "pointing_error_max_deg": round(float(err.max()), 4),
            "motor_energy_j": round(self.motor_energy_j, 1),
            "cl_energy_j": round(self.cl_energy_j, 1),
            "de_energy_j": round(self.de_energy_j, 1),
            "homing_and_return_energy_j": round(self.homing_energy_j, 1),
            "longest_move_s": round(self.max_move_s, 2),
        }


def _servo(gains: tuple[float, float], gravity: float) -> AxisServo:
    def load(angle_deg: float) -> float:
        return -gravity * math.sin(math.radians(angle_deg))

    return AxisServo(AxisDrive(load_torque=load), gains)


def simulate_day(day: datetime, site: SiteConfig = SiteConfig(), run: RunConfig = RunConfig()) -> DayResult:
    if run.mode not in ("simplified", "exact"):
        raise ValueError(f"unknown mode {run.mode!r}")
    day = day.replace(hour=0, minute=0, second=0, microsecond=0)
    cl = _servo(CL_GAINS, run.cl_gravity_torque)
    de = _servo(DE_GAINS, run.de_gravity_torque)
    res = DayResult(day)

    noon = clock_time_of_solar_noon(day, site.longitude, site.utc_offset)
    res.noon_clock = noon
    res.noon_altitude = float(sun_noaa(noon, site.latitude, site.longitude, site.utc_offset).altitude)
    de_daily = 90.0 - res.noon_altitude

    def move(servo: AxisServo, target: float) -> float:
        before = servo.drive.energy_j
        r = servo.move_to(target)
        if not r.reached:
            raise RuntimeError(f"axis did not reach {target:.3f} deg (fault)")
        if r.duration_s > 0.0:
            res.moves += 1
        res.max_move_s = max(res.max_move_s, r.duration_s)
        return servo.drive.energy_j - before

    n_steps = int(round((run.end_hour - run.start_hour) * 3600.0 / run.period_s))
    for k in range(n_steps + 1):
        t = day + timedelta(hours=run.start_hour, seconds=k * run.period_s)
        sun = sun_noaa(t, site.latitude, site.longitude, site.utc_offset)
        s = sun_vector(sun)
        if run.mode == "simplified":
            cl_t, de_t = -float(sun.hour_angle), de_daily
        else:
            a = axis_angles_exact(s)
            cl_t, de_t = float(a.cl), float(a.de)

        if k == 0 or run.mode == "exact":
            res.de_energy_j += move(de, de_t)
        res.cl_energy_j += move(cl, cl_t)

        n = panel_normal(cl.drive.angle_deg, de.drive.angle_deg)
        res.times.append(run.start_hour + k * run.period_s / 3600.0)
        res.cl.append(cl.drive.angle_deg)
        res.de.append(de.drive.angle_deg)
        res.cl_target.append(cl_t)
        res.de_target.append(de_t)
        res.sun.append(s)
        res.error_deg.append(float(pointing_error(n, s)))

    # Return to the reference position at T2.
    e_cl = move(cl, 0.0)
    e_de = move(de, 0.0)
    res.cl_energy_j += e_cl
    res.de_energy_j += e_de
    res.homing_energy_j = e_cl + e_de
    res.end_cl, res.end_de = cl.drive.angle_deg, de.drive.angle_deg
    return res
