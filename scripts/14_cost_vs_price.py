"""Cost vs price: real Swedish day-ahead prices (OPSD, SE1-SE4, 2015-2020) vs modelled system costs.

P1 Prices are hourly day-ahead (Nord Pool via OPSD, EUR/MWh). 2021-2025 (crisis years) are NOT included:
   OPSD ends in 2020. They can be added from the ENTSO-E Transparency Platform (free API key).
P2 Conversion for readers: 1 EUR/MWh ~ 1.1 ore/kWh at ~11 SEK/EUR (rounded; 2015-20 rates were ~9.4-10.6).
Outputs: out/cost_vs_price.json, article/img/16_cost_vs_price.svg, article/img/17_price_shape.svg
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import vre_lib as V

ART = V.ROOT / "article" / "img"
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "svg.fonttype": "none"})
ZONES = ["SE_1", "SE_2", "SE_3", "SE_4"]


def main():
    cols = [f"{z}_price_day_ahead" for z in ZONES] + ["SE_load_actual_entsoe_transparency"]
    df = pd.read_csv(V.ROOT / "data" / "raw" / "opsd_60min.csv", usecols=["utc_timestamp"] + cols,
                     index_col=0, parse_dates=True).loc["2015":"2020"]
    df = df[cols]                     # usecols returns file order; select explicitly before renaming
    df.columns = ZONES + ["load"]
    R = {}
    ann = df[ZONES].groupby(df.index.year).mean().round(1)
    R["annual_mean_EUR_MWh"] = ann.to_dict(orient="index")
    p3 = df["SE_3"].dropna()
    R["SE3_percentiles"] = {f"p{q}": round(float(np.percentile(p3, q)), 1) for q in [1, 10, 50, 90, 99]}
    R["SE3_min"], R["SE3_max"] = round(float(p3.min()), 1), round(float(p3.max()), 1)
    R["SE3_max_over_min_positive_p1"] = round(float(p3.max() / max(np.percentile(p3, 1), 1)), 1)
    # how much of a consumption-weighted bill comes from the most expensive hours (SE3 price, SE load)
    j = df[["SE_3", "load"]].dropna()
    spend = (j.SE_3 * j.load)
    order = j.SE_3.sort_values(ascending=False).index
    cum = spend.loc[order].cumsum() / spend.sum()
    n = len(order)
    R["share_of_spend_top_1pct_hours"] = round(float(cum.iloc[int(n * 0.01)]), 3)
    R["share_of_spend_top_10pct_hours"] = round(float(cum.iloc[int(n * 0.10)]), 3)
    # year-to-year spread vs mix-choice spread
    ym = ann["SE_3"]
    R["SE3_annual_min_max"] = [float(ym.min()), float(ym.max())]
    b = pd.read_csv(V.OUT / "decision_branches.csv", index_col=0)
    R["model_cost_range"] = [round(float(b.cost_EUR_per_MWh.min())), round(float(b.cost_EUR_per_MWh.max()))]
    (V.OUT / "cost_vs_price.json").write_text(json.dumps(R, indent=1))
    print(json.dumps(R, indent=1))

    # chart 16: hourly SE3 price distribution vs modelled system cost band
    fig, ax = plt.subplots(figsize=(9, 4))
    d = p3.resample("D").mean()
    ax.plot(d.index, d, color="#555", lw=0.6, label="SE3 day-ahead price, daily average (measured)")
    ax.axhspan(70, 140, color="#2a9d8f", alpha=0.18, label="modelled long-run system cost range (€70–140)")
    ax.axhspan(100, 105, color="#2a9d8f", alpha=0.5, label="difference between near-optimal mixes (~€5)")
    ax.set_ylabel("€/MWh  (×1.1 ≈ öre/kWh)")
    ax.set_title("Prices move far more than the cost differences between technology mixes", fontweight="bold", fontsize=12)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    fig.savefig(ART / "16_cost_vs_price.svg", bbox_inches="tight")
    fig.savefig(V.OUT / "article_16_cost_vs_price.png", bbox_inches="tight", dpi=80)
    plt.close(fig)

    # chart 17: where the money goes: share of annual spend vs share of hours
    fig, ax = plt.subplots(figsize=(6.5, 4))
    x = np.arange(1, n + 1) / n * 100
    ax.plot(x, cum.to_numpy() * 100, color="#1f5fa8", lw=2)
    ax.plot([0, 100], [0, 100], color="#999", ls="--", lw=1, label="if every hour cost the same")
    ax.set_xscale("log"); ax.set_xlim(0.1, 100)
    ax.set_xlabel("most expensive hours, % of all hours (log)"); ax.set_ylabel("% of total spend")
    ax.set_title("SE3 2015–20: share of spend in the priciest hours", fontweight="bold", fontsize=12)
    ax.legend(frameon=False)
    fig.savefig(ART / "17_price_shape.svg", bbox_inches="tight")
    fig.savefig(V.OUT / "article_17_price_shape.png", bbox_inches="tight", dpi=80)
    plt.close(fig)


if __name__ == "__main__":
    main()
