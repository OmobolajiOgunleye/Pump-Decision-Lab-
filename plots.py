"""All charts in one place. Each function returns a matplotlib figure.

Chart titles state the takeaway, so a reader who only skims the images
still gets the message.
"""
import matplotlib.pyplot as plt
import numpy as np

from . import energy, maintenance, profile
from .config import Assumptions

BLUE, ORANGE, GREY, GREEN, RED = "#2B6CB0", "#DD6B20", "#718096", "#2F855A", "#C53030"
ZONE_COLOURS = {"A": "#2F855A", "B": "#9AE6B4", "C": "#F6AD55", "D": "#C53030"}

plt.rcParams.update({
    "font.size": 11, "axes.titlesize": 13, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 110, "savefig.dpi": 160, "savefig.bbox": "tight",
})


def fig_flag_vs_sensors(df):
    fig, axes = plt.subplots(2, 3, figsize=(11, 6), sharey=True)
    for ax, col in zip(axes.ravel(), profile.SENSORS):
        t = profile.flag_rate_by_bin(df, col)
        ax.plot(range(1, 6), t["flag_rate"] * 100, "o-", color=BLUE, lw=2)
        ax.axhline(50, color=GREY, ls=":", lw=1)
        ax.set_ylim(0, 100)
        ax.set_xticks(range(1, 6), ["low", "", "mid", "", "high"])
        ax.set_title(col.replace("_", " "), fontsize=11)
    axes[0, 0].set_ylabel("% flagged for maintenance")
    axes[1, 0].set_ylabel("% flagged for maintenance")
    fig.suptitle("Share of readings flagged for maintenance, across the low-to-high range of each measurement",
                 fontsize=12, fontweight="bold", y=1.02)
    fig.tight_layout()
    return fig


def fig_vibration_zones(df):
    shares = profile.zone_shares_by_pump(df) * 100
    fig, ax = plt.subplots(figsize=(8, 4))
    left = np.zeros(len(shares))
    for z in "ABCD":
        ax.barh([f"Pump {p}" for p in shares.index], shares[z], left=left,
                color=ZONE_COLOURS[z], label=f"Zone {z}")
        left += shares[z].to_numpy()
    ax.invert_yaxis()
    ax.set_xlabel("% of readings")
    ax.set_xlim(0, 100)
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.18), frameon=False)
    ax.set_title("Share of readings in each vibration severity zone, by pump")
    ax.title.set_fontsize(11)
    return fig


def fig_break_even(a: Assumptions):
    p = np.linspace(0, 1, 200)
    p_star = maintenance.break_even_probability(a.pm_cost, a.failure_cost)
    fig, ax = plt.subplots(figsize=(8, 4.4))
    ax.plot(p * 100, p * a.failure_cost / 1e6, color=RED, lw=2.5, label="Wait and risk a failure")
    ax.axhline(a.pm_cost / 1e6, color=GREEN, lw=2.5, label="Service now")
    ax.axvline(p_star * 100, color=GREY, ls=":", lw=1.5)
    ax.fill_between(p * 100, 0, a.failure_cost / 1e6, where=p < p_star, color=GREEN, alpha=0.08)
    ax.fill_between(p * 100, 0, a.failure_cost / 1e6, where=p >= p_star, color=RED, alpha=0.08)
    ax.annotate(f"Break-even risk = {p_star:.0%}", (p_star * 100, a.pm_cost / 1e6),
                xytext=(42, a.pm_cost / 1e6 + 4.4), arrowprops={"arrowstyle": "->"})
    ax.set_xlabel("Chance the pump fails before we next get a chance to service it (%)")
    ax.set_ylabel("Expected cost (₦ million)")
    ax.set_ylim(0, a.failure_cost / 1e6)
    ax.set_title(f"Service as soon as failure risk passes {p_star:.0%}: waiting costs more beyond that")
    ax.title.set_fontsize(11.5)
    ax.legend(frameon=False, loc="upper left")
    return fig


def fig_optimal_interval(a: Assumptions):
    k, s = a.weibull_shape, a.weibull_scale_h
    T = np.linspace(0.1 * s, 2 * s, 400)
    yearly = maintenance.cost_rate(T, a.pm_cost, a.failure_cost, k, s) * a.hours_per_year / 1e6
    rtf = maintenance.run_to_failure_rate(a.failure_cost, k, s) * a.hours_per_year / 1e6
    t_star = maintenance.optimal_interval(a.pm_cost, a.failure_cost, k, s)
    best = float(maintenance.cost_rate(t_star, a.pm_cost, a.failure_cost, k, s)) * a.hours_per_year / 1e6
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    ax.plot(T, yearly, color=BLUE, lw=2.5, label="Service every T hours")
    ax.axhline(rtf, color=RED, ls="--", lw=2, label=f"Run to failure (₦{rtf:.1f}m per year)")
    ax.plot([t_star], [best], "o", color=GREEN, ms=10, zorder=5)
    ax.annotate(f"Best: every {t_star:,.0f} h\n₦{best:.1f}m per year "
                f"({1 - best / rtf:.0%} cheaper)", (t_star, best),
                xytext=(t_star + 1300, best * 0.35),
                arrowprops={"arrowstyle": "->"}, color=GREEN, fontweight="bold")
    ax.set_xlabel("Hours between planned services")
    ax.set_ylabel("Cost per pump per year (₦ million)")
    ax.set_ylim(0, max(yearly.max(), rtf) * 1.05)
    ax.set_title("There is a sweet spot: too early wastes money, too late invites breakdowns")
    ax.title.set_fontsize(11.5)
    ax.legend(frameon=False, loc="center right")
    return fig


def fig_sensitivity(a: Assumptions):
    table = maintenance.sensitivity_table(a)
    fig, ax = plt.subplots(figsize=(8, 4.4))
    labels = {1.5: "Gentle wear-out (shape 1.5)", 2.5: "Typical wear-out (shape 2.5)",
              4.0: "Sharp wear-out (shape 4)"}
    for (shape, grp), colour in zip(table.groupby("wear_out_shape"), [GREY, BLUE, ORANGE]):
        ax.plot(grp["failure_to_service_cost_ratio"], grp["best_interval_h"], "o-", color=colour,
                lw=2, label=labels[shape])
    ax.set_xscale("log")
    ax.set_xticks([2, 5, 10, 20, 50], ["2x", "5x", "10x", "20x", "50x"])
    ax.set_xlabel("How many times more a failure costs than a planned service")
    ax.set_ylabel("Best service interval (hours)")
    ax.set_title("The costlier a failure, the sooner you should service")
    ax.legend(frameon=False)
    return fig


def fig_energy_by_pump(df, a: Assumptions):
    t = energy.fleet_energy(df, a)
    fig, ax = plt.subplots(figsize=(8, 4.2))
    bars = ax.bar([f"Pump {p}" for p in t.index], t["annual_cost"] / 1e6, color=BLUE)
    for bar, (_, row) in zip(bars, t.iterrows()):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                f"{row.annual_mwh:.0f} MWh\n{row.annual_co2_t:.0f} t CO2",
                ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("Electricity cost per year (₦ million)")
    ax.set_ylim(0, t["annual_cost"].max() / 1e6 * 1.25)
    ax.set_title(f"Running cost of each pump at ₦{a.tariff_ngn_per_kwh:,.1f}/kWh")
    return fig


def fig_vfd_curve(a: Assumptions):
    x = np.linspace(0, 0.4, 100)
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.plot(x * 100, energy.vfd_saving_fraction(x) * 100, color=BLUE, lw=2.5)
    for pt, colour in [(0.10, GREEN), (0.20, ORANGE)]:
        y = float(energy.vfd_saving_fraction(pt)) * 100
        ax.plot([pt * 100], [y], "o", color=colour, ms=9)
        ax.annotate(f"{pt:.0%} slower -> {y:.0f}% less power", (pt * 100, y),
                    xytext=(pt * 100 + 3, y - 12), color=colour, fontweight="bold",
                    arrowprops={"arrowstyle": "->", "color": colour})
    ax.set_xlabel("Reduction in pump speed (%)")
    ax.set_ylabel("Reduction in power use (%)")
    ax.set_title("The cube law: a small slowdown gives a big energy saving")
    return fig


def fig_speed_profile(df, a: Assumptions):
    cap = a.speed_cap_fraction * df["RPM"].max()
    over = (df["RPM"] > cap).mean()
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    ax.hist(df["RPM"], bins=40, color=BLUE, alpha=0.85)
    ax.axvline(cap, color=ORANGE, lw=2.5, ls="--")
    ax.text(cap + 25, ax.get_ylim()[1] * 0.93, f"Cap at {cap:,.0f} RPM\n{over:.0%} of readings are above it",
            color=ORANGE, fontweight="bold", va="top")
    ax.set_xlabel("Pump speed (RPM)")
    ax.set_ylabel("Number of readings")
    ax.set_title("The pumps spend their time across the whole 1,000 to 3,000 RPM range")
    ax.title.set_fontsize(11.5)
    return fig


def fig_waiting_cost(df, a: Assumptions):
    k, s = a.weibull_shape, a.weibull_scale_h
    t_star = maintenance.optimal_interval(a.pm_cost, a.failure_cost, k, s)
    best = float(maintenance.cost_rate(t_star, a.pm_cost, a.failure_cost, k, s)) / 1000
    age = np.linspace(100, 10000, 400)
    wait = maintenance.hazard_rate(age, k, s) * (a.failure_cost - a.pm_cost) / 1000
    beyond = (df["Operational_Hours"] > t_star).mean()
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    ax.plot(age, wait, color=RED, lw=2.5, label="Extra cost of running one more hour")
    ax.axhline(best, color=GREEN, lw=2, ls="--", label="Best long-run cost per hour")
    ax.axvline(t_star, color=GREY, ls=":", lw=1.5)
    ax.fill_between(age, 0, wait.max() * 1.05, where=age > t_star, color=RED, alpha=0.07)
    ax.text(t_star + 150, wait.max() * 0.62, f"{beyond:.0%} of readings are\nbeyond {t_star:,.0f} h",
            color=RED, fontweight="bold")
    ax.set_xlabel("Operational hours")
    ax.set_ylabel("₦ thousand per running hour")
    ax.set_ylim(0, wait.max() * 1.05)
    ax.set_title("Past the best interval, each extra hour costs more than servicing would")
    ax.title.set_fontsize(11.5)
    ax.legend(frameon=False, loc="upper left")
    return fig


def fig_speed_cap_tradeoff(df, a: Assumptions):
    sweep = energy.speed_cap_sweep(df, a)
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    ax.plot(sweep["cap_fraction"] * 100, sweep["energy_saved_fraction"] * 100, "o-", color=GREEN, lw=2.5,
            label="Energy saved")
    ax.plot(sweep["cap_fraction"] * 100, sweep["flow_given_up_fraction"] * 100, "o-", color=ORANGE, lw=2.5,
            label="Flow given up")
    ax.axvline(a.speed_cap_fraction * 100, color=GREY, ls=":", lw=1.5)
    ax.set_xlabel("Speed cap (% of the fastest recorded RPM)")
    ax.set_ylabel("% of fleet total")
    ax.set_title("Lower the cap and energy savings grow faster than the flow you give up")
    ax.title.set_fontsize(11.5)
    ax.invert_xaxis()
    ax.legend(frameon=False)
    return fig


def fig_cash_flow_cases(df, a: Assumptions):
    cases = energy.investment_cases(df, a)
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    for (_, row), colour in zip(cases.iterrows(), [GREEN, RED]):
        flows = energy.cumulative_cash_flow(row["saving_per_year"], row["investment"], a)
        ax.plot(flows.index, flows / 1e6, "o-", color=colour, lw=2.5,
                label=f"{row['case']} (payback {row['payback_years']:.1f} y)")
    ax.axhline(0, color="black", lw=1)
    ax.set_xlabel("Year")
    ax.set_ylabel("Cumulative cash, discounted (₦ million)")
    ax.set_title("Whether drives are already fitted decides if the speed cap pays")
    ax.title.set_fontsize(11.5)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    return fig
