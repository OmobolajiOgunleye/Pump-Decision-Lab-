"""Every number you might want to change lives here, in one place.

All money is in Nigerian naira (₦). Change any value and re-run: the whole
story updates. The defaults are plausible round numbers for a small
industrial pump fleet, NOT measured facts. Replace them with your own
plant's figures for a real decision.

Anchors used for the placeholders (check current values before relying on them):
  - Electricity: NERC Band A (20 h/day supply) was ₦209.50/kWh in the December 2026
    tariff orders. If your site self-generates (diesel or gas), use YOUR cost per kWh,
    which is usually much higher than grid power.
  - Exchange rate: about ₦1,400 per US dollar was used to scale the cost placeholders.
  - Discount rate: 18%, in line with recent Nigerian treasury-bill yields.
"""
from dataclasses import dataclass

# ISO 10816-3-style vibration severity limits (mm/s RMS), illustrative.
# Zone A: new machine | B: fine for long-term use | C: restricted use | D: damage likely.
# Always check the current standard for your machine class and foundation type.
VIBRATION_ZONE_LIMITS = {"A": 1.4, "B": 2.8, "C": 4.5}


@dataclass(frozen=True)
class Assumptions:
    # --- What units is the CSV in? (the file does not say, so we state our guess) ---
    pressure_unit: str = "psi"      # one of: kPa, bar, psi, MPa
    flow_unit: str = "m3/h"         # one of: m3/h, L/s, gpm, L/min

    # --- How the plant runs ---
    hours_per_year: float = 8000.0  # running hours per pump per year

    # --- Cost of a PLANNED service (you choose the time, the spare is ready) ---
    pm_parts_labour: float = 1_700_000.0       # seals, bearings, technician time
    planned_downtime_h: float = 3.0       # hours the pump is stopped
    planned_loss_fraction: float = 0.2    # planned stops hurt less (standby pump, quiet period)

    # --- Cost of an UNPLANNED failure (it breaks at the worst moment) ---
    repair_cost: float = 11_000_000.0           # emergency parts, overtime, secondary damage
    unplanned_downtime_h: float = 12.0    # hours lost
    production_loss_per_h: float = 2_100_000.0 # money lost for every hour the line is down

    # --- How the pump wears out (Weibull model) ---
    weibull_shape: float = 2.5     # >1 means "gets more likely to fail as it ages"
    weibull_scale_h: float = 6000.0  # characteristic life in hours (63% have failed by then)

    # --- Energy and carbon ---
    pump_efficiency: float = 0.60
    motor_efficiency: float = 0.92
    tariff_ngn_per_kwh: float = 209.5
    co2_kg_per_kwh: float = 0.50   # grid emission factor; use your own supplier's value

    # --- Speed and drives ---
    risk_window_h: float = 500.0                  # planning window used in risk language
    speed_cap_fraction: float = 0.80              # cap speed at 80% of the fastest recorded RPM
    drive_setpoint_change_cost: float = 350_000.0 # per pump, if variable-speed drives are ALREADY fitted
    drive_retrofit_cost_per_pump: float = 4_200_000.0  # per pump, if a drive must be bought and installed
    discount_rate: float = 0.18
    horizon_years: int = 5

    # ---- Derived values (do not edit) ----
    @property
    def pm_cost(self) -> float:
        """Total cost of one planned service."""
        return self.pm_parts_labour + (
            self.planned_downtime_h * self.production_loss_per_h * self.planned_loss_fraction
        )

    @property
    def failure_cost(self) -> float:
        """Total cost of one unplanned failure."""
        return self.repair_cost + self.unplanned_downtime_h * self.production_loss_per_h
