# Hardware

Bill of materials of the laboratory prototype, from Table 1 (p. 132), Section 3
(pp. 130–131) and the appendix figures and tables (pp. 136–138) of the paper.
Quantities are given only where the paper states them.

## Structure and mechanics

| Part | Specification | Source |
|---|---|---|
| Frame profile | OBC-30 30 L, aluminium 6063 anodised, 30×30 mm, 3.16 cm², 0.85 kg/m, Ix = Iy = 2.95 cm⁴, Wx = Wy = 1.97 cm³, standard length 6000 mm | Fig. 8, p. 138 |
| Frame profile (Table 1 values) | 30×30 mm, 790 g/m, 3.1 cm² | Table 1, p. 132 |
| Connectors | OBC standard profile connectors | p. 131 |
| Support columns | 45° inclined profiles against buckling of the main column | p. 130 |
| Shafts | AISI 1020 steel, safety factor 2, 15 mm (12 mm minimum by calculation) | p. 131 |
| Bearings | 4 × UCP202 pillow blocks, 99% reliability, application factor 1.2, 30,000 h life | p. 131 |
| Counterweight | balances the panel to reduce motor torque | p. 130 |
| Structure inertia | 3 kg·m² | Table 1, p. 132 |

## Drives (one per axis)

| Part | Specification | Source |
|---|---|---|
| DC gearmotor | series 1.61.068.5xx: 13.5 V (9–18 V), no-load 5.7 min⁻¹ at < 0.5 A, rated 3.5 min⁻¹ at < 1.0 A, max continuous torque 7.5 N·m, −40 to +95 °C | Fig. 6, p. 137 |
| Motor inertia | 0.01 (unit printed as kg·m²/s²) | Table 1, p. 132 |
| Worm gearbox | Sahand W/30/63B14/50/11: ratio 50, brass-alloy gear, alloy-steel worm, aluminium housing, size 30, input shaft 11 mm, output shaft 14 mm | Fig. 7, p. 137 |
| Gearbox efficiency used in sizing | 0.5 | eq. 4, p. 131 |
| Encoder | incremental, on each motor (resolution not stated) | Fig. 4, p. 134 |

## Electronics

| Part | Specification | Source |
|---|---|---|
| Controller | Arduino Mega 2560 (ATmega2560, 16 MHz, 256 KB flash, 8 KB SRAM, 4 KB EEPROM, 54 digital I/O, 15 PWM, 16 analog in, 5 V logic, 7–12 V input) | Table 4, p. 136 |
| Real-time clock | DS1307 RTC board | Table 1, p. 132 |
| Motor driver | L298N dual H-bridge | Table 1, p. 132 |

## Panel

| Part | Specification | Source |
|---|---|---|
| PV module | ZT-60: 60 W, Voc 21.61 V, Isc 3.70 A, Vmp 18.01 V, Imp 3.36 A, module efficiency 12.83%, cell efficiency 17.30%, system voltage 1000 V, temperature coefficients Voc −0.36 %/°C, Isc +0.06 %/°C, Pm −0.36 %/°C, −40 to +85 °C | Table 3, p. 136 |

## Wiring used by the reconstructed sketch

The paper does not give pin assignments. `firmware/tracker/tracker.ino` uses:

| Signal | CL axis | DE axis |
|---|---|---|
| L298N enable (PWM) | D5 | D6 |
| L298N direction | D22, D23 | D24, D25 |
| Encoder A (interrupt) | D2 | D3 |
| Encoder B | D4 | D26 |
| Home switch (to GND) | D30 | D31 |
| DS1307 | SDA D20, SCL D21 | |
