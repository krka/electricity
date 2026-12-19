"""Simplified, consistent charts for the blog article -> article/img/*.svg

Every chart reads the same outputs as the analysis (out/*.csv, data/processed/*.pkl), so numbers match.
Also writes article/numbers.json with every figure quoted in the article text.
"""
import importlib
import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import vre_lib as V

ART = V.ROOT / "article" / "img"
ART.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, GREY, RED, GREEN = "#1f5fa8", "#e08a1e", "#9a9a9a", "#c4473a", "#2a9d8f"
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "axes.titlesize": 13, "axes.titleweight": "bold",
                     "svg.fonttype": "none", "font.family": "sans-serif"})
N = {}


def save(fig, name):
    fig.savefig(ART / f"{name}.svg", bbox_inches="tight")
    fig.savefig(V.OUT / f"article_{name}.png", bbox_inches="tight", dpi=80)
    plt.close(fig)


def main():
    wind, pv, load = V.load_data()
    years = len(load) / 8760
    sc = pd.read_csv(V.OUT / "scenarios.csv")
    C = V.COUNTRIES

    # 1 Sweden 2019, real measured data: daily load vs wind
    lo = pd.read_pickle(V.PROC / "load_opsd.pkl")["SE"].loc["2019"]
    vre = pd.read_pickle(V.PROC / "vre_opsd.pkl")["SE"]["wind"].loc["2019"]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.plot(lo.resample("D").mean().index, lo.resample("D").mean() / 1e3, color="k", lw=1.2, label="Consumption")
    w = vre.resample("D").mean() / 1e3
    ax.fill_between(w.index, w, color=BLUE, alpha=0.5, lw=0, label="Wind power")
    ax.set_ylabel("GW (daily average)"); ax.legend(loc="upper center", ncol=2, frameon=False)
    ax.set_title("Sweden 2019 (measured): demand follows the seasons, wind follows the weather")
    save(fig, "01_sweden_2019")
    N["se_wind_2019_TWh"] = round(vre.sum() / 1e6, 1)
    N["se_wind_2019_min_day_GW"] = round(w.min(), 2)
    N["se_wind_2019_max_day_GW"] = round(w.max(), 2)

    # 2 correlation vs distance
    p = pd.read_csv(V.OUT / "wind_corr_pairs.csv")
    fig, ax = plt.subplots(figsize=(7.5, 4))
    ax.scatter(p.km, p["corr"], s=18, color=BLUE)
    d = np.linspace(0, p.km.max(), 100)
    ax.plot(d, np.exp(-d / 543), color=ORANGE, lw=2)
    for a, b in [("NL", "BE"), ("DE", "NL"), ("SE", "ES"), ("SE", "DE"), ("GB", "IT")]:
        r = p[((p.a == a) & (p.b == b)) | ((p.a == b) & (p.b == a))].iloc[0]
        ax.annotate(f"{a}–{b}", (r.km, r["corr"]), xytext=(4, 4), textcoords="offset points", fontsize=10)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xlabel("Distance between countries (km)"); ax.set_ylabel("Correlation of hourly wind")
    ax.set_title("Nearby countries share weather; far-apart ones don't")
    save(fig, "02_correlation_distance")
    N["corr_halving_km"] = round(543 * np.log(2))
    for a, b in [("NL", "BE"), ("SE", "ES"), ("SE", "DE")]:
        r = p[((p.a == a) & (p.b == b)) | ((p.a == b) & (p.b == a))].iloc[0]
        N[f"corr_{a}_{b}"] = round(r["corr"], 2)

    # 3 spreading: lull lengths and low-wind hours
    st = pd.read_csv(V.OUT / "wind_aggregation_stats.csv").set_index("area")
    lulls = pd.read_csv(V.OUT / "wind_lulls_days.csv", index_col=0)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    areas = ["DE", "SE", "Nordics", "Europe-17"]
    axes[0].bar(areas, st.loc[areas, "hours_below_10pct_per_yr"], color=[GREY, GREY, GREY, BLUE])
    axes[0].set_title("Hours per year with almost no wind\n(below 10% of capacity)")
    lab = {"DE": "DE", "SE": "SE", "Nordics": "Nordics", "Europe-17": "Europe-17"}
    w_ = load[C].mean() / wind[C].mean()
    grp = {"DE": ["DE"], "SE": ["SE"], "Nordics": V.NORDIC, "Europe-17": C}
    half = {}
    for a, m in grp.items():
        agg = ((wind[m] * w_[m]).sum(axis=1) / w_[m].sum()).to_numpy()
        mask = np.concatenate([[0], (agg < 0.5 * agg.mean()).astype(np.int8), [0]])
        dm = np.diff(mask)
        half[a] = (np.flatnonzero(dm == -1) - np.flatnonzero(dm == 1)).max() / 24
    axes[1].bar(areas, [half[a] for a in areas], color=[GREY, GREY, GREY, BLUE])
    axes[1].set_title("Longest spell below half its\nown average output, days")
    for ax in axes:
        ax.grid(axis="x", visible=False)
        for c in ax.containers:
            ax.bar_label(c, fmt="%.0f", fontsize=10)
    save(fig, "03_spreading")
    for a in areas:
        N[f"low_wind_h_{a}"] = round(st.loc[a, "hours_below_10pct_per_yr"])
        N[f"lull_half_days_{a}"] = round(half[a], 1)
    N["lull10_days_Europe"] = round(lulls.loc[0.1, "Europe-17"], 1)
    N["lull10_days_DE"] = round(lulls.loc[0.1, "DE"], 1)

    # 4 simultaneous surplus
    gen = V.vre_generation(wind, pv, load, 1.5, V.DEFAULT_WIND_SHARE)
    res = (load[C] - gen[C]).to_numpy()
    n_sur = (res < 0).sum(axis=1)
    js = pd.read_csv(V.OUT / "wind_joint_surplus.csv")
    fig, ax = plt.subplots(figsize=(8, 3.6))
    h = np.bincount(n_sur, minlength=18) / years
    ax.bar(range(18), h, color=[ORANGE if i >= 15 else GREY for i in range(18)])
    ax.set_xlabel("Number of the 17 countries with surplus in the same hour")
    ax.set_ylabel("Hours per year")
    ax.set_title("When there's too much, it's usually too much everywhere")
    ax.grid(axis="x", visible=False)
    save(fig, "04_simultaneous_surplus")
    N["h_15plus_surplus"] = round((n_sur >= 15).sum() / years)
    N["export_share_min"] = round(js.share_usable_elsewhere.min() * 100)
    N["export_share_max"] = round(js.share_usable_elsewhere.max() * 100)
    N["export_share_SE"] = round(js.set_index("country").loc["SE", "share_usable_elsewhere"] * 100)
    N["export_share_DE"] = round(js.set_index("country").loc["DE", "share_usable_elsewhere"] * 100)

    # 5 worst winter episode (modelled 1.5x, Europe copper plate) daily means
    ser = pd.read_pickle(V.OUT / "series.pkl")
    idx = ser["index"]
    r = ser["series"][("Europe (copper plate)", 1.5, 0.7)].astype("float64")
    Lt = load[C].sum(axis=1).to_numpy()
    s = V.storage_need(r, 1.0)
    a0, b0 = V.episode_of_max(s["depletion"])
    lo_, hi_ = a0 - 24 * 14, b0 + 24 * 14
    df = pd.DataFrame({"load": Lt[lo_:hi_], "vre": (Lt - r)[lo_:hi_]}, index=idx[lo_:hi_]).resample("D").mean() / 1e3
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.plot(df.index, df.load, color="k", lw=1.5, label="Demand")
    ax.plot(df.index, df.vre, color=BLUE, lw=1.5, label="Wind + solar (built to 1.5× yearly demand)")
    ax.fill_between(df.index, df.vre, df.load, where=df.vre < df.load, color=RED, alpha=0.3, lw=0, label="Shortfall")
    ax.set_ylabel("GW (daily average)"); ax.legend(frameon=False, fontsize=10, loc="upper left")
    ax.set_title("Europe, Nov–Dec 2022 weather: three weeks of shortfall despite overbuilding")
    save(fig, "05_winter_2022")
    N["episode_days"] = round((b0 - a0) / 24)
    N["episode_TWh"] = round(s["storage_mwh"] / 1e6)
    N["episode_start"] = str(idx[a0].date()); N["episode_end"] = str(idx[b0].date())

    # 6 more wind barely reduces the firm need
    eu = sc[(sc.region == "Europe (copper plate)") & (sc.wind_share == 0.7)].sort_values("overbuild")
    mean_load = eu.mean_load_GW.iloc[0]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(eu.overbuild.astype(str) + "×", eu.peak_residual_GW, color=RED, alpha=0.8)
    ax.axhline(mean_load, color="k", ls="--", lw=1)
    ax.text(3.45, mean_load + 5, "average demand", ha="right", fontsize=10)
    for i, (g, sp) in enumerate(zip(eu.peak_residual_GW, eu.surplus_TWh_per_yr)):
        ax.text(i, g / 2, f"{g:.0f} GW", ha="center", color="w", fontweight="bold")
        ax.text(i, g + 8, f"surplus\n{sp:,.0f} TWh/yr", ha="center", fontsize=9, color=ORANGE)
    ax.set_ylim(0, mean_load * 1.35)
    ax.set_xlabel("Wind + solar built, as multiple of yearly demand"); ax.set_ylabel("GW")
    ax.set_title("Backup still needed in the worst hour, Europe-17")
    ax.grid(axis="x", visible=False)
    save(fig, "06_more_wind_backup")
    N["mean_load_GW"] = round(mean_load)
    N["annual_load_TWh"] = round(eu.annual_load_TWh.iloc[0])
    for _, row in eu.iterrows():
        N[f"peak_res_{row.overbuild}"] = round(row.peak_residual_GW)
        N[f"surplus_{row.overbuild}"] = round(row.surplus_TWh_per_yr)
        N[f"storage_{row.overbuild}"] = round(row["storage_TWh_eff1.0"])
        N[f"storage_h2_{row.overbuild}"] = round(row["storage_TWh_eff0.4"]) if np.isfinite(row["storage_TWh_eff0.4"]) else None

    # 7 storage needed vs overbuild + battery comparison
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(eu.overbuild.astype(str) + "×", eu["storage_TWh_eff1.0"], color=BLUE)
    ax.set_yscale("log")
    for i, v in enumerate(eu["storage_TWh_eff1.0"]):
        ax.text(i, v * 1.1, f"{v:,.0f} TWh", ha="center", fontsize=10)
    ax.axhline(V.GLOBAL_BATTERY_PRODUCTION_TWH_PER_YR, color=ORANGE, lw=2)
    ax.text(-0.4, 1.7, "all batteries the world makes in a year (~1.5 TWh)", color=ORANGE, fontsize=10)
    ax.axhline(V.NORDIC_HYDRO_RESERVOIR_TWH, color=GREEN, lw=2)
    ax.text(-0.4, 135, "all Nordic hydro reservoirs (~120 TWh)", color=GREEN, fontsize=10)
    ax.set_xlabel("Wind + solar built, as multiple of yearly demand")
    ax.set_ylabel("TWh (log scale)"); ax.set_title("Storage needed to never run short, Europe-17 (no losses)")
    ax.grid(axis="x", visible=False)
    save(fig, "07_storage_needed")

    # 8 three gaps: the residual duration curve, deficit side, simplified to three timescales
    bdf = pd.read_csv(V.OUT / "bands_Europe.csv")
    fig, ax = plt.subplots(figsize=(8, 4))
    rr = np.sort(ser["series"][("Europe (copper plate)", 1.0, 0.7)])[::-1] / 1e3
    x = np.arange(len(rr)) / years
    keep = np.unique(np.linspace(0, len(rr) - 1, 2000).astype(int))  # downsample: sorted curve, no visible change
    rr, x = rr[keep], x[keep]
    ax.plot(x, rr, color="k", lw=1.5)
    ax.fill_between(x, rr, 0, where=rr > 0, color=RED, alpha=0.25, lw=0)
    ax.fill_between(x, rr, 0, where=rr < 0, color=ORANGE, alpha=0.3, lw=0)
    ax.axhline(0, color="k", lw=0.8)
    ax.text(300, 150, "shortfall:\nsomething else\nmust deliver", color=RED, fontsize=10)
    ax.text(6500, -250, "surplus:\nstore, use or\nthrow away", color=ORANGE, fontsize=10)
    ax.set_xlabel("Hours per year, sorted from biggest shortfall to biggest surplus")
    ax.set_ylabel("Demand minus wind+solar, GW")
    ax.set_title("Every hour of a year, sorted (Europe-17, wind+solar = 1× demand)")
    save(fig, "08_residual_sorted")
    N["deficit_h_1.0"] = round(eu.set_index("overbuild").loc[1.0, "deficit_h_per_yr"])

    # 9 branch comparison
    b = pd.read_csv(V.OUT / "decision_branches.csv", index_col=0)
    names = {"A1 100% nuclear (n sized to peak load, no backup)": "100% nuclear",
             "A2 nuclear + H2 peakers (best n, no VRE)": "Nuclear + peakers",
             "B1 VRE 1.5x + H2 backup only": "Lots of wind+solar + H₂ backup",
             "C1 cost-optimal mix, clean, base nuclear": "Best fossil-free mix",
             "C3 cost-optimal mix, fossil allowed, CO2 80": "Best mix, gas allowed",
             "D0 today-like fossil: no VRE/nuclear, CO2 80": "All gas"}
    bb = b.loc[list(names)].rename(index=names)
    fig, ax = plt.subplots(figsize=(8.5, 4))
    col = [GREY, GREY, BLUE, GREEN, ORANGE, ORANGE]
    y = np.arange(len(bb))
    ax.barh(y, bb.cost_EUR_per_MWh, color=col)
    for i, (c, co2) in enumerate(zip(bb.cost_EUR_per_MWh, bb.co2_g_per_kWh)):
        ax.text(c + 2, i, f"€{c:.0f}/MWh · {co2:.0f} g CO₂/kWh", va="center", fontsize=10)
    ax.set_yticks(y, bb.index); ax.invert_yaxis(); ax.set_xlim(0, 230)
    ax.set_xlabel("System cost, € per MWh consumed (generation + backup only)")
    ax.set_title("What different strategies cost, Europe-17")
    ax.grid(axis="y", visible=False)
    save(fig, "09_branches")
    for k, v in names.items():
        N[f"cost_{v}"] = round(b.loc[k, "cost_EUR_per_MWh"])
        N[f"co2_{v}"] = round(b.loc[k, "co2_g_per_kWh"])
    N["nuc_cf_100pct"] = round(b.loc["A1 100% nuclear (n sized to peak load, no backup)", "nuclear_cf"] * 100)
    N["backup_GW_nuc_peakers"] = round(b.loc["A2 nuclear + H2 peakers (best n, no VRE)", "backup_GW"])
    N["cost_cheap_nuclear_mix"] = round(b.loc["C2 cost-optimal mix, clean, cheap nuclear", "cost_EUR_per_MWh"])

    # 10 flat plateau: cheapest cost for each wind+solar level (nuclear chosen optimally)
    g = pd.read_csv(V.OUT / "system_cost_grid.csv")
    fig, ax = plt.subplots(figsize=(8, 4))
    for nuc, lab, c in [("base", "nuclear at €8,000/kW", BLUE), ("cheap", "nuclear at €5,000/kW", GREEN)]:
        d = g[(g.region == "Europe (copper plate)") & (g.backup == "clean") & (g.nuclear_cost == nuc)]
        best = d.loc[d.groupby("k").cost_EUR_per_MWh.idxmin()]
        ax.plot(best.k, best.cost_EUR_per_MWh, "o-", color=c, label=lab)
        mn = best.cost_EUR_per_MWh.min()
        ax.axhspan(mn, mn * 1.05, color=c, alpha=0.12)
    ax.set_xlabel("Wind + solar built, as multiple of yearly demand (rest: nuclear + H₂ backup, chosen optimally)")
    ax.set_ylabel("€/MWh"); ax.legend(frameon=False)
    ax.set_title("Fossil-free Europe: many mixes cost about the same")
    save(fig, "10_flat_plateau")
    d = g[(g.region == "Europe (copper plate)") & (g.backup == "clean") & (g.nuclear_cost == "base")]
    near = d[d.cost_EUR_per_MWh <= d.cost_EUR_per_MWh.min() * 1.05]
    N["plateau_k_min"], N["plateau_k_max"] = float(near.k.min()), float(near.k.max())
    N["plateau_n_max"] = float(near.nuclear_frac.max())
    N["optimal_nuclear_at_1.5"] = float(d[d.k == 1.5].loc[d[d.k == 1.5].cost_EUR_per_MWh.idxmin(), "nuclear_frac"])

    # 11 storage cost per delivered MWh vs cycles (analytic, same assumptions as 10_storage_value S2)
    cyc = np.logspace(0, 2.5, 100)
    fig, ax = plt.subplots(figsize=(8, 4))
    for c_kwh, col_ in [(50, RED), (20, ORANGE), (5, GREEN)]:
        ax.plot(cyc, c_kwh * 0.0725 * 1000 / cyc, color=col_, lw=2, label=f"reservoir at €{c_kwh}/kWh")
    ax.axhline(280, color="k", ls="--", lw=1)
    ax.text(110, 300, "fuel cost of an H₂ peaker", fontsize=10)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Times per year the storage is filled and emptied")
    ax.set_ylabel("Storage cost per MWh delivered, €")
    ax.set_title("Storage pays when it cycles often, not once a year")
    ax.legend(frameon=False)
    save(fig, "11_storage_cycles")

    # 12 Nordic hydro + wind
    nh = pd.read_csv(V.OUT / "nordic_hydro.csv")
    nh = nh[nh.wind_share == 0.7]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(nh.vre_overbuild_vs_load, nh.remaining_deficit_TWh_per_yr, "o-", color=RED, label="shortfall left, TWh/yr")
    ax.plot(nh.vre_overbuild_vs_load, nh.vre_surplus_TWh_per_yr, "s-", color=ORANGE, label="surplus, TWh/yr")
    ax.set_xlabel("Nordic wind + solar, as multiple of Nordic yearly demand (plus existing hydro)")
    ax.set_ylabel("TWh per year"); ax.legend(frameon=False)
    ax.set_title("Nordics: hydro + a moderate amount of wind nearly closes the gap")
    save(fig, "12_nordic_hydro")
    row = nh.set_index("vre_overbuild_vs_load").loc[0.5]
    N["nordic_05_peak_GW"] = round(row.remaining_peak_GW, 1)
    N["nordic_05_hours"] = round(row.hours_with_deficit_per_yr)

    # misc numbers from scenarios/storage value
    iso = sc[(sc.region == "Europe (sum of isolated)") & (sc.overbuild == 1.5) & (sc.wind_share == 0.7)].iloc[0]
    cp = sc[(sc.region == "Europe (copper plate)") & (sc.overbuild == 1.5) & (sc.wind_share == 0.7)].iloc[0]
    N["iso_storage_1.5"], N["cp_storage_1.5"] = round(iso["storage_TWh_eff1.0"]), round(cp["storage_TWh_eff1.0"])
    N["iso_peak_1.5"], N["cp_peak_1.5"] = round(iso.peak_residual_GW), round(cp.peak_residual_GW)
    sv = pd.read_csv(V.OUT / "storage_value.csv")
    N["sv_best_5"] = round(sv["total_EUR_MWh @ 5 EUR/kWh"].min())
    N["sv_none_1.0"] = round(sv[(sv.k == 1.0) & (sv.P_GW == 0)]["total_EUR_MWh @ 5 EUR/kWh"].iloc[0])
    (V.ROOT / "article" / "numbers.json").write_text(json.dumps(N, indent=1, default=float))
    print(json.dumps(N, indent=1, default=float))


if __name__ == "__main__":
    main()
