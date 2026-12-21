import pytest

from solar_tracker.reported import TABLE2, TEXT, gain_pct, recompute, table2_is_consistent


def test_table2_values_are_as_published():
    assert TABLE2.fixed_generated_j == 253_577.16
    assert TABLE2.tracker_generated_j == 383_436.72
    assert TABLE2.tracker_motor_j == 12_000.0
    assert TABLE2.tracker_net_j == 371_436.72


def test_table2_net_is_generated_minus_motor():
    assert table2_is_consistent()


def test_recomputed_gains():
    r = recompute()
    assert r["net_gain_pct_from_table2"] == pytest.approx(46.48, abs=0.01)
    assert r["gross_gain_pct_from_table2"] == pytest.approx(51.21, abs=0.01)
    assert r["net_gain_pct_from_text_wh"] == pytest.approx(46.67, abs=0.01)


def test_stated_gain_lies_between_net_and_gross():
    r = recompute()
    assert r["net_gain_pct_from_table2"] < TEXT.stated_net_gain_pct < r["gross_gain_pct_from_table2"]


def test_energy_in_wh():
    r = recompute()
    assert r["fixed_wh"] == pytest.approx(70.44, abs=0.01)
    assert r["tracker_generated_wh"] == pytest.approx(106.51, abs=0.01)
    assert r["motor_wh"] == pytest.approx(3.33, abs=0.01)
    assert r["tracker_net_wh"] == pytest.approx(103.18, abs=0.01)


def test_motor_energy_as_mean_power_over_test():
    assert recompute()["motor_mean_power_w"] == pytest.approx(0.513, abs=0.001)


def test_gain_pct():
    assert gain_pct(150.0, 100.0) == pytest.approx(50.0)
