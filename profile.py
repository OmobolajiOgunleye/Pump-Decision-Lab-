"""Step 1: what does the fleet look like?

Plain descriptions of the five pumps: how they run, how old they are
(in running hours), how fast they turn, and how often maintenance is flagged.
"""
import numpy as np
import pandas as pd

from .config import VIBRATION_ZONE_LIMITS

SENSORS = ["Temperature", "Vibration", "Pressure", "Flow_Rate", "RPM", "Operational_Hours"]
TARGET = "Maintenance_Flag"


def load_data(path: str) -> pd.DataFrame:
    return pd.read_csv(path)


def basic_facts(df: pd.DataFrame) -> dict:
    return {
        "rows": len(df),
        "pumps": int(df["Pump_ID"].nunique()),
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "maintenance_flag_rate": float(df[TARGET].mean()),
    }


def fleet_profile(df: pd.DataFrame) -> pd.DataFrame:
    """One row per pump: average operating conditions and maintenance flag rate."""
    out = df.groupby("Pump_ID").agg(
        readings=("RPM", "size"),
        avg_temperature=("Temperature", "mean"),
        avg_vibration=("Vibration", "mean"),
        avg_pressure=("Pressure", "mean"),
        avg_flow=("Flow_Rate", "mean"),
        avg_rpm=("RPM", "mean"),
        avg_hours=("Operational_Hours", "mean"),
        flag_rate=(TARGET, "mean"),
    )
    return out


def flag_rate_by_bin(df: pd.DataFrame, sensor: str, bins: int = 5) -> pd.DataFrame:
    """Share of rows flagged for maintenance in each fifth of a sensor's range."""
    groups = pd.qcut(df[sensor], bins)
    return df.groupby(groups, observed=True).agg(
        sensor_mean=(sensor, "mean"), flag_rate=(TARGET, "mean"), rows=(TARGET, "size")
    ).reset_index(drop=True)


def speed_bands(df: pd.DataFrame, edges=(1000, 1500, 2000, 2500, 2750, 3000)) -> pd.DataFrame:
    """Share of readings in each speed band, per pump (rows sum to 1)."""
    bands = pd.cut(df["RPM"], bins=list(edges), include_lowest=True)
    return pd.crosstab(df["Pump_ID"], bands, normalize="index")


def vibration_zone(v: pd.Series) -> pd.Series:
    """Label each vibration reading with a severity zone A-D."""
    a, b, c = (VIBRATION_ZONE_LIMITS[k] for k in "ABC")
    return pd.cut(v, bins=[-np.inf, a, b, c, np.inf], labels=list("ABCD"))


def zone_shares_by_pump(df: pd.DataFrame) -> pd.DataFrame:
    zones = vibration_zone(df["Vibration"])
    return pd.crosstab(df["Pump_ID"], zones, normalize="index")[list("ABCD")]
