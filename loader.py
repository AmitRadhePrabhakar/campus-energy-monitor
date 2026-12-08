"""PERSON 1 - Data loader & cleaner.

load_csv(path) -> (clean_df, issues_log)

clean_df columns: timestamp, building, kwh, date, hour, flag
flag values: ok | duplicate_merged | interpolated | missing | negative_removed

Design decisions (explain these to the judges):
  * Duplicate timestamp (same building + hour): values are AVERAGED, logged.
  * Negative reading: physically impossible -> set to NaN, logged.
  * Missing / blank hours: each building is re-indexed to a full hourly range.
    Gaps of <= MAX_GAP_HOURS are linearly interpolated; longer gaps stay NaN
    (we don't invent data) and are flagged.
  * Buildings may have different record counts: nothing is padded outside a
    building's own first..last timestamp.
"""
import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ["timestamp", "building", "kwh"]
MAX_GAP_HOURS = 3
ISSUE_COLUMNS = ["building", "timestamp", "issue", "detail", "action"]


def _log(issues, building, timestamp, issue, detail, action):
    issues.append({"building": building, "timestamp": timestamp,
                   "issue": issue, "detail": detail, "action": action})


def load_csv(path, max_gap=MAX_GAP_HOURS):
    issues = []
    raw = pd.read_csv(path)
    raw.columns = [str(c).strip().lower() for c in raw.columns]

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing_cols:
        raise ValueError(f"CSV is missing required column(s): {missing_cols}. "
                         f"Expected: {REQUIRED_COLUMNS}")

    raw = raw[REQUIRED_COLUMNS].copy()
    raw["building"] = raw["building"].astype(str).str.strip()
    raw["timestamp"] = pd.to_datetime(raw["timestamp"], errors="coerce")
    raw["kwh"] = pd.to_numeric(raw["kwh"], errors="coerce")

    # 1) unparseable timestamps -> drop
    bad_ts = raw["timestamp"].isna()
    for _, r in raw[bad_ts].iterrows():
        _log(issues, r["building"], None, "Invalid timestamp",
             f"kwh={r['kwh']}", "row dropped")
    raw = raw[~bad_ts].copy()
    raw["timestamp"] = raw["timestamp"].dt.floor("h")

    if raw.empty:
        raise ValueError("No valid rows found in the CSV.")

    # 2) blank / non-numeric readings (kept as NaN, handled as gaps later)
    neg = raw["kwh"] < 0
    blank = raw["kwh"].isna()
    for _, r in raw[blank].iterrows():
        _log(issues, r["building"], r["timestamp"], "Blank/non-numeric reading",
             "kwh is empty or not a number", "treated as missing hour")

    # 3) negative readings -> NaN
    neg_keys = set(zip(raw.loc[neg, "building"], raw.loc[neg, "timestamp"]))
    for _, r in raw[neg].iterrows():
        _log(issues, r["building"], r["timestamp"], "Negative reading",
             f"kwh={r['kwh']}", "set to NaN (sensor error)")
    raw.loc[neg, "kwh"] = np.nan

    # 4) duplicate timestamps -> average
    dup = raw.duplicated(["building", "timestamp"], keep=False)
    dup_keys = set()
    for (b, t), g in raw[dup].groupby(["building", "timestamp"]):
        dup_keys.add((b, t))
        _log(issues, b, t, "Duplicate timestamp",
             f"{len(g)} rows, values={g['kwh'].tolist()}",
             "averaged into one reading")
    clean = raw.groupby(["building", "timestamp"], as_index=False)["kwh"].mean()

    keys = list(zip(clean["building"], clean["timestamp"]))
    clean["flag"] = "ok"
    clean.loc[[k in dup_keys for k in keys], "flag"] = "duplicate_merged"
    is_neg = [k in neg_keys for k in keys]
    clean.loc[clean["kwh"].isna() & pd.Series(is_neg, index=clean.index), "flag"] = "negative_removed"
    clean.loc[clean["kwh"].isna() & (clean["flag"] == "ok"), "flag"] = "missing"

    # 5) full hourly index per building, fill short gaps
    frames = []
    for b, g in clean.groupby("building"):
        g = g.set_index("timestamp").sort_index().drop(columns="building")
        full = pd.date_range(g.index.min(), g.index.max(), freq="h")
        g = g.reindex(full)
        g.index.name = "timestamp"
        g["building"] = b
        g["flag"] = g["flag"].fillna("missing")

        s = g["kwh"]
        isna = s.isna()
        run_id = (isna != isna.shift()).cumsum()
        run_len = isna.groupby(run_id).transform("sum")
        interp = s.interpolate(method="linear", limit_area="inside")
        fill_mask = isna & (run_len <= max_gap) & interp.notna()

        for _, run in g[isna].groupby(run_id[isna]):
            filled = bool(fill_mask.loc[run.index].all())
            reasons = ", ".join(sorted(set(run["flag"])))
            _log(issues, b, run.index[0], "Missing/invalid hours",
                 f"{len(run)} hour(s) ({reasons})",
                 "interpolated" if filled else f"left blank (gap > {max_gap}h)")

        g.loc[fill_mask, "kwh"] = interp[fill_mask]
        g.loc[fill_mask, "flag"] = "interpolated"
        frames.append(g.reset_index())

    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values(["building", "timestamp"]).reset_index(drop=True)
    df["date"] = df["timestamp"].dt.date
    df["hour"] = df["timestamp"].dt.hour
    df = df[["timestamp", "building", "kwh", "date", "hour", "flag"]]

    issues_df = pd.DataFrame(issues, columns=ISSUE_COLUMNS)
    return df, issues_df
