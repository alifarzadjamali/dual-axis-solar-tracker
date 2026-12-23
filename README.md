# dual-axis-solar-tracker

[![Checks](https://github.com/alifarzadjamali/dual-axis-solar-tracker/actions/workflows/checks.yml/badge.svg)](https://github.com/alifarzadjamali/dual-axis-solar-tracker/actions/workflows/checks.yml)

Python reconstruction of an open-loop dual-axis **polar** solar tracker: solar
geometry, CL/DE axis kinematics, drive sizing, a self-locking worm-gear drive
model, PI position control with encoder feedback, a full-day simulation and the
energy comparison with a fixed panel.

Laboratory prototype built at Shahid Beheshti University (MSc research,
2016–2019), published in 2023. This repository reconstructs the published method
in Python for study and simulation. The original laboratory code and CAD files
are not included.

> Gitifar S., Mirjalili A. S., Jamali A., Pirvalizadeh S., Fakhari V.
> *Experimental evaluation of the open-loop control method for a dual-axis solar tracker.*
> Modares Mechanical Engineering 23(2), 127–138, 2023.
> [doi:10.52547/mme.23.2.127](https://doi.org/10.52547/mme.23.2.127) (CC BY-NC 4.0)

The paper is in Persian. [`docs/paper_summary.md`](docs/paper_summary.md) is an
English summary with every table transcribed and page references.

## What it shows

- **Solar geometry and kinematics:** the paper's equations checked against the NOAA algorithm and pvlib, with exact and simplified axis laws.
- **Mechanical design checks:** drive torque and power, shaft stress and worm self-locking, recomputed next to the published values.
- **Control:** a PI loop with anti-windup and encoder quantisation on a gearmotor model, plus an Arduino sketch that CI compiles.
- **Energy:** a clear-sky fixed-versus-tracker comparison, kept separate from the published measurements.

## What the tracker does

Two axes, both able to turn 360°:

- **CL (clock)**: the panel turns about a north–south axis and follows the
  hour angle at a constant 15°/h.
- **DE (declination)**: the panel turns about an east–west axis. It is set
  **once a day** to `90° − noon altitude`, so this motor runs only at the start
  and end of the day.

Each axis has a 13.5 V DC gearmotor and a 1:50 worm gearbox. The worm gearbox
self-locks, so the panel holds against wind with the motors off. An Arduino Mega
computes the sun position from a DS1307 real-time clock (open loop, no sun
sensor), and a PI loop per axis drives an L298N H-bridge to the target angle with
encoder feedback.

![Control structure](docs/figures/block_diagram.png)

## Repository map

| Path | Content | Paper |
|---|---|---|
| `src/solar_tracker/solar_position.py` | eqs. 5–9 and the NOAA algorithm, compared | pp. 132–133 |
| `src/solar_tracker/kinematics.py` | panel normal (eq. 11), exact axis angles (eq. 12), simplified law (eq. 13) | p. 133 |
| `src/solar_tracker/mechanics.py` | drive sizing (eqs. 1–4), static shaft check, worm self-locking | p. 131 |
| `src/solar_tracker/motor.py` | gearmotor fitted to the Fig. 6 datasheet, worm gearbox without back-drive | pp. 131, 137 |
| `src/solar_tracker/controller.py` | discrete PI with anti-windup, encoder quantisation | pp. 133–134 |
| `src/solar_tracker/simulation.py` | day sequence of the Fig. 3 flowchart: start, daily DE, CL every Ts, return | p. 133 |
| `src/solar_tracker/pv.py`, `energy.py` | ZT-60 panel under clear sky, fixed vs tracker energy | pp. 134, 136 |
| `src/solar_tracker/reported.py` | Table 2 as published, with recomputed ratios | p. 134 |
| `firmware/tracker/tracker.ino` | Arduino sketch reconstructing the flowchart (compiled in CI) | Fig. 3 |
| `scripts/run_simulation.py` | writes `results/*.json` and `docs/figures/*.png` | |

## Quick start

```bash
uv sync
uv run pytest                         # 91 tests
uv run python scripts/run_simulation.py
```

Every simulated number below comes from `results/simulation.json`,
`results/annual_sweep.json` and `results/published.json`, written by the script
above on 21 December 2026.

## Published experimental results

From the paper (Table 2, p. 134), Tehran, about 09:00–15:30. Measured on the
prototype; not produced by this code.

| Test | Generated (J) | Motors (J) | Net (J) | Net (Wh) |
|---|---|---|---|---|
| Fixed panel | 253,577.16 | – | 253,577.16 | 70.44 |
| Dual-axis polar tracker, open loop | 383,436.72 | 12,000 | 371,436.72 | 103.18 |

| Gain over the fixed panel | Value |
|---|---|
| Stated in the paper (net) | **48.83%** (about 49%) |
| Recomputed from Table 2, net | 46.48% |
| Recomputed from Table 2, gross (before motor energy) | 51.21% |
| Recomputed from the rounded text values (110 Wh / 75 Wh) | 46.67% |

The stated 48.83% lies between the net and gross ratios computed from Table 2.
The paper does not show the calculation, so the source of the difference is not
known; both figures are given and the published values are unchanged.

## Simulation results

Clear-sky model, Tehran (35.8° N, 51.4° E, UTC+3:30), 09:00–15:30 local time,
CL moved every Ts = 60 s. These are simulations, not measurements.

### Drive sizing (eqs. 1–4)

| Quantity | Paper | Recomputed |
|---|---|---|
| Critical acceleration, eq. 2 | 7×10⁻³ rad/s² | 6.98×10⁻³ rad/s² |
| Inertia term `I·α` | – | 0.021 N·m |
| Main-axis torque, eq. 1 | 45 N·m | 45 N·m (weight moment 44.98 N·m, about 102 N at 0.44 m) |
| Peak power, eq. 3 | 0.315 W | 0.314 W |
| Motor input torque, eq. 4 (`T_out` = 13.5 N·m) | 0.54 N·m | 0.54 N·m |
| Motor input torque with `T_out` = 45 N·m | – | 1.8 N·m (rated 7.5 N·m, margin 4.2×) |
| Axis speed, 3.5 rpm through 1:50 | 0.4°/s needed | 0.42°/s |

The weight moment dominates: the inertia term is 0.05% of the 45 N·m. Two
further checks with textbook values (not from the paper): a static
distortion-energy shaft check with AISI 1020 (S_y = 210 MPa, safety factor 2)
gives 10.4 mm under the eq. 4 torque alone, so the paper's 12 mm minimum implies
about 13.4 N·m of bending as well; and a single-start worm with a 3° lead angle
and μ = 0.05 gives a forward efficiency of 0.495, matching the paper's η = 0.5,
with a back-drive efficiency below zero (self-locking).

### Pointing accuracy of the simplified law

![Pointing error](docs/figures/pointing_error.png)

| Day | Max pointing error, DE once a day (eq. 13) | Max error, both axes every Ts (eq. 12) |
|---|---|---|
| 21 March | 0.11° | 0.04° |
| 21 June | 9.20° | 0.04° |
| 23 September | 0.08° | 0.04° |
| 21 December | 9.50° | 0.04° |

The paper reports about 0.25° for the simplified algorithm (p. 135). The model
agrees near the equinoxes. Away from them the error grows with the declination
and reaches about 9.7° at the end of the test window near the solstices (annual
sweep). Because power falls with the cosine of the error, the energy cost is
small: on 21 December the simplified law collects 316.90 Wh against 317.59 Wh
with exact tracking (0.2%).

### PI axis control

![PI step response](docs/figures/step_response.png)

Paper gains (CL Kp = 10, Ki = 1; DE Kp = 10, Ki = 2), error in degrees at the
encoder shaft, output in volts. With an assumed 360-count encoder on the
gearmotor shaft, one count is 0.02° at the axis. A 0.25° step takes 0.34 s and a
5° step 7.34 s, both ending within one count with no overshoot. The output stays
saturated until the last count, so CL and DE respond identically: with a 1:50
worm and a high proportional gain, the loop behaves almost as a
move-until-reached controller, which is what the flowchart describes.

### Energy, fixed panel vs tracker (clear sky)

![Simulated power](docs/figures/power_simulated.png)

| Day | Fixed (Wh) | Tracker generated (Wh) | Motors (Wh) | Tracker net (Wh) | Net gain |
|---|---|---|---|---|---|
| 21 March | 331.24 | 366.89 | 0.765 | 366.12 | 10.53% |
| 21 June | 331.39 | 361.17 | 0.638 | 360.53 | 8.79% |
| 23 September | 318.56 | 353.25 | 0.766 | 352.48 | 10.65% |
| 21 December | 292.64 | 316.90 | 0.894 | 316.01 | 7.99% |

Over a weekly sweep of the year the clear-sky net gain stays between 7.98% and
10.74%, and the simulated motor energy between 0.64 and 0.89 Wh per day.

![Annual sweep](docs/figures/annual.png)

### Why the simulated and published gains differ

The clear-sky gain (8–11%) is much lower than the measured gain (46–51%). The
model contains only geometry, a clear-sky irradiance model and the panel's
temperature coefficient. Under those conditions a fixed panel facing the noon
sun is never more than about 50° off the sun in this window, so it keeps most of
its output. The measured fixed panel behaved differently: in Fig. 5 its power
starts near 0 W at 09:00 and rises to its peak only around 12:30, and its mean
power over the test was 10.8 W, against about 50 W in the clear-sky model.
Conditions on the test day that the model does not include, such as haze,
cloud, morning shading, panel temperature and the electrical load, can account
for this, but the paper does not report them and the model cannot tell them
apart. The same applies to motor energy: the paper's 12,000 J equals a constant
0.51 W over the 6.5 h test, while the simulated motor drives use 2.3–3.4 kJ per
day; the paper does not say what the measurement included.

The simulation is therefore not a check on the published result. It shows what
the geometry and the drive alone predict.

## Limitations

- Clear-sky simulation only: no weather, shading, soiling or electrical load, so the model cannot reproduce the measured gain.
- The motor, encoder and gain units are partly assumed (see the next table) and were not identified from the prototype.
- The once-a-day declination law points up to about 9.7° off near the solstices.
- The Arduino sketch is reconstructed from the published flowchart. It compiles but has not run on the original hardware.

## Assumptions not in the paper

| Item | Value used | Why |
|---|---|---|
| Gain units | error in degrees at the encoder shaft, output in volts | the paper gives no units |
| Encoder | 360 counts/rev on the gearmotor output | resolution not given |
| Tracking period Ts | 60 s | not given |
| Gravity load on CL | 45 N·m × sin(CL angle), no counterweight | worst case of eq. 1 |
| Sky | Hottel clear-sky beam, Liu–Jordan diffuse, site altitude 1.2 km, albedo 0.2 | no weather data published |
| Cell temperature | NOCT 45 °C, ambient 15 °C | ZT-60 NOCT not given |
| Reference position | CL = 0, DE = 0 (panel horizontal) | not defined numerically |

## Sign convention

Eq. 8 makes the azimuth negative in the morning, so the first component of the
sun vector (eq. 10) is negative when the sun is in the east. Eq. 13a gives a
positive CL angle in the morning. The code uses `θ_CL = −ω` in the eq. 11 frame
so that both describe the same physical motion. Eq. 8 is also kept exactly as
printed, with a test showing where its arcsine saturates (sun north of the
east–west line on summer mornings); the vector form uses `atan2` instead.

## Planned

Reserved for material from the original project:

- SolidWorks CAD files and FEA screenshots
- Photos and video of the physical prototype
- Simulink model of the control loops
- Logged experimental data, if found
- Hybrid closed-loop sensing (LDR or camera) extension

## Credits and licence

Co-authors of the paper: S. Gitifar, A. S. Mirjalili, A. Jamali, S. Pirvalizadeh
and V. Fakhari (Faculty of Mechanical and Energy Engineering, Shahid Beheshti
University). The research was supported by the Niroo Research Institute. Cite the
paper, not this repository, for the method and the experimental results
([`CITATION.cff`](CITATION.cff)).

Code: MIT. The paper is CC BY-NC 4.0; all figures here are newly generated from
the code, and the block diagram is redrawn after the paper's Fig. 4.
