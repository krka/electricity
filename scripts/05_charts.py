"""Charts into out/*.png (reads out/scenarios.csv, out/series.pkl, out/storage_by_year.csv)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import vre_lib as V

plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.3, "font.size": 9})
EU, NO_ = "Europe (copper plate)", "Nordics (copper plate)"
COL = {EU: "#1f5fa8", NO_: "#2a9d8f", "SE": "#e9a03b", "DE": "#c4473a",
       "Europe (sum of isolated)": "#8fb3dc", "Nordics (sum of isolated)": "#9fd6cf"}
BAND_COL = {"battery (short gaps)": "#7fc97f", V.TECHS[2].name: "#fdc086",
            V.TECHS[1].name: "#f0027f", V.TECHS[0].name: "#386cb0"}
NOTE = ("Assumptions: 17 countries, Renewables.ninja 1980-2024 weather, 2015-19 load shapes recycled; "
        "wind/solar sized to mean load x overbuild; no hydro/nuclear/DR (see vre_lib.py A1-A9).")


def save(fig, name):
    fig.text(0.01, 0.005, NOTE, fontsize=6, color="0.4")
    fig.savefig(V.OUT / name, bbox_inches="tight")
    plt.close(fig)
    print("wrote", V.OUT / name)


def main():
    sc = pd.read_csv(V.OUT / "scenarios.csv")
    ser = pd.read_pickle(V.OUT / "series.pkl")
    idx, S = ser["index"], ser["series"]
    _, _, load = V.load_data()
    years = len(idx) / 8760
    lbar = {EU: load[V.COUNTRIES].sum(axis=1).mean(), NO_: load[V.NORDIC].sum(axis=1).mean(),
            "SE": load["SE"].mean(), "DE": load["DE"].mean()}
    ws = V.DEFAULT_WIND_SHARE

    # 1 residual load duration curves
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for ax, ob in zip(axes, [1.0, 1.5]):
        for name in [EU, NO_, "SE", "DE"]:
            if (name, ob, ws) not in S:
                continue
            r = np.sort(S[(name, ob, ws)])[::-1] / lbar[name]
            ax.plot(np.arange(len(r)) / years, r, color=COL[name], label=name, lw=1.4)
        ax.axhline(0, color="k", lw=0.7)
        ax.set_title(f"Residual load duration curve, overbuild {ob}x, {int(ws*100)}% wind")
        ax.set_xlabel("hours per year (sorted)")
    axes[0].set_ylabel("residual load / mean load")
    axes[0].legend()
    save(fig, "01_residual_load_duration.png")

    # 2 bands on the positive RLDC (+ screening curves)
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.9), gridspec_kw={"width_ratios": [1, 1, 0.8]})
    band_rows = []
    for ax, (name, ob) in zip(axes[:2], [(EU, 1.0), (EU, 1.5)]):
        r = S[(name, ob, ws)].astype("float64")
        bdf, summ = V.bands(r, years)
        dy = bdf.level_mw.diff().iloc[1]
        for _, row in bdf.iterrows():
            ax.barh(row.level_mw / 1e3, row.hours_per_yr, height=dy / 1e3, color=BAND_COL[row.band],
                    align="edge", lw=0)
        ax.set_title(f"Europe-17, {ob}x: deficit bands")
        ax.set_xlabel("hours per year residual load exceeds level")
        ax.set_ylabel("residual load level, GW")
        for b in BAND_COL:
            band_rows.append({"region": name, "overbuild": ob, "band": b,
                              "GW": summ.get(f"{b} | MW", 0) / 1e3, "TWh_per_yr": summ.get(f"{b} | MWh/yr", 0) / 1e6})
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in BAND_COL.values()]
    axes[0].legend(handles, list(BAND_COL), fontsize=7, loc="upper right")
    h = np.linspace(0, 8760, 200)
    for t in V.TECHS:
        axes[2].plot(h, t.fixed + t.var * h / 1000, label=t.name, color=list(BAND_COL.values())[3 - V.TECHS.index(t)])
    axes[2].axvline(V.H_MID, ls=":", c="0.4"); axes[2].axvline(V.H_BASE, ls=":", c="0.4")
    axes[2].set_title(f"Screening curves (A9)\ncrossovers {V.H_MID:.0f} h, {V.H_BASE:.0f} h")
    axes[2].set_xlabel("operating hours per year"); axes[2].set_ylabel("EUR/kW-yr")
    axes[2].legend(fontsize=7)
    save(fig, "02_bands_screening.png")
    pd.DataFrame(band_rows).round(1).to_csv(V.OUT / "bands_summary.csv", index=False)

    # 3 storage vs overbuild
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    for name in [EU, "Europe (sum of isolated)", NO_, "Nordics (sum of isolated)", "SE", "DE"]:
        d = sc[(sc.region == name) & (sc.wind_share == ws)].sort_values("overbuild")
        ax.plot(d.overbuild, d["storage_TWh_eff1.0"], "o-", color=COL[name], label=f"{name}")
        ax.plot(d.overbuild, d["storage_TWh_eff0.4"].replace(np.inf, np.nan), "x--", color=COL[name], alpha=0.8)
    for y, lab in [(V.NORDIC_HYDRO_RESERVOIR_TWH, "Nordic hydro reservoirs ~120 TWh"),
                   (V.SE_HYDRO_RESERVOIR_TWH, "Swedish hydro reservoirs ~34 TWh"),
                   (V.GLOBAL_BATTERY_PRODUCTION_TWH_PER_YR, "global battery production ~1.5 TWh/yr")]:
        ax.axhline(y, color="0.3", lw=0.8, ls=":")
        ax.text(2.02, y, lab, fontsize=7, va="center")
    ax.set_yscale("log"); ax.set_xlabel("overbuild (mean VRE output / mean load)")
    ax.set_ylabel("storage energy needed, TWh (log)")
    ax.set_title(f"Storage to cover every deficit 1980-2024 ({int(ws*100)}% wind)\nsolid = lossless, dashed = 40% round trip (H2); missing = infeasible")
    ax.legend(fontsize=7, loc="lower left")
    save(fig, "03_storage_vs_overbuild.png")

    # 4 depletion timeline
    fig, ax = plt.subplots(figsize=(11, 3.6))
    for name, ob in [(EU, 1.5), (NO_, 1.5), (EU, 1.25)]:
        s = V.storage_need(S[(name, ob, ws)].astype("float64"), 1.0)
        dd = pd.Series(s["depletion"] / 1e6, index=idx).resample("D").max()
        ax.plot(dd.index, dd, color=COL[name], lw=0.8 if ob == 1.5 else 0.6,
                alpha=1 if ob == 1.5 else 0.5, label=f"{name}, {ob}x (max {dd.max():.0f} TWh)")
    ax.invert_yaxis(); ax.set_ylabel("storage depletion below full, TWh")
    ax.set_title("How far an ideal storage would be drawn down, 45 weather years (lossless)")
    ax.legend(fontsize=7)
    save(fig, "04_storage_depletion_timeline.png")

    # 5 worst episode, Europe 1.5x
    r = S[(EU, 1.5, ws)].astype("float64")
    s = V.storage_need(r, 1.0)
    a, b = V.episode_of_max(s["depletion"])
    lo, hi = max(0, a - 24 * 14), min(len(r), b + 24 * 14)
    L = load[V.COUNTRIES].sum(axis=1).to_numpy()[lo:hi]
    t = idx[lo:hi]
    fig, ax = plt.subplots(figsize=(11, 3.6))
    ax.plot(t, L / 1e3, color="k", lw=0.8, label="load")
    ax.plot(t, (L - r[lo:hi]) / 1e3, color=COL[EU], lw=0.8, label="wind+solar (1.5x)")
    ax.axvspan(idx[a], idx[b], color="0.85", label=f"drawdown {(b-a)/24:.0f} days, {s['storage_mwh']/1e6:.0f} TWh")
    ax.set_ylabel("GW"); ax.legend(fontsize=7)
    ax.set_title("Worst European episode for storage, copper plate, 1.5x overbuild")
    save(fig, "05_worst_episode_europe.png")

    # 6 heatmaps overbuild x wind share
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for ax, name in zip(axes, [EU, NO_]):
        p = sc[sc.region == name].pivot(index="wind_share", columns="overbuild", values="storage_TWh_eff1.0")
        im = ax.imshow(np.log10(p.to_numpy()), cmap="viridis_r", aspect="auto")
        for i in range(p.shape[0]):
            for j in range(p.shape[1]):
                ax.text(j, i, f"{p.iat[i, j]:.0f}", ha="center", va="center", color="w", fontsize=8)
        ax.set_xticks(range(p.shape[1]), p.columns); ax.set_yticks(range(p.shape[0]), p.index)
        ax.set_xlabel("overbuild"); ax.set_ylabel("wind share of VRE energy")
        ax.set_title(f"{name}: storage TWh (lossless)"); ax.grid(False)
    save(fig, "06_storage_heatmap.png")

    # 7 geographic spreading
    d = sc[(sc.wind_share == ws) & (sc.overbuild == 1.5)].set_index("region")
    pairs = [("Nordics (sum of isolated)", NO_), ("Europe (sum of isolated)", EU)]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    for ax, col, lab in zip(axes, ["peak_residual_GW", "storage_TWh_eff1.0", "curtailed_TWh_per_yr_eff0.8"],
                            ["peak residual load (firm need), GW", "storage energy, TWh", "curtailed after 80%-eff storage, TWh/yr"]):
        x = np.arange(len(pairs))
        ax.bar(x - 0.2, [d.loc[p[0], col] for p in pairs], 0.4, color="0.7", label="each country isolated (sum)")
        ax.bar(x + 0.2, [d.loc[p[1], col] for p in pairs], 0.4, color=[COL[NO_], COL[EU]], label="copper plate")
        ax.set_xticks(x, ["Nordics", "Europe-17"]); ax.set_title(lab, fontsize=9)
    axes[0].legend(fontsize=7)
    fig.suptitle("Value of geographic spreading at 1.5x overbuild, 70% wind", y=1.02)
    save(fig, "07_geographic_spreading.png")

    # 8 single-year vs multi-year storage
    py = pd.read_csv(V.OUT / "storage_by_year.csv")
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for name in [EU, NO_]:
        q = py[(py.region == name) & (py.overbuild == 1.5)]
        ax.plot(q.year, q["storage_TWh_eff1.0_within_year"], "o-", ms=3, color=COL[name], label=f"{name}: each year alone")
        full = sc[(sc.region == name) & (sc.overbuild == 1.5) & (sc.wind_share == ws)]["storage_TWh_eff1.0"].iat[0]
        ax.axhline(full, color=COL[name], ls="--", lw=0.9, label=f"{name}: all 45 years ({full:.0f} TWh)")
    ax.set_ylabel("storage TWh"); ax.legend(fontsize=7)
    ax.set_title("A single weather year badly understates storage needs (1.5x, lossless)")
    save(fig, "08_single_vs_multi_year.png")


if __name__ == "__main__":
    main()
