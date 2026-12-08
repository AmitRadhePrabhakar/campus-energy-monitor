"""PERSON 3 - Ranking & threshold detection."""
import pandas as pd


def rank_buildings(summary, by="total_kwh"):
    """Rank highest consumer first. Use by='avg_kwh_per_hour' for a fair
    comparison when buildings have different numbers of records."""
    if by not in summary.columns:
        raise ValueError(f"Cannot rank by '{by}'. Options: {list(summary.columns)}")
    out = summary.sort_values(by, ascending=False).reset_index(drop=True)
    out.insert(0, "rank", out.index + 1)
    return out


def find_threshold_hours(df, threshold=None, percentile=95, per_building=None):
    """Return every building-hour ABOVE its limit.

    Limit priority per building:
        1. per_building dict  (e.g. {"Library": 120})
        2. global `threshold` (kWh)
        3. the building's own `percentile` of valid readings (default 95th)
    """
    valid = df.dropna(subset=["kwh"])
    limits = {}
    for b, g in valid.groupby("building"):
        if per_building and b in per_building:
            limits[b] = float(per_building[b])
        elif threshold is not None:
            limits[b] = float(threshold)
        else:
            limits[b] = float(g["kwh"].quantile(percentile / 100))

    lim = valid["building"].map(limits)
    out = valid[valid["kwh"] > lim].copy()
    out["threshold_kwh"] = lim[out.index].round(2)
    out["excess_kwh"] = (out["kwh"] - out["threshold_kwh"]).round(2)
    cols = ["building", "timestamp", "hour", "kwh", "threshold_kwh", "excess_kwh"]
    return out[cols].sort_values(["building", "timestamp"]).reset_index(drop=True)


def violations_per_building(violations, all_buildings):
    counts = violations.groupby("building").size() if not violations.empty else pd.Series(dtype=int)
    counts = counts.reindex(sorted(all_buildings), fill_value=0)
    out = counts.rename("violations").reset_index()
    out.columns = ["building", "violations"]
    return out.sort_values("violations", ascending=False).reset_index(drop=True)


def campus_peak_hours(df):
    """Average campus-wide load for each hour of day (all buildings summed)."""
    by_ts = df.groupby("timestamp")["kwh"].sum(min_count=1)
    hourly = by_ts.groupby(by_ts.index.hour).mean()
    hourly = hourly.rename("avg_campus_kwh").rename_axis("hour").reset_index()
    return hourly


def peak_window(hourly, width=3):
    """Find the consecutive `width`-hour window with the highest load."""
    vals = hourly.set_index("hour")["avg_campus_kwh"].reindex(range(24), fill_value=0).values
    best = max(range(24), key=lambda s: sum(vals[(s + i) % 24] for i in range(width)))
    avg = sum(vals[(best + i) % 24] for i in range(width)) / width
    return {"start_hour": best, "end_hour": (best + width) % 24, "avg_kwh": float(avg)}
