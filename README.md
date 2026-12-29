# Pump Decision Lab

**When is pump maintenance worth paying for, and how should the pumps be run to save money and energy?**

A reproducible **Python** project that puts naira figures on two costs a plant lives with: pumps that fail, and pumps that use more electricity than they need. It uses the Large Industrial Pump Maintenance Dataset (5 pumps, 20,000 readings of temperature, vibration, pressure, flow, RPM and operating hours).

Built with: **pandas, NumPy, SciPy and Matplotlib** (plus pytest for tests). All money is in **Nigerian naira (₦)**.

---

## The one-minute version

| # | Question | Answer |
|---|---|---|
| 1 | How often should a pump be serviced to spend the least overall? | About every **1,946 running hours**, and sooner if failure risk passes **8%**. Servicing at that interval costs about **₦20.5m per pump per year**, against **₦54.4m** if pumps run to failure. |
| 2 | Where does the fleet sit today? | **81% of readings** are at operating hours beyond that interval, where each extra hour costs several times more than servicing would. |
| 3 | What does the fleet cost to run? | About **286 MWh, ₦59.8m and 143 t CO2 per year**. |
| 4 | What would a speed cap save? | Capping speed at **2,400 RPM** (80% of maximum) saves **8.5% of energy** (₦5.1m per year) and gives up **3.3% of flow**. Payback is **0.3 years if the drives are already fitted**, but **4.1 years if drives must be retrofitted**. |

**Every naira figure uses placeholder costs** (they live in one file you can edit). The point is the method, which works unchanged on a real plant's numbers.

## Do these pumps use variable-speed drives?

The RPM column spreads evenly from 1,000 to 3,000. A motor connected straight to the 50 Hz grid runs at an almost fixed speed (about 2,950 RPM for a 2-pole motor, 1,475 for a 4-pole), so speeds this varied point to **speed-controlled operation**, most commonly a variable-frequency drive (VFD). Engines, turbines and fluid couplings can also vary speed, so the data suggests a VFD but cannot prove it. The nameplate, motor control centre or P&ID would confirm it. The answer changes the investment case a lot, so the energy analysis evaluates both situations.

![Speed profile](docs/figures/01_speed_profile.png)

## What the project builds

### 1. The break-even risk
Waiting costs `risk x failure cost`. Servicing costs `service cost`. Above `service cost / failure cost` (8.2% here), servicing now is cheaper.

![Break-even](docs/figures/04_break_even.png)

### 2. The best service interval
Pumps wear out. Using a Weibull reliability model, I computed the average cost per running hour for every possible service interval. Too early wastes money, too late invites breakdowns, and there is a clear lowest point.

![Optimal interval](docs/figures/05_optimal_interval.png)

| Strategy | Interval (h) | Failures / yr | Planned services / yr | Cost per pump per year |
|---|---|---|---|---|
| Run to failure | never | 1.5 | 0.0 | ₦54,399,453 |
| Service too early | 973 | 0.1 | 8.2 | ₦27,303,089 |
| **Service at the optimum** | **1,946** | **0.2** | **3.9** | **₦20,458,598** |
| Service too late | 2,918 | 0.4 | 2.4 | ₦23,007,809 |

Across the fleet of five pumps, servicing at the optimum instead of running to failure saves about **₦169.7m per year** under these assumptions. The best interval shifts with the assumptions, so I tested that too:

![Sensitivity](docs/figures/06_sensitivity.png)

### 3. Where the fleet sits on the wear curve
Each reading's `Operational_Hours` places it on the wear curve (treated as hours since the last overhaul). Past the best interval, the extra cost of one more running hour overtakes the best long-run cost per hour.

![Cost of waiting](docs/figures/07_waiting_cost.png)

The maintenance flag is raised in about half of all readings regardless of any single sensor's level, so maintenance timing here is driven by running hours and cost, not by sensor thresholds.

### 4. Energy and carbon
`power = flow x pressure / 3600 / (pump efficiency x motor efficiency)`, applied to every reading and priced at the NERC Band A tariff of ₦209.50/kWh (December 2026 orders). Sites that self-generate pay more per kWh, so savings would be larger there.

![Energy by pump](docs/figures/08_energy_by_pump.png)

Pump speed, flow and power follow the **affinity laws**: power falls with the *cube* of speed.

![Cube law](docs/figures/09_cube_law.png)

### 5. The speed cap: savings against flow given up
Every reading above the cap is cut back to it. Because of the cube law, energy savings grow faster than the flow given up.

![Speed cap trade-off](docs/figures/10_speed_cap_tradeoff.png)

![Cash flow](docs/figures/11_cash_flow_cases.png)

| Case | Investment | Saving per year | Payback | 5-year NPV |
|---|---|---|---|---|
| Drives already fitted (setpoint change) | ₦1,750,000 | ₦5,113,812 | 0.3 y | ₦14,241,765 |
| Drives must be retrofitted | ₦21,000,000 | ₦5,113,812 | 4.1 y | ₦-5,008,235 |

The first practical step costs nothing: find out whether the drives are already fitted.

## What this shows about the work

| Engineering | Data | Business |
|---|---|---|
| Hydraulic power, affinity laws, vibration severity zones, Weibull wear-out | Fleet profiling with pandas, speed and age analysis, scenario sweeps | Break-even analysis, optimal service interval, payback, NPV, sensitivity |

## Run it yourself

```bash
git clone <this repo>
cd pump-decision-lab
pip install -r requirements.txt

python run_all.py     # runs everything: prints the full results report and rebuilds every chart
pytest                # 16 tests that check the maths by hand

# Quick answers for YOUR numbers (naira):
python calculator.py maintenance --pm-cost 2960000 --failure-cost 36200000
python calculator.py energy --flow 10 --pressure 200 --tariff 209.5
```

Optional: `notebooks/pump_decision_lab.ipynb` is the same analysis as a guided walkthrough for people who prefer Jupyter.

## Folder map

```
data/        the CSV
src/pumplab/ profile.py (the fleet)  maintenance.py (when to service?)
             energy.py (running cost, speed, drives)  plots.py (all charts)  config.py (ALL assumptions)
run_all.py      one command: full report in the terminal + charts in docs/figures/
notebooks/   optional guided walkthrough
docs/        charts and results.json
tests/       hand-checked maths
calculator.py   command-line tool for your own numbers
```

## Assumptions and limitations (please read)

- **All costs, wear-out parameters and the CO2 factor are illustrative placeholders** in `config.py`. Replace them with a real plant's figures before drawing conclusions about it.
- **Units are assumed** (pressure in psi, flow in m3/h, pressure treated as the rise across the pump) because the file does not state them. Change them in `Assumptions`.
- **`Operational_Hours` is treated as time since the last overhaul.** If it means age since commissioning, the wear-curve placement changes.
- The five pumps are treated as identical in wear-out behaviour.
- The speed-cap saving is a **screening estimate**: it assumes friction dominates the system and that the process can accept the lower flow.
- Vibration limits are ISO 10816-3-style, for illustration. Check the current standard for your machine class.
- The tariff and discount rate are anchored to Nigerian figures as of December 2026 (NERC Band A, treasury-bill yields) and will change over time.

## With real plant data, next steps

1. Fit the wear-out parameters from actual failure and repair records.
2. Link failures to their dates and test whether vibration or temperature trends give early warning.
3. Measure electrical power directly instead of estimating it.
4. Add pump curves to see how far each pump runs from its best efficiency point.

## Glossary

- **Weibull distribution**: a standard model for how equipment wears out over time.
- **Affinity laws**: rules linking pump speed to flow (proportional) and power (cube).
- **VFD (variable-frequency drive)**: electronics that let a motor run at any speed.
- **NPV (net present value)**: total future savings, discounted for time, minus the upfront cost. Positive means worth doing.
- **Payback**: years until savings repay the investment.

*Built by [Your Name]. Licensed under MIT.*
