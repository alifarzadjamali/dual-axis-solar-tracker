from datetime import datetime

import numpy as np
import pytest

from solar_tracker.energy import compare_day
from solar_tracker.kinematics import panel_normal
from solar_tracker.pv import PanelSpec, SkyModel, panel_power, plane_of_array
from solar_tracker.simulation import RunConfig


def test_stc_power_is_rated_power():
    spec = PanelSpec()
    # At 1000 W/m^2 the NOCT model puts the cell above 25 C, so power is below 60 W
    # by gamma_P x (T_c - 25); with the cell held at 25 C it is exactly 60 W.
    t_cell_ambient = 25.0 - (spec.noct - 20.0) / 800.0 * 1000.0
    assert panel_power(1000.0, ambient_c=t_cell_ambient) == pytest.approx(60.0)
    assert panel_power(1000.0, ambient_c=25.0) < 60.0


def test_module_area_from_efficiency():
    assert PanelSpec().area_m2 == pytest.approx(0.4677, abs=1e-3)


def test_power_scales_with_irradiance_and_clips_negative():
    p = panel_power(np.array([-10.0, 0.0, 500.0]))
    assert p[0] == 0.0 and p[1] == 0.0 and p[2] > 0.0


def test_clear_sky_beam_is_plausible_at_tehran():
    dni, dhi = SkyModel().irradiance(np.array([0.0, 60.0, 95.0]), 172)
    assert 850.0 < dni[0] < 1100.0
    assert dni[1] < dni[0]
    assert dni[2] == 0.0 and dhi[2] == 0.0


def test_poa_on_normal_panel_exceeds_horizontal():
    sun = np.array([0.3, 0.5, np.sqrt(1 - 0.34)])
    flat = panel_normal(0.0, 0.0)
    poa_flat = plane_of_array(flat, sun, 900.0, 100.0)
    poa_normal = plane_of_array(sun, sun, 900.0, 100.0)
    assert poa_normal > poa_flat


@pytest.fixture(scope="module")
def equinox():
    return compare_day(datetime(2023, 3, 21), run=RunConfig(period_s=300.0))


def test_tracker_beats_fixed_and_matches_ideal_at_equinox(equinox):
    assert equinox.tracker_wh > equinox.fixed_wh
    assert equinox.tracker_wh == pytest.approx(equinox.ideal_wh, rel=1e-3)


def test_fixed_panel_peaks_near_noon(equinox):
    i = int(np.argmax(equinox.fixed_w))
    assert abs(equinox.hours[i] - 12.2) < 0.2
    assert equinox.fixed_w[i] == pytest.approx(equinox.tracker_w[i], rel=1e-3)


def test_energy_bookkeeping(equinox):
    s = equinox.summary()
    assert s["tracker_net_wh"] == pytest.approx(s["tracker_generated_wh"] - s["motor_wh"], abs=0.01)
    assert equinox.net_gain < equinox.gross_gain
    assert equinox.motor_wh == pytest.approx(equinox.sim.motor_energy_j / 3600.0)
