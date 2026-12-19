"""Soaking up surplus: value of (pumped-hydro-like) storage added to VRE systems.

For Europe-17 copper plate at VRE overbuild k, add storage with pump power P (GW, charge = discharge),
energy E (TWh) and round-trip efficiency ETA. Greedy dispatch: charge from any surplus, discharge into any
deficit. What's left is covered by clean H2 backup (screening curves, 06_system_cost.py B5).

S1 ETA 0.75 (pumped hydro, losses on charging). Results with ETA 0.4 (power-to-H2-to-power) are also reported.
S2 Storage cost, 50 y life, 7 % WACC (CRF 0.0725):
     power (pumps/turbines, tunnels) 1000 EUR/kW + 1.5 % FOM -> ~88 EUR/kW-yr
     energy (reservoir) three cases: 5 / 20 / 50 EUR/kWh  ->  0.36 / 1.45 / 3.6 EUR/kWh-yr
     (Large seasonal pumped hydro is estimated at roughly 1-200 USD/kWh energy cost depending on the site,
      Hunt et al. 2020, Nat. Commun. 11:947; daily PHS with small reservoirs is much higher per kWh.)
S3 Greedy dispatch (no foresight) understates storage value somewhat vs an optimised LP.
S4 Starts half full. Copper plate; no reservoir inflow (pure pumped storage, not natural hydro).
Outputs out/storage_value.csv, out/16_storage_value.png
"""
import importlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import vre_lib as V

SC = importlib.import_module("06_system_cost")
POWER_KWYR = 1000 * 0.0725 + 15
ENERGY_KWHYR = {"5 EUR/kWh": 5 * 0.0725, "20 EUR/kWh": 20 * 0.0725, "50 EUR/kWh": 50 * 0.0725}


def dispatch(r, p_mw, e_mwh, eta):
    soc = 0.5 * e_mwh
    out = np.empty_like(r)
    for t in range(len(r)):
        x = r[t]
        if x < 0:                                   # surplus -> charge
            ch = min(-x, p_mw, (e_mwh - soc) / eta)
            soc += ch * eta
            out[t] = x + ch                         # remaining (negative) = curtailed
        else:
            dis = min(x, p_mw, soc)
            soc -= dis
            out[t] = x - dis
    return out


def main():
    wind, pv, load = V.load_data()
    years = len(load) / 8760
    L, gw, gp, capw, capp = SC.region_inputs(wind, pv, load, V.COUNTRIES)
    ws = V.DEFAULT_WIND_SHARE
    techs = SC.backups("clean", 0)
    load_mwh = L.sum() / years
    rows = []
    for k in [1.0, 1.25, 1.5]:
        r = L - k * (ws * gw + (1 - ws) * gp)
        vre_cost = (k * ws * capw * SC.WIND_KWYR + k * (1 - ws) * capp * SC.PV_KWYR) * 1000
        for eta in [0.75, 0.4]:
            for P in [0, 50, 100, 200]:
                for E in ([0] if P == 0 else [0.5, 5, 20, 50]):
                    out = dispatch(r, P * 1e3, E * 1e6, eta) if P else r
                    bc, bmw, _, en = SC.backup_cost(np.clip(out, 0, None), years, techs)
                    row = {"k": k, "eta": eta, "P_GW": P, "E_TWh": E,
                           "backup_GW": bmw / 1e3, "backup_TWh_yr": sum(en.values()) / 1e6 if en else 0,
                           "curtailed_TWh_yr": np.clip(-out, 0, None).sum() / years / 1e6,
                           "stored_in_TWh_yr": (np.clip(-r, 0, None).sum() - np.clip(-out, 0, None).sum()) / years / 1e6,
                           "cycles_per_yr": ((np.clip(-r, 0, None).sum() - np.clip(-out, 0, None).sum()) / years
                                             * eta / (E * 1e6)) if E else 0,
                           "vre_plus_backup_EUR_MWh": (vre_cost + bc) / load_mwh}
                    for lab, ekwyr in ENERGY_KWHYR.items():
                        st = (P * 1e6 * POWER_KWYR + E * 1e9 * ekwyr)
                        row[f"total_EUR_MWh @ {lab}"] = (vre_cost + bc + st) / load_mwh
                    rows.append(row)
            print("done k", k, "eta", eta)
    df = pd.DataFrame(rows)
    df.to_csv(V.OUT / "storage_value.csv", index=False)
    pd.set_option("display.width", 250)
    print(df.round(2).to_string(index=False))

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2), sharey=True)
    for ax, lab in zip(axes, ENERGY_KWHYR):
        for k, c in zip([1.0, 1.25, 1.5], ["#c4473a", "#e9a03b", "#1f5fa8"]):
            for P, ls in [(100, "-"), (200, "--")]:
                d = df[(df.k == k) & (df.eta == 0.75) & ((df.P_GW == P) | (df.P_GW == 0))].sort_values("E_TWh")
                ax.plot(d.E_TWh, d[f"total_EUR_MWh @ {lab}"], ls, marker="o", ms=3, color=c,
                        label=f"VRE {k}x, pumps {P} GW")
        ax.set_xscale("symlog", linthresh=0.5); ax.set_xlabel("storage energy, TWh (0 = none)")
        ax.set_title(f"reservoir cost {lab}, pumps 1000 EUR/kW, eta 75%", fontsize=9)
    axes[0].set_ylabel("system cost EUR/MWh (VRE + storage + H2 backup)")
    axes[0].legend(fontsize=7)
    fig.text(0.01, 0.0, "S1-S4 in 10_storage_value.py; Europe-17 copper plate, 45 weather years, greedy dispatch.",
             fontsize=6, color="0.4")
    fig.savefig(V.OUT / "16_storage_value.png", bbox_inches="tight", dpi=130)


if __name__ == "__main__":
    main()
