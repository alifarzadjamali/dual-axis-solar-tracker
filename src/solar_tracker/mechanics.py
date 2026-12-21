"""Drive sizing (eqs. 1-4), static shaft check and worm-gear self-locking.

Values marked "paper" come from Section 3 (pp. 130-131). Values marked "assumed"
are not in the paper and are textbook figures, used only where a check needs them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# ---------------------------------------------------------------- paper values

STRUCTURE_INERTIA = 3.0  # kg m^2, paper
COM_DISTANCE = 0.44  # m, centre of mass from the main axis, paper
MAIN_AXIS_TORQUE = 45.0  # N m, paper (result of eq. 1)
DESIGN_SPEED_DEG_S = 0.4  # deg/s, paper (eq. 2)
ACCEL_TIME = 1.0  # s, paper (eq. 2)
GEAR_RATIO = 50.0  # worm gearbox 1:50, paper
GEAR_EFFICIENCY = 0.5  # eta in eq. 4, paper
EQ4_OUTPUT_TORQUE = 13.5  # N m, T_out as printed in eq. 4
MOTOR_RATED_TORQUE = 7.5  # N m, Fig. 6 (max continuous)
MOTOR_RATED_SPEED_RPM = 3.5  # rpm, Fig. 6 and p. 131
SHAFT_SAFETY_FACTOR = 2.0  # paper
SHAFT_MIN_DIAMETER = 0.012  # m, smallest calculated, paper
SHAFT_USED_DIAMETER = 0.015  # m, paper

# ---------------------------------------------------------------- assumed values

AISI1020_YIELD = 210e6  # Pa, hot-rolled AISI 1020 (Shigley, Table A-20), assumed


# ---------------------------------------------------------------- eqs. 1-4


def critical_acceleration(speed_deg_s: float = DESIGN_SPEED_DEG_S, time_s: float = ACCEL_TIME) -> float:
    """Eq. 2: alpha = d omega / d t = omega / t (rad/s^2)."""
    return math.radians(speed_deg_s) / time_s


def drive_torque(inertia: float, alpha: float, weight_moment: float) -> float:
    """Eq. 1: T_d = I alpha + (weight x distance).

    The paper prints the second term as ``omega d``; it must be the moment of the
    supported weight about the axis for the units of eq. 1 to hold.
    """
    return inertia * alpha + weight_moment


def weight_moment_from_paper(total_torque: float = MAIN_AXIS_TORQUE,
                             inertia: float = STRUCTURE_INERTIA) -> float:
    """Weight moment implied by T_d = 45 N m in eq. 1."""
    return total_torque - inertia * critical_acceleration()


def peak_power(torque: float, speed_deg_s: float = DESIGN_SPEED_DEG_S) -> float:
    """Eq. 3: P_max = T_d omega (W)."""
    return torque * math.radians(speed_deg_s)


def motor_input_torque(output_torque: float, ratio: float = GEAR_RATIO,
                       efficiency: float = GEAR_EFFICIENCY) -> float:
    """Eq. 4: T_in = T_out / (m_g eta)."""
    return output_torque / (ratio * efficiency)


def axis_speed_deg_s(motor_rpm: float = MOTOR_RATED_SPEED_RPM, ratio: float = GEAR_RATIO) -> float:
    """Axis speed after the worm gearbox, in deg/s."""
    return motor_rpm / ratio * 360.0 / 60.0


@dataclass(frozen=True)
class DriveSizing:
    """Every number of Section 3.1 recomputed from the paper's inputs."""

    alpha: float
    inertia_torque: float
    weight_moment: float
    supported_weight_n: float
    drive_torque: float
    peak_power_w: float
    input_torque_eq4: float
    input_torque_from_45nm: float
    axis_speed_deg_s: float
    motor_torque_margin: float


def size_drive() -> DriveSizing:
    alpha = critical_acceleration()
    wm = weight_moment_from_paper()
    td = drive_torque(STRUCTURE_INERTIA, alpha, wm)
    t_in_45 = motor_input_torque(td)
    return DriveSizing(
        alpha=alpha,
        inertia_torque=STRUCTURE_INERTIA * alpha,
        weight_moment=wm,
        supported_weight_n=wm / COM_DISTANCE,
        drive_torque=td,
        peak_power_w=peak_power(td),
        input_torque_eq4=motor_input_torque(EQ4_OUTPUT_TORQUE),
        input_torque_from_45nm=t_in_45,
        axis_speed_deg_s=axis_speed_deg_s(),
        motor_torque_margin=MOTOR_RATED_TORQUE / t_in_45,
    )


# ---------------------------------------------------------------- shaft check


def shaft_min_diameter(torque: float, bending: float = 0.0, yield_strength: float = AISI1020_YIELD,
                       safety_factor: float = SHAFT_SAFETY_FACTOR) -> float:
    """Static distortion-energy diameter (m) for a solid round shaft.

    d = [32 n / (pi S_y) * sqrt(M^2 + 3/4 T^2)]^(1/3)  (Shigley, ch. 7).
    """
    eq = math.sqrt(bending**2 + 0.75 * torque**2)
    return (32.0 * safety_factor * eq / (math.pi * yield_strength)) ** (1.0 / 3.0)


def shaft_capacity(diameter: float, yield_strength: float = AISI1020_YIELD,
                   safety_factor: float = SHAFT_SAFETY_FACTOR) -> float:
    """Largest sqrt(M^2 + 3/4 T^2) (N m) a shaft carries at the given safety factor."""
    return math.pi * yield_strength * diameter**3 / (32.0 * safety_factor)


def implied_bending(diameter: float, torque: float) -> float:
    """Bending moment that makes ``diameter`` the exact minimum for ``torque``."""
    cap = shaft_capacity(diameter)
    return math.sqrt(max(cap**2 - 0.75 * torque**2, 0.0))


# ---------------------------------------------------------------- worm gear


def worm_efficiency(lead_angle_deg: float, mu: float, pressure_angle_deg: float = 20.0) -> float:
    """Forward efficiency, worm driving (Shigley, eq. 13-46)."""
    lam, phi = math.radians(lead_angle_deg), math.radians(pressure_angle_deg)
    return (math.cos(phi) - mu * math.tan(lam)) / (math.cos(phi) + mu / math.tan(lam))


def backdrive_efficiency(lead_angle_deg: float, mu: float, pressure_angle_deg: float = 20.0) -> float:
    """Efficiency with the gear driving the worm. Zero or below means it cannot move."""
    lam, phi = math.radians(lead_angle_deg), math.radians(pressure_angle_deg)
    return (math.cos(phi) - mu / math.tan(lam)) / (math.cos(phi) + mu * math.tan(lam))


def is_self_locking(lead_angle_deg: float, mu: float, pressure_angle_deg: float = 20.0) -> bool:
    """A load on the gear cannot turn the worm when mu >= cos(phi_n) tan(lambda)."""
    lam, phi = math.radians(lead_angle_deg), math.radians(pressure_angle_deg)
    return mu >= math.cos(phi) * math.tan(lam)


def backdrive_from_forward(eta_forward: float) -> float:
    """Back-drive efficiency from forward efficiency, ignoring pressure angle.

    With eta_f = tan(l)/tan(l + p) and eta_b = tan(l - p)/tan(l), small angles give
    eta_b ~ 2 - 1/eta_f, so eta_f <= 0.5 is the usual self-locking rule of thumb.
    """
    return 2.0 - 1.0 / eta_forward
