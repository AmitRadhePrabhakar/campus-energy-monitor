"""PERSON 4 - Integration / CLI.

Usage:
    python main.py                                   # uses data/sample.csv, 95th percentile limit
    python main.py --file data/sample.csv --threshold 150
    python main.py --percentile 90
"""
import argparse
import os

from loader import load_csv
from analytics import daily_stats, building_summary
from ranking import (rank_buildings, find_threshold_hours, violations_per_building,
                     campus_peak_hours, peak_window)
from report import generate_report, save_charts


def run_pipeline(file, threshold=None, percentile=95, rank_by="total_kwh", outdir="output"):
    os.makedirs(outdir, exist_ok=True)

    df, issues = load_csv(file)                       # Person 1
    daily = daily_stats(df)                           # Person 2
    summary = building_summary(daily)
    ranked = rank_buildings(summary, by=rank_by)      # Person 3
    violations = find_threshold_hours(df, threshold=threshold, percentile=percentile)
    viol_counts = violations_per_building(violations, df["building"].unique())
    hourly = campus_peak_hours(df)
    window = peak_window(hourly)

    desc = f"{threshold} kWh (all buildings)" if threshold is not None \
        else f"each building's {percentile}th percentile"
    report = generate_report(ranked, violations, viol_counts, issues, df,   # Person 4
                             hourly, window, desc)

    with open(f"{outdir}/report.md", "w", encoding="utf-8") as f:
        f.write(report)
    issues.to_csv(f"{outdir}/issues_log.csv", index=False)
    daily.to_csv(f"{outdir}/daily_stats.csv", index=False)
    violations.to_csv(f"{outdir}/threshold_violations.csv", index=False)
    save_charts(ranked, df, outdir)

    return {"df": df, "issues": issues, "daily": daily, "ranked": ranked,
            "violations": violations, "viol_counts": viol_counts,
            "hourly": hourly, "window": window, "report": report}


def main():
    p = argparse.ArgumentParser(description="Campus energy monitor")
    p.add_argument("--file", default="data/sample.csv")
    p.add_argument("--threshold", type=float, default=None,
                   help="global kWh limit; if omitted, each building's percentile is used")
    p.add_argument("--percentile", type=float, default=95)
    p.add_argument("--rank-by", default="total_kwh",
                   choices=["total_kwh", "avg_kwh_per_hour", "mean_daily_kwh", "peak_kwh"])
    p.add_argument("--out", default="output")
    a = p.parse_args()

    res = run_pipeline(a.file, a.threshold, a.percentile, a.rank_by, a.out)
    print(f"Data issues found: {len(res['issues'])}")
    if len(res["issues"]):
        print(res["issues"].to_string(index=False, max_colwidth=45))
    print("\n" + res["report"])
    print(f"Files saved in '{a.out}/': report.md, issues_log.csv, daily_stats.csv, "
          f"threshold_violations.csv, ranking_bar.png, hourly_heatmap.png")


if __name__ == "__main__":
    main()
