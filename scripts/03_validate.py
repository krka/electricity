"""Sanity checks before analysis. Writes out/validation.csv and prints a table.

1. Annual OPSD load (TWh) per country vs reference statistics (REF below, approximate, from
   national TSOs/statistics agencies; ENTSO-E 'load' excludes some self-consumption, so a few %
   below gross national consumption is expected).
2. Renewables.ninja capacity factors vs actual OPSD generation 2015-2019: hourly correlation
   of normalised wind/solar profiles. (Actual fleet grew over the period, so each year is
   normalised separately.)
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROC, OUT = ROOT / "data" / "processed", ROOT / "out"

# Approximate 2019 electricity consumption, TWh (references for order-of-magnitude checks).
REF_2019 = {
    "SE": (138, "Energimyndigheten/SCB: ~138 TWh total use 2019 incl. losses"),
    "DE": (510, "AGEB: ~512 TWh gross consumption 2019"),
    "FR": (473, "RTE Bilan 2019: 473 TWh gross consumption"),
    "GB": (290, "DUKES: ~ 290 TWh GB demand incl. losses (UK ~ 346 TWh incl. NI & embedded)"),
    "NO": (134, "SSB: ~ 134 TWh 2019"),
    "FI": (86, "Statistics Finland: 86 TWh 2019"),
    "ES": (250, "REE: ~ 249 TWh peninsular+islands 2019"),
    "IT": (320, "Terna: 319.6 TWh 2019"),
}


def main():
    OUT.mkdir(exist_ok=True)
    load = pd.read_pickle(PROC / "load_opsd.pkl")
    annual = (load.groupby(load.index.year).sum() / 1e6).round(1)
    print("Annual OPSD load, TWh\n", annual.T.to_string())
    rows = []
    for c, (ref, src) in REF_2019.items():
        rows.append({"country": c, "opsd_2019_TWh": annual.loc[2019, c], "ref_TWh": ref,
                     "ratio": round(annual.loc[2019, c] / ref, 3), "ref_source": src})
    chk = pd.DataFrame(rows)
    print("\nLoad check vs references\n", chk.drop(columns="ref_source").to_string(index=False))

    wind = pd.read_pickle(PROC / "cf_wind.pkl")
    pv = pd.read_pickle(PROC / "cf_pv.pkl")
    vre = pd.read_pickle(PROC / "vre_opsd.pkl")
    corr = []
    for c, df in vre.items():
        df = df.copy()
        df.index = df.index.tz_localize("UTC") if df.index.tz is None else df.index
        for tech, cf in (("wind", wind), ("solar", pv)):
            act = df[tech].replace(0, np.nan) if tech == "solar" else df[tech]
            j = pd.concat([act, cf[c]], axis=1, keys=["act", "cf"]).dropna()
            if tech == "solar":  # compare daylight only would inflate; use all hours with zero fill
                j = pd.concat([df[tech].fillna(0), cf[c]], axis=1, keys=["act", "cf"]).dropna()
            if j["act"].sum() <= 0 or len(j) < 8760:
                continue
            r = np.mean([g["act"].corr(g["cf"]) for _, g in j.groupby(j.index.year) if g["act"].std() > 0])
            corr.append({"country": c, "tech": tech, "hourly_corr": round(r, 3)})
    corr = pd.DataFrame(corr).pivot(index="country", columns="tech", values="hourly_corr")
    print("\nNinja CF vs actual generation, mean within-year hourly correlation 2015-2019\n", corr.to_string())

    print("\nNinja mean capacity factors 1980-2024\n",
          pd.DataFrame({"wind": wind.mean(), "pv": pv.mean()}).round(3).T.to_string())
    chk.to_csv(OUT / "validation_load.csv", index=False)
    corr.to_csv(OUT / "validation_ninja_corr.csv")
    annual.to_csv(OUT / "opsd_annual_load_TWh.csv")


if __name__ == "__main__":
    main()
