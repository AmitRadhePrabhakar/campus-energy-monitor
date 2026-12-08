"""Creates data/sample.csv: 7 days of hourly kWh for 5 buildings,
with deliberately injected data problems (see INJECTED ERRORS below)."""
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
hours = pd.date_range("2026-11-02", periods=24 * 7, freq="h")


def profile(base, amp, start, end):
    """Base load + extra load between start and end hour (+ noise)."""
    h = hours.hour
    active = ((h >= start) & (h < end)).astype(float)
    return base + amp * active + rng.normal(0, 4, len(hours))


buildings = {
    "Library":         profile(40, 90, 9, 20),
    "Lab Block":       profile(130, 40, 9, 18),   # high overnight base load
    "Hostel A":        profile(70, 60, 18, 23),
    "Admin Block":     profile(20, 70, 9, 17),
    "Sports Complex":  profile(15, 50, 16, 21),
}

frames = []
for name, vals in buildings.items():
    frames.append(pd.DataFrame({"timestamp": hours, "building": name,
                                "kwh": np.round(vals, 2)}))
df = pd.concat(frames, ignore_index=True)


def drop(building, start, end):
    global df
    m = (df.building == building) & (df.timestamp >= start) & (df.timestamp <= end)
    df = df[~m]


# ---- INJECTED ERRORS ----
drop("Library", "2026-11-03 10:00", "2026-11-03 11:00")         # short gap (2h)
drop("Hostel A", "2026-11-04 02:00", "2026-11-04 07:00")        # long gap (6h)
drop("Admin Block", "2026-11-06 00:00", "2026-11-06 23:00")     # entire day missing
drop("Sports Complex", "2026-11-02 00:00", "2026-11-04 23:00")  # fewer records
df.loc[(df.building == "Hostel A") & (df.timestamp == "2026-11-05 03:00"), "kwh"] = -12.5  # negative
df.loc[(df.building == "Lab Block") & (df.timestamp == "2026-11-02 09:00"), "kwh"] = np.nan  # blank
df.loc[(df.building == "Lab Block") & (df.timestamp == "2026-11-04 15:00"), "kwh"] = 320.0  # spike
dup = pd.DataFrame([{"timestamp": pd.Timestamp("2026-11-03 14:00"),
                     "building": "Library", "kwh": 150.0}])          # duplicate timestamp
df = pd.concat([df, dup], ignore_index=True)

df = df.sort_values(["timestamp", "building"]).reset_index(drop=True)
df.to_csv("data/sample.csv", index=False, date_format="%Y-%m-%d %H:%M:%S")
print(f"Wrote data/sample.csv with {len(df)} rows")
