"""Second review round. Writes out/review2_checks.json and article charts 14-16.

(a) Cyclic storage: if the 45-year sequence repeats forever, the lossless requirement = max(B) - min(B).
(b) Low-output validation corrected for fleet growth: capacity proxy = rolling 60-day 99.5th percentile of output
    (same method applied to measured and modelled), share of hours below 5/10/15/20 % of proxy, 2015-19.
(c) Simultaneous calm: lift = P(both calm)/(P(A)P(B)) for all pairs, unconditional and within-month
    (computed per calendar month, then averaged), to control for shared seasonality.
(d) Offshore cost consistency: share of offshore in the 'current fleet' profiles (from ninja file headers) and a
    blended wind cost with offshore at 3,000 EUR/kW (+FOM 70) -> sensitivity.
(e) Combined scenarios: several assumptions changed together.
"""
import importlib
import json
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import vre_lib as V

SC = importlib.import_module("06_system_cost")
ART = V.ROOT / "article" / "img"
R = {}
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "svg.fonttype": "none"})


def save(fig, name):
    fig.savefig(ART / f"{name}.svg", bbox_inches="tight")
    fig.savefig(V.OUT / f"article_{name}.png", bbox_inches="tight", dpi=80)
    plt.close(fig)


def main():
    wind, pv, load = V.load_data()
    years = len(load) / 8760
    C = V.COUNTRIES
    ser = pd.read_pickle(V.OUT / "series.pkl")
    idx = ser["index"]

    # (a)
    r = ser["series"][("Europe (copper plate)", 1.0, 0.7)].astype("float64")
    B = np.cumsum(-r) / 1e6
    R["a_start_full_TWh"] = round(float((np.maximum.accumulate(B) - B).max()))
    R["a_cyclic_TWh"] = round(float(B.max() - B.min()))
    R["a_end_balance_TWh"] = round(float(B[-1]), 3)
    # sub-period test: rescale wind+solar so each half balances on its own, then cyclic requirement
    Lt = load[C].sum(axis=1).to_numpy("float64"); G = Lt - r
    for lab, m in [("1980-2001", idx.year <= 2001), ("2002-2024", idx.year >= 2002)]:
        g = G[m] * Lt[m].sum() / G[m].sum()
        b = np.cumsum(g - Lt[m]) / 1e6
        R[f"a_cyclic_{lab}_TWh"] = round(float(b.max() - b.min()))
    R["a_vre_mean_ratio_2002on_vs_before"] = round(float(G[idx.year >= 2002].mean() / G[idx.year <= 2001].mean()), 4)
    Bd = pd.Series(B, index=idx).resample("W").last()
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.plot(Bd.index, Bd, color="#1f5fa8", lw=1.2)
    ax.axhline(0, color="k", lw=0.6)
    imax, imin = int(B.argmax()), int(B.argmin())
    ax.annotate(f"high point {idx[imax].year}", (idx[imax], B[imax]), xytext=(12, -4), textcoords="offset points", ha="left", fontsize=10)
    ax.annotate(f"low point {idx[imin].year}", (idx[imin], B[imin]), xytext=(0, -16), textcoords="offset points", ha="center", fontsize=10)
    ax.set_ylabel("TWh"); ax.set_title("Running total of surplus minus shortfall, Europe-17, wind+solar = 1× demand",
                                       fontweight="bold", fontsize=12)
    save(fig, "14_cumulative_balance")

    # (b)
    vre = pd.read_pickle(V.PROC / "vre_opsd.pkl")
    th = [0.05, 0.10, 0.15, 0.20]
    rows = []
    for c in C:
        act = vre[c]["wind"].copy()
        act.index = act.index.tz_localize("UTC") if act.index.tz is None else act.index
        j = pd.concat([act, wind[c]], axis=1, keys=["act", "cf"]).dropna()
        if len(j) < 8760 * 3 or j.act.sum() <= 0:
            continue
        for col in ["act", "cf"]:
            cap = j[col].rolling(24 * 60, center=True, min_periods=24 * 20).quantile(0.995)
            norm = (j[col] / cap).dropna()
            rows.append({"country": c, "src": "measured" if col == "act" else "modelled",
                         **{f"below_{int(t*100)}": (norm < t).mean() for t in th}})
    v = pd.DataFrame(rows)
    pooled = v.groupby("src")[[f"below_{int(t*100)}" for t in th]].median()
    R["b_validation_median_share"] = pooled.round(3).to_dict(orient="index")
    num = v[v.src == "measured"].set_index("country").drop(columns="src")
    den = v[v.src == "modelled"].set_index("country").drop(columns="src").replace(0, np.nan)
    ratio = num / den
    R["b_ratio_measured_over_model_below10"] = {k: round(x, 2) for k, x in ratio["below_10"].items()}
    fig, ax = plt.subplots(figsize=(8, 3.8))
    x = np.arange(len(th))
    ax.bar(x - 0.2, pooled.loc["measured"], 0.4, color="#333", label="measured (2015–19)")
    ax.bar(x + 0.2, pooled.loc["modelled"], 0.4, color="#1f5fa8", label="modelled from weather (same hours)")
    ax.set_xticks(x, [f"below {int(t*100)}%" for t in th]); ax.set_ylabel("share of hours")
    ax.set_title("Low wind output: model vs measured (median of 17 countries)", fontweight="bold", fontsize=12)
    ax.legend(frameon=False); ax.grid(axis="x", visible=False)
    save(fig, "15_validation_low_output")

    # (c)
    low = (wind[C] < 0.10)
    months = wind.index.month
    pairs = []
    from itertools import combinations
    for a, b in combinations(C, 2):
        pa, pb, pab = low[a].mean(), low[b].mean(), (low[a] & low[b]).mean()
        lifts_m = []
        for m in range(1, 13):
            s = months == m
            qa, qb, qab = low[a][s].mean(), low[b][s].mean(), (low[a][s] & low[b][s]).mean()
            if qa > 0 and qb > 0:
                lifts_m.append(qab / (qa * qb))
        pairs.append({"pair": f"{a}-{b}", "corr": wind[a].corr(wind[b]), "lift": pab / (pa * pb) if pa * pb else np.nan,
                      "lift_within_month": float(np.mean(lifts_m))})
    pp = pd.DataFrame(pairs)
    pp.to_csv(V.OUT / "calm_lift_pairs.csv", index=False)
    far = pp[pp["corr"].abs() < 0.1]
    R["c_SE_ES"] = pp[pp.pair == "SE-ES"].round(2).to_dict(orient="records")[0]
    R["c_uncorrelated_pairs_n"] = int(len(far))
    R["c_uncorrelated_median_lift"] = round(far.lift.median(), 2)
    R["c_uncorrelated_median_lift_within_month"] = round(far.lift_within_month.median(), 2)
    R["c_share_uncorrelated_pairs_lift_above_1"] = round((far.lift_within_month > 1).mean(), 2)

    # (d) offshore share of current fleet profiles
    off = {}
    for c in C:
        def cap(kind):
            p = V.ROOT / "data" / "raw" / "ninja" / f"wind_{c}.csv"
            head = p.open().read(3000)
            m = re.search(r"represents (\d+) MW", head)
            return int(m.group(1)) if m else None
        off[c] = cap("total")
    R["d_total_fleet_MW_in_profiles"] = off
    # offshore capacity 2024 (approx, GW) for the main offshore countries -- documented assumption
    OFFSHORE_GW = {"GB": 15, "DE": 9, "NL": 4.7, "DK": 2.7, "BE": 2.3, "FR": 1.5, "SE": 0.2, "FI": 0.1, "PT": 0.03,
                   "IE": 0.03, "NO": 0.1, "PL": 0.0, "ES": 0.0, "IT": 0.03}
    tot = sum(v_ for v_ in off.values() if v_) / 1e3
    offs = sum(OFFSHORE_GW.values())
    share = offs / tot
    R["d_offshore_capacity_share"] = round(share, 3)
    blended_kw = (1 - share) * 142 + share * (3000 * 0.0858 + 70)
    R["d_blended_wind_EUR_kWyr"] = round(blended_kw)

    # (e) combined scenarios (and the blended offshore cost) via 12_review_checks' optimiser logic
    L, gw, gp, capw, capp = SC.region_inputs(wind, pv, load, C)
    ks = [0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0]
    ns = np.round(np.arange(0, 1.61, 0.1), 2)

    def optimum(h2=100, nuc=690, wind_kw=142, pv_kw=63):
        techs = [("H2-OCGT", 55, h2 / 0.36, 0.0), ("H2-CCGT", 110, h2 / 0.57, 0.0)]
        SC.WIND_KWYR, SC.PV_KWYR = wind_kw, pv_kw
        best = min((SC.evaluate(L, gw, gp, capw, capp, k, n, 0.7, years, nuc, techs) for k in ks for n in ns),
                   key=lambda r_: r_["cost_EUR_per_MWh"])
        SC.WIND_KWYR, SC.PV_KWYR = 142, 63
        return {"cost": round(best["cost_EUR_per_MWh"]), "vre_x": best["k"], "nuclear_x": best["nuclear_frac"],
                "backup_GW": round(best["backup_GW"]), "backup_TWh": round(best["backup_share"] * L.sum() / years / 1e6)}

    R["e_scenarios"] = {
        "base": optimum(),
        "offshore-consistent wind cost": optimum(wind_kw=blended_kw),
        "favours nuclear (nuclear €5k, H2 €250, wind/solar +30%)": optimum(h2=250, nuc=475, wind_kw=142 * 1.3, pv_kw=63 * 1.3),
        "favours renewables (nuclear €12k, H2 €50, wind/solar −30%)": optimum(h2=50, nuc=975, wind_kw=142 * 0.7, pv_kw=63 * 0.7),
        "middle-of-road but pricey H2 (H2 €200, offshore-consistent wind)": optimum(h2=200, wind_kw=blended_kw),
        "cheap everything (nuclear €5k, H2 €50, wind/solar −30%)": optimum(h2=50, nuc=475, wind_kw=142 * 0.7, pv_kw=63 * 0.7),
    }
    (V.OUT / "review2_checks.json").write_text(json.dumps(R, indent=1, default=float))
    print(json.dumps(R, indent=1, default=float))


if __name__ == "__main__":
    main()
