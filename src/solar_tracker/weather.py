"""Hourly weather for a year, resampled to the simulation step.

The file holds hourly means (see ``data/README.md``). Within an hour the beam
irradiance is held constant while the sun is up, and the diffuse irradiance follows
the cosine of the zenith angle. Both are scaled so the hourly mean is preserved, so
resampling neither adds nor removes energy.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

COLUMNS = ("ghi", "dni", "dhi", "ghi_clear", "temp_c", "wind_ms")


@dataclass(frozen=True)
class HourlyWeather:
    start_utc: datetime  # start of the first hour
    ghi: np.ndarray  # W/m^2, hourly means
    dni: np.ndarray
    dhi: np.ndarray
    ghi_clear: np.ndarray
    temp_c: np.ndarray
    wind_ms: np.ndarray  # at 10 m

    def __len__(self) -> int:
        return len(self.ghi)

    @property
    def clear_sky_index(self) -> np.ndarray:
        """GHI over clear-sky GHI per hour; NaN when the sun is down or very low."""
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(self.ghi_clear > 20.0, self.ghi / self.ghi_clear, np.nan)

    def resample(self, cos_zenith: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Beam normal and diffuse horizontal irradiance per step.

        ``cos_zenith`` covers the same hours with a whole number of steps per hour.
        """
        steps, rest = divmod(len(cos_zenith), len(self))
        if rest or steps == 0:
            raise ValueError("cos_zenith must have a whole number of steps per hour")
        cz = np.clip(np.asarray(cos_zenith, dtype=float), 0.0, None).reshape(len(self), steps)

        def spread(hourly: np.ndarray, weight: np.ndarray) -> np.ndarray:
            mean = weight.mean(axis=1)
            scale = np.divide(hourly, mean, out=np.zeros(len(self)), where=mean > 0.0)
            return (scale[:, None] * weight).ravel()

        return spread(self.dni, (cz > 0.0).astype(float)), spread(self.dhi, cz)


def load_weather(path: str | Path) -> HourlyWeather:
    """Read a CSV written by ``scripts/fetch_weather.py``."""
    with Path(path).open(newline="") as f:
        rows = list(csv.DictReader(f))
    stamps = [datetime.fromisoformat(row["hour_utc"]) for row in rows]
    gaps = {(b - a).total_seconds() for a, b in zip(stamps, stamps[1:], strict=False)}
    if gaps != {3600.0}:
        raise ValueError(f"{path}: hours are not consecutive")
    return HourlyWeather(stamps[0], *(np.array([float(row[c]) for row in rows]) for c in COLUMNS))
