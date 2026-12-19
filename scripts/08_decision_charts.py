"""Charts for the decision tree: cost surface (VRE x nuclear) and branch comparison."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import vre_lib as V

NOTE = "Costs/assumptions B1-B6 in 06_system_cost.py; no storage, copper plate, 45 weather years."


def main():
    g = pd.read_csv(V.OUT / "system_cost_grid.csv")
    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    for ax, (kind, co2, nuc, title) in zip(axes, [("clean", 0, "base", "fossil-free, nuclear 8000 EUR/kW"),
                                                  ("clean", 0, "cheap", "fossil-free, nuclear 5000 EUR/kW"),
                                                  ("fossil", 80, "base", "gas/coal backup allowed, CO2 80 EUR/t")]):
        d = g[(g.region == "Europe (copper plate)") & (g.backup == kind) & (g.co2_price == co2) & (g.nuclear_cost == nuc)]
        p = d.pivot(index="nuclear_frac", columns="k", values="cost_EUR_per_MWh")
        im = ax.imshow(p.to_numpy(), origin="lower", aspect="auto", cmap="RdYlGn_r",
                       vmin=p.min().min(), vmax=p.min().min() * 1.6)
        i, j = np.unravel_index(np.nanargmin(p.to_numpy()), p.shape)
        ax.contour(p.to_numpy(), levels=[p.min().min() * 1.05], colors="k", linewidths=1)
        ax.plot(j, i, "k*", ms=12)
        ax.set_xticks(range(p.shape[1]), p.columns)
        ax.set_yticks(range(0, p.shape[0], 2), p.index[::2])
        ax.set_xlabel("wind+solar output / mean load"); ax.set_ylabel("available nuclear / mean load")
        ax.set_title(f"{title}\nmin {p.min().min():.0f} EUR/MWh; black line = within 5%", fontsize=9)
        ax.grid(False)
        fig.colorbar(im, ax=ax, label="EUR/MWh of load")
    fig.text(0.01, 0.0, NOTE, fontsize=6, color="0.4")
    fig.savefig(V.OUT / "10_cost_surface_europe.png", bbox_inches="tight", dpi=130)

    b = pd.read_csv(V.OUT / "decision_branches.csv", index_col=0)
    fig, ax = plt.subplots(figsize=(10, 5))
    y = np.arange(len(b))
    left = np.zeros(len(b))
    for col, c, lab in [("vre_EUR_per_MWh", "#2a9d8f", "wind+solar"), ("nuc_EUR_per_MWh", "#386cb0", "nuclear"),
                        ("backup_EUR_per_MWh", "#e9a03b", "backup (H2 or fossil)")]:
        ax.barh(y, b[col], left=left, color=c, label=lab)
        left += b[col].to_numpy()
    for yi, (tot, co2) in enumerate(zip(left, b.co2_g_per_kWh)):
        ax.text(tot + 1, yi, f"{tot:.0f}  |  {co2:.0f} gCO2/kWh", va="center", fontsize=7)
    ax.set_yticks(y, b.index, fontsize=7); ax.invert_yaxis()
    ax.set_xlabel("system cost, EUR per MWh of load (excl. grid, storage)")
    ax.set_title("Decision-tree branches, Europe-17 copper plate")
    ax.legend(fontsize=7, loc="lower right"); ax.set_xlim(0, left.max() * 1.35)
    fig.text(0.01, 0.0, NOTE, fontsize=6, color="0.4")
    fig.savefig(V.OUT / "11_branches_europe.png", bbox_inches="tight", dpi=130)

    for region in ["Europe (copper plate)", "Nordics (copper plate)"]:
        d = g[(g.region == region) & (g.backup == "clean") & (g.nuclear_cost == "base")]
        near = d[d.cost_EUR_per_MWh <= d.cost_EUR_per_MWh.min() * 1.05]
        print(region, "min", round(d.cost_EUR_per_MWh.min(), 1), "| within 5%: k",
              sorted(near.k.unique()), "nuclear", near.nuclear_frac.min(), "-", near.nuclear_frac.max())


if __name__ == "__main__":
    main()
