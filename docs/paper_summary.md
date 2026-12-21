# Paper summary

Gitifar S., Mirjalili A. S., Jamali A., Pirvalizadeh S., Fakhari V.
*Experimental evaluation of the open-loop control method for a dual-axis solar tracker.*
Modares Mechanical Engineering 23(2), 127–138, 2023.
[doi:10.52547/mme.23.2.127](https://doi.org/10.52547/mme.23.2.127).
Published under CC BY-NC 4.0. The body is in Persian; this is an English summary.
Page numbers below are the journal page numbers (127–138).

## 1. Problem and contribution (pp. 127–130)

A dual-axis tracker in a **polar (declination–clock)** arrangement, built at
laboratory scale and run with an **open-loop** controller: the target angles are
computed from date, time and site, not sensed from the sun. Features claimed for
the design:

- both axes can rotate a full 360°, so the tracker works near the poles and in
  early and late hours when the sun is low and far north or south;
- self-locking drives (worm gearboxes), so wind or vibration cannot turn the
  panel and the motors draw no power while holding;
- quick assembly from bolted aluminium profile.

The two axes are named **CL** (clock axis, follows the hour angle, panel turns
about a north–south axis) and **DE** (declination axis, panel turns about an
east–west axis). Each axis has a DC gearmotor and a 1:50 worm gearbox
(Fig. 1, p. 130). A counterweight balances the panel to reduce motor torque.

## 2. Mechanical design (pp. 130–131)

| Item | Value in the paper | Page |
|---|---|---|
| Drive torque, eq. 1 | `T_d = I·α + ω·d` as printed; `I` mass moment of inertia, `d` distance of the centre of mass from the main axis | 131 |
| Structure inertia `I` | 3 kg·m² | 131 |
| Centre of mass from main axis `d` | 44 cm | 131 |
| Critical angular acceleration, eq. 2 | `α = Δω/Δt = ω/t = 7×10⁻³ rad/s²` (0 to 0.4°/s in 1 s) | 131 |
| Torque about the main axis | 45 N·m | 131 |
| Peak power, eq. 3 | `P_max = T_d·ω = 0.315 W` | 131 |
| Worm gearbox | ratio 1:50, self-locking | 131 |
| Motor input torque, eq. 4 | `T_in = T_out/(m_g·η) = 13.5/(50×0.5) = 0.54 N·m` | 131 |
| Shafts | AISI 1020 steel, safety factor 2; smallest calculated diameter 12 mm, 15 mm used | 131 |
| Bearings | 4 × UCP202, reliability 99%, application factor 1.2, life 30,000 h; 12 mm bore would suffice, 15 mm chosen to match the shafts | 131 |
| Structure | 6063 aluminium profile, 30×30 mm, OBC standard connectors | 131 |
| Motor | rated speed 3.5 rpm, rated torque 7.5 N·m | 131 |

Notes on reading the printed equations:

- Eq. 1 is printed as `Iα + ωd`. The text defines ω as angular velocity, but
  the second term must be a moment (weight × distance) for the units to work.
  With `I·α = 3 × 0.007 = 0.021 N·m`, almost all of the 45 N·m is the weight
  moment, which implies a supported weight of about 45/0.44 ≈ 102 N.
- Eq. 3: `45 N·m × 0.4°/s = 45 × 0.00698 rad/s = 0.314 W`, which rounds to the
  printed 0.315 W.
- Eq. 4 uses `T_out = 13.5 N·m`, not the 45 N·m from eq. 1; the paper gives no
  link between the two values. With 45 N·m the input torque would be
  45/(50×0.5) = 1.8 N·m, still below the 7.5 N·m motor rating. The code
  reproduces both, and the published 0.54 N·m is kept as published.
- The secondary (DE) axis torque is described as small because the centre of
  mass of the parts it carries lies almost on its axis.

## 3. Components (Table 1, p. 132; Figs. 6–8 and Tables 3–4, pp. 136–138)

**Table 1. Specifications of the prototype (p. 132)**

| Group | Parameter | Value |
|---|---|---|
| PV panel ZT-60 | Rated power (Pm) | 60 W |
| | Voltage at max power (Vmp) | 18.01 V |
| | Current at max power (Imp) | 3.36 A |
| DC motor | Inertia (J) | 0.01 (printed unit kg·m²/s²) |
| | Speed | 5.7 rpm (the datasheet in Fig. 6 lists this as no-load speed) |
| | Current | < 0.5 A (datasheet: no-load current) |
| | Voltage | 13.5 V |
| | Max torque | 7.5 N·m |
| Gearbox | Ratio | 1:50 |
| Structure (profile) | Section | 30 mm × 30 mm |
| | Weight per metre | 790 g |
| | Area | 3.1 cm² |
| | Inertia of structure | 3 kg·m² |
| | Material | Aluminium 6063 |
| Control | Board | Arduino Mega, ATmega2560 |
| | Real-time clock | DS1307 RTC board |
| | Motor driver | L298N |

**Fig. 6, DC gearmotor datasheet (p. 137)**, series 1.61.068.5xx: operating
voltage 13.5 V (range 9–18 V), no-load speed 5.7 min⁻¹, no-load current < 0.5 A,
max continuous torque 7.5 N·m, rated speed 3.5 min⁻¹, rated current < 1.0 A,
travel range 140°, ambient −40 to +95 °C. Its speed–torque chart runs to about
20 N·m.

**Fig. 7, worm gearbox (p. 137)**, Sahand W/30/63B14/50/11: ratio 50, brass
alloy gear, alloy steel worm, aluminium housing, size 30, input shaft 11 mm,
output shaft 14 mm.

**Fig. 8, profile (p. 138)**, OBC-30 30 L: AL-6063 anodised, area 3.16 cm²,
0.85 kg/m, Ix = Iy = 2.95 cm⁴, Wx = Wy = 1.97 cm³, length 6000 mm.

**Table 3 (appendix, p. 136), ZT-60 PV module**

| Parameter | Value |
|---|---|
| Nominal power (Pm) | 60 W |
| Open-circuit voltage (Voc) | 21.61 V |
| Short-circuit current (Isc) | 3.70 A |
| Voltage at max power (Vmp) | 18.01 V |
| Current at max power (Imp) | 3.36 A |
| Module efficiency | 12.83% |
| Cell efficiency | 17.30% |
| System voltage | 1000 V |
| Temp. coefficient Voc | −0.36 %/°C |
| Temp. coefficient Isc | 0.06 %/°C |
| Temp. coefficient Pm | −0.36 %/°C |
| Operating temperature | −40 to +85 °C |

**Table 4 (appendix, p. 136), controller board:** ATmega2560, 5 V operating,
7–12 V input, 54 digital I/O (15 PWM), 16 analog inputs, 256 KB flash, 8 KB
SRAM, 4 KB EEPROM, 16 MHz clock.

## 4. Solar geometry (pp. 132–133)

The lab code uses the NOAA algorithm (ref. 30). The paper gives the simplified
equations:

| Eq. | Expression | Meaning |
|---|---|---|
| 5 | `δ = 23.5·sin(360(284 + N_d)/365)` | declination, `N_d` day of year |
| 6 | `ω = 15(12 − h)` | hour angle, `h` solar time in hours |
| 7 | `α_A = asin(sin δ sin θ + cos δ cos ω cos θ)` | altitude, `θ` latitude |
| 8 | `γ = asin(−cos δ sin ω / cos α_A)` | azimuth |
| 9 | `cos θ_z = cos δ cos ω cos θ + sin δ sin θ` | zenith angle |
| 10 | `n_xyz = (sin γ cos α_A, cos γ cos α_A, sin α_A)` | sun direction |
| 11 | `n_xyz = (sin θ_CL, sin θ_DE cos θ_CL, cos θ_CL cos θ_DE)` | panel normal from the axis angles |
| 12 | `tan θ_DE = cos γ cot α_A`, `sin θ_CL = sin γ cos α_A` | exact axis angles |
| 13a | `θ'_CL = ω` | simplified: CL turns at a constant 15°/h |
| 13b | `θ'_DE = 90° − α_A^noon` | simplified: DE set once a day at solar noon |

The test site is Tehran, longitude 51.4° and latitude 35.8° (p. 133).

Notes:

- Eq. 8 uses `asin`, so it returns azimuths only in −90°…90°. It is valid
  while the sun is on the equator side of the east–west line; on summer
  mornings and evenings it is not. The code keeps eq. 8 as printed and uses
  `atan2` in the vector form.
- With eq. 8, `γ` is negative in the morning, so the first component of eq. 10
  is negative when the sun is in the east. Eq. 13a gives a positive `θ_CL` in
  the morning. The two equations therefore measure CL with opposite signs; the
  code applies eq. 13a as `θ_CL = −ω` in the eq. 11 frame and documents it.

## 5. Control (pp. 133–134)

- **Flowchart (Fig. 3, p. 133).** Inputs: latitude θ, longitude φ, UTC offset,
  start time T1, end time T2 and tracking period Ts. Home both axes to the
  reference; read the RTC; if the time is between T1 and T2, compute the DE
  angle and move DE, then move CL to its target, reading the encoder until each
  axis reaches its target; every Ts, read the RTC and move CL again; after T2,
  return both axes to the reference position.
- **Block diagram (Fig. 4, p. 134).** Time, longitude, latitude and date feed
  the azimuth/altitude and CL/DE angle calculation; each axis has its own
  closed loop: PI controller → driver and motor → gearbox → axis angle, with
  the angle fed back.
- **Gains (p. 133).** CL: Kp = 10, Ki = 1. DE: Kp = 10, Ki = 2.
- **Simplification (p. 133).** DE is adjusted once a day, at solar noon, to cut
  motor energy. The paper reports that the pointing error of this simplified
  algorithm, against adjusting DE at every instant, is about **0.25°**
  (p. 135).

## 6. Experiment and results (pp. 134–135)

- The fixed panel was set so that it faced the sun at solar noon. The tracker
  ran the open-loop algorithm. Both panels ran from about 09:00 to 15:30;
  voltage and current were logged and the power computed (Fig. 5, p. 134).
- Stated assumptions: DE adjusted once a day, uniform irradiance in time and
  space, sampling much faster than the inverter frequency, no effect of dust
  or particles (panels clean). Wind, vibration and panel temperature were not
  considered because the tests were not run in summer.
- Fig. 5: the fixed panel peaks at about 33–35 W between 12:00 and 13:00 and falls to about
  15 W by 15:30; the tracker stays at about 27–31 W for the whole test.
- Energy is the area under the power curves, computed in MATLAB.

**Table 2. Net and generated energy, fixed panel and polar tracker (p. 134)**

| # | Test | Generated energy (J) | Motor energy (J) | Net energy (J) |
|---|---|---|---|---|
| 1 | Fixed panel | 253,577.16 | – | 253,577.16 |
| 2 | Dual-axis polar tracker, open loop | 383,436.72 | 12,000 | 371,436.72 |

Text on p. 134: fixed panel 75 Wh, tracker 115 Wh, both motors about 3 Wh,
tracker net 110 Wh, "about 49% (exactly 48.83%)" more net energy than the
fixed panel. Conclusion (p. 135): 49% more than the fixed panel, compared with
45% reported for the Jamroen et al. tracker (ref. 26).

### Recomputed from Table 2

`src/solar_tracker/reported.py` computes these from the published values:

| Quantity | Value |
|---|---|
| Fixed panel | 253,577.16 J = 70.44 Wh |
| Tracker generated | 383,436.72 J = 106.51 Wh |
| Motors | 12,000 J = 3.33 Wh |
| Tracker net | 371,436.72 J = 103.18 Wh |
| Net gain over fixed, from Table 2 | 46.48% |
| Gross gain over fixed, from Table 2 | 51.21% |
| Net gain from the rounded Wh in the text (110/75) | 46.67% |
| Paper's stated net gain | 48.83% (about 49%) |

The stated 48.83% does not follow from Table 2 or from the rounded Wh values in
the text; it lies between the net (46.48%) and gross (51.21%) gains computed
from the table. The paper does not show the calculation, so the source of the
difference cannot be determined from the text. Both figures are reported here
and the published numbers are left unchanged.

## 7. Funding

Supported by the Niroo Research Institute (project 96/51313/07), p. 135.
