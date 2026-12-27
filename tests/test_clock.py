import math
from datetime import datetime

import pytest

from solar_tracker.clock import clock_pointing_error, days_between_syncs, drift_seconds


def test_twenty_ppm_is_about_ten_minutes_a_year():
    assert drift_seconds(365.0) / 60.0 == pytest.approx(10.5, abs=0.1)


@pytest.mark.parametrize(
    "day, declination",
    [(datetime(2023, 3, 21, 10), 0.0), (datetime(2023, 6, 21, 10), 23.44)],
)
def test_one_minute_is_a_quarter_degree_times_cos_declination(day, declination):
    expected = 0.25 * math.cos(math.radians(declination))
    assert clock_pointing_error(day, 60.0) == pytest.approx(expected, abs=0.002)
    assert clock_pointing_error(day, -60.0) == pytest.approx(expected, abs=0.002)


def test_correct_clock_has_no_error():
    assert clock_pointing_error(datetime(2023, 3, 21, 10), 0.0) == pytest.approx(0.0, abs=1e-5)


def test_sync_interval_keeps_the_limit():
    days = days_between_syncs(0.5)
    error = clock_pointing_error(datetime(2023, 3, 21, 12), drift_seconds(days))
    assert error == pytest.approx(0.5, abs=0.005)
    assert days_between_syncs(0.5, ppm=40.0) == pytest.approx(days / 2.0)


def test_invalid_limits_rejected():
    with pytest.raises(ValueError):
        days_between_syncs(0.0)
