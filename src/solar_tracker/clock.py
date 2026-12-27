"""Pointing error caused by a wrong real-time clock.

An open-loop tracker knows the sun only through its clock. The sun moves 15 deg/h,
so a clock that is wrong by one minute turns the target by up to 0.25 deg. The
error in the sun direction is 0.25 deg/min times cos(declination).

The DS1307 has no temperature compensation; its accuracy is that of its 32.768 kHz
crystal. 20 ppm is a common crystal rating and is used as the default here.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from .kinematics import pointing_error
from .simulation import SiteConfig
from .solar_position import sun_noaa, sun_vector

CRYSTAL_PPM = 20.0
SECONDS_PER_DAY = 86400.0
DEG_PER_SECOND = 360.0 / SECONDS_PER_DAY


def drift_seconds(days: float, ppm: float = CRYSTAL_PPM) -> float:
    """Clock error after ``days`` without a time sync."""
    return days * SECONDS_PER_DAY * ppm * 1e-6


def clock_pointing_error(local_time: datetime, error_s: float, site: SiteConfig = SiteConfig()) -> float:
    """Angle (deg) between the true sun and the sun computed from a clock ``error_s`` fast."""
    def direction(t: datetime):
        return sun_vector(sun_noaa(t, site.latitude, site.longitude, site.utc_offset))

    return float(pointing_error(direction(local_time + timedelta(seconds=error_s)), direction(local_time)))


def days_between_syncs(max_error_deg: float, ppm: float = CRYSTAL_PPM) -> float:
    """Longest time without a sync that keeps the clock's share of the error below a limit.

    Uses the full 15 deg/h rate, which is reached at the equinoxes (declination 0).
    """
    if max_error_deg <= 0.0 or ppm <= 0.0:
        raise ValueError("max_error_deg and ppm must be positive")
    return max_error_deg / DEG_PER_SECOND / drift_seconds(1.0, ppm)
