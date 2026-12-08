"""PERSON 4 - Report & charts.

generate_report(...) -> Markdown string
save_charts(...)     -> writes ranking_bar.png and hourly_heatmap.png
"""
import matplotlib
matplotlib.use("Agg")  # no window needed; works on any machine
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

NIGHT_HOURS = [0, 1, 2, 3, 4, 5]


def _clock(h):
    return f"{int(h):02d}:00"


def md_table(df):
    if df.empty:
        return "_none_"
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        cells = [f"{v:,.1f}" if isinstance(v, float) else str(v) for v in r]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def build_recommendations(df, ranked, viol_counts, window):
    """Simple rule-based advice. Every rule is explainable."""
    recs = []
    top = ranked.iloc[0]
    recs.append(f"**Audit {top['building']} first** - it is the highest consumer "
                f"({top['total_kwh']:,.0f} kWh over the period).")

    night = df[df["hour"].isin(NIGHT_HOURS)].groupby("building")["kwh"].mean()
    overall = df.groupby("building")["kwh"].mean()
    ratio = (night / overall).dropna()
    heavy = ratio[ratio >= 0.8].sort_values(ascending=False)
    for b, r in heavy.head(2).items():
        recs.append(f"**{b}** uses {r:.0%} of its average load between 00:00 and 05:59 - "
                    f"check HVAC, lighting and equipment schedules for after-hours shutdown.")

    recs.append(f"**Shift flexible loads** (pumps, laundry, charging, lab equipment) out of the "
                f"campus peak window {_clock(window['start_hour'])}-{_clock(window['end_hour'])}.")

    worst = viol_counts.iloc[0] if not viol_counts.empty else None
    if worst is not None and worst["violations"] > 0:
        recs.append(f"**{worst['building']}** crossed its threshold {int(worst['violations'])} times "
                    f"- install sub-metering or alerts to find the cause.")
    return recs


def generate_report(ranked, violations, viol_counts, issues, df, hourly, window,
                    threshold_desc):
    L = []
    L.append("# Campus Energy Conservation Report\n")
    L.append(f"_Period: {df['timestamp'].min():%d %b %Y} to {df['timestamp'].max():%d %b %Y} "
             f"| Buildings: {df['building'].nunique()} | Threshold: {threshold_desc}_\n")

    L.append("## 1. Top 3 consumers")
    L.append(md_table(ranked.head(3)[["rank", "building", "total_kwh", "avg_kwh_per_hour", "peak_kwh"]]))

    L.append("\n## 2. Fair ranking (average kWh per valid hour)")
    fair = ranked.sort_values("avg_kwh_per_hour", ascending=False)[
        ["building", "avg_kwh_per_hour", "valid_hours", "completeness_pct"]]
    L.append(md_table(fair))
    L.append("_Buildings with fewer records are compared by hourly average, not raw totals._")

    L.append("\n## 3. Campus peak window")
    L.append(f"Highest sustained load is **{_clock(window['start_hour'])}-{_clock(window['end_hour'])}** "
             f"(avg {window['avg_kwh']:,.0f} kWh per hour across all buildings).")

    L.append("\n## 4. Threshold violations")
    if violations.empty:
        L.append("No building-hours crossed the threshold.")
    else:
        L.append(md_table(viol_counts))
        worst = violations.sort_values("excess_kwh", ascending=False).iloc[0]
        L.append(f"\nLargest single excess: **{worst['building']}** at {worst['timestamp']:%d %b %H:%M} "
                 f"({worst['kwh']:,.0f} kWh, {worst['excess_kwh']:,.0f} above limit).")

    L.append("\n## 5. Data quality notes")
    if issues.empty:
        L.append("No data problems detected.")
    else:
        counts = issues.groupby("issue").size().rename("count").reset_index()
        L.append(md_table(counts))
        low = ranked[ranked["completeness_pct"] < 90][["building", "completeness_pct"]]
        if not low.empty:
            L.append("\nBuildings with < 90% data completeness (treat their totals with care):")
            L.append(md_table(low))

    L.append("\n## 6. Conservation recommendations")
    for i, r in enumerate(build_recommendations(df, ranked, viol_counts, window), 1):
        L.append(f"{i}. {r}")
    return "\n".join(L) + "\n"


def save_charts(ranked, df, outdir):
    # 1) bar chart: ranking
    fig, ax = plt.subplots(figsize=(8, 4.5))
    r = ranked.sort_values("total_kwh")
    ax.barh(r["building"], r["total_kwh"], color="#2f7ed8")
    ax.set_xlabel("Total kWh")
    ax.set_title("Building energy ranking")
    fig.tight_layout()
    fig.savefig(f"{outdir}/ranking_bar.png", dpi=130)
    plt.close(fig)

    # 2) heatmap: building x hour-of-day (average kWh)
    pivot = df.pivot_table(index="building", columns="hour", values="kwh", aggfunc="mean")
    pivot = pivot.reindex(columns=range(24))
    fig, ax = plt.subplots(figsize=(10, 4.5))
    im = ax.imshow(pivot.values, aspect="auto", cmap="YlOrRd")
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels(pivot.index)
    ax.set_xticks(range(24))
    ax.set_xlabel("Hour of day")
    ax.set_title("Average hourly load (kWh)")
    fig.colorbar(im, ax=ax)
    fig.tight_layout()
    fig.savefig(f"{outdir}/hourly_heatmap.png", dpi=130)
    plt.close(fig)
