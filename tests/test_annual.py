from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest

from solar_tracker.annual import (
    Electronics,
    Strategy,
    best_fixed_tilt,
    fixed_panel_kwh,
    run_year,
    step_time,
    year_conditions,
)
from solar_tracker.solar_position import (
    TEHRAN_LATITUDE,
    TEHRAN_LONGITUDE,
    TEHRAN_UTC_OFFSET,
    sun_noaa,
    sun_vector,
)
from solar_tracker.weather import load_weather

DATA = Path(__file__).parents[1] / "data" / "tehran_2023_hourly.csv"
PAPER_WINDOW = (9.0, 15.5)


@pytest.fixture(scope="module")
def weather():
    return load_weather(DATA)


@pytest.fixture(scope="module")
def year(weather):
    return year_conditions(weather, step_min=5)


def test_sun_matches_the_noaa_function(weather, year):
    for step in range(0, len(year.sun), 4999):
        local = step_time(weather, step, 5) + timedelta(hours=TEHRAN_UTC_OFFSET)
        ref = sun_vector(sun_noaa(local, TEHRAN_LATITUDE, TEHRAN_LONGITUDE, TEHRAN_UTC_OFFSET))
        error = np.degrees(np.arccos(np.clip(year.sun[step] @ ref, -1.0, 1.0)))
        assert error < 0.02


def test_best_fixed_tilt_is_a_maximum(year):
    tilt = best_fixed_tilt(year)
    assert 20.0 < tilt < 45.0
    assert fixed_panel_kwh(year, tilt) >= fixed_panel_kwh(year, TEHRAN_LATITUDE)


def test_energy_order_of_the_strategies(year):
    fixed = fixed_panel_kwh(year, best_fixed_tilt(year))
    short = run_year(year, Strategy(window=PAPER_WINDOW))
    full = run_year(year, Strategy())
    exact = run_year(year, Strategy(law="exact"))
    assert fixed < full.generated_kwh < exact.generated_kwh
    assert short.generated_kwh < full.generated_kwh
    assert exact.mean_error_deg < 0.1 < full.mean_error_deg


def test_panel_is_horizontal_outside_the_window(year):
    res = run_year(year, Strategy(window=PAPER_WINDOW))
    outside = (year.clock < 9.0) | (year.clock > 15.5)
    assert np.abs(res.cl[outside]).max() == 0.0
    assert np.abs(res.de[outside]).max() == 0.0


def test_standby_is_charged_day_and_night(year):
    always = run_year(year, Strategy(electronics=Electronics(0.5, 0.5)))
    sleeping = run_year(year, Strategy(electronics=Electronics(0.5, 0.0)))
    assert always.standby_kwh == pytest.approx(0.5 * 8.76)
    assert sleeping.standby_kwh == pytest.approx(always.standby_kwh / 2.0, rel=0.03)
    assert always.net_kwh == pytest.approx(always.generated_kwh - always.motor_kwh - always.standby_kwh)


def test_unknown_law_rejected():
    with pytest.raises(ValueError, match="law"):
        Strategy(law="closed-loop")
