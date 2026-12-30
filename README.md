# Dual-axis solar tracker

[![Checks](https://github.com/alifarzadjamali/dual-axis-solar-tracker/actions/workflows/checks.yml/badge.svg)](https://github.com/alifarzadjamali/dual-axis-solar-tracker/actions/workflows/checks.yml)

During my MSc at Shahid Beheshti University, I worked on a solar tracker that followed the sun using a clock. Our team built the prototype between 2016 and 2019. Years later I reconstructed it in Python to answer a question we hadn't tested in the lab: how often does the panel actually need to move?

![Tracker control diagram showing the clock, controller and two motor drives](docs/figures/block_diagram.png)

One motor follows the sun across the sky. The other adjusts for its seasonal position once a day. A self-locking gearbox holds the panel in place between moves.

## What we measured in the lab

During a test in Tehran from about 09:00 to 15:30, the fixed panel produced **70.44 Wh**. The tracker delivered **103.18 Wh** after accounting for the energy its motors used. That gives a **46.48% net gain** from Table 2. Our paper reports 48.83% and doesn't show how that percentage was calculated. The paper is in Persian, so I've included an English summary with the original tables. [Published paper](https://doi.org/10.52547/mme.23.2.127) · [English summary](docs/paper_summary.md)

## How often should the motors move?

I compared seven control strategies using a year of hourly weather data for Tehran. In one run I let the controller correct the panel's position every minute. In another I made it wait until the panel was a full degree off target.

| Simulated strategy | Motor moves per day | Net energy over the year |
| --- | ---: | ---: |
| Follow the exact angles throughout the day | 1,197 | 130.96 kWh |
| Wait for a 1° difference before moving | 168 | 130.95 kWh |

Waiting cut motor starts by **86%** for a difference of just **0.01 kWh** over the simulated year. If I had the prototype back in the lab, this is the comparison I'd run first. [Results for all seven strategies](results/annual_strategies.json)

## Geometry, control and simulation

I calculated the sun's position from the site and time, then converted it into a target angle for each axis. A PI controller used encoder readings to move each motor to its target. In Python I could give every strategy the same weather and count motor starts, panel output, and the energy consumed by the motors and controller. The [engineering notes](docs/engineering-notes.md) cover the equations, drive sizing, control response and assumptions.

## Run the annual comparison

With [uv](https://docs.astral.sh/uv/) installed, run these commands from the repository root. The Tehran weather data is included.

```bash
uv sync
uv run python scripts/run_annual.py
```

Open [annual_strategies.json](results/annual_strategies.json) after the run to compare net energy and motor starts across all seven strategies.

## What I'd still want to measure

The lab test covered part of one day. We don't have enough detail about shading, weather or electrical load to recreate that day's gain. The annual model uses one year of hourly weather, which smooths over short gusts and passing clouds. I'd want motor starts and controller power logged on the physical tracker before drawing conclusions about wear or annual savings. The [Arduino sketch](firmware/tracker/tracker.ino) was reconstructed from the paper and hasn't been run on the original prototype.
