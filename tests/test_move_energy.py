import math

import pytest

from solar_tracker.controller import CL_GAINS, AxisServo
from solar_tracker.motor import AxisDrive, move_energy


def servo_energy(start: float, end: float, gravity: float) -> float:
    def load(angle: float) -> float:
        return -gravity * math.sin(math.radians(angle))

    servo = AxisServo(AxisDrive(load_torque=load, angle_deg=start), CL_GAINS)
    result = servo.move_to(end)
    assert result.reached
    return result.energy_j


@pytest.mark.parametrize("start, end", [(0.0, 5.0), (0.0, -40.0), (50.0, 0.0), (-50.0, 50.0), (60.0, 80.0)])
@pytest.mark.parametrize("gravity", [0.0, 45.0])
def test_matches_the_simulated_servo(start, end, gravity):
    assert move_energy(start, end, gravity) == pytest.approx(servo_energy(start, end, gravity), rel=0.02)


def test_splitting_a_move_costs_nothing_extra():
    whole = move_energy(0.0, 30.0, 45.0)
    parts = sum(move_energy(a, a + 1.0, 45.0) for a in range(30))
    assert parts == pytest.approx(whole, rel=1e-9)


def test_lifting_costs_more_than_lowering():
    assert move_energy(0.0, 60.0, 45.0) > move_energy(60.0, 0.0, 45.0)


def test_stalling_load_is_rejected():
    with pytest.raises(ValueError, match="stalls"):
        move_energy(0.0, 90.0, 600.0)
