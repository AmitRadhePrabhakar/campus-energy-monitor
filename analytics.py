"""PERSON 2 - Analytics engine.

daily_stats(df)        -> one row per building per day
building_summary(daily)-> one row per building

Fairness rule for unequal record counts: averages use the number of VALID
readings (n_readings), never a fixed 24. completeness_pct shows how much of
each day was actually measured.
"""
import pandas as pd


def daily_stats(df):
    g = df.groupby(["building", "date"])
    out = g.agg(total_kwh=("kwh", "sum"),
                avg_kwh=("kwh", "mean"),
                peak_kwh=("kwh", "max"),
                n_readings=("kwh", "count")).reset_index()

    # a day with zero valid readings has no total (not "0 kWh")
    out.loc[out["n_readings"] == 0, "total_kwh"] = float("nan")

    valid = df.dropna(subset=["kwh"])
    if not valid.empty:
        idx = valid.groupby(["building", "date"])["kwh"].idxmax()
        peak_hours = (valid.loc[idx, ["building", "date", "hour"]]
                      .rename(columns={"hour": "peak_hour"}))
        out = out.merge(peak_hours, on=["building", "date"], how="left")
    else:
        out["peak_hour"] = float("nan")

    out["completeness_pct"] = (out["n_readings"] / 24 * 100).round(1)
    return out


def building_summary(daily):
    g = daily.groupby("building")
    s = g.agg(total_kwh=("total_kwh", "sum"),
              mean_daily_kwh=("total_kwh", "mean"),
              peak_kwh=("peak_kwh", "max"),
              valid_hours=("n_readings", "sum"),
              days=("date", "nunique"),
              completeness_pct=("completeness_pct", "mean")).reset_index()
    s["avg_kwh_per_hour"] = s["total_kwh"] / s["valid_hours"].where(s["valid_hours"] > 0)
    s["completeness_pct"] = s["completeness_pct"].round(1)
    return s
