"""Branch 'VRE + hydro' for the Nordics: how far does existing reservoir hydro go as the backup?

Model (H1..H4):
  H1 Nordic reservoir hydro: 52 GW turbine capacity (NO ~33, SE ~16, FI ~3), 120 TWh reservoir.
  H2 Annual inflow 210 TWh (approx. Nordic average hydro output); the same every year -> NO DRY YEARS
     (real inflow varies roughly +-40 TWh/yr, so this is optimistic). Monthly inflow shape stylised: snowmelt peak
     in May-July (INFLOW_SHAPE). Run-of-river not separated: all inflow treated as storable.
  H3 Dispatch is greedy: cover the deficit after VRE (and optional nuclear) up to capacity and reservoir level;
     spill when the reservoir is full. No pumping from VRE surplus (Nordic pumped storage is small).
     A minimum-flow constraint is ignored.
  H4 Load is the synthetic Nordic load (L1). The remaining deficit needs other backup (reported in GW/TWh).
Output: out/nordic_hydro.csv, out/09_nordic_hydro.png
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import vre_lib as V

CAP_MW, RES_MWH, INFLOW_MWH_YR = 52_000, 120e6, 210e6
INFLOW_SHAPE = np.array([3, 2.5, 2.5, 4, 15, 21, 14, 9, 9, 8, 7, 5], float)
INFLOW_SHAPE /= INFLOW_SHAPE.sum()


def simulate(deficit, months, start_level=0.7):
    hours_in_month = np.bincount(months, minlength=13)[1:] / (len(months) / 8760)
    inflow = INFLOW_MWH_YR * INFLOW_SHAPE[months - 1] / hours_in_month[months - 1]
    level = start_level * RES_MWH
    release = np.empty_like(deficit)
    lvl = np.empty_like(deficit)
    spill = 0.0
    for t in range(len(deficit)):
        level += inflow[t]
        if level > RES_MWH:
            spill += level - RES_MWH
            level = RES_MWH
        rel = min(deficit[t], CAP_MW, level)
        level -= rel
        release[t], lvl[t] = rel, level
    return release, lvl, spill


def main():
    wind, pv, load = V.load_data()
    years = len(load) / 8760
    m = V.NORDIC
    L = load[m].sum(axis=1).to_numpy("float64")
    months = load.index.month.to_numpy()
    rows, keep = [], {}
    for ws in [0.7, 0.9]:
        for k in [0.0, 0.25, 0.4, 0.5, 0.75, 1.0]:
            gen = V.vre_generation(wind[m], pv[m], load[m], k, ws).sum(axis=1).to_numpy("float64") if k else 0 * L
            deficit = np.clip(L - gen, 0, None)
            rel, lvl, spill = simulate(deficit, months)
            rest = deficit - rel
            rows.append({"wind_share": ws, "vre_overbuild_vs_load": k,
                         "hydro_TWh_per_yr": rel.sum() / years / 1e6, "hydro_spill_TWh_per_yr": spill / years / 1e6,
                         "remaining_deficit_TWh_per_yr": rest.sum() / years / 1e6,
                         "remaining_peak_GW": rest.max() / 1e3,
                         "hours_with_deficit_per_yr": (rest > 1).sum() / years,
                         "vre_surplus_TWh_per_yr": np.clip(gen - L, 0, None).sum() / years / 1e6,
                         "min_reservoir_TWh": lvl.min() / 1e6})
            keep[(ws, k)] = (lvl, rest)
    df = pd.DataFrame(rows)
    df.to_csv(V.OUT / "nordic_hydro.csv", index=False)
    print(df.round(1).to_string(index=False))

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    d = df[df.wind_share == 0.7]
    axes[0].plot(d.vre_overbuild_vs_load, d.remaining_peak_GW, "o-", label="remaining peak deficit, GW")
    axes[0].plot(d.vre_overbuild_vs_load, d.remaining_deficit_TWh_per_yr, "s-", label="remaining deficit, TWh/yr")
    axes[0].plot(d.vre_overbuild_vs_load, d.vre_surplus_TWh_per_yr, "^-", label="VRE surplus, TWh/yr")
    axes[0].set_xlabel("wind+solar output / Nordic load (70% wind)")
    axes[0].set_title("Nordics: existing hydro (52 GW, 120 TWh, 210 TWh/yr inflow) as backup")
    axes[0].legend(fontsize=7)
    lvl, _ = keep[(0.7, 0.5)]
    s = pd.Series(lvl / 1e6, index=load.index).resample("W").mean()
    axes[1].plot(s.index, s, lw=0.7)
    axes[1].set_title("Reservoir level, VRE = 0.5x load (TWh)")
    fig.text(0.01, 0.005, "H1-H4 in 07_nordic_hydro.py: constant inflow (no dry years), greedy dispatch, no pumping.",
             fontsize=6, color="0.4")
    fig.savefig(V.OUT / "09_nordic_hydro.png", bbox_inches="tight", dpi=130)


if __name__ == "__main__":
    main()
