import math

import pytest

from solar_tracker.controller import CL_GAINS, DE_GAINS, AxisServo, Encoder, PIController
from solar_tracker.motor import RPM, AxisDrive, GearmotorParams, WormParams


def gravity(torque=45.0):
    return lambda angle: -torque * math.sin(math.radians(angle))


def run(drive, volts, seconds, dt=0.001):
    for _ in range(int(seconds / dt)):
        drive.step(volts, dt)


# ---------------------------------------------------------------- motor


def test_fit_reproduces_datasheet_points():
    m = GearmotorParams()
    # No-load and rated points both satisfy V = R I + k w at 13.5 V.
    assert m.resistance * 0.5 + m.k * 5.7 * RPM == pytest.approx(13.5)
    assert m.resistance * 1.0 + m.k * 3.5 * RPM == pytest.approx(13.5)
    # Torque at the rated current is close to the 7.5 N m rating.
    assert m.k * (1.0 - 0.5) == pytest.approx(7.5, rel=0.1)
    assert 18.0 < m.stall_torque < 23.0


def test_no_load_speed_through_worm():
    d = AxisDrive()
    run(d, 13.5, 2.0)
    assert d.motor_speed == pytest.approx(5.7 * RPM, rel=1e-3)
    assert d.angle_deg / 2.0 == pytest.approx(5.7 / 50 * 6.0, rel=0.01)


def test_worm_with_eta_half_is_self_locking():
    assert WormParams().self_locking
    assert not WormParams(efficiency=0.7).self_locking


def test_unpowered_axis_holds_under_gravity():
    d = AxisDrive(load_torque=gravity(), angle_deg=30.0)
    run(d, 0.0, 5.0)
    assert d.angle_deg == 30.0
    assert d.energy_j == 0.0


def test_aiding_load_does_not_speed_up_a_self_locking_drive():
    up = AxisDrive(load_torque=lambda a: 45.0)  # load pushes the angle up
    free = AxisDrive()
    run(up, 13.5, 1.0)
    run(free, 13.5, 1.0)
    assert up.angle_deg == pytest.approx(free.angle_deg, rel=1e-6)


def test_opposing_load_slows_the_axis_and_costs_energy():
    loaded = AxisDrive(load_torque=lambda a: -45.0)
    free = AxisDrive()
    run(loaded, 13.5, 1.0)
    run(free, 13.5, 1.0)
    assert loaded.angle_deg < free.angle_deg
    assert loaded.energy_j > free.energy_j


def test_low_voltage_cannot_break_away():
    d = AxisDrive()
    run(d, 2.0, 1.0)  # R I0 = 3.76 V is needed to overcome friction
    assert d.angle_deg == 0.0
    assert d.energy_j > 0.0  # stalled winding still draws current


# ---------------------------------------------------------------- controller


def test_encoder_quantisation():
    e = Encoder(360)
    assert e.read(10.4) == 10.0
    assert e.read(10.6) == 11.0
    assert e.read(-0.4) == 0.0


def test_pi_integrates_and_freezes_in_saturation():
    pi = PIController(kp=10.0, ki=1.0, limit=13.5)
    assert pi.update(0.5, 0.1) == pytest.approx(5.05)
    pi.reset()
    for _ in range(100):
        pi.update(100.0, 0.1)  # deep saturation
    assert pi.integral == 0.0
    assert pi.update(100.0, 0.1) == 13.5


@pytest.mark.parametrize("gains", [CL_GAINS, DE_GAINS])
@pytest.mark.parametrize("target", [0.25, 3.0, -15.0])
def test_step_response_settles_within_one_encoder_count(gains, target):
    servo = AxisServo(AxisDrive(load_torque=gravity()), gains)
    res = servo.move_to(target)
    count_at_axis = servo.encoder.deg_per_count / servo.drive.worm.ratio
    assert res.reached
    assert abs(res.final_error_axis_deg) <= count_at_axis
    assert res.overshoot_axis_deg <= count_at_axis


def test_axis_stays_put_after_move():
    servo = AxisServo(AxisDrive(load_torque=gravity()), CL_GAINS)
    servo.move_to(20.0)
    held = servo.drive.angle_deg
    run(servo.drive, 0.0, 10.0)
    assert servo.drive.angle_deg == held


def test_move_time_matches_axis_speed():
    servo = AxisServo(AxisDrive(), CL_GAINS)
    res = servo.move_to(10.0)
    # 0.684 deg/s at full voltage, minus the final deceleration
    assert 10.0 / 0.684 <= res.duration_s < 10.0 / 0.684 + 1.0
