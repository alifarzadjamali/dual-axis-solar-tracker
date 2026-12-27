from datetime import datetime, timedelta

import numpy as np
import pytest

from solar_tracker.kinematics import axis_angles_exact, pointing_error
from solar_tracker.mounting import Mounting, calibrate
from solar_tracker.solar_position import (
    TEHRAN_LATITUDE,
    TEHRAN_LONGITUDE,
    TEHRAN_UTC_OFFSET,
    sun_noaa,
    sun_vector,
)

TRUE = Mounting.from_angles(yaw_deg=4.0, tilt_ns_deg=1.5, tilt_ew_deg=-2.0)


def suns(day: datetime, hours) -> np.ndarray:
    return np.array([
        sun_vector(sun_noaa(day + timedelta(hours=float(h)), TEHRAN_LATITUDE, TEHRAN_LONGITUDE,
                            TEHRAN_UTC_OFFSET))
        for h in hours
    ])


DAY = suns(datetime(2023, 6, 21), np.arange(8.0, 17.0, 0.5))


def test_level_base_changes_nothing():
    level = Mounting.from_angles()
    a, b = level.axis_angles(DAY), axis_angles_exact(DAY)
    np.testing.assert_allclose(a.cl, b.cl)
    np.testing.assert_allclose(a.de, b.de)


def test_uncorrected_error_stays_below_the_base_rotation():
    a = axis_angles_exact(DAY)
    error = pointing_error(TRUE.world_normal(a.cl, a.de), DAY)
    assert 1.0 < error.max() <= TRUE.angle_deg + 1e-6


def test_perfect_sightings_recover_the_rotation():
    seen = suns(datetime(2023, 3, 21), [9.0, 12.0, 15.0])
    a = TRUE.axis_angles(seen)
    np.testing.assert_allclose(calibrate(a.cl, a.de, seen).rotation, TRUE.rotation, atol=1e-9)


def test_noisy_sightings_correct_another_day():
    rng = np.random.default_rng(0)
    seen = suns(datetime(2023, 3, 21), np.linspace(9.0, 15.0, 6))
    a = TRUE.axis_angles(seen)
    fitted = calibrate(a.cl + rng.normal(0, 0.3, 6), a.de + rng.normal(0, 0.3, 6), seen)
    b = fitted.axis_angles(DAY)
    assert pointing_error(TRUE.world_normal(b.cl, b.de), DAY).max() < 1.0


def test_unusable_sightings_rejected():
    one = suns(datetime(2023, 3, 21), [9.0])
    a = TRUE.axis_angles(one)
    with pytest.raises(ValueError, match="at least two"):
        calibrate(a.cl, a.de, one)
    same = np.repeat(one, 4, axis=0)
    b = TRUE.axis_angles(same)
    with pytest.raises(ValueError, match="too close"):
        calibrate(b.cl, b.de, same)
