"""Run the whole analysis from the command line.

    python run_all.py

Prints the full results report and saves:  docs/figures/*.png  and  docs/results.json
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

from pumplab import Assumptions, energy, maintenance, plots, profile  # noqa: E402

DATA = ROOT / "data" / "Large_Industrial_Pump_Maintenance_Dataset.csv"
FIG = ROOT / "docs" / "figures"


def naira(x):
    return f"₦{x:,.0f}"


def main():
    a = Assumptions()
    df = profile.load_data(DATA)
    FIG.mkdir(parents=True, exist_ok=True)

    figures = {
        "01_speed_profile": plots.fig_speed_profile(df, a),
        "02_flag_vs_sensors": plots.fig_flag_vs_sensors(df),
        "03_vibration_zones": plots.fig_vibration_zones(df),
        "04_break_even": plots.fig_break_even(a),
        "05_optimal_interval": plots.fig_optimal_interval(a),
        "06_sensitivity": plots.fig_sensitivity(a),
        "07_waiting_cost": plots.fig_waiting_cost(df, a),
        "08_energy_by_pump": plots.fig_energy_by_pump(df, a),
        "09_cube_law": plots.fig_vfd_curve(a),
        "10_speed_cap_tradeoff": plots.fig_speed_cap_tradeoff(df, a),
        "11_cash_flow_cases": plots.fig_cash_flow_cases(df, a),
    }
    for name, fig in figures.items():
        fig.savefig(FIG / f"{name}.png")

    strat = maintenance.strategy_table(a)
    risk = maintenance.risk_summary(df, a)
    fleet = energy.fleet_energy(df, a)
    cap = energy.speed_cap_case(df, a)
    cases = energy.investment_cases(df, a)
    t_star = maintenance.optimal_interval(a.pm_cost, a.failure_cost, a.weibull_shape, a.weibull_scale_h)
    rtf = strat.loc[strat.strategy == "Run to failure", "annual_cost"].iloc[0]
    opt = strat.loc[strat.strategy == "Service at the optimum", "annual_cost"].iloc[0]
    n = len(fleet)

    results = {
        "data": profile.basic_facts(df),
        "pm_cost": a.pm_cost, "failure_cost": a.failure_cost,
        "break_even_risk": maintenance.break_even_probability(a.pm_cost, a.failure_cost),
        "optimal_interval_h": t_star,
        "annual_cost_per_pump_run_to_failure": rtf,
        "annual_cost_per_pump_optimal": opt,
        "fleet_annual_saving_from_maintenance": (rtf - opt) * n,
        "share_of_readings_beyond_interval": float((df["Operational_Hours"] > t_star).mean()),
        "fleet_electricity_cost": fleet["annual_cost"].sum(),
        "fleet_mwh": fleet["annual_mwh"].sum(),
        "fleet_co2_t": fleet["annual_co2_t"].sum(),
        "speed_cap_rpm": a.speed_cap_fraction * float(df["RPM"].max()),
        "speed_cap_share_of_time": float((df["RPM"] > a.speed_cap_fraction * df["RPM"].max()).mean()),
        "speed_cap_saving_fraction": float(cap["saved_mwh"].sum() / fleet["annual_mwh"].sum()),
        "speed_cap_saving_ngn": cap["saved_ngn_per_year"].sum(),
        "speed_cap_saved_mwh": cap["saved_mwh"].sum(),
        "speed_cap_saved_co2_t": cap["saved_co2_t"].sum(),
        "speed_cap_flow_given_up": float((cap["flow_given_up_fraction"] * df.groupby("Pump_ID")["Flow_Rate"].sum()).sum()
                                         / df["Flow_Rate"].sum()),
        "investment_cases": cases.to_dict("records"),
    }
    (ROOT / "docs" / "results.json").write_text(json.dumps(results, indent=2, default=float))
    print_report(a, df, strat, risk, fleet, cap, cases, results)


def print_report(a, df, strat, risk, fleet, cap, cases, r):
    line = "=" * 74
    print(f"\n{line}\nPUMP DECISION LAB: results with the default assumptions\n{line}")

    print("\nPART 1. THE FLEET")
    d = r["data"]
    print(f"  {d['rows']:,} readings across {d['pumps']} pumps; "
          f"maintenance flagged in {d['maintenance_flag_rate']:.1%} of readings")
    prof = profile.fleet_profile(df).round(1)
    print(prof.to_string())
    print(f"  Speed range: {df['RPM'].min():,.0f} to {df['RPM'].max():,.0f} RPM "
          f"(average {df['RPM'].mean():,.0f})")

    print("\nPART 2. WHEN IS MAINTENANCE WORTH PAYING FOR?")
    print(f"  Planned service: {naira(a.pm_cost)}   Failure: {naira(a.failure_cost)}"
          f"   (a failure costs {a.failure_cost / a.pm_cost:.0f}x more)")
    print(f"  Break-even failure risk: {r['break_even_risk']:.1%}")
    print(f"  Best service interval:   every {r['optimal_interval_h']:,.0f} running hours")
    table = strat.copy()
    table["annual_cost"] = table["annual_cost"].map(naira)
    print(table.round(1).to_string(index=False))
    print(f"  Fleet saving vs run-to-failure: {naira(r['fleet_annual_saving_from_maintenance'])} per year")
    print(f"  Readings beyond the best interval: {r['share_of_readings_beyond_interval']:.0%}")
    print(risk.round(2).to_string())

    print("\nPART 3. ENERGY, SPEED AND CARBON")
    print(f"  Fleet electricity: {r['fleet_mwh']:,.0f} MWh, {naira(r['fleet_electricity_cost'])}, "
          f"{r['fleet_co2_t']:,.0f} t CO2 per year")
    print(f"  Cap speed at {r['speed_cap_rpm']:,.0f} RPM ({a.speed_cap_fraction:.0%} of max): "
          f"{r['speed_cap_share_of_time']:.0%} of readings are affected")
    print(f"    saves {r['speed_cap_saving_fraction']:.1%} of energy = {naira(r['speed_cap_saving_ngn'])} per year, "
          f"{r['speed_cap_saved_co2_t']:,.0f} t CO2; gives up {r['speed_cap_flow_given_up']:.1%} of flow")
    show = cases.copy()
    for c in ["investment", "saving_per_year", "npv"]:
        show[c] = show[c].map(naira)
    show["payback_years"] = show["payback_years"].round(2)
    print(show.to_string(index=False))
    print("\nCharts saved in docs/figures/. Costs are placeholders: edit src/pumplab/config.py.")


if __name__ == "__main__":
    main()
