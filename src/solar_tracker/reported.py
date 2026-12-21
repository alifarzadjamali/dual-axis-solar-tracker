"""Published experimental results (Table 2 and text, p. 134), kept as printed.

Nothing here is simulated. The ratios are recomputed from the published values so
the stated percentage can be checked; the published values are not changed.
"""

from __future__ import annotations

from dataclasses import dataclass

J_PER_WH = 3600.0
TEST_HOURS = 6.5  # about 09:00 to 15:30, p. 134


@dataclass(frozen=True)
class Table2:
    fixed_generated_j: float = 253_577.16
    tracker_generated_j: float = 383_436.72
    tracker_motor_j: float = 12_000.0
    tracker_net_j: float = 371_436.72


@dataclass(frozen=True)
class TextValues:
    """Rounded values in the text of p. 134."""

    fixed_wh: float = 75.0
    tracker_wh: float = 115.0
    motor_wh: float = 3.0
    tracker_net_wh: float = 110.0
    stated_net_gain_pct: float = 48.83
    stated_net_gain_rounded_pct: float = 49.0


TABLE2 = Table2()
TEXT = TextValues()


def gain_pct(new: float, base: float) -> float:
    return 100.0 * (new / base - 1.0)


def table2_is_consistent(t: Table2 = TABLE2) -> bool:
    """Net energy equals generated minus motor energy, to the printed precision."""
    return abs(t.tracker_generated_j - t.tracker_motor_j - t.tracker_net_j) < 0.01


def recompute(t: Table2 = TABLE2, text: TextValues = TEXT) -> dict:
    return {
        "fixed_wh": t.fixed_generated_j / J_PER_WH,
        "tracker_generated_wh": t.tracker_generated_j / J_PER_WH,
        "motor_wh": t.tracker_motor_j / J_PER_WH,
        "tracker_net_wh": t.tracker_net_j / J_PER_WH,
        "net_gain_pct_from_table2": gain_pct(t.tracker_net_j, t.fixed_generated_j),
        "gross_gain_pct_from_table2": gain_pct(t.tracker_generated_j, t.fixed_generated_j),
        "net_gain_pct_from_text_wh": gain_pct(text.tracker_net_wh, text.fixed_wh),
        "stated_net_gain_pct": text.stated_net_gain_pct,
        "motor_share_of_generated_pct": 100.0 * t.tracker_motor_j / t.tracker_generated_j,
        "motor_mean_power_w": t.tracker_motor_j / (TEST_HOURS * 3600.0),
        "fixed_mean_power_w": t.fixed_generated_j / (TEST_HOURS * 3600.0),
        "tracker_mean_power_w": t.tracker_generated_j / (TEST_HOURS * 3600.0),
    }
