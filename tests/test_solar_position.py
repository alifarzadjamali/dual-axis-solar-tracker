from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pvlib
import pytest

from solar_tracker.solar_position import TEHRAN_LATITUDE as LAT
from solar_tracker.solar_position import TEHRAN_LONGITUDE as LON
from solar_tracker.solar_position import TEHRAN_UTC_OFFSET as TZ
from solar_tracker.solar_position import (
    azimuth_paper,
    clock_time_of_solar_noon,
    compare,
    declination_paper,
    hour_angle_paper,
    solar_noon_altitude_paper,
    sun_noaa,
    sun_paper,
    sun_vector,
)

TIMES = [
    datetime(2023, 3, 21, 10, 0),
    datetime(2023, 6, 21, 9, 0),
    datetime(2023, 9, 23, 12, 0),
    datetime(2023, 12, 21, 15, 30),
    datetime(2024, 2, 10, 13, 15),
]


def _spa(local: datetime) -> pd.Series:
    utc = pd.DatetimeIndex([local - timedelta(hours=TZ)]).tz_localize("UTC")
    return pvlib.solarposition.get_solarposition(utc, LAT, LON, method="nrel_numpy").iloc[0]


@pytest.mark.parametrize("local", TIMES)
def test_noaa_matches_spa_for_tehran(local):
    ours = sun_noaa(local, LAT, LON, TZ)
    ref = _spa(local)
    assert float(ours.altitude) == pytest.approx(ref["elevation"], abs=0.05)
    assert float(ours.azimuth_north) == pytest.approx(ref["azimuth"], abs=0.05)


def test_declination_eq5_extremes():
    assert declination_paper(172) == pytest.approx(23.45, abs=0.06)
    assert declination_paper(355) == pytest.approx(-23.5, abs=0.06)
    assert abs(declination_paper(81)) < 0.5


def test_hour_angle_eq6_sign_and_rate():
    assert hour_angle_paper(12.0) == 0.0
    assert hour_angle_paper(9.0) == 45.0
    assert hour_angle_paper(13.0) - hour_angle_paper(14.0) == 15.0


def test_noon_altitude_equals_90_minus_lat_plus_dec():
    for n in (1, 80, 172, 266, 355):
        expected = 90.0 - LAT + float(declination_paper(n))
        assert solar_noon_altitude_paper(n, LAT) == pytest.approx(expected, abs=1e-9)


def test_zenith_is_complement_of_altitude():
    s = sun_paper(np.array([30, 120, 300]), np.array([9.5, 12.0, 15.0]), LAT)
    np.testing.assert_allclose(s.zenith + s.altitude, 90.0, atol=1e-9)


def test_eq8_morning_is_negative_and_symmetric():
    s_am = sun_paper(40, 10.0, LAT)
    s_pm = sun_paper(40, 14.0, LAT)
    assert s_am.azimuth_equator < 0 < s_pm.azimuth_equator
    assert float(s_am.azimuth_equator) == pytest.approx(-float(s_pm.azimuth_equator))


def test_eq8_saturates_when_sun_is_north_of_east_west_line():
    # 21 June, 07:00 solar time: the true azimuth is more than 90 deg from south,
    # which the arcsine of eq. 8 cannot return.
    dec, w = float(declination_paper(172)), float(hour_angle_paper(7.0))
    alt = sun_paper(172, 7.0, LAT).altitude
    assert abs(float(azimuth_paper(dec, w, alt))) <= 90.0
    vec = sun_vector(sun_noaa(datetime(2023, 6, 21, 6, 0), LAT, LON, TZ))
    assert vec[1] < 0  # y points toward the equator; the sun is on the polar side


def test_sun_vector_is_unit_and_matches_altitude():
    s = sun_noaa(datetime(2023, 4, 2, 11, 0), LAT, LON, TZ)
    v = sun_vector(s)
    assert np.linalg.norm(v) == pytest.approx(1.0)
    assert np.degrees(np.arcsin(v[2])) == pytest.approx(float(s.altitude))


def test_solar_noon_clock_time_in_tehran():
    # 51.4 E vs the 52.5 E meridian of UTC+3:30 delays noon by 4.4 min; on 3 Nov the
    # equation of time is about +16.4 min, so solar noon is near 11:48.
    noon = clock_time_of_solar_noon(datetime(2023, 11, 3), LON, TZ)
    assert noon.hour == 11
    assert 47 <= noon.minute <= 49
    assert abs(float(sun_noaa(noon, LAT, LON, TZ).hour_angle)) < 0.01


@pytest.mark.parametrize("day", [datetime(2023, 3, 21), datetime(2023, 6, 21), datetime(2023, 12, 21)])
def test_paper_equations_are_close_to_noaa(day):
    diff = compare(day, LAT, LON, TZ)
    assert diff["max_altitude_diff_deg"] < 1.5
    assert diff["declination_diff_deg"] < 1.5
