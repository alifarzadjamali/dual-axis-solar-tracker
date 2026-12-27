import numpy as np
import pytest

from solar_tracker.policies import CloudRule, Hysteresis


def test_high_signal_rule_uses_both_thresholds():
    rule = Hysteresis(enter=8.0, leave=6.0)
    signal = np.array([5.0, 7.0, 8.0, 7.0, 6.5, 6.0, 7.0])
    assert rule.apply(signal).tolist() == [False, False, True, True, True, False, False]


def test_low_signal_rule():
    rule = Hysteresis(enter=0.3, leave=0.4)
    signal = np.array([0.9, 0.35, 0.2, 0.35, 0.45, 0.35])
    assert rule.apply(signal).tolist() == [False, False, True, True, False, False]


def test_dwell_blocks_chatter():
    signal = np.tile([0.0, 1.0], 30)
    quick = Hysteresis(0.8, 0.2).apply(signal)
    slow = Hysteresis(0.8, 0.2, min_dwell=10).apply(signal)
    assert np.count_nonzero(np.diff(quick.astype(int))) > 50
    changes = np.flatnonzero(np.diff(slow.astype(int)))
    assert np.diff(changes).min() >= 10


def test_missing_reading_keeps_the_state():
    rule = Hysteresis(enter=0.3, leave=0.4)
    assert rule.apply(np.array([0.2, np.nan, np.nan, 0.5])).tolist() == [True, True, True, False]


def test_cloud_rule_dwell_is_in_minutes():
    index = np.array([0.1] + [0.9] * 60)
    assert CloudRule(dwell_min=30.0).active(index, step_min=1).sum() == 30
    assert CloudRule(dwell_min=30.0).active(index, step_min=5).sum() == 6


def test_invalid_rules_rejected():
    with pytest.raises(ValueError):
        Hysteresis(1.0, 1.0)
    with pytest.raises(ValueError):
        Hysteresis(1.0, 0.5, min_dwell=0)
