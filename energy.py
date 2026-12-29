"""Step 3: what does a pump cost to run, and can we run it smarter?

Pumps are often the biggest electricity users on a site. The physics is
simple enough to do on one line:

    hydraulic power (kW) = flow (m3/h) x pressure rise (kPa) / 3600
    electrical power     = hydraulic power / (pump efficiency x motor efficiency)
"""
import numpy as np
import pandas as pd

from .config import Assumptions

PRESSURE_TO_KPA = {"kPa": 1.0, "MPa": 1000.0, "bar": 100.0, "psi": 6.89476}
FLOW_TO_M3H = {"m3/h": 1.0, "L/s": 3.6, "L/min": 0.06, "gpm": 0.2271247}


def electrical_kw(df: pd.DataFrame, a: Assumptions) -> pd.Series:
    """Electrical power drawn at each reading, in kW."""
    flow = df["Flow_Rate"] * FLOW_TO_M3H[a.flow_unit]
    pressure = df["Pressure"] * PRESSURE_TO_KPA[a.pressure_unit]
    hydraulic_kw = flow * pressure / 3600.0
    return hydraulic_kw / (a.pump_efficiency * a.motor_efficiency)


def fleet_energy(df: pd.DataFrame, a: Assumptions) -> pd.DataFrame:
    """Typical power, yearly energy, cost and CO2 for each pump."""
    kw = electrical_kw(df, a).groupby(df["Pump_ID"]).mean()
    out = pd.DataFrame({"average_kw": kw})
    out["annual_mwh"] = out["average_kw"] * a.hours_per_year / 1000
    out["annual_cost"] = out["average_kw"] * a.hours_per_year * a.tariff_ngn_per_kwh
    out["annual_co2_t"] = out["average_kw"] * a.hours_per_year * a.co2_kg_per_kwh / 1000
    return out


def vfd_saving_fraction(speed_reduction) -> float:
    """Fraction of power saved by slowing a pump down (affinity law).

    Flow falls in proportion to speed, but POWER falls with the CUBE of speed.
    Run 20% slower and you keep 0.8 x 0.8 x 0.8 = 51% of the power.
    Valid when friction dominates the system and the process accepts the
    lower flow; with a large static head the real saving is smaller.
    """
    return 1 - (1 - np.asarray(speed_reduction, dtype=float)) ** 3


def _apply_cap(df: pd.DataFrame, a: Assumptions, cap_fraction: float):
    """Power before and after the cap, and flow given up, for every reading."""
    cap = cap_fraction * df["RPM"].max()
    over = df["RPM"] > cap
    kw = electrical_kw(df, a)
    new_kw = kw.where(~over, kw * (cap / df["RPM"]) ** 3)
    flow_lost = (df["Flow_Rate"] * (1 - cap / df["RPM"])).where(over, 0.0)
    return over, kw, new_kw, flow_lost


def speed_cap_case(df: pd.DataFrame, a: Assumptions, cap_fraction: float = None) -> pd.DataFrame:
    """What if no pump ran faster than a cap (a share of the fastest recorded RPM)?

    For every reading above the cap, speed is cut back to the cap. Flow falls in
    proportion to speed and power falls with its cube (affinity laws), so each
    capped reading uses (cap / RPM)^3 of the power it used before. Readings at or
    below the cap are unchanged. The price of the saving is the flow given up.
    """
    cap_fraction = a.speed_cap_fraction if cap_fraction is None else cap_fraction
    over, kw, new_kw, flow_lost = _apply_cap(df, a, cap_fraction)
    g = df["Pump_ID"]
    out = pd.DataFrame({
        "share_of_time_capped": over.groupby(g).mean(),
        "saving_fraction": 1 - new_kw.groupby(g).mean() / kw.groupby(g).mean(),
        "flow_given_up_fraction": flow_lost.groupby(g).sum() / df["Flow_Rate"].groupby(g).sum(),
    })
    base = fleet_energy(df, a)
    out["saved_mwh"] = base["annual_mwh"] * out["saving_fraction"]
    out["saved_ngn_per_year"] = base["annual_cost"] * out["saving_fraction"]
    out["saved_co2_t"] = base["annual_co2_t"] * out["saving_fraction"]
    return out


def speed_cap_sweep(df: pd.DataFrame, a: Assumptions, fractions=None) -> pd.DataFrame:
    """Fleet-wide energy saved and flow given up for a range of speed caps."""
    fractions = np.arange(0.60, 1.001, 0.05) if fractions is None else fractions
    rows = []
    for f in fractions:
        _, kw, new_kw, flow_lost = _apply_cap(df, a, float(f))
        rows.append({"cap_fraction": float(f),
                     "energy_saved_fraction": float(1 - new_kw.sum() / kw.sum()),
                     "flow_given_up_fraction": float(flow_lost.sum() / df["Flow_Rate"].sum())})
    return pd.DataFrame(rows)


def investment_cases(df: pd.DataFrame, a: Assumptions) -> pd.DataFrame:
    """Compare two situations for the speed cap: drives already fitted, or retrofit needed."""
    case = speed_cap_case(df, a)
    saving = float(case["saved_ngn_per_year"].sum())
    n = len(case)
    years = np.arange(1, a.horizon_years + 1)
    pv = float((saving / (1 + a.discount_rate) ** years).sum())
    rows = []
    for label, per_pump in [("Drives already fitted (setpoint change)", a.drive_setpoint_change_cost),
                            ("Drives must be retrofitted", a.drive_retrofit_cost_per_pump)]:
        capex = per_pump * n
        rows.append({"case": label, "investment": capex, "saving_per_year": saving,
                     "payback_years": capex / saving, "npv": pv - capex})
    return pd.DataFrame(rows)


def cumulative_cash_flow(annual_saving: float, capex: float, a: Assumptions) -> pd.Series:
    """Running total of discounted cash, year 0 to the horizon."""
    flows = [-capex] + [annual_saving / (1 + a.discount_rate) ** t
                        for t in range(1, a.horizon_years + 1)]
    return pd.Series(np.cumsum(flows), index=range(0, a.horizon_years + 1))
