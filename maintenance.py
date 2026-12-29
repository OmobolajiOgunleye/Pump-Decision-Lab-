"""Step 2: when is maintenance worth paying for?

The core trade-off: service too often and you waste money; service too late
and a breakdown costs far more. These functions find the sweet spot.
"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import gamma, gammainc

from .config import Assumptions


# ---------- The wear-out model (Weibull) ----------

def reliability(t, shape: float, scale: float):
    """Chance a pump is still running after t hours."""
    return np.exp(-(np.asarray(t, dtype=float) / scale) ** shape)


def mean_life(shape: float, scale: float) -> float:
    """Average hours to failure if we never service the pump."""
    return scale * gamma(1 + 1 / shape)


def _expected_cycle_hours(T, shape, scale):
    """Average hours a pump runs before it is serviced at T hours OR fails first."""
    return mean_life(shape, scale) * gammainc(1 / shape, (np.asarray(T, float) / scale) ** shape)


# ---------- Cost per hour of different strategies ----------

def cost_rate(T, pm_cost, failure_cost, shape, scale):
    """Average cost per running hour if we service every T hours.

    Each 'cycle' ends one of two ways: the pump survives to T and gets a
    planned service (cost pm_cost), or it fails first (cost failure_cost).
    """
    T = np.asarray(T, dtype=float)
    r = reliability(T, shape, scale)
    return (pm_cost * r + failure_cost * (1 - r)) / _expected_cycle_hours(T, shape, scale)


def run_to_failure_rate(failure_cost, shape, scale) -> float:
    """Cost per hour if we never service and just repair after each breakdown."""
    return failure_cost / mean_life(shape, scale)


def optimal_interval(pm_cost, failure_cost, shape, scale):
    """Service interval (hours) that minimises cost per hour.

    Returns None when planned service never pays off (a pump that does not
    wear out, shape <= 1, or planned service that costs nearly as much as a failure).
    """
    if shape <= 1:
        return None
    grid = np.linspace(0.05 * scale, 3 * scale, 600)
    rates = cost_rate(grid, pm_cost, failure_cost, shape, scale)
    i = int(np.argmin(rates))
    lo, hi = grid[max(i - 1, 0)], grid[min(i + 1, len(grid) - 1)]
    best = minimize_scalar(lambda t: float(cost_rate(t, pm_cost, failure_cost, shape, scale)),
                           bounds=(lo, hi), method="bounded")
    if best.fun >= run_to_failure_rate(failure_cost, shape, scale) * 0.999:
        return None
    return float(best.x)


def break_even_probability(pm_cost: float, failure_cost: float) -> float:
    """Failure risk above which servicing now is cheaper than waiting.

    Waiting costs (risk x failure_cost). Servicing costs pm_cost. They are
    equal when risk = pm_cost / failure_cost.
    """
    return pm_cost / failure_cost


# ---------- Comparing strategies side by side ----------

def strategy_table(a: Assumptions) -> pd.DataFrame:
    """Annual cost per pump under four maintenance strategies."""
    k, s = a.weibull_shape, a.weibull_scale_h
    t_star = optimal_interval(a.pm_cost, a.failure_cost, k, s)
    rows = [{"strategy": "Run to failure", "interval_h": np.inf,
             "failures_per_year": a.hours_per_year / mean_life(k, s),
             "planned_services_per_year": 0.0,
             "annual_cost": run_to_failure_rate(a.failure_cost, k, s) * a.hours_per_year}]
    if t_star is not None:
        for label, T in [("Service too early", 0.5 * t_star),
                         ("Service at the optimum", t_star),
                         ("Service too late", 1.5 * t_star)]:
            r = float(reliability(T, k, s))
            cycle = float(_expected_cycle_hours(T, k, s))
            rows.append({"strategy": label, "interval_h": T,
                         "failures_per_year": (1 - r) / cycle * a.hours_per_year,
                         "planned_services_per_year": r / cycle * a.hours_per_year,
                         "annual_cost": float(cost_rate(T, a.pm_cost, a.failure_cost, k, s))
                                        * a.hours_per_year})
    return pd.DataFrame(rows)


def sensitivity_table(a: Assumptions, ratios=(2, 3, 5, 10, 20, 50), shapes=(1.5, 2.5, 4.0)):
    """How the best interval changes as failures get more expensive (vs a planned service)."""
    rows = []
    for shape in shapes:
        for ratio in ratios:
            t = optimal_interval(a.pm_cost, a.pm_cost * ratio, shape, a.weibull_scale_h)
            rows.append({"wear_out_shape": shape, "failure_to_service_cost_ratio": ratio,
                         "best_interval_h": t})
    return pd.DataFrame(rows)


# ---------- Where is each reading on the wear curve? ----------

def hazard_rate(age_h, shape: float, scale: float):
    """Failures per running hour for a pump that has already run age_h hours.

    This rises with age for a wearing-out pump, which is why running far past
    the service interval gets steadily riskier.
    """
    return (shape / scale) * (np.asarray(age_h, dtype=float) / scale) ** (shape - 1)


def risk_register(df: pd.DataFrame, a: Assumptions) -> pd.DataFrame:
    """Place every reading on the wear curve using its Operational_Hours.

    Assumption: Operational_Hours is the running time since the pump was last
    overhauled. 'Cost of waiting' is the extra expected cost of running one
    more hour instead of servicing. When it exceeds the best long-run cost
    rate, waiting has stopped paying (this happens exactly at the best interval).
    """
    k, s = a.weibull_shape, a.weibull_scale_h
    t_star = optimal_interval(a.pm_cost, a.failure_cost, k, s)
    best_rate = float(cost_rate(t_star, a.pm_cost, a.failure_cost, k, s))
    out = df[["Pump_ID", "Operational_Hours"]].copy()
    h = hazard_rate(out["Operational_Hours"], k, s)
    out["failures_per_1000h"] = h * 1000
    out["cost_of_waiting_per_h"] = h * (a.failure_cost - a.pm_cost)
    out["beyond_interval"] = out["Operational_Hours"] > t_star
    out["optimum_cost_rate_per_h"] = best_rate
    return out


def risk_summary(df: pd.DataFrame, a: Assumptions) -> pd.DataFrame:
    """Per pump: how much of its running sits beyond the best service interval."""
    reg = risk_register(df, a)
    g = reg.groupby("Pump_ID")
    return pd.DataFrame({
        "avg_hours": g["Operational_Hours"].mean(),
        "share_beyond_interval": g["beyond_interval"].mean(),
        "failures_per_1000h": g["failures_per_1000h"].mean(),
        "waiting_cost_vs_optimum": g["cost_of_waiting_per_h"].mean() / reg["optimum_cost_rate_per_h"].iloc[0],
    })
