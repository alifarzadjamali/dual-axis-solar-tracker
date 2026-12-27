"""The Arduino sketch and the Python model must use the same paper constants."""

import re
from pathlib import Path

import pytest

from solar_tracker.controller import CL_GAINS, DE_GAINS
from solar_tracker.mechanics import GEAR_RATIO
from solar_tracker.solar_position import TEHRAN_LATITUDE, TEHRAN_LONGITUDE, TEHRAN_UTC_OFFSET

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
