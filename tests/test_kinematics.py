import numpy as np
import pytest

from solar_tracker.kinematics import (
    axis_angles_eq12,
    axis_angles_exact,
    axis_angles_simplified,
    fixed_panel_normal,
    panel_normal,
    pointing_error,
)
from solar_tracker.solar_position import (
    TEHRAN_LATITUDE as LAT,
)
from solar_tracker.solar_position import (
    solar_noon_altitude_paper,
    sun_paper,
    sun_vector,
)

HOURS = np.arange(9.0, 15.51, 0.25)


def _day(n):
    sun = sun_paper(n, HOURS, LAT)
    return sun, sun_vector(sun)


def test_panel_normal_is_unit():
    cl, de = np.meshgrid(np.linspace(-180, 180, 13), np.linspace(-90, 90, 7))
    np.testing.assert_allclose(np.linalg.norm(panel_normal(cl, de), axis=-1), 1.0)


@pytest.mark.parametrize("n", [15, 80, 172, 266, 355])
def test_exact_angles_point_at_the_sun(n):
    _, s = _day(n)
    a = axis_angles_exact(s)
    assert pointing_error(panel_normal(a.cl, a.de), s).max() < 1e-4  # arccos rounding near 1


def test_printed_eq12_matches_vector_form_when_sun_is_equatorward():
    sun, s = _day(330)  # winter: sun south of the east-west line all day
    printed = axis_angles_eq12(sun.altitude, sun.azimuth_equator)
    vec = axis_angles_exact(s)
    np.testing.assert_allclose(printed.cl, vec.cl, atol=1e-9)
    np.testing.assert_allclose(printed.de, vec.de, atol=1e-9)


def test_simplified_cl_turns_at_15_deg_per_hour():
    sun, _ = _day(100)
    a = axis_angles_simplified(sun.hour_angle, solar_noon_altitude_paper(100, LAT))
    np.testing.assert_allclose(np.diff(a.cl) / np.diff(HOURS), 15.0)


@pytest.mark.parametrize("n", [15, 80, 172, 266, 355])
def test_simplified_de_equals_exact_de_at_noon(n):
    alt_noon = solar_noon_altitude_paper(n, LAT)
    s_noon = sun_vector(sun_paper(n, 12.0, LAT))
    exact = axis_angles_exact(s_noon)
    simple = axis_angles_simplified(0.0, alt_noon)
    assert float(exact.de) == pytest.approx(float(simple.de), abs=1e-9)
    assert float(exact.cl) == pytest.approx(0.0, abs=1e-9)


def test_simplified_law_error_is_small_near_equinox():
    # Paper, p. 135: about 0.25 deg against adjusting DE continuously.
    for n in (80, 266):
        sun, s = _day(n)
        a = axis_angles_simplified(sun.hour_angle, solar_noon_altitude_paper(n, LAT))
        assert pointing_error(panel_normal(a.cl, a.de), s).max() < 0.5


def test_simplified_law_error_grows_with_declination():
    errs = []
    for n in (80, 120, 172):
        sun, s = _day(n)
        a = axis_angles_simplified(sun.hour_angle, solar_noon_altitude_paper(n, LAT))
        errs.append(pointing_error(panel_normal(a.cl, a.de), s).max())
    assert errs[0] < errs[1] < errs[2]
    assert errs[2] < 12.0


def test_fixed_panel_faces_sun_at_noon_only():
    alt = solar_noon_altitude_paper(300, LAT)
    sun, s = _day(300)
    err = pointing_error(fixed_panel_normal(alt), s)
    assert err[HOURS == 12.0][0] == pytest.approx(0.0, abs=1e-9)
    assert err[0] > 40.0
