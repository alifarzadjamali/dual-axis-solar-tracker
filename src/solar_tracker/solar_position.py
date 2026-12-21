"""Sun position: the paper's simplified equations (eqs. 5-9) and the NOAA algorithm.

Angles are in degrees unless a name ends in ``_rad``. Latitude is positive north,
longitude positive east. ``utc_offset`` is the site's standard time offset in hours
(Tehran: +3.5).

The paper's equations take solar time and day of year. The NOAA algorithm takes a
clock time and returns the same quantities, plus the equation of time that links
clock time to solar time. ``compare`` evaluates both on the same instants.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

TEHRAN_LATITUDE = 35.8
TEHRAN_LONGITUDE = 51.4
TEHRAN_UTC_OFFSET = 3.5

_D2R = np.pi / 180.0
_R2D = 180.0 / np.pi


# ---------------------------------------------------------------- paper eqs. 5-9


def declination_paper(day_of_year: float | np.ndarray) -> np.ndarray:
    """Eq. 5: delta = 23.5 sin(360 (284 + N) / 365)."""
    n = np.asarray(day_of_year, dtype=float)
    return 23.5 * np.sin(_D2R * 360.0 * (284.0 + n) / 365.0)


def hour_angle_paper(solar_hour: float | np.ndarray) -> np.ndarray:
    """Eq. 6: omega = 15 (12 - h). Positive before solar noon."""
    return 15.0 * (12.0 - np.asarray(solar_hour, dtype=float))


def altitude_paper(declination: np.ndarray, hour_angle: np.ndarray, latitude: float) -> np.ndarray:
    """Eq. 7: alpha_A = asin(sin d sin t + cos d cos w cos t)."""
    d, w, t = _D2R * np.asarray(declination), _D2R * np.asarray(hour_angle), _D2R * latitude
    s = np.sin(d) * np.sin(t) + np.cos(d) * np.cos(w) * np.cos(t)
    return _R2D * np.arcsin(np.clip(s, -1.0, 1.0))


def azimuth_paper(declination: np.ndarray, hour_angle: np.ndarray, altitude: np.ndarray) -> np.ndarray:
    """Eq. 8: gamma = asin(-cos d sin w / cos alpha_A).

    Measured from the meridian toward the equator, negative toward the east (morning).
    The arcsine limits the result to [-90, 90], so it is only valid while the sun is
    on the equator side of the east-west line.
    """
    d, w, a = _D2R * np.asarray(declination), _D2R * np.asarray(hour_angle), _D2R * np.asarray(altitude)
    s = -np.cos(d) * np.sin(w) / np.cos(a)
    return _R2D * np.arcsin(np.clip(s, -1.0, 1.0))


def zenith_paper(declination: np.ndarray, hour_angle: np.ndarray, latitude: float) -> np.ndarray:
    """Eq. 9: cos theta_z = cos d cos w cos t + sin d sin t."""
    d, w, t = _D2R * np.asarray(declination), _D2R * np.asarray(hour_angle), _D2R * latitude
    c = np.cos(d) * np.cos(w) * np.cos(t) + np.sin(d) * np.sin(t)
    return _R2D * np.arccos(np.clip(c, -1.0, 1.0))


@dataclass(frozen=True)
class SunAngles:
    """Sun angles for one or more instants (degrees)."""

    declination: np.ndarray
    hour_angle: np.ndarray
    altitude: np.ndarray
    azimuth_equator: np.ndarray  # from the meridian toward the equator, east negative
    zenith: np.ndarray

    @property
    def azimuth_north(self) -> np.ndarray:
        """Compass azimuth, clockwise from north (northern hemisphere convention)."""
        return np.mod(180.0 + self.azimuth_equator, 360.0)


def sun_paper(day_of_year: float | np.ndarray, solar_hour: float | np.ndarray, latitude: float) -> SunAngles:
    """All of eqs. 5-9 for day of year and solar time."""
    dec = declination_paper(day_of_year)
    w = hour_angle_paper(solar_hour)
    alt = altitude_paper(dec, w, latitude)
    return SunAngles(dec, w, alt, azimuth_paper(dec, w, alt), zenith_paper(dec, w, latitude))


def solar_noon_altitude_paper(day_of_year: float, latitude: float) -> float:
    """alpha_A at omega = 0, used by eq. 13b."""
    return float(altitude_paper(declination_paper(day_of_year), 0.0, latitude))


# ---------------------------------------------------------------- NOAA algorithm


def _julian_century(when_utc: datetime) -> float:
    jd = when_utc.timestamp() / 86400.0 + 2440587.5
    return (jd - 2451545.0) / 36525.0


def noaa_core(when_utc: datetime) -> tuple[float, float]:
    """Declination and equation of time (minutes) from the NOAA solar calculator.

    Follows the NOAA Global Monitoring Laboratory spreadsheet (Meeus-based): mean
    longitude and anomaly, equation of centre, apparent longitude with nutation
    correction, corrected obliquity.
    """
    t = _julian_century(when_utc)
    l0 = np.mod(280.46646 + t * (36000.76983 + t * 0.0003032), 360.0)
    m = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    mr = _D2R * m
    c = (
        np.sin(mr) * (1.914602 - t * (0.004817 + 0.000014 * t))
        + np.sin(2 * mr) * (0.019993 - 0.000101 * t)
        + np.sin(3 * mr) * 0.000289
    )
    true_long = l0 + c
    omega = 125.04 - 1934.136 * t
    app_long = true_long - 0.00569 - 0.00478 * np.sin(_D2R * omega)
    mean_obliq = 23.0 + (26.0 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60.0) / 60.0
    obliq = mean_obliq + 0.00256 * np.cos(_D2R * omega)
    decl = _R2D * np.arcsin(np.sin(_D2R * obliq) * np.sin(_D2R * app_long))
    y = np.tan(_D2R * obliq / 2.0) ** 2
    l0r = _D2R * l0
    eot = 4.0 * _R2D * (
        y * np.sin(2 * l0r)
        - 2 * e * np.sin(mr)
        + 4 * e * y * np.sin(mr) * np.cos(2 * l0r)
        - 0.5 * y * y * np.sin(4 * l0r)
        - 1.25 * e * e * np.sin(2 * mr)
    )
    return float(decl), float(eot)


def solar_hour(local_time: datetime, longitude: float, utc_offset: float) -> float:
    """True solar time in hours for a local standard clock time (NOAA)."""
    _, eot = noaa_core(local_time - timedelta(hours=utc_offset))
    minutes = local_time.hour * 60 + local_time.minute + local_time.second / 60.0
    minutes += eot + 4.0 * longitude - 60.0 * utc_offset
    return minutes / 60.0


def clock_time_of_solar_noon(day: datetime, longitude: float, utc_offset: float) -> datetime:
    """Local standard clock time at which the hour angle is zero."""
    noon = day.replace(hour=12, minute=0, second=0, microsecond=0)
    _, eot = noaa_core(noon - timedelta(hours=utc_offset))
    minutes = 720.0 - 4.0 * longitude - eot + 60.0 * utc_offset
    return day.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=minutes)


def sun_noaa(local_time: datetime, latitude: float, longitude: float, utc_offset: float) -> SunAngles:
    """Sun angles at a local standard clock time with the NOAA algorithm.

    Hour angle uses the paper's sign (positive before noon). Altitude includes no
    refraction correction, so it is geometric and directly comparable to eq. 7.
    """
    decl, _ = noaa_core(local_time - timedelta(hours=utc_offset))
    h = solar_hour(local_time, longitude, utc_offset)
    w = 15.0 * (12.0 - h)
    alt = float(altitude_paper(decl, w, latitude))
    # Robust azimuth with atan2: east and north components in the local horizon frame.
    d, wr, t = _D2R * decl, _D2R * w, _D2R * latitude
    east = np.cos(d) * np.sin(wr)
    north = np.sin(d) * np.cos(t) - np.cos(d) * np.cos(wr) * np.sin(t)
    az_north = np.mod(_R2D * np.arctan2(east, north), 360.0)
    az_equator = az_north - 180.0
    zen = 90.0 - alt
    return SunAngles(
        np.asarray(decl), np.asarray(w), np.asarray(alt), np.asarray(az_equator), np.asarray(zen)
    )


def sun_vector(sun: SunAngles) -> np.ndarray:
    """Eq. 10 in vector form, robust to azimuths beyond +-90 deg.

    Frame of eq. 10: x along sin(gamma) (west, since gamma < 0 in the morning),
    y toward the equator, z up.
    """
    a = _D2R * np.asarray(sun.altitude)
    g = _D2R * np.asarray(sun.azimuth_equator)
    return np.stack([np.sin(g) * np.cos(a), np.cos(g) * np.cos(a), np.sin(a)], axis=-1)


def compare(day: datetime, latitude: float, longitude: float, utc_offset: float,
            start_hour: float = 9.0, end_hour: float = 15.5, step_min: float = 15.0) -> dict:
    """Paper equations vs NOAA over a day; returns the max absolute differences."""
    n = day.timetuple().tm_yday
    times = np.arange(start_hour, end_hour + 1e-9, step_min / 60.0)
    d_alt, d_az, d_dec = [], [], []
    for clock in times:
        t = day.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=float(clock))
        ref = sun_noaa(t, latitude, longitude, utc_offset)
        h = solar_hour(t, longitude, utc_offset)
        p = sun_paper(n, h, latitude)
        d_alt.append(abs(float(p.altitude) - float(ref.altitude)))
        d_az.append(abs(float(p.azimuth_equator) - float(ref.azimuth_equator)))
        d_dec.append(abs(float(p.declination) - float(ref.declination)))
    return {
        "day_of_year": n,
        "max_altitude_diff_deg": max(d_alt),
        "max_azimuth_diff_deg": max(d_az),
        "declination_diff_deg": max(d_dec),
    }
