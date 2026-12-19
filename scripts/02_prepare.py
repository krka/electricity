"""Clean raw data into data/processed/*.pkl

Outputs
  cf_wind.pkl, cf_pv.pkl : hourly capacity factors 1980-2024 (UTC, Feb 29 dropped), col = country
  load_opsd.pkl          : hourly actual load 2015-2019 (MW), col = country, gaps <=24 h interpolated
  vre_opsd.pkl           : actual wind+solar generation 2015-2019 (for validation only)
  load_synth.pkl         : synthetic load aligned to the 1980-2024 weather index (see ASSUMPTION L1)

ASSUMPTION L1: No hourly load exists for 1980-2014. Each weather year is paired with one of the
  five OPSD load years 2015-2019 (cycled), shifted by up to +-3 days so weekdays line up. Every
  synthetic year is rescaled to the country's 2015-2019 mean annual load. This keeps realistic
  daily/weekly/seasonal shape but LOSES the weather-load correlation (cold, still winter weeks
  have higher heating load). Results are therefore optimistic for Dunkelflaute in the Nordics/FR.
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, PROC = ROOT / "data" / "raw", ROOT / "data" / "processed"
COUNTRIES = ["SE", "NO", "DK", "FI", "DE", "FR", "GB", "NL", "BE", "AT",
             "PL", "CZ", "CH", "ES", "PT", "IT", "IE"]
OPSD_PREFIX = {c: c for c in COUNTRIES} | {"GB": "GB_GBN"}
LOAD_YEARS = [2015, 2016, 2017, 2018, 2019]


def drop_feb29(df):
    return df[~((df.index.month == 2) & (df.index.day == 29))]


def read_ninja(kind):
    cols = {}
    for c in COUNTRIES:
        s = pd.read_csv(RAW / "ninja" / f"{kind}_{c}.csv", skiprows=3, usecols=["time", "NATIONAL"],
                        index_col="time", parse_dates=True)["NATIONAL"]
        cols[c] = s
    df = pd.DataFrame(cols)
    df.index = df.index.tz_convert("UTC")
    return drop_feb29(df).astype("float32")


def read_opsd():
    want = []
    for c, p in OPSD_PREFIX.items():
        want += [f"{p}_load_actual_entsoe_transparency", f"{p}_solar_generation_actual",
                 f"{p}_wind_generation_actual", f"{p}_wind_onshore_generation_actual",
                 f"{p}_wind_offshore_generation_actual"]
    hdr = pd.read_csv(RAW / "opsd_60min.csv", nrows=0).columns
    df = pd.read_csv(RAW / "opsd_60min.csv", usecols=["utc_timestamp"] + [w for w in want if w in hdr],
                     index_col=0, parse_dates=True)
    df = df.loc["2015-01-01":"2019-12-31 23:00"]
    load, vre = {}, {}
    for c, p in OPSD_PREFIX.items():
        load[c] = df[f"{p}_load_actual_entsoe_transparency"]
        wind = df.get(f"{p}_wind_generation_actual")
        if wind is None or wind.isna().mean() > 0.2:
            parts = [df[k] for k in (f"{p}_wind_onshore_generation_actual",
                                     f"{p}_wind_offshore_generation_actual") if k in df]
            wind = sum(x.fillna(0) for x in parts)
        solar = df.get(f"{p}_solar_generation_actual", pd.Series(0.0, index=df.index))
        vre[c] = pd.DataFrame({"wind": wind, "solar": solar})
    load = pd.DataFrame(load)
    missing = load.isna().mean()
    load = load.interpolate(limit=24, limit_direction="both")
    # remaining long gaps: fill with same hour one week earlier/later
    for _ in range(4):
        load = load.fillna(load.shift(168)).fillna(load.shift(-168))
    return drop_feb29(load), vre, missing


def synth_load(load, index):
    """ASSUMPTION L1 (see module docstring)."""
    out = np.zeros((len(index), load.shape[1]), dtype="float64")
    annual_mean = load.groupby(load.index.year).sum().mean()
    for i, wy in enumerate(sorted(set(index.year))):
        ly = LOAD_YEARS[i % len(LOAD_YEARS)]
        src = load.loc[str(ly)].to_numpy()
        # align weekday of Jan 1
        shift_days = (pd.Timestamp(f"{wy}-01-01").dayofweek - pd.Timestamp(f"{ly}-01-01").dayofweek) % 7
        if shift_days > 3:
            shift_days -= 7
        src = np.roll(src, shift_days * 24, axis=0)
        src = src / src.sum(axis=0) * annual_mean.to_numpy()
        mask = index.year == wy
        out[mask] = src[: mask.sum()]
    return pd.DataFrame(out, index=index, columns=load.columns).astype("float32")


def main():
    PROC.mkdir(parents=True, exist_ok=True)
    wind, pv = read_ninja("wind"), read_ninja("pv")
    wind, pv = wind.loc[:"2024-12-31 23:00"], pv.loc[:"2024-12-31 23:00"]
    idx = wind.index.intersection(pv.index)
    wind, pv = wind.loc[idx], pv.loc[idx]
    load, vre, missing = read_opsd()
    print("OPSD load: share of hours missing before filling\n", (missing * 100).round(2).to_string())
    wind.to_pickle(PROC / "cf_wind.pkl")
    pv.to_pickle(PROC / "cf_pv.pkl")
    load.to_pickle(PROC / "load_opsd.pkl")
    pd.to_pickle(vre, PROC / "vre_opsd.pkl")
    synth_load(load, idx).to_pickle(PROC / "load_synth.pkl")
    print("hours in weather record:", len(idx), idx[0], idx[-1])


if __name__ == "__main__":
    main()
