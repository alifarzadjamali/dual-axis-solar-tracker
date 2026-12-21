"""ZT-60 panel output under clear-sky irradiance.

Panel data are from the paper (Table 3, p. 136). The irradiance and temperature
models are not in the paper; they are standard textbook models chosen so the
fixed-vs-tracker comparison can be simulated:

- extraterrestrial normal irradiance: G_on = 1367 (1 + 0.033 cos(360 n / 365));
- clear-sky beam transmittance: Hottel (1976), with site altitude and the
  mid-latitude summer or winter climate corrections;
- clear-sky diffuse on the horizontal: Liu and Jordan, tau_d = 0.271 - 0.294 tau_b;
- plane of array: beam cos(AOI) + isotropic sky diffuse + ground reflection;
- cell temperature: NOCT model, NOCT = 45 C (typical; ZT-60 value not given);
- power: P = Pm G/1000 (1 + gamma_P (T_c - 25)), gamma_P = -0.36 %/C.

Clear sky is an upper bound: the measured test day included haze and cloud
that the model does not know about.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_D2R = np.pi / 180.0


@dataclass(frozen=True)
class PanelSpec:
    """ZT-60, Table 3 (p. 136)."""

    p_max: float = 60.0  # W
    v_oc: float = 21.61  # V
    i_sc: float = 3.70  # A
    v_mp: float = 18.01  # V
    i_mp: float = 3.36  # A
    module_efficiency: float = 0.1283
    cell_efficiency: float = 0.1730
    temp_coeff_voc: float = -0.0036  # 1/C
    temp_coeff_isc: float = 0.0006  # 1/C
    temp_coeff_pmax: float = -0.0036  # 1/C
    noct: float = 45.0  # C, assumed

    @property
    def area_m2(self) -> float:
        """Module area implied by rated power and module efficiency at 1000 W/m^2."""
        return self.p_max / (1000.0 * self.module_efficiency)


@dataclass(frozen=True)
class SkyModel:
    site_altitude_km: float = 1.2  # Tehran, assumed
    albedo: float = 0.2
    ambient_c: float = 15.0

    def climate_factors(self, day_of_year: int) -> tuple[float, float, float]:
        """Hottel corrections (r0, r1, rk): mid-latitude summer Apr-Sep, else winter."""
        summer = 91 <= day_of_year <= 273
        return (0.97, 0.99, 1.02) if summer else (1.03, 1.01, 1.00)

    def beam_transmittance(self, zenith_deg: np.ndarray, day_of_year: int) -> np.ndarray:
        a = self.site_altitude_km
        a0 = 0.4237 - 0.00821 * (6.0 - a) ** 2
        a1 = 0.5055 + 0.00595 * (6.5 - a) ** 2
        k = 0.2711 + 0.01858 * (2.5 - a) ** 2
        r0, r1, rk = self.climate_factors(day_of_year)
        cz = np.cos(_D2R * np.asarray(zenith_deg, dtype=float))
        with np.errstate(divide="ignore", over="ignore"):
            tau = r0 * a0 + r1 * a1 * np.exp(-rk * k / np.where(cz > 0, cz, np.nan))
        return np.nan_to_num(tau, nan=0.0)

    def irradiance(self, zenith_deg: np.ndarray, day_of_year: int) -> tuple[np.ndarray, np.ndarray]:
        """Beam normal and diffuse horizontal irradiance (W/m^2)."""
        g_on = 1367.0 * (1.0 + 0.033 * np.cos(_D2R * 360.0 * day_of_year / 365.0))
        tau_b = self.beam_transmittance(zenith_deg, day_of_year)
        cz = np.clip(np.cos(_D2R * np.asarray(zenith_deg, dtype=float)), 0.0, None)
        dni = g_on * tau_b * (cz > 0)
        dhi = g_on * cz * np.clip(0.271 - 0.294 * tau_b, 0.0, None)
        return dni, dhi


def plane_of_array(normal: np.ndarray, sun_vec: np.ndarray, dni: np.ndarray, dhi: np.ndarray,
                   albedo: float = 0.2) -> np.ndarray:
    """Irradiance on the panel (W/m^2): beam + isotropic sky diffuse + ground."""
    n = np.asarray(normal, dtype=float)
    s = np.asarray(sun_vec, dtype=float)
    cos_aoi = np.clip(np.sum(n * s, axis=-1), 0.0, 1.0)
    cos_tilt = n[..., 2]
    ghi = dni * np.clip(s[..., 2], 0.0, None) + dhi
    return dni * cos_aoi + dhi * (1.0 + cos_tilt) / 2.0 + albedo * ghi * (1.0 - cos_tilt) / 2.0


def panel_power(poa: np.ndarray, ambient_c: float = 15.0, spec: PanelSpec = PanelSpec()) -> np.ndarray:
    """DC power at the maximum power point (W)."""
    g = np.clip(np.asarray(poa, dtype=float), 0.0, None)
    t_cell = ambient_c + (spec.noct - 20.0) / 800.0 * g
    return spec.p_max * g / 1000.0 * (1.0 + spec.temp_coeff_pmax * (t_cell - 25.0))
