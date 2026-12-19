"""Standalone wind analysis: spatial correlation, 'is there always wind somewhere', lulls and joint surplus.

Data: Renewables.ninja national wind CF 1980-2024 (current fleet; W1: each country's fleet as it is today).
W2 Aggregates weight each country by the wind capacity of the main scenario (capacity ~ mean load / mean CF),
   i.e. the fleet that would supply each country's load on average.
W3 Country centroids are approximate (centre of wind-producing area, hand-picked).
W4 Surplus analysis uses the main scenario (1.5x overbuild, 70% wind) residual load per country.
Outputs: out/wind_*.csv, out/12..15_*.png
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import vre_lib as V

CENTROID = {"SE": (61.0, 15.5), "NO": (61.5, 8.5), "DK": (56.0, 9.5), "FI": (63.5, 25.5), "DE": (52.5, 10.0),
            "FR": (47.0, 2.5), "GB": (54.0, -2.5), "NL": (52.5, 5.0), "BE": (50.8, 4.5), "AT": (48.0, 16.0),
            "PL": (52.5, 18.5), "CZ": (49.8, 15.5), "CH": (46.8, 8.2), "ES": (41.0, -3.5), "PT": (40.0, -8.0),
            "IT": (41.0, 15.0), "IE": (53.2, -8.0)}


def km(a, b):
    la1, lo1, la2, lo2 = map(np.radians, (*a, *b))
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(h))


def runs(mask):
    m = np.concatenate([[0], mask.astype(np.int8), [0]])
    d = np.diff(m)
    return np.flatnonzero(d == -1) - np.flatnonzero(d == 1)


def main():
    wind, pv, load = V.load_data()
    years = len(wind) / 8760
    C = V.COUNTRIES
    w = load[C].mean() / wind[C].mean()
    w = w / w.sum()
    groups = {"Europe-17": C, "Nordics": V.NORDIC, **{c: [c] for c in ["SE", "DE", "GB", "ES"]}}
    agg = {g: (wind[m] * w[m]).sum(axis=1) / w[m].sum() for g, m in groups.items()}

    # 1 correlation vs distance
    corr = wind[C].corr()
    pairs = [(a, b, km(CENTROID[a], CENTROID[b]), corr.loc[a, b]) for i, a in enumerate(C) for b in C[i + 1:]]
    pdf = pd.DataFrame(pairs, columns=["a", "b", "km", "corr"])
    x = pdf.km.to_numpy(); y = pdf["corr"].clip(lower=1e-3).to_numpy()
    L = -1 / np.polyfit(x, np.log(y), 1)[0]  # corr ~ exp(-d/L)
    pdf.to_csv(V.OUT / "wind_corr_pairs.csv", index=False)
    corr.round(2).to_csv(V.OUT / "wind_corr_matrix.csv")

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    im = axes[0].imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    axes[0].set_xticks(range(len(C)), C, fontsize=7); axes[0].set_yticks(range(len(C)), C, fontsize=7)
    axes[0].set_title("Hourly wind CF correlation 1980-2024"); axes[0].grid(False)
    fig.colorbar(im, ax=axes[0])
    axes[1].scatter(pdf.km, pdf["corr"], s=12)
    d = np.linspace(0, x.max(), 100)
    axes[1].plot(d, np.exp(-d / L), "r-", label=f"fit exp(-d/{L:.0f} km)")
    for _, r in pdf.nlargest(3, "corr").iterrows():
        axes[1].annotate(f"{r.a}-{r.b}", (r.km, r["corr"]), fontsize=6)
    for _, r in pdf.nsmallest(3, "corr").iterrows():
        axes[1].annotate(f"{r.a}-{r.b}", (r.km, r["corr"]), fontsize=6)
    axes[1].axhline(0, c="k", lw=0.6); axes[1].set_xlabel("distance between centroids, km")
    axes[1].set_ylabel("correlation"); axes[1].legend(); axes[1].set_title("Correlation falls with distance")
    fig.savefig(V.OUT / "12_wind_correlation.png", bbox_inches="tight", dpi=130)

    # 2 distributions + 'always wind somewhere'
    stats = []
    for g, s in agg.items():
        a = s.to_numpy()
        lull = runs(a < 0.10)
        stats.append({"area": g, "mean_cf": a.mean(), "min_cf": a.min(), "p1_cf": np.percentile(a, 1),
                      "hours_below_5pct_per_yr": (a < 0.05).sum() / years,
                      "hours_below_10pct_per_yr": (a < 0.10).sum() / years,
                      "longest_below_10pct_h": lull.max() if len(lull) else 0,
                      "hours_above_60pct_per_yr": (a > 0.60).sum() / years,
                      "std_over_mean": a.std() / a.mean()})
    st = pd.DataFrame(stats)
    st.to_csv(V.OUT / "wind_aggregation_stats.csv", index=False)
    W = wind[C].to_numpy()
    best = W.max(axis=1)
    n_windy = (W > 0.25).sum(axis=1)
    n_calm = (W < 0.10).sum(axis=1)
    some = pd.DataFrame({"min over hours of best-country CF": [best.min()],
                         "hours/yr no country above 25% CF": [(best < 0.25).sum() / years],
                         "hours/yr >=12 of 17 countries below 10% CF": [(n_calm >= 12).sum() / years],
                         "hours/yr all 17 below 10% CF": [(n_calm == 17).sum() / years],
                         "mean countries above 25% CF": [n_windy.mean()]})
    some.T.to_csv(V.OUT / "wind_somewhere.csv")

    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    for g in ["SE", "DE", "Nordics", "Europe-17"]:
        a = np.sort(agg[g].to_numpy())[::-1]
        axes[0].plot(np.arange(len(a)) / years, a, label=g)
    axes[0].set_xlabel("hours per year"); axes[0].set_ylabel("wind capacity factor")
    axes[0].set_title("Duration curves: aggregation flattens, but doesn't lift the floor much"); axes[0].legend()
    axes[1].hist(n_windy, bins=np.arange(19) - 0.5, density=True, color="#1f5fa8")
    axes[1].set_xlabel("number of the 17 countries with CF > 25% in the same hour")
    axes[1].set_title("Is it all-or-nothing? (share of hours)")
    x_ = agg["Europe-17"].to_numpy()
    axes[2].hist(x_, bins=60, density=True, alpha=0.6, label="Europe-17")
    axes[2].hist(agg["DE"].to_numpy(), bins=60, density=True, alpha=0.5, label="DE")
    axes[2].set_xlabel("capacity factor"); axes[2].set_title("Hourly CF distribution"); axes[2].legend()
    fig.savefig(V.OUT / "13_wind_aggregation.png", bbox_inches="tight", dpi=130)

    # 3 lull persistence: longest run below threshold vs threshold
    fig, ax = plt.subplots(figsize=(7, 4))
    th = np.linspace(0.03, 0.30, 28)
    lr = {}
    for g in ["SE", "DE", "GB", "Nordics", "Europe-17"]:
        a = agg[g].to_numpy()
        lr[g] = [max(runs(a < t), default=0) / 24 for t in th]
        ax.plot(th, lr[g], label=g)
    ax.set_xlabel("capacity factor threshold"); ax.set_ylabel("longest continuous spell below threshold, days")
    ax.set_title("Wind lulls 1980-2024: longest spell below threshold"); ax.legend()
    fig.savefig(V.OUT / "14_wind_lulls.png", bbox_inches="tight", dpi=130)
    pd.DataFrame(lr, index=th.round(2)).round(1).to_csv(V.OUT / "wind_lulls_days.csv")

    # 4 joint surplus: can a surplus be exported, or is everyone long at once?
    gen = V.vre_generation(wind, pv, load, 1.5, V.DEFAULT_WIND_SHARE)
    res = (load[C] - gen[C]).to_numpy()
    surplus_c = res < 0
    tot = res.sum(axis=1)
    rows = []
    for i, c in enumerate(C):
        own = np.clip(-res[:, i], 0, None)
        exportable = own * (tot > 0)          # Europe as a whole still short -> surplus usable elsewhere
        rows.append({"country": c, "own_surplus_TWh_yr": own.sum() / years / 1e6,
                     "share_usable_elsewhere": exportable.sum() / own.sum()})
    js = pd.DataFrame(rows)
    js.to_csv(V.OUT / "wind_joint_surplus.csv", index=False)
    n_sur = surplus_c.sum(axis=1)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    axes[0].hist(n_sur, bins=np.arange(19) - 0.5, density=True, color="#e9a03b")
    axes[0].set_xlabel("countries in surplus in the same hour (1.5x, 70% wind)")
    axes[0].set_title("Surplus is highly simultaneous")
    axes[1].barh(js.country, js.share_usable_elsewhere, color="#2a9d8f")
    axes[1].set_xlabel("share of a country's surplus that Europe could absorb (copper plate)")
    axes[1].set_title("Exports help only while someone else is short")
    fig.savefig(V.OUT / "15_joint_surplus.png", bbox_inches="tight", dpi=130)

    pd.set_option("display.width", 200)
    print(f"decorrelation length ~{L:.0f} km")
    print(st.round(3).to_string(index=False)); print(some.T.round(2).to_string())
    print("hours/yr with >=15 of 17 countries in surplus:", round((n_sur >= 15).sum() / years),
          "| Europe-total surplus hours/yr:", round((tot < 0).sum() / years))
    print(js.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
