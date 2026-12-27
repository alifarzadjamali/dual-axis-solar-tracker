"""DC gearmotor driving one axis through a self-locking 1:50 worm gearbox.

The motor is the gearmotor of Fig. 6 (13.5 V, no-load 5.7 rpm at < 0.5 A, rated
3.5 rpm and 7.5 N m at < 1.0 A). Everything is modelled at its output shaft, where
the encoder sits, and the worm gearbox then divides the speed by 50.

    V = R I + k w                (armature, inductance neglected)
    J dw/dt = k I - T_f - T_load (T_f: Coulomb friction, from the no-load current)

``k`` and ``R`` are fitted so that both datasheet points satisfy the voltage
equation at 13.5 V, using the datasheet currents as equalities. Friction is
``k I_0``. Stall torque then comes out near 21 N m, close to the end of the
speed-torque chart in Fig. 6.

Worm gearbox: forward efficiency 0.5 (eq. 4). A load that opposes motion is
reflected to the motor as T / (N eta). A load that aids motion is reflected as
T eta_b / N with eta_b = 2 - 1/eta = 0, so it never drives the motor: with the
motor off, or too weak to overcome friction, the axis holds its position.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

RPM = 2.0 * math.pi / 60.0


@dataclass(frozen=True)
class GearmotorParams:
    voltage: float = 13.5  # V, Fig. 6
    no_load_speed_rpm: float = 5.7  # Fig. 6
    no_load_current: float = 0.5  # A, Fig. 6 (upper bound used as value)
    rated_speed_rpm: float = 3.5  # Fig. 6
    rated_current: float = 1.0  # A, Fig. 6 (upper bound used as value)
    inertia: float = 0.01  # kg m^2 at the output shaft, Table 1

    @property
    def k(self) -> float:
        """Torque / back-emf constant at the output shaft (N m/A = V s/rad)."""
        w0, wr = self.no_load_speed_rpm * RPM, self.rated_speed_rpm * RPM
        di = self.rated_current - self.no_load_current
        # V = R I0 + k w0 and V = R Ir + k wr  ->  R = k (w0 - wr) / di
        return self.voltage / ((w0 - wr) / di * self.no_load_current + w0)

    @property
    def resistance(self) -> float:
        w0, wr = self.no_load_speed_rpm * RPM, self.rated_speed_rpm * RPM
        return self.k * (w0 - wr) / (self.rated_current - self.no_load_current)

    @property
    def friction_torque(self) -> float:
        return self.k * self.no_load_current

    @property
    def stall_torque(self) -> float:
        return self.k * self.voltage / self.resistance - self.friction_torque


@dataclass(frozen=True)
class WormParams:
    ratio: float = 50.0  # paper
    efficiency: float = 0.5  # paper, eq. 4

    @property
    def backdrive_efficiency(self) -> float:
        return max(2.0 - 1.0 / self.efficiency, 0.0)

    @property
    def self_locking(self) -> bool:
        return self.backdrive_efficiency <= 0.0


@dataclass
class AxisDrive:
    """One tracker axis: gearmotor, worm gearbox and load.

    ``load_torque`` is a function of the axis angle (deg) returning the load torque
    at the axis (N m), positive when it pushes the angle up.
    """

    motor: GearmotorParams = field(default_factory=GearmotorParams)
    worm: WormParams = field(default_factory=WormParams)
    load_inertia: float = 3.0  # kg m^2 at the axis, Table 1
    load_torque: callable = staticmethod(lambda angle_deg: 0.0)
    driver_drop: float = 0.0  # V lost in the H-bridge; L298N datasheet: 1.8-4.9 V
    supply: float = 13.5  # V

    angle_deg: float = 0.0  # axis angle
    motor_speed: float = 0.0  # rad/s at the gearmotor output (encoder shaft)
    energy_j: float = 0.0  # electrical energy drawn from the supply

    @property
    def inertia_at_motor(self) -> float:
        return self.motor.inertia + self.load_inertia / self.worm.ratio**2

    @property
    def max_voltage(self) -> float:
        return self.supply - self.driver_drop

    @property
    def encoder_angle_deg(self) -> float:
        """Angle of the gearmotor output shaft (deg), before quantisation."""
        return self.angle_deg * self.worm.ratio

    def _reflected_load(self, direction: float) -> float:
        """Load torque at the motor shaft opposing motion in ``direction`` (+1/-1)."""
        t_axis = self.load_torque(self.angle_deg)
        opposing = -direction * t_axis  # > 0 when the load resists this direction
        if opposing >= 0.0:
            return opposing / (self.worm.ratio * self.worm.efficiency)
        return opposing * self.worm.backdrive_efficiency / self.worm.ratio

    def step(self, voltage: float, dt: float) -> None:
        """Advance by ``dt`` with a constant motor voltage (exact for the linear part)."""
        m = self.motor
        u = max(-self.max_voltage, min(self.max_voltage, voltage))
        k, r, j = m.k, m.resistance, self.inertia_at_motor

        w = self.motor_speed
        direction = math.copysign(1.0, w) if w != 0.0 else math.copysign(1.0, u) if u != 0.0 else 0.0
        if direction == 0.0:
            return  # no drive and at rest: the worm holds the axis

        drive = k * u / r  # torque at zero speed
        resist = m.friction_torque + self._reflected_load(direction)
        if w == 0.0 and abs(drive) <= resist:
            # Not enough torque to break away. Current still flows through the winding.
            i = u / r
            self.energy_j += (abs(u) + self.driver_drop * (u != 0.0)) * abs(i) * dt
            return

        # J dw/dt = (k/R) u - (k^2/R) w - direction * resist
        tau = j * r / k**2
        w_ss = (drive - direction * resist) * r / k**2
        decay = math.exp(-dt / tau)
        w_new = w_ss + (w - w_ss) * decay
        # Friction cannot reverse the motion: stop at zero crossing.
        if direction * w_new < 0.0:
            w_new = 0.0
        # Mean speed over the step (exact integral of the exponential).
        w_mean = w_ss + (w - w_ss) * tau / dt * (1.0 - decay)
        if direction * w_mean < 0.0:
            w_mean = 0.0
        i_mean = (u - k * w_mean) / r
        self.energy_j += (abs(u) + self.driver_drop * (u != 0.0)) * abs(i_mean) * dt
        self.angle_deg += math.degrees(w_mean * dt) / self.worm.ratio
        self.motor_speed = w_new


def move_energy(start_deg: float, end_deg: float, gravity_torque: float = 0.0,
                motor: GearmotorParams = GearmotorParams(), worm: WormParams = WormParams()) -> float:
    """Electrical energy (J) of one axis move, without stepping the PI loop.

    The load is ``-gravity_torque * sin(angle)``, as in the day simulation. The PI
    output is saturated for almost the whole move and the electromechanical time
    constant is below 1 ms, so the motor runs at the steady speed for full supply
    voltage. The energy is the midpoint integral of ``V I dt`` over the angle.
    """
    travel = end_deg - start_deg
    if travel == 0.0:
        return 0.0
    direction = math.copysign(1.0, travel)
    n = max(1, math.ceil(abs(travel)))
    step_shaft_rad = math.radians(abs(travel) / n) * worm.ratio
    k, r, v = motor.k, motor.resistance, motor.voltage
    energy = 0.0
    for i in range(n):
        angle = start_deg + travel * (i + 0.5) / n
        opposing = direction * gravity_torque * math.sin(math.radians(angle))
        if opposing >= 0.0:
            load = opposing / (worm.ratio * worm.efficiency)
        else:
            load = opposing * worm.backdrive_efficiency / worm.ratio
        current = (motor.friction_torque + load) / k
        speed = (v - r * current) / k
        if speed <= 0.0:
            raise ValueError(f"load of {opposing:.1f} N m stalls the motor at {angle:.1f} deg")
        energy += v * current * step_shaft_rad / speed
    return energy
