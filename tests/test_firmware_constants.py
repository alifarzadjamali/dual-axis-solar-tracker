"""The Arduino sketch and the Python model must use the same paper constants."""

import math
import re
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from solar_tracker.controller import CL_GAINS, DE_GAINS
from solar_tracker.mechanics import GEAR_RATIO
from solar_tracker.solar_position import (
    TEHRAN_LATITUDE,
    TEHRAN_LONGITUDE,
    TEHRAN_UTC_OFFSET,
    sun_noaa,
    sun_vector,
)

SKETCH = (Path(__file__).parents[1] / "firmware" / "tracker" / "tracker.ino").read_text()


def const(name: str) -> float:
    m = re.search(rf"\b{name}\s*=\s*([-0-9.]+)", SKETCH)
    assert m, name
    return float(m.group(1))


@pytest.mark.parametrize(
    "name, value",
    [
        ("LATITUDE", TEHRAN_LATITUDE),
        ("LONGITUDE", TEHRAN_LONGITUDE),
        ("UTC_OFFSET", TEHRAN_UTC_OFFSET),
        ("GEAR_RATIO", GEAR_RATIO),
        ("T1_HOUR", 9.0),
        ("T2_HOUR", 15.5),
    ],
)
def test_constant_matches_model(name, value):
    assert const(name) == value


def test_pi_gains_match_paper():
    cl = re.search(r'Axis CL = \{[^}]*?([0-9.]+), ([0-9.]+), 0, 0\.0\}', SKETCH)
    de = re.search(r'Axis DE = \{[^}]*?([0-9.]+), ([0-9.]+), 0, 0\.0\}', SKETCH)
    assert (float(cl.group(1)), float(cl.group(2))) == CL_GAINS
    assert (float(de.group(1)), float(de.group(2))) == DE_GAINS


def test_sketch_is_marked_as_reconstruction():
    assert "not the original laboratory code" in SKETCH


def test_every_move_and_homing_result_is_checked():
    """A failed move or homing must reach the FAULT state, so no call may drop its result."""
    calls = re.findall(r"^[ \t]*(?:moveTo|home)\(.*\);", SKETCH, flags=re.M)
    assert calls == []
    assert SKETCH.count("FAULT;") >= 4


def test_paper_law_is_the_default_mode():
    assert re.search(r"EXACT_TRACKING = false;", SKETCH)
    assert 0.0 < const("DEAD_BAND_DEG") <= 1.0


def test_exact_mode_vector_matches_model():
    """Evaluate the sketch's sun-vector expressions and compare with the Python model."""
    body = SKETCH[SKETCH.index("void exactAngles"):]
    day = datetime(2023, 6, 21)
    for hour in (7.0, 9.0, 12.0, 15.5, 18.0):
        sun = sun_noaa(day + timedelta(hours=hour), TEHRAN_LATITUDE, TEHRAN_LONGITUDE, TEHRAN_UTC_OFFSET)
        names = {
            "d": math.radians(sun.declination), "w": math.radians(sun.hour_angle),
            "lat": math.radians(TEHRAN_LATITUDE), "sin": math.sin, "cos": math.cos,
        }
        vec = [eval(re.search(rf"float {axis} = (.+);", body).group(1), names) for axis in "xyz"]
        assert vec == pytest.approx(list(sun_vector(sun)), abs=1e-9)
