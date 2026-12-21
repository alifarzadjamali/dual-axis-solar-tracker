"""Discrete PI position loop per axis with encoder feedback (Fig. 4).

Gains are the paper's: CL Kp = 10, Ki = 1; DE Kp = 10, Ki = 2. The paper does
not state their units. Here the error is in degrees at the encoder shaft (the
gearmotor output, 50x the axis angle) and the output is the motor voltage, which
the L298N applies by PWM and which saturates at the supply.

Anti-windup is conditional integration: the integrator freezes while the output
is saturated in the direction of the error. Following the flowchart (Fig. 3), a
move ends when the encoder reads the target within ``tolerance_counts``; the
motor is then switched off and the worm gearbox holds the axis.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .motor import AxisDrive

CL_GAINS = (10.0, 1.0)  # (Kp, Ki), paper p. 133
DE_GAINS = (10.0, 2.0)  # (Kp, Ki), paper p. 133


@dataclass(frozen=True)
class Encoder:
    """Incremental encoder on the gearmotor output shaft.

    The paper does not give its resolution. 360 counts/rev after quadrature is
    assumed: 1 deg per count at the encoder shaft, 0.02 deg at the axis.
    """

    counts_per_rev: int = 360

    @property
    def deg_per_count(self) -> float:
        return 360.0 / self.counts_per_rev

    def read(self, shaft_angle_deg: float) -> float:
        """Quantised shaft angle (deg)."""
        q = self.deg_per_count
        return math.floor(shaft_angle_deg / q + 0.5) * q


@dataclass
class PIController:
    kp: float
    ki: float
    limit: float  # output saturation (V)
    integral: float = 0.0
    saturated: bool = False

    def reset(self) -> None:
        self.integral = 0.0
        self.saturated = False

    def update(self, error: float, dt: float) -> float:
        raw = self.kp * error + self.ki * (self.integral + error * dt)
        out = max(-self.limit, min(self.limit, raw))
        self.saturated = out != raw
        # Conditional integration: do not integrate further into saturation.
        if not (self.saturated and math.copysign(1.0, error) == math.copysign(1.0, raw)):
            self.integral += error * dt
        return out


@dataclass
class MoveResult:
    reached: bool
    duration_s: float
    energy_j: float
    final_error_axis_deg: float
    overshoot_axis_deg: float
    trace_t: list = field(default_factory=list)
    trace_angle: list = field(default_factory=list)
    trace_voltage: list = field(default_factory=list)


@dataclass
class AxisServo:
    """PI loop, encoder and drive for one axis."""

    drive: AxisDrive
    gains: tuple[float, float]
    encoder: Encoder = field(default_factory=Encoder)
    control_period: float = 0.01  # s, Arduino loop period (assumed)
    physics_substeps: int = 10
    tolerance_counts: int = 1
    max_move_time: float = 900.0  # s, fault limit for one move

    def __post_init__(self) -> None:
        self.pi = PIController(*self.gains, limit=self.drive.max_voltage)

    def measured_axis_deg(self) -> float:
        return self.encoder.read(self.drive.encoder_angle_deg) / self.drive.worm.ratio

    def move_to(self, target_axis_deg: float, record: bool = False) -> MoveResult:
        """Run the PI loop until the encoder reads the target, then switch off."""
        ratio = self.drive.worm.ratio
        tol = self.tolerance_counts * self.encoder.deg_per_count  # at the encoder shaft
        e0 = self.drive.energy_j
        start = self.drive.angle_deg
        direction = math.copysign(1.0, target_axis_deg - start)
        overshoot = 0.0
        self.pi.reset()
        t = 0.0
        res = MoveResult(False, 0.0, 0.0, 0.0, 0.0)
        dt_phys = self.control_period / self.physics_substeps
        while t < self.max_move_time:
            error = (target_axis_deg - self.measured_axis_deg()) * ratio
            if abs(error) < tol - 1e-9 or (abs(error) <= tol and self.drive.motor_speed == 0.0):
                res.reached = True
                break
            u = self.pi.update(error, self.control_period)
            for _ in range(self.physics_substeps):
                self.drive.step(u, dt_phys)
            t += self.control_period
            overshoot = max(overshoot, direction * (self.drive.angle_deg - target_axis_deg))
            if record:
                res.trace_t.append(t)
                res.trace_angle.append(self.drive.angle_deg)
                res.trace_voltage.append(u)
        # Motor off: let the shaft coast to rest against friction; the worm then holds.
        for _ in range(1000):
            if self.drive.motor_speed == 0.0:
                break
            self.drive.step(0.0, dt_phys)
        res.duration_s = t
        res.energy_j = self.drive.energy_j - e0
        res.final_error_axis_deg = self.drive.angle_deg - target_axis_deg
        res.overshoot_axis_deg = max(overshoot, 0.0)
        return res
