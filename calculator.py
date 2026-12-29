"""Command-line calculator: plug in YOUR costs, get an answer in seconds.

Examples
--------
    python calculator.py maintenance --pm-cost 2960000 --failure-cost 36200000
    python calculator.py energy --flow 10 --pressure 200 --hours 8000 --tariff 209.5
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from pumplab import Assumptions, energy, maintenance  # noqa: E402


def run_maintenance(args):
    k, s = args.shape, args.scale
    p_star = maintenance.break_even_probability(args.pm_cost, args.failure_cost)
    t_star = maintenance.optimal_interval(args.pm_cost, args.failure_cost, k, s)
    rtf = maintenance.run_to_failure_rate(args.failure_cost, k, s) * args.hours
    print(f"Break-even failure risk : {p_star:.1%}  (service when risk is above this)")
    if t_star is None:
        print("Best strategy           : run to failure (planned service does not pay off here)")
        return
    best = float(maintenance.cost_rate(t_star, args.pm_cost, args.failure_cost, k, s)) * args.hours
    print(f"Best service interval   : every {t_star:,.0f} running hours")
    print(f"Cost per pump per year  : ₦{best:,.0f}  vs  ₦{rtf:,.0f} if run to failure")
    print(f"Saving per pump per year: ₦{rtf - best:,.0f}  ({1 - best / rtf:.0%})")


def run_energy(args):
    a = Assumptions(pressure_unit=args.pressure_unit, flow_unit=args.flow_unit,
                    tariff_ngn_per_kwh=args.tariff, co2_kg_per_kwh=args.co2,
                    pump_efficiency=args.pump_eff, motor_efficiency=args.motor_eff)
    flow = args.flow * energy.FLOW_TO_M3H[a.flow_unit]
    pressure = args.pressure * energy.PRESSURE_TO_KPA[a.pressure_unit]
    kw = flow * pressure / 3600 / (a.pump_efficiency * a.motor_efficiency)
    kwh = kw * args.hours
    print(f"Electrical power   : {kw:.2f} kW")
    print(f"Energy per year    : {kwh / 1000:.1f} MWh  = ₦{kwh * a.tariff_ngn_per_kwh:,.0f}"
          f"  and {kwh * a.co2_kg_per_kwh / 1000:.1f} t CO2")
    for cut in (0.10, 0.15, 0.20):
        f = float(energy.vfd_saving_fraction(cut))
        print(f"Run {cut:.0%} slower    : saves {f:.0%} -> ₦{kwh * a.tariff_ngn_per_kwh * f:,.0f}/year,"
              f" {kwh * a.co2_kg_per_kwh * f / 1000:.1f} t CO2/year")


def main():
    d = Assumptions()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)

    m = sub.add_parser("maintenance", help="when should I service this pump?")
    m.add_argument("--pm-cost", type=float, default=d.pm_cost, help="cost of one planned service (₦)")
    m.add_argument("--failure-cost", type=float, default=d.failure_cost, help="cost of one failure (₦)")
    m.add_argument("--shape", type=float, default=d.weibull_shape, help="wear-out shape (>1 = wears out)")
    m.add_argument("--scale", type=float, default=d.weibull_scale_h, help="characteristic life (hours)")
    m.add_argument("--hours", type=float, default=d.hours_per_year, help="running hours per year")
    m.set_defaults(func=run_maintenance)

    e = sub.add_parser("energy", help="what does this pump cost to run?")
    e.add_argument("--flow", type=float, required=True)
    e.add_argument("--pressure", type=float, required=True, help="pressure rise across the pump")
    e.add_argument("--flow-unit", default=d.flow_unit, choices=list(energy.FLOW_TO_M3H))
    e.add_argument("--pressure-unit", default=d.pressure_unit, choices=list(energy.PRESSURE_TO_KPA))
    e.add_argument("--hours", type=float, default=d.hours_per_year)
    e.add_argument("--tariff", type=float, default=d.tariff_ngn_per_kwh, help="₦ per kWh")
    e.add_argument("--co2", type=float, default=d.co2_kg_per_kwh, help="kg CO2 per kWh")
    e.add_argument("--pump-eff", type=float, default=d.pump_efficiency)
    e.add_argument("--motor-eff", type=float, default=d.motor_efficiency)
    e.set_defaults(func=run_energy)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
