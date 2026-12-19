"""Checks prompted by external review. Writes out/review_checks.json and article/img/13_sensitivity.svg.

(a) Storage at 1x: does the cumulative balance return to zero? Requirement = max drawdown of cumulative balance.
(b) Zero correlation != independence: P(low wind in A | low wind in B) vs P(low wind in A).
(c) Low-output validation: share of hours with output below 25% of the year's mean, ninja vs measured 2015-19.
(d) Capacity credit: worst-hour backup reduction per GW of wind+solar.
(e) Cost sensitivities (fossil-free optimum): H2 price, nuclear capex, wind/solar capex, WACC.
"""
import importlib
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import vre_lib as V

SC = importlib.import_module("06_system_cost")
R = {}


def main():
    wind, pv, load = V.load_data()
    years = len(load) / 8760
    C = V.COUNTRIES

    # (a)
    ser = pd.read_pickle(V.OUT / "series.pkl")
    r = ser["series"][("Europe (copper plate)", 1.0, 0.7)].astype("float64")
    cum = np.cumsum(-r) / 1e6  # TWh, + = surplus accumulated
    R["a_net_balance_end_TWh"] = round(cum[-1], 2)
    R["a_net_balance_end_pct_of_annual_load"] = round(cum[-1] / (load[C].sum(axis=1).sum() / years / 1e6) * 100, 4)
    dd = np.maximum.accumulate(cum) - cum
    R["a_max_drawdown_TWh"] = round(dd.max(), 0)
    i_end = int(dd.argmax()); i_peak = int(np.argmax(cum[: i_end + 1]))
    idx = ser["index"]
    R["a_drawdown_from"], R["a_drawdown_to"] = str(idx[i_peak].date()), str(idx[i_end].date())
    # cyclic version: storage can start at any level; with net ~0 the requirement is max - min of cumulative
    R["a_range_TWh"] = round(cum.max() - cum.min(), 0)
    annual = pd.Series(-r, index=idx).groupby(idx.year).sum() / 1e6
    R["a_annual_balance_std_TWh"] = round(annual.std(), 0)
    R["a_worst_year"], R["a_worst_year_TWh"] = int(annual.idxmin()), round(annual.min(), 0)

    # (b) conditional low-wind probabilities (low = below 10% CF)
    low = wind[C] < 0.10
    rows = []
    for a, b in [("SE", "ES"), ("SE", "IT"), ("GB", "PL"), ("DE", "ES"), ("FI", "PT"), ("SE", "DE"), ("NL", "BE")]:
        pa, pb = low[a].mean(), low[b].mean()
        pab = (low[a] & low[b]).mean()
        rows.append({"pair": f"{a}-{b}", "corr": round(wind[a].corr(wind[b]), 2), "P_A": round(pa, 3),
                     "P_A_given_B": round(pab / pb, 3), "lift": round(pab / (pa * pb), 2)})
    R["b_conditional_low_wind"] = rows

    # (c) low-output validation
    vre = pd.read_pickle(V.PROC / "vre_opsd.pkl")
    val = []
    for c in C:
        act = vre[c]["wind"].copy()
        act.index = act.index.tz_localize("UTC") if act.index.tz is None else act.index
        j = pd.concat([act, wind[c]], axis=1, keys=["act", "cf"]).dropna()
        if len(j) < 8760 * 3 or j.act.sum() <= 0:
            continue
        fa, fn = [], []
        for _, g in j.groupby(j.index.year):
            fa.append((g.act < 0.25 * g.act.mean()).mean()); fn.append((g.cf < 0.25 * g.cf.mean()).mean())
        val.append({"country": c, "measured_share_low": round(np.mean(fa), 3), "ninja_share_low": round(np.mean(fn), 3)})
    R["c_low_output_validation"] = val

    # (d) capacity credit
    sc = pd.read_csv(V.OUT / "scenarios.csv")
    eu = sc[(sc.region == "Europe (copper plate)") & (sc.wind_share == 0.7)].set_index("overbuild")
    Lt = load[C].sum(axis=1)
    R["d_peak_load_GW"] = round(Lt.max() / 1e3)
    L, gw, gp, capw, capp = SC.region_inputs(wind, pv, load, C)
    cap_per_k = (0.7 * capw + 0.3 * capp) / 1e3
    R["d_vre_GW_per_1x"] = round(cap_per_k)
    pts = [(0.0, Lt.max() / 1e3)] + [(k, eu.loc[k, "peak_residual_GW"]) for k in [1.0, 1.5, 2.0]]
    R["d_steps"] = [{"from": a[0], "to": b[0], "backup_cut_GW": round(a[1] - b[1]),
                     "credit_pct_of_added_capacity": round((a[1] - b[1]) / ((b[0] - a[0]) * cap_per_k) * 100, 1)}
                    for a, b in zip(pts, pts[1:])]
    R["d_curtailed_share_1.5"] = round(eu.loc[1.5, "surplus_TWh_per_yr"] / (eu.loc[1.5, "surplus_TWh_per_yr"] + eu.loc[1.5, "annual_load_TWh"] * 1.5 - eu.loc[1.5, "surplus_TWh_per_yr"]) * 100)

    # (e) sensitivities on the fossil-free optimum
    ks = [0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0]
    ns = np.round(np.arange(0, 1.61, 0.1), 2)

    def optimum(h2=100, nuc=690, wind_kw=142, pv_kw=63, wacc_scale=1.0):
        techs = [("H2-OCGT", 55 * wacc_scale, h2 / 0.36, 0.0), ("H2-CCGT", 110 * wacc_scale, h2 / 0.57, 0.0)]
        SC.WIND_KWYR, SC.PV_KWYR = wind_kw * wacc_scale, pv_kw * wacc_scale
        best = None
        for k in ks:
            for n in ns:
                row = SC.evaluate(L, gw, gp, capw, capp, k, n, 0.7, years, nuc * wacc_scale, techs)
                if best is None or row["cost_EUR_per_MWh"] < best["cost_EUR_per_MWh"]:
                    best = row
        SC.WIND_KWYR, SC.PV_KWYR = 142, 63
        return {"cost": round(best["cost_EUR_per_MWh"]), "vre_x": best["k"], "nuclear_x": best["nuclear_frac"],
                "backup_GW": round(best["backup_GW"])}

    # WACC 4 % / 10 %: scale annualised capital roughly by CRF ratio (approx. for 25-60 y assets)
    crf = lambda i, n: i / (1 - (1 + i) ** -n)
    sens = {"base": optimum()}
    for h2 in [50, 150, 250]:
        sens[f"H2 €{h2}/MWh"] = optimum(h2=h2)
    for capex, ann in [(5000, 475), (12000, 975)]:
        sens[f"nuclear €{capex}/kW"] = optimum(nuc=ann)
    sens["wind+solar −30%"] = optimum(wind_kw=142 * 0.7, pv_kw=63 * 0.7)
    sens["wind+solar +30%"] = optimum(wind_kw=142 * 1.3, pv_kw=63 * 1.3)
    sens["WACC 4% (all)"] = optimum(wacc_scale=crf(0.04, 40) / crf(0.07, 40))
    sens["WACC 10% (all)"] = optimum(wacc_scale=crf(0.10, 40) / crf(0.07, 40))
    sens["nuclear WACC 10%, others 7%"] = optimum(nuc=(8000 * crf(0.10, 60) + 120))
    R["e_sensitivity"] = sens
    (V.OUT / "review_checks.json").write_text(json.dumps(R, indent=1, default=float))
    print(json.dumps(R, indent=1, default=float))

    labels = list(sens)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    y = np.arange(len(labels))
    cost = [sens[l]["cost"] for l in labels]
    ax.barh(y, cost, color=["#1f5fa8" if l == "base" else "#9a9a9a" for l in labels])
    for i, l in enumerate(labels):
        s = sens[l]
        ax.text(cost[i] + 1, i, f"€{s['cost']} · wind+solar {s['vre_x']}× · nuclear {s['nuclear_x']}×",
                va="center", fontsize=10)
    ax.set_yticks(y, labels); ax.invert_yaxis(); ax.set_xlim(0, max(cost) * 1.7)
    ax.set_xlabel("Cheapest fossil-free system, €/MWh (and the mix that achieves it)")
    ax.set_title("Which assumptions move the answer?", fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(V.ROOT / "article" / "img" / "13_sensitivity.svg", bbox_inches="tight")
    fig.savefig(V.OUT / "article_13_sensitivity.png", bbox_inches="tight", dpi=80)


if __name__ == "__main__":
    main()
