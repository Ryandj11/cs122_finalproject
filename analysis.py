from __future__ import annotations

from calendar import month_name
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = [
    "date",
    "city",
    "temp_mean_c",
    "temp_max_c",
    "temp_min_c",
    "precipitation_mm",
]
NUMERIC_COLUMNS = [
    "temp_mean_c",
    "temp_max_c",
    "temp_min_c",
    "precipitation_mm",
]


def load_weather_dataframe(rows_or_path: list[dict[str, Any]] | str | Path) -> pd.DataFrame:
    if isinstance(rows_or_path, (str, Path)):
        df = pd.read_csv(rows_or_path)
    else:
        df = pd.DataFrame(rows_or_path)

    if df.empty or not set(REQUIRED_COLUMNS).issubset(df.columns):
        return pd.DataFrame(columns=REQUIRED_COLUMNS)

    df = df[REQUIRED_COLUMNS].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["date", "city"] + NUMERIC_COLUMNS)
    df = df.sort_values(["date", "city"]).reset_index(drop=True)
    return df


def analyze_comparison(rows_or_path: list[dict[str, Any]] | str | Path) -> dict[str, Any] | None:
    df = load_weather_dataframe(rows_or_path)
    if df.empty:
        return None

    cities = list(dict.fromkeys(df["city"].tolist()))
    first_date = df["date"].iloc[0]
    period_label = f"{month_name[first_date.month]} {first_date.year}"

    city_stats: list[dict[str, Any]] = []
    for city in cities:
        city_df = df[df["city"] == city].sort_values("date").reset_index(drop=True)
        if city_df.empty:
            continue

        high_idx = int(city_df["temp_max_c"].idxmax())
        low_idx = int(city_df["temp_min_c"].idxmin())

        temps = city_df["temp_mean_c"].to_numpy(dtype=float)
        day_nums = np.arange(len(temps), dtype=float)
        trend_slope = float(np.polyfit(day_nums, temps, 1)[0]) if len(temps) >= 2 else 0.0

        city_stats.append({
            "city": city,
            "days": int(len(city_df)),
            "avg_temp_c": float(city_df["temp_mean_c"].mean()),
            "max_temp_c": float(city_df["temp_max_c"].max()),
            "max_temp_date": city_df.loc[high_idx, "date"].strftime("%b %d"),
            "min_temp_c": float(city_df["temp_min_c"].min()),
            "min_temp_date": city_df.loc[low_idx, "date"].strftime("%b %d"),
            "total_precip_mm": float(city_df["precipitation_mm"].sum()),
            "temp_trend_c_per_day": trend_slope,
        })

    if not city_stats:
        return None

    return {
        "period_label": period_label,
        "cities": cities,
        "city_stats": city_stats,
        "dataframe": df,
    }