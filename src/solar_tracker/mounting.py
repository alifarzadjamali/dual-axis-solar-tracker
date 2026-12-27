"""Installation error of the tracker base: its effect, its calibration and its correction.

Open-loop tracking trusts that the base is level and faces the equator. If it is
not, every computed angle is off by the same rotation R:

    n_world = R n(cl, de),    n from eq. 11

``calibrate`` recovers R from a few sightings: the user jogs both axes until the
panel faces the sun (for example until a rod normal to the panel casts no shadow)
and stores the axis angles and the time. The best rotation between the two sets of
directions is Wahba's problem, solved with the SVD. The tracker then aims at
R^T s instead of s.

An offset of the DE home switch is a rotation about the east-west axis, so R
absorbs it. An offset of the CL home switch is not a base rotation and has to be
removed at the switch.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .kinematics import AxisAngles, axis_angles_exact, panel_normal


def _axis_rotation(axis: int, angle_deg: float) -> np.ndarray:
    c, s = np.cos(np.radians(angle_deg)), np.sin(np.radians(angle_deg))
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m = np.eye(3)
    m[i, i] = m[j, j] = c
    m[i, j], m[j, i] = -s, s
    return m


@dataclass(frozen=True)
class Mounting:
    """Rotation of the base in the eq. 10 frame (x west, y toward the equator, z up)."""

    rotation: np.ndarray

    @classmethod
    def from_angles(cls, yaw_deg: float = 0.0, tilt_ns_deg: float = 0.0,
                    tilt_ew_deg: float = 0.0) -> Mounting:
        """Yaw about the vertical, then tilts about the east-west and north-south axes."""
        return cls(_axis_rotation(2, yaw_deg) @ _axis_rotation(0, tilt_ns_deg)
                   @ _axis_rotation(1, tilt_ew_deg))

    @property
    def angle_deg(self) -> float:
        """Total rotation angle."""
        return float(np.degrees(np.arccos(np.clip((np.trace(self.rotation) - 1.0) / 2.0, -1.0, 1.0))))

    def world_normal(self, cl: float | np.ndarray, de: float | np.ndarray) -> np.ndarray:
        """Where the panel really points for the given axis angles."""
        return panel_normal(cl, de) @ self.rotation.T

    def axis_angles(self, sun_vec: np.ndarray) -> AxisAngles:
        """Eq. 12 with the base rotation removed."""
        return axis_angles_exact(np.asarray(sun_vec) @ self.rotation)


def calibrate(cl: np.ndarray, de: np.ndarray, sun_vec: np.ndarray) -> Mounting:
    """Base rotation from axis angles at which the panel was seen to face the sun.

    Needs at least two sightings with the sun in clearly different directions; a
    few hours between the first and the last is enough.
    """
    n = panel_normal(np.asarray(cl, dtype=float), np.asarray(de, dtype=float))
    s = np.asarray(sun_vec, dtype=float)
    if n.ndim != 2 or n.shape != s.shape or len(n) < 2:
        raise ValueError("need at least two sightings, with one sun vector each")
    u, sigma, vt = np.linalg.svd(s.T @ n)
    # The second singular value measures the spread of the sightings.
    if sigma[1] / len(n) < 1e-3:
        raise ValueError("sightings are too close together to fix the rotation")
    sign = np.sign(np.linalg.det(u @ vt))
    return Mounting(u @ np.diag([1.0, 1.0, sign]) @ vt)
