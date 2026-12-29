"""Tests that check the maths against hand calculations."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from pumplab import Assumptions, energy, maintenance, profile  # noqa: E402


def test_break_even_probability_is_cost_ratio():
    assert maintenance.break_even_probability(2000, 20000) == pytest.approx(0.10)


def test_reliability_at_characteristic_life_is_37_percent():
    assert float(maintenance.reliability(6000, 2.5, 6000)) == pytest.approx(np.exp(-1))


def test_mean_life_of_exponential_equals_scale():
    assert maintenance.mean_life(1.0, 5000) == pytest.approx(5000)


def test_cost_rate_converges_to_run_to_failure_for_long_intervals():
    long = maintenance.cost_rate(1e6, 2000, 20000, 2.5, 6000)
    assert float(long) == pytest.approx(maintenance.run_to_failure_rate(20000, 2.5, 6000), rel=1e-3)


def test_optimal_interval_beats_both_extremes():
    t = maintenance.optimal_interval(2000, 20000, 2.5, 6000)
    best = float(maintenance.cost_rate(t, 2000, 20000, 2.5, 6000))
    assert best < float(maintenance.cost_rate(t * 0.5, 2000, 20000, 2.5, 6000))
    assert best < float(maintenance.cost_rate(t * 1.5, 2000, 20000, 2.5, 6000))
    assert best < maintenance.run_to_failure_rate(20000, 2.5, 6000)


def test_no_optimal_interval_when_pump_does_not_wear_out():
    assert maintenance.optimal_interval(2000, 20000, 1.0, 6000) is None


def test_costlier_failures_mean_shorter_intervals():
    assert maintenance.optimal_interval(2000, 60000, 2.5, 6000) < maintenance.optimal_interval(2000, 6000, 2.5, 6000)


def test_cost_of_waiting_equals_best_rate_at_the_optimal_interval():
    """Classic result: at the best interval, hazard x (failure - service cost) = best cost rate."""
    k, s, cp, cf = 2.5, 6000, 2000, 20000
    t = maintenance.optimal_interval(cp, cf, k, s)
    waiting = float(maintenance.hazard_rate(t, k, s)) * (cf - cp)
    assert waiting == pytest.approx(float(maintenance.cost_rate(t, cp, cf, k, s)), rel=1e-3)


def test_hazard_rises_with_age_for_a_wearing_pump():
    h = maintenance.hazard_rate([1000, 3000, 6000], 2.5, 6000)
    assert h[0] < h[1] < h[2]


def test_affinity_law_20_percent_slower_saves_48_8_percent():
    assert float(energy.vfd_saving_fraction(0.20)) == pytest.approx(1 - 0.8 ** 3)


def test_hydraulic_power_hand_calculation():
    # 36 m3/h at 1000 kPa = 10 kW hydraulic; at 50% total efficiency -> 20 kW electrical
    a = Assumptions(pressure_unit="kPa", flow_unit="m3/h", pump_efficiency=0.5, motor_efficiency=1.0)
    df = pd.DataFrame({"Flow_Rate": [36.0], "Pressure": [1000.0]})
    assert float(energy.electrical_kw(df, a).iloc[0]) == pytest.approx(20.0)


def test_unit_conversion_psi_to_kpa():
    a = Assumptions(pressure_unit="psi", flow_unit="m3/h", pump_efficiency=1.0, motor_efficiency=1.0)
    df = pd.DataFrame({"Flow_Rate": [3600.0], "Pressure": [100.0]})
    assert float(energy.electrical_kw(df, a).iloc[0]) == pytest.approx(689.476, rel=1e-4)


def test_speed_cap_saving_matches_cube_law_by_hand():
    # Two equal readings: one at the 3000 rpm maximum, one at 1500 rpm. Cap = 80% = 2400 rpm.
    a = Assumptions(speed_cap_fraction=0.8)
    df = pd.DataFrame({"Pump_ID": [1, 1], "RPM": [3000.0, 1500.0],
                       "Flow_Rate": [10.0, 10.0], "Pressure": [100.0, 100.0]})
    case = energy.speed_cap_case(df, a)
    # first reading keeps (2400/3000)^3 = 0.512 of its power, second unchanged
    expected = 1 - (0.512 + 1) / 2
    assert float(case["saving_fraction"].iloc[0]) == pytest.approx(expected)
    # flow given up: 10 * (1 - 0.8) = 2 of 20 total
    assert float(case["flow_given_up_fraction"].iloc[0]) == pytest.approx(0.10)


def test_speed_cap_at_full_speed_changes_nothing():
    a = Assumptions()
    df = pd.DataFrame({"Pump_ID": [1, 1], "RPM": [3000.0, 1500.0],
                       "Flow_Rate": [10.0, 10.0], "Pressure": [100.0, 100.0]})
    assert float(energy.speed_cap_case(df, a, cap_fraction=1.0)["saving_fraction"].iloc[0]) == 0.0


def test_vibration_zone_edges():
    assert list(profile.vibration_zone(pd.Series([1.0, 2.0, 3.0, 5.0]))) == ["A", "B", "C", "D"]


def test_speed_bands_rows_sum_to_one():
    df = pd.DataFrame({"Pump_ID": [1, 1, 2, 2], "RPM": [1200.0, 2900.0, 1800.0, 2600.0]})
    assert profile.speed_bands(df).sum(axis=1).tolist() == pytest.approx([1.0, 1.0])
