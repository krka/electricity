"""Run all scenarios. Writes out/scenarios.csv, out/storage_by_year.csv, out/bands_*.csv, out/series.pkl."""
import numpy as np
import pandas as pd

import vre_lib as V


def metrics(name, kind, load_mw, gen_mw, overbuild, wind_share, years, index):
    r = load_mw - gen_mw
    lbar = load_mw.mean()
    run, start = V.longest_run(r > 0)
    row = {"region": name, "kind": kind, "overbuild": overbuild, "wind_share": wind_share,
           "mean_load_GW": lbar / 1e3, "annual_load_TWh": load_mw.sum() / years / 1e6,
           "peak_residual_GW": r.max() / 1e3, "peak_residual_x_meanload": r.max() / lbar,
           "deficit_h_per_yr": (r > 0).sum() / years,
           "deficit_TWh_per_yr": np.clip(r, 0, None).sum() / years / 1e6,
           "surplus_TWh_per_yr": np.clip(-r, 0, None).sum() / years / 1e6,
           "longest_deficit_h": run, "longest_deficit_start": str(index[start]) if start >= 0 else ""}
    for eff in V.EFFICIENCIES:
        s = V.storage_need(r, eff)
        a, b = V.episode_of_max(s["depletion"])
        row |= {f"storage_TWh_eff{eff}": s["storage_mwh"] / 1e6 if s["feasible"] else np.inf,
                f"storage_days_eff{eff}": s["storage_mwh"] / lbar / 24 if s["feasible"] else np.inf,
                f"curtailed_TWh_per_yr_eff{eff}": s["spilled_mwh"] / years / 1e6 if s["feasible"] else np.nan,
                f"drawdown_days_eff{eff}": (b - a) / 24 if s["feasible"] else np.nan,
                f"drawdown_start_eff{eff}": str(index[a]) if s["feasible"] else ""}
    return row, r


def main():
    wind, pv, load = V.load_data()
    years = len(load) / 8760
    idx = load.index
    rows, per_year, keep = [], [], {}
    for ob in V.OVERBUILDS:
        for ws in V.WIND_SHARES:
            gen = V.vre_generation(wind, pv, load, ob, ws)
            for c in V.COUNTRIES:
                row, r = metrics(c, "isolated", load[c].to_numpy("float64"), gen[c].to_numpy("float64"),
                                 ob, ws, years, idx)
                rows.append(row)
                if (ob, ws) == (V.DEFAULT_OVERBUILD, V.DEFAULT_WIND_SHARE) or c == "SE":
                    keep[(c, ob, ws)] = r.astype("float32")
            for name, members in V.REGIONS.items():
                row, r = metrics(name, "region", load[members].sum(axis=1).to_numpy("float64"),
                                 gen[members].sum(axis=1).to_numpy("float64"), ob, ws, years, idx)
                rows.append(row)
                keep[(name, ob, ws)] = r.astype("float32")
                # storage need if each weather year had to balance on its own (typical 1-yr study)
                if ws == V.DEFAULT_WIND_SHARE:
                    for y in sorted(set(idx.year)):
                        m = idx.year == y
                        s = V.storage_need(r[m], 1.0)
                        per_year.append({"region": name, "overbuild": ob, "year": y,
                                         "storage_TWh_eff1.0_within_year": s["storage_mwh"] / 1e6,
                                         "net_TWh": -r[m].sum() / 1e6})
            print(f"done overbuild={ob} wind_share={ws}")
    df = pd.DataFrame(rows)
    # sum of isolated-country needs (no sharing) for comparison with copper plate
    iso = df[df.kind == "isolated"].copy()
    iso["group"] = np.where(iso.region.isin(V.NORDIC), "Nordics", "other")
    agg_cols = [c for c in df.columns if c.startswith("storage_TWh") or c.startswith("curtailed")
                or c in ("deficit_TWh_per_yr", "surplus_TWh_per_yr", "annual_load_TWh")]
    for label, sub in (("Europe (sum of isolated)", iso), ("Nordics (sum of isolated)", iso[iso.group == "Nordics"])):
        g = sub.groupby(["overbuild", "wind_share"])[agg_cols].sum().reset_index()
        g["region"], g["kind"] = label, "sum_isolated"
        g["peak_residual_GW"] = sub.groupby(["overbuild", "wind_share"])["peak_residual_GW"].sum().to_numpy()
        df = pd.concat([df, g], ignore_index=True)
    V.OUT.mkdir(exist_ok=True)
    df.to_csv(V.OUT / "scenarios.csv", index=False)
    pd.DataFrame(per_year).to_csv(V.OUT / "storage_by_year.csv", index=False)
    pd.to_pickle({"index": idx, "series": keep}, V.OUT / "series.pkl")

    for name in ["Europe (copper plate)", "Nordics (copper plate)", "SE", "DE"]:
        r = keep[(name, V.DEFAULT_OVERBUILD, V.DEFAULT_WIND_SHARE)].astype("float64")
        bdf, summ = V.bands(r, years)
        bdf.to_csv(V.OUT / f"bands_{name.split()[0]}.csv", index=False)
        print(name, {k: round(v / 1e3, 1) for k, v in summ.items()}, "(GW / GWh/yr)")


if __name__ == "__main__":
    main()
