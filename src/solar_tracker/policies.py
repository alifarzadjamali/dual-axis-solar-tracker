"""Switching rules that decide when the panel leaves the sun and lies horizontal.

Each rule turns a noisy signal into an on/off state with two thresholds and a
minimum dwell time, so passing clouds or gusts do not drive the motors back and
forth.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Hysteresis:
    """On when the signal passes ``enter``, off when it passes back over ``leave``.

    With ``enter > leave`` the rule triggers on high values (wind), with
    ``enter < leave`` on low values (clear-sky index). A state lasts at least
    ``min_dwell`` steps. NaN (no reading) keeps the current state.
    """

    enter: float
    leave: float
    min_dwell: int = 1

    def __post_init__(self) -> None:
        if self.enter == self.leave:
            raise ValueError("enter and leave must differ")
        if self.min_dwell < 1:
            raise ValueError("min_dwell must be at least one step")

    def apply(self, signal: np.ndarray) -> np.ndarray:
        """State per step, starting off."""
        sign = 1.0 if self.enter > self.leave else -1.0
        enter, leave = sign * self.enter, sign * self.leave
        out = np.zeros(len(signal), dtype=bool)
        on, held = False, self.min_dwell  # the first switch does not have to wait
        for k, x in enumerate((sign * np.asarray(signal, dtype=float)).tolist()):
            if held >= self.min_dwell and ((not on and x >= enter) or (on and x <= leave)):
                on, held = not on, 0
            held += 1
            out[k] = on
        return out


@dataclass(frozen=True)
class CloudRule:
    """Lie horizontal under heavy cloud, where the light is diffuse and comes from the whole sky.

    Uses the clear-sky index (irradiance over clear-sky irradiance). Thresholds are
    engineering choices, not fitted to the weather file.
    """

    enter_index: float = 0.3
    leave_index: float = 0.4
    dwell_min: float = 30.0

    def active(self, clear_sky_index: np.ndarray, step_min: int) -> np.ndarray:
        dwell = max(1, round(self.dwell_min / step_min))
        return Hysteresis(self.enter_index, self.leave_index, dwell).apply(clear_sky_index)


@dataclass(frozen=True)
class WindRule:
    """Stow horizontal in strong wind, where the panel presents its edge to the wind.

    Speeds are hourly means at 10 m; gusts are commonly around 1.5 times higher, so
    the 8 m/s default corresponds to gusts near 12 m/s. The prototype's wind limit is
    not published, so set the thresholds from the real structure before using them.
    """

    enter_ms: float = 8.0
    leave_ms: float = 6.0
    dwell_min: float = 60.0

    def active(self, wind_ms: np.ndarray, step_min: int) -> np.ndarray:
        dwell = max(1, round(self.dwell_min / step_min))
        return Hysteresis(self.enter_ms, self.leave_ms, dwell).apply(wind_ms)
