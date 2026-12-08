"""Run with:  pytest -v"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from loader import load_csv
from analytics import daily_stats, building_summary
from ranking import find_threshold_hours, rank_buildings


def write(tmp_path, rows):
    p = tmp_path / "t.csv"
    p.write_text("timestamp,building,kwh\n" + "\n".join(rows) + "\n")
    return str(p)


def test_duplicate_timestamp_is_averaged_and_logged(tmp_path):
    f = write(tmp_path, ["2026-01-01 10:00,A,100", "2026-01-01 10:00,A,120",
                         "2026-01-01 11:00,A,110"])
    df, issues = load_csv(f)
    assert len(df) == 2
    assert df.loc[df.hour == 10, "kwh"].iloc[0] == 110
    assert "Duplicate timestamp" in set(issues["issue"])


def test_negative_reading_removed_and_logged(tmp_path):
    f = write(tmp_path, ["2026-01-01 10:00,A,100", "2026-01-01 11:00,A,-5",
                         "2026-01-01 12:00,A,120"])
    df, issues = load_csv(f)
    assert (df["kwh"].dropna() >= 0).all()
    assert "Negative reading" in set(issues["issue"])
    assert df.loc[df.hour == 11, "kwh"].iloc[0] == 110      # interpolated
    assert df.loc[df.hour == 11, "flag"].iloc[0] == "interpolated"


def test_short_gap_is_interpolated(tmp_path):
    f = write(tmp_path, ["2026-01-01 10:00,A,100", "2026-01-01 13:00,A,130"])
    df, _ = load_csv(f)
    assert df["kwh"].tolist() == [100, 110, 120, 130]


def test_long_gap_is_left_blank(tmp_path):
    f = write(tmp_path, ["2026-01-01 10:00,A,100", "2026-01-01 16:00,A,160"])
    df, issues = load_csv(f)
    assert df["kwh"].isna().sum() == 5
    assert any("left blank" in a for a in issues["action"])


def test_unequal_record_counts_use_valid_counts(tmp_path):
    rows = [f"2026-01-01 {h:02d}:00,A,100" for h in range(24)]
    rows += [f"2026-01-01 {h:02d}:00,B,50" for h in range(12)]
    df, _ = load_csv(write(tmp_path, rows))
    summary = building_summary(daily_stats(df)).set_index("building")
    assert summary.loc["B", "avg_kwh_per_hour"] == 50           # not 50*12/24
    assert summary.loc["B", "completeness_pct"] == 50.0
    assert summary.loc["A", "completeness_pct"] == 100.0


def test_whole_missing_day_does_not_crash(tmp_path):
    rows = ["2026-01-01 00:00,A,10", "2026-01-03 00:00,A,10"]
    df, _ = load_csv(write(tmp_path, rows))
    daily = daily_stats(df)
    day2 = daily[daily["date"] == pd.Timestamp("2026-01-02").date()].iloc[0]
    assert day2["n_readings"] == 0 and day2["completeness_pct"] == 0


def test_no_violations_returns_empty(tmp_path):
    f = write(tmp_path, ["2026-01-01 10:00,A,10", "2026-01-01 11:00,A,12"])
    df, _ = load_csv(f)
    assert find_threshold_hours(df, threshold=999).empty


def test_ranking_orders_highest_first(tmp_path):
    rows = ["2026-01-01 10:00,A,10", "2026-01-01 10:00,B,99"]
    df, _ = load_csv(write(tmp_path, rows))
    ranked = rank_buildings(building_summary(daily_stats(df)))
    assert ranked.loc[0, "building"] == "B" and ranked.loc[0, "rank"] == 1


def test_missing_column_raises_clear_error(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("time,site,usage\n2026-01-01,A,1\n")
    try:
        load_csv(str(p))
        assert False, "should have raised"
    except ValueError as e:
        assert "missing required column" in str(e)
