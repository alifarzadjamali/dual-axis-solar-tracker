"""Energy over a full year of hourly weather, for several tracking strategies.

The day simulation steps the PI loop and assumes a clear sky. Here a year is run at
one-minute steps (the tracking period Ts) with hourly weather, and moves cost
``motor.move_energy``. The panel is taken to be at its new position from the step in
which it moves; the longest move, about 90 deg at 0.42 deg/s, takes under 4 minutes.

Net energy = panel output - motor energy - electronics standby.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from .kinematics import axis_angles_exact, panel_normal
from .mechanics import MAIN_AXIS_TORQUE
from .motor import move_energy
from .policies import CloudRule, WindRule
from .pv import PanelSpec, panel_power, plane_of_array
from .simulation import SiteConfig
from .solar_position import noaa_core
from .weather import HourlyWeather

ALBEDO = 0.2
ENCODER_COUNT_DEG = 0.02  # one encoder count at the axis; smaller moves are not possible


@dataclass(frozen=True)
class Electronics:
    """Controller supply power (W). 0.5 W is the paper's 12 kJ spread over 6.5 h."""

    day_w: float = 0.5
    night_w: float = 0.5


@dataclass(frozen=True)
class Strategy:
    """How the tracker chooses its axis targets.

    ``law``: "simplified" (eq. 13, DE once a day) or "exact" (eq. 12, both axes).
    ``window``: local clock hours to track in, or None to track whenever the sun is
    above ``min_altitude``. Outside it the panel waits horizontal (CL = DE = 0).
    ``cloud``: optional rule that lays the panel horizontal under heavy cloud.
    ``wind``: optional rule that stows the panel horizontal in strong wind.
    ``dead_band_deg``: while tracking, an axis moves only when it is off by this much.
    """

    law: str = "simplified"
    window: tuple[float, float] | None = None
    min_altitude: float = 5.0
    dead_band_deg: float = 0.0
    cloud: CloudRule | None = None
    wind: WindRule | None = None
    electronics: Electronics = Electronics()

    def __post_init__(self) -> None:
        if self.law not in ("simplified", "exact"):
            raise ValueError(f"unknown law {self.law!r}")
        if self.dead_band_deg < 0.0:
            raise ValueError("dead_band_deg must not be negative")


@dataclass(frozen=True)
class YearConditions:
    """Sun and weather at every step, shared by all strategies."""

    step_min: int
    clock: np.ndarray  # local clock hours, 0-24
    hour_angle: np.ndarray  # deg, positive before noon
    declination: np.ndarray  # deg
    sun: np.ndarray  # unit vectors, eq. 10 frame
    dni: np.ndarray
    dhi: np.ndarray
    temp_c: np.ndarray
    clear_sky_index: np.ndarray  # NaN when the sun is down or very low
    wind_ms: np.ndarray
    latitude: float

    @property
    def altitude(self) -> np.ndarray:
        return np.degrees(np.arcsin(np.clip(self.sun[:, 2], -1.0, 1.0)))

    def power(self, normals: np.ndarray) -> np.ndarray:
        """Panel output (W) for the given panel normals."""
        poa = plane_of_array(normals, self.sun, self.dni, self.dhi, ALBEDO)
        return panel_power(poa, self.temp_c, PanelSpec())

    def energy_kwh(self, watts: np.ndarray) -> float:
        return float(np.sum(watts)) * self.step_min / 60.0 / 1000.0


def year_conditions(weather: HourlyWeather, site: SiteConfig = SiteConfig(),
                    step_min: int = 1) -> YearConditions:
    """Sun position at the middle of every step, and the weather resampled to it."""
    n = len(weather) * 60 // step_min
    minutes = (np.arange(n) + 0.5) * step_min  # since the first hour, UTC
    # Declination and the equation of time change slowly: interpolate between daily values.
    days = np.arange(len(weather) // 24 + 2)
    daily = np.array([noaa_core(weather.start_utc + timedelta(days=int(d))) for d in days])
    decl = np.interp(minutes / 1440.0, days, daily[:, 0])
    eot = np.interp(minutes / 1440.0, days, daily[:, 1])

    offset = weather.start_utc.hour * 60.0
    solar_h = ((minutes + offset + eot + 4.0 * site.longitude) / 60.0) % 24.0
    w = 15.0 * (12.0 - solar_h)
    d, wr, lat = np.radians(decl), np.radians(w), math.radians(site.latitude)
    sun = np.stack([
        -np.cos(d) * np.sin(wr),
        np.cos(d) * np.cos(wr) * math.sin(lat) - np.sin(d) * math.cos(lat),
        np.cos(d) * np.cos(wr) * math.cos(lat) + np.sin(d) * math.sin(lat),
    ], axis=-1)
    dni, dhi = weather.resample(sun[:, 2])
    return YearConditions(
        step_min=step_min,
        clock=((minutes + offset) / 60.0 + site.utc_offset) % 24.0,
        hour_angle=w, declination=decl, sun=sun, dni=dni, dhi=dhi,
        temp_c=np.repeat(weather.temp_c, 60 // step_min),
        clear_sky_index=np.repeat(weather.clear_sky_index, 60 // step_min),
        wind_ms=np.repeat(weather.wind_ms, 60 // step_min),
        latitude=site.latitude,
    )


@dataclass(frozen=True)
class YearResult:
    generated_kwh: float
    motor_kwh: float
    standby_kwh: float
    moves: int
    tracking_hours: float
    mean_error_deg: float  # beam-weighted angle between panel normal and sun
    cl: np.ndarray
    de: np.ndarray

    @property
    def net_kwh(self) -> float:
        return self.generated_kwh - self.motor_kwh - self.standby_kwh


def fixed_panel_kwh(year: YearConditions, tilt_deg: float) -> float:
    """Fixed panel facing the equator at one tilt all year."""
    normals = np.broadcast_to(panel_normal(0.0, tilt_deg), year.sun.shape)
    return year.energy_kwh(year.power(normals))


def best_fixed_tilt(year: YearConditions) -> float:
    """Whole-degree tilt with the most annual energy: the fairest fixed baseline."""
    return float(max(range(0, 91), key=lambda tilt: fixed_panel_kwh(year, tilt)))


def _tracking_mask(year: YearConditions, strategy: Strategy) -> np.ndarray:
    if strategy.window is None:
        mask = year.altitude >= strategy.min_altitude
    else:
        start, end = strategy.window
        mask = (year.clock >= start) & (year.clock <= end) & (year.sun[:, 2] > 0.0)
    if strategy.cloud is not None:
        mask = mask & ~strategy.cloud.active(year.clear_sky_index, year.step_min)
    if strategy.wind is not None:
        mask = mask & ~strategy.wind.active(year.wind_ms, year.step_min)
    return mask


def _targets(year: YearConditions, strategy: Strategy) -> tuple[np.ndarray, np.ndarray]:
    if strategy.law == "exact":
        a = axis_angles_exact(year.sun)
        return a.cl, a.de
    # Eq. 13b with the noon declination: 90 - noon altitude = latitude - declination.
    per_day = 1440 // year.step_min
    noon = np.abs(year.hour_angle.reshape(-1, per_day)).argmin(axis=1)
    decl = year.declination.reshape(-1, per_day)[np.arange(len(noon)), noon]
    return -year.hour_angle, np.repeat(year.latitude - decl, per_day)


def _follow(cl_t: np.ndarray, de_t: np.ndarray, tracking: np.ndarray, dead_band: float = 0.0
            ) -> tuple[np.ndarray, np.ndarray, float, int]:
    """Step both axes through the targets; parked steps go to the reference position.

    Turning DE by e moves the panel normal by about e cos(CL), so the DE dead-band is
    applied to that product, as in the Arduino sketch. Parking ignores the dead-band.
    """
    band = max(dead_band, ENCODER_COUNT_DEG)
    cl, de, energy, moves = 0.0, 0.0, 0.0, 0
    out = np.zeros((len(tracking), 2))
    for k, (c, d, on) in enumerate(zip(cl_t.tolist(), de_t.tolist(), tracking.tolist(), strict=True)):
        if not on:
            c = d = 0.0
        limit = band if on else ENCODER_COUNT_DEG
        if abs(d - de) * (math.cos(math.radians(c)) if on else 1.0) >= limit:
            energy += move_energy(de, d)
            de, moves = d, moves + 1
        if abs(c - cl) >= limit:
            energy += move_energy(cl, c, MAIN_AXIS_TORQUE)
            cl, moves = c, moves + 1
        out[k] = cl, de
    return out[:, 0], out[:, 1], energy, moves


def run_year(year: YearConditions, strategy: Strategy = Strategy()) -> YearResult:
    tracking = _tracking_mask(year, strategy)
    cl, de, motor_j, moves = _follow(*_targets(year, strategy), tracking, strategy.dead_band_deg)
    normals = panel_normal(cl, de)
    cos_error = np.clip(np.sum(normals * year.sun, axis=-1), -1.0, 1.0)
    beam = year.dni * tracking
    night = year.sun[:, 2] <= 0.0
    standby = np.where(night, strategy.electronics.night_w, strategy.electronics.day_w)
    return YearResult(
        generated_kwh=year.energy_kwh(year.power(normals)),
        motor_kwh=motor_j / 3.6e6,
        standby_kwh=year.energy_kwh(standby),
        moves=moves,
        tracking_hours=float(np.count_nonzero(tracking)) * year.step_min / 60.0,
        mean_error_deg=float(np.average(np.degrees(np.arccos(cos_error)), weights=beam)),
        cl=cl, de=de,
    )


def step_time(weather: HourlyWeather, step: int, step_min: int = 1) -> datetime:
    """UTC time at the middle of a step."""
    return weather.start_utc + timedelta(minutes=(step + 0.5) * step_min)
