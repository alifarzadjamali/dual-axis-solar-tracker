from datetime import datetime

import numpy as np
import pytest

from solar_tracker.simulation import RunConfig, simulate_day

FAST = dict(period_s=300.0)


@pytest.fixture(scope="module")
def equinox():
    return simulate_day(datetime(2023, 3, 21), run=RunConfig(**FAST))


def test_axes_end_the_day_at_reference(equinox):
    count_at_axis = 1.0 / 50.0
    assert abs(equinox.end_cl) <= count_at_axis
    assert abs(equinox.end_de) <= count_at_axis
    assert equinox.homing_energy_j > 0.0


def test_de_is_set_once_and_held(equinox):
    de = np.asarray(equinox.de)
    assert np.ptp(de) == 0.0
    assert de[0] == pytest.approx(90.0 - equinox.noon_altitude, abs=0.02)


def test_cl_follows_hour_angle_rate(equinox):
    t = np.asarray(equinox.times)
    cl = np.asarray(equinox.cl)
    rate = np.polyfit(t, cl, 1)[0]
    assert rate == pytest.approx(15.0, abs=0.1)


def test_equinox_pointing_error_is_small(equinox):
    assert max(equinox.error_deg) < 0.3


def test_exact_mode_points_better_than_simplified_at_solstice():
    run_s = simulate_day(datetime(2023, 6, 21), run=RunConfig(**FAST))
    run_e = simulate_day(datetime(2023, 6, 21), run=RunConfig(mode="exact", **FAST))
    assert max(run_e.error_deg) < 0.1
    assert max(run_s.error_deg) > 5.0
    assert run_e.moves > run_s.moves


def test_motor_energy_is_positive_and_bounded(equinox):
    # Upper bound: both motors at full no-load power for the whole 6.5 h test.
    assert 0.0 < equinox.motor_energy_j < 2 * 6.75 * 6.5 * 3600


def test_unknown_mode_rejected():
    with pytest.raises(ValueError):
        simulate_day(datetime(2023, 3, 21), run=RunConfig(mode="closed-loop"))
