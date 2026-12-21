import pytest

from solar_tracker import mechanics as m


def test_eq2_critical_acceleration():
    # Paper: 0 to 0.4 deg/s in 1 s gives about 7e-3 rad/s^2.
    assert m.critical_acceleration() == pytest.approx(7e-3, rel=0.01)


def test_eq1_inertia_term_is_negligible_and_total_is_45():
    s = m.size_drive()
    assert s.inertia_torque == pytest.approx(0.021, abs=1e-3)
    assert s.drive_torque == pytest.approx(45.0)
    assert s.supported_weight_n == pytest.approx(102.2, abs=0.1)


def test_eq3_peak_power():
    assert m.peak_power(45.0) == pytest.approx(0.315, abs=0.002)


def test_eq4_motor_input_torque_as_published():
    assert m.motor_input_torque(13.5) == pytest.approx(0.54)


def test_eq4_with_45nm_still_within_motor_rating():
    s = m.size_drive()
    assert s.input_torque_from_45nm == pytest.approx(1.8)
    assert s.motor_torque_margin > 4.0


def test_motor_speed_meets_design_speed():
    # 3.5 rpm through 1:50 gives 0.42 deg/s, just above the 0.4 deg/s design speed.
    assert m.axis_speed_deg_s() == pytest.approx(0.42)
    assert m.axis_speed_deg_s() >= m.DESIGN_SPEED_DEG_S


def test_shaft_15mm_carries_more_than_12mm():
    assert m.shaft_capacity(0.015) > m.shaft_capacity(0.012)
    assert m.shaft_capacity(0.015) / m.shaft_capacity(0.012) == pytest.approx((15 / 12) ** 3)


def test_shaft_torsion_only_is_below_12mm_for_eq4_torque():
    # With T_out = 13.5 N m and no bending the static check needs about 10.4 mm, so
    # the paper's 12 mm includes a bending load it does not state.
    d = m.shaft_min_diameter(13.5)
    assert 0.010 < d < m.SHAFT_MIN_DIAMETER
    assert m.implied_bending(m.SHAFT_MIN_DIAMETER, 13.5) == pytest.approx(13.4, abs=0.2)


def test_shaft_min_diameter_inverts_capacity():
    d = m.shaft_min_diameter(20.0, bending=10.0)
    assert m.shaft_capacity(d) == pytest.approx((10.0**2 + 0.75 * 20.0**2) ** 0.5)


def test_worm_with_3deg_lead_and_mu_005_matches_eta_05_and_self_locks():
    # Assumed geometry: single-start worm, lead angle 3 deg, bronze on steel mu = 0.05.
    assert m.worm_efficiency(3.0, 0.05) == pytest.approx(0.5, abs=0.01)
    assert m.is_self_locking(3.0, 0.05)
    assert m.backdrive_efficiency(3.0, 0.05) <= 0.0


def test_steep_worm_is_not_self_locking():
    assert not m.is_self_locking(15.0, 0.05)
    assert m.backdrive_efficiency(15.0, 0.05) > 0.0


def test_rule_of_thumb_eta_half():
    assert m.backdrive_from_forward(0.5) == pytest.approx(0.0)
    assert m.backdrive_from_forward(0.4) < 0.0
    assert m.backdrive_from_forward(0.7) > 0.0
