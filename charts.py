from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

LINE_STYLES = [
    {"color": "dodgerblue", "marker": "o", "linestyle": "-", "linewidth": 2.0},
    {"color": "firebrick", "marker": "s", "linestyle": "--", "linewidth": 2.0},
]
BAR_COLORS = ["dodgerblue", "firebrick", "teal", "darkorange"]


def generate_charts(
    analysis_data: dict[str, Any],
    output_dir: Path,
    file_prefix: str = "comparison",
) -> dict[str, str]:
    df: pd.DataFrame = analysis_data["dataframe"]
    period_label: str = analysis_data["period_label"]
    cities: list[str] = analysis_data["cities"]
    city_stats: list[dict[str, Any]] = analysis_data["city_stats"]

    output_dir.mkdir(parents=True, exist_ok=True)
    temp_filename = f"{file_prefix}_temp.png"
    precip_filename = f"{file_prefix}_precip.png"
    temp_path = output_dir / temp_filename
    precip_path = output_dir / precip_filename

    # 1. Daily mean temperature line chart comparing cities
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for idx, city in enumerate(cities):
        city_df = df[df["city"] == city].sort_values("date")
        if city_df.empty:
            continue
        style = LINE_STYLES[idx % len(LINE_STYLES)]
        ax.plot(
            city_df["date"],
            city_df["temp_mean_c"],
            label=city,
            color=style["color"],
            marker=style["marker"],
            markersize=4,
            linestyle=style["linestyle"],
            linewidth=style["linewidth"],
        )

        # Annotate the highest and lowest daily mean temperature for the first city
        if idx == 0:
            max_row = city_df.loc[city_df["temp_mean_c"].idxmax()]
            min_row = city_df.loc[city_df["temp_mean_c"].idxmin()]
            ax.annotate(
                f"High: {max_row['temp_mean_c']:.1f}°C ({max_row['date'].strftime('%b %d')})",
                xy=(max_row["date"], max_row["temp_mean_c"]),
                xytext=(0, 10),
                textcoords="offset points",
                ha="center",
                fontsize=8.5,
                arrowprops=dict(arrowstyle="->", color=style["color"], lw=0.8),
            )
            ax.annotate(
                f"Low: {min_row['temp_mean_c']:.1f}°C ({min_row['date'].strftime('%b %d')})",
                xy=(min_row["date"], min_row["temp_mean_c"]),
                xytext=(0, -14),
                textcoords="offset points",
                ha="center",
                fontsize=8.5,
                arrowprops=dict(arrowstyle="->", color=style["color"], lw=0.8),
            )

    ax.set_title(f"Daily Mean Temperature — {period_label}")
    ax.set_xlabel("Date")
    ax.set_ylabel("Mean Temperature (°C)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.tick_params(axis="x", rotation=25)
    ax.grid(True, linestyle="--", linewidth=0.5, alpha=0.5)
    ax.legend()
    fig.tight_layout()
    fig.savefig(temp_path, dpi=150)
    plt.close(fig)

    # 2. Total monthly precipitation bar chart
    labels = [stat["city"] for stat in city_stats]
    totals = [stat["total_precip_mm"] for stat in city_stats]
    colors = [BAR_COLORS[i % len(BAR_COLORS)] for i in range(len(labels))]

    fig, ax = plt.subplots(figsize=(8, 4.2))
    bars = ax.bar(labels, totals, color=colors, width=0.5)
    for bar, total in zip(bars, totals):
        ax.annotate(
            f"{total:.1f} mm",
            xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 5),
            textcoords="offset points",
            ha="center",
            fontsize=9,
        )

    ax.set_title(f"Total Monthly Precipitation — {period_label}")
    ax.set_xlabel("City")
    ax.set_ylabel("Total Precipitation (mm)")
    ax.grid(True, axis="y", linestyle="--", linewidth=0.5, alpha=0.5)
    fig.tight_layout()
    fig.savefig(precip_path, dpi=150)
    plt.close(fig)

    return {
        "temp_chart_filename": temp_filename,
        "precip_chart_filename": precip_filename,
    }