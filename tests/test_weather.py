from pathlib import Path

import numpy as np
import pytest

from solar_tracker.weather import load_weather

DATA = Path(__file__).parents[1] / "data" / "tehran_2023_hourly.csv"


@pytest.fixture(scope="module")
def weather():
    return load_weather(DATA)


def test_full_year_with_physical_values(weather):
    assert len(weather) == 8760
    assert weather.start_utc.year == 2023
    assert weather.dni.min() >= 0.0 and weather.dni.max() < 1367.0
    # Tehran receives roughly 1.7-2.0 MWh/m^2 a year on the horizontal.
    assert 1600.0 < weather.ghi.sum() / 1000.0 < 2100.0


def test_brightest_hour_is_near_solar_noon(weather):
    # Solar noon in Tehran is close to 08:35 UTC.
    by_hour = weather.ghi.reshape(-1, 24).mean(axis=0)
    assert int(by_hour.argmax()) == 8


def test_resampling_keeps_the_hourly_means(weather):
    # Any daylight pattern works here: sun up from 02:15 to 15:00 UTC.
    hours = np.arange(8760 * 4) / 4.0 % 24.0
    cz = np.where((hours >= 2.25) & (hours < 15.0), np.sin(np.pi * (hours - 2.0) / 13.2), 0.0)
    dni, dhi = weather.resample(cz)
    lit = cz.reshape(-1, 4).max(axis=1) > 0.0
    np.testing.assert_allclose(dni.reshape(-1, 4).mean(axis=1)[lit], weather.dni[lit])
    np.testing.assert_allclose(dhi.reshape(-1, 4).mean(axis=1)[lit], weather.dhi[lit])
    assert dni[cz == 0.0].max() == 0.0


def test_uneven_steps_rejected(weather):
    with pytest.raises(ValueError, match="whole number"):
        weather.resample(np.ones(8761))


def test_gap_in_the_file_rejected(tmp_path):
    lines = DATA.read_text().splitlines()
    broken = tmp_path / "gap.csv"
    broken.write_text("\n".join(lines[:5] + lines[6:10]))
    with pytest.raises(ValueError, match="consecutive"):
        load_weather(broken)
