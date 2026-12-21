"""Polar tracker kinematics: axis angles from the sun direction (eqs. 10-13).

Frame (eq. 10): x along sin(gamma), which points west in the northern hemisphere
because gamma < 0 in the morning; y horizontal toward the equator; z up.

Eq. 11 gives the panel normal for clock angle ``cl`` and declination angle ``de``:

    n = (sin cl, sin de cos cl, cos cl cos de)

DE is the base axis (east-west). CL is carried by DE, so the CL axis tilts with it.
At cl = 0 the normal lies in the meridian plane, tilted ``de`` from vertical
toward the equator.

Eq. 12 inverts eq. 11 for a given sun direction. Eq. 13 is the paper's simplified
law: CL follows the hour angle at a constant 15 deg/h and DE is set once a day to
90 deg minus the noon altitude. Eq. 13a measures CL positive toward the morning
sun, while eq. 11 has the morning sun at negative x; in the eq. 11 frame the
simplified CL angle is therefore -omega.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_D2R = np.pi / 180.0
_R2D = 180.0 / np.pi


@dataclass(frozen=True)
class AxisAngles:
    """Clock (CL) and declination (DE) axis angles in degrees, eq. 11 frame."""

    cl: np.ndarray
    de: np.ndarray


def panel_normal(cl: float | np.ndarray, de: float | np.ndarray) -> np.ndarray:
    """Eq. 11: unit normal of the panel for the given axis angles."""
    c, d = _D2R * np.asarray(cl, dtype=float), _D2R * np.asarray(de, dtype=float)
    return np.stack([np.sin(c), np.sin(d) * np.cos(c), np.cos(c) * np.cos(d)], axis=-1)


def axis_angles_exact(sun_vec: np.ndarray) -> AxisAngles:
    """Eq. 12 in vector form: sin cl = s_x, tan de = s_y / s_z.

    With s = (sin g cos a, cos g cos a, sin a) this is exactly
    sin cl = sin g cos a and tan de = cos g cot a. ``atan2`` keeps DE correct when
    the sun is on the polar side of the east-west line (DE can turn 360 deg).
    """
    s = np.asarray(sun_vec, dtype=float)
    cl = _R2D * np.arcsin(np.clip(s[..., 0], -1.0, 1.0))
    de = _R2D * np.arctan2(s[..., 1], s[..., 2])
    return AxisAngles(cl, de)


def axis_angles_eq12(altitude: float | np.ndarray, azimuth_equator: float | np.ndarray) -> AxisAngles:
    """Eq. 12 exactly as printed, from altitude and the eq. 8 azimuth."""
    a, g = _D2R * np.asarray(altitude, dtype=float), _D2R * np.asarray(azimuth_equator, dtype=float)
    de = _R2D * np.arctan(np.cos(g) / np.tan(a))
    cl = _R2D * np.arcsin(np.sin(g) * np.cos(a))
    return AxisAngles(cl, de)


def axis_angles_simplified(hour_angle: float | np.ndarray, noon_altitude: float) -> AxisAngles:
    """Eq. 13: cl = omega (sign mapped to the eq. 11 frame), de = 90 - alpha_noon."""
    w = np.asarray(hour_angle, dtype=float)
    return AxisAngles(-w, np.full_like(w, 90.0 - noon_altitude))


def pointing_error(normal: np.ndarray, sun_vec: np.ndarray) -> np.ndarray:
    """Angle between the panel normal and the sun direction (degrees)."""
    c = np.sum(np.asarray(normal) * np.asarray(sun_vec), axis=-1)
    return _R2D * np.arccos(np.clip(c, -1.0, 1.0))


def cosine_of_incidence(normal: np.ndarray, sun_vec: np.ndarray) -> np.ndarray:
    """cos(angle of incidence), clipped at zero when the sun is behind the panel."""
    return np.clip(np.sum(np.asarray(normal) * np.asarray(sun_vec), axis=-1), 0.0, 1.0)


def fixed_panel_normal(noon_altitude: float) -> np.ndarray:
    """Fixed panel facing the equator, perpendicular to the sun at solar noon.

    The paper sets the fixed panel this way on the test day (p. 134). It equals
    eq. 11 with cl = 0 and de = 90 - alpha_noon.
    """
    return panel_normal(0.0, 90.0 - noon_altitude)
