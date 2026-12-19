"""Decision-tree branches: system cost / CO2 for VRE x nuclear x backup choices.

For each (VRE overbuild k, nuclear capacity n) on a grid:
  residual after VRE r = load - vre
  nuclear output = clip(r, 0, n)       # B1: nuclear load-follows freely down to 0 (optimistic; real min ~50%)
  remaining R = clip(r - n, 0)         # covered by backup technologies, chosen per slice of the duration
                                        # curve as the cheapest (screening curve, exact over all hours)
  total cost = VRE fixed + nuclear fixed + nuclear fuel + backup fixed+var; divided by load MWh
No storage in this script (batteries/H2 storage would trim peaks; see 04 for storage volumes).

COST ASSUMPTIONS (B2..B5), EUR 2025, 7 % WACC:
  B2 Onshore wind 1300 EUR/kW, 25 y, FOM 30 -> 142 EUR/kW-yr. PV 600 EUR/kW, 25 y, FOM 12 -> 63 EUR/kW-yr.
  B3 Nuclear 'base' 690 EUR/kW-yr (8000 EUR/kW) + 10 EUR/MWh; 'cheap' 475 (5000 EUR/kW).
     Fleet availability 90 %: n is AVAILABLE capacity, installed = n / 0.9.
  B4 Fossil backups: gas 35 EUR/MWh_th, coal 10 EUR/MWh_th, CO2 price P (80 or 200 EUR/t).
     OCGT 55 EUR/kW-yr, 38 %, 0.53 t/MWh. CCGT 100, 58 %, 0.35 t/MWh. Coal 200, 40 %, 0.85 t/MWh.
  B5 Clean backups: H2-OCGT / H2-CCGT from vre_lib A9 (H2 at 100 EUR/MWh_th, delivered).
Environmental side metrics (B6, rough): land wind 0.3 km2/MW (spacing, mostly co-usable), PV 0.015 km2/MW;
  spent fuel ~22 t heavy metal per GW-yr of nuclear output.
"""
import numpy as np
import pandas as pd

import vre_lib as V

WIND_KWYR, PV_KWYR = 142, 63
NUC = {"base": 690, "cheap": 475}
NUC_VAR, NUC_AVAIL = 10, 0.9


def backups(kind, co2):
    if kind == "clean":
        return [("H2-OCGT", 55, 280, 0.0), ("H2-CCGT", 110, 180, 0.0)]
    return [("gas OCGT", 55, 35 / 0.38 + 0.53 * co2, 0.53),
            ("gas CCGT", 100, 35 / 0.58 + 0.35 * co2, 0.35),
            ("coal", 200, 10 / 0.40 + 0.85 * co2, 0.85)]


def backup_cost(R, years, techs):
    """Exact screening-curve cost to serve R>=0 (MW hourly). Returns EUR/yr, MW, CO2 t/yr, energy by tech."""
    s = np.sort(R[R > 0])[::-1]
    if len(s) == 0:
        return 0.0, 0.0, 0.0, {}
    dy = s - np.append(s[1:], 0.0)               # slice heights (MW)
    h = np.arange(1, len(s) + 1) / years         # hours/yr each slice runs
    F = np.array([t[1] * 1000 for t in techs])[:, None]
    v = np.array([t[2] for t in techs])[:, None]
    c = F + v * h[None, :]                        # EUR per MW of slice per yr
    best = c.argmin(axis=0)
    cost = (c[best, np.arange(len(h))] * dy).sum()
    energy = {techs[i][0]: (dy * h)[best == i].sum() for i in range(len(techs))}
    co2 = sum(energy[t[0]] * t[3] for t in techs)
    return cost, s[0], co2, energy


def evaluate(load, gen_unit_w, gen_unit_p, cap_w_unit, cap_p_unit, k, n_frac, ws, years, nuc_cost, techs):
    lbar = load.mean()
    vre = k * (ws * gen_unit_w + (1 - ws) * gen_unit_p)
    r = load - vre
    n = n_frac * lbar
    nuc_out = np.clip(r, 0, n)
    R = np.clip(r - n, 0, None)
    bc, bmw, co2, energy = backup_cost(R, years, techs)
    cap_w, cap_p = k * ws * cap_w_unit, k * (1 - ws) * cap_p_unit
    cost_vre = (cap_w * WIND_KWYR + cap_p * PV_KWYR) * 1000
    cost_nuc = n / NUC_AVAIL * nuc_cost * 1000 + nuc_out.sum() / years * NUC_VAR
    load_mwh = load.sum() / years
    return {"k": k, "nuclear_frac": n_frac,
            "cost_EUR_per_MWh": (cost_vre + cost_nuc + bc) / load_mwh,
            "vre_EUR_per_MWh": cost_vre / load_mwh, "nuc_EUR_per_MWh": cost_nuc / load_mwh,
            "backup_EUR_per_MWh": bc / load_mwh, "backup_GW": bmw / 1e3,
            "nuclear_cf": nuc_out.mean() / (n / NUC_AVAIL) if n > 0 else np.nan,
            "co2_g_per_kWh": co2 / load_mwh * 1000,
            "curtailed_share": np.clip(-r, 0, None).sum() / years / load_mwh,  # VRE surplus / load
            "backup_share": sum(energy.values()) / load_mwh if energy else 0.0,
            "wind_GW": cap_w / 1e3, "pv_GW": cap_p / 1e3,
            "land_km2": cap_w * 0.3 + cap_p * 0.015,
            "spent_fuel_t_per_yr": nuc_out.sum() / years / 1e3 / 8760 * 22}


def region_inputs(wind, pv, load, members):
    """Unit (k=1, single tech) generation and capacities so that each country's tech supplies its mean load."""
    L = load[members].sum(axis=1).to_numpy("float64")
    gw = (load[members].mean() * wind[members] / wind[members].mean()).sum(axis=1).to_numpy("float64")
    gp = (load[members].mean() * pv[members] / pv[members].mean()).sum(axis=1).to_numpy("float64")
    capw = (load[members].mean() / wind[members].mean()).sum()
    capp = (load[members].mean() / pv[members].mean()).sum()
    return L, gw, gp, capw, capp


def main():
    wind, pv, load = V.load_data()
    years = len(load) / 8760
    ks = [0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0]
    ns = np.round(np.arange(0, 1.61, 0.1), 2)
    cases = [("clean", 0, "base"), ("clean", 0, "cheap"), ("fossil", 80, "base"), ("fossil", 200, "base")]
    rows = []
    for region, members in [("Europe (copper plate)", V.COUNTRIES), ("Nordics (copper plate)", V.NORDIC)]:
        L, gw, gp, capw, capp = region_inputs(wind, pv, load, members)
        for kind, co2, nuc in cases:
            techs = backups(kind, co2)
            for k in ks:
                for n in ns:
                    row = evaluate(L, gw, gp, capw, capp, k, n, V.DEFAULT_WIND_SHARE, years, NUC[nuc], techs)
                    rows.append({"region": region, "backup": kind, "co2_price": co2, "nuclear_cost": nuc} | row)
        print("done", region)
    df = pd.DataFrame(rows)
    df.to_csv(V.OUT / "system_cost_grid.csv", index=False)

    # named branches for the decision tree (Europe)
    eu = df[df.region == "Europe (copper plate)"]
    def pick(kind, co2, nuc, k=None, n=None):
        d = eu[(eu.backup == kind) & (eu.co2_price == co2) & (eu.nuclear_cost == nuc)]
        if k is not None:
            d = d[d.k == k]
        if n is not None:
            d = d[d.nuclear_frac == n]
        return d.loc[d.cost_EUR_per_MWh.idxmin()]
    branches = {
        "A1 100% nuclear (n sized to peak load, no backup)": pick("clean", 0, "base", k=0, n=1.5),
        "A2 nuclear + H2 peakers (best n, no VRE)": pick("clean", 0, "base", k=0),
        "A3 same, cheap nuclear": pick("clean", 0, "cheap", k=0),
        "B1 VRE 1.5x + H2 backup only": pick("clean", 0, "base", k=1.5, n=0),
        "B2 VRE 1.5x + best nuclear + H2": pick("clean", 0, "base", k=1.5),
        "B3 VRE 1.5x + fossil backup, CO2 80": pick("fossil", 80, "base", k=1.5, n=0),
        "B4 VRE 1.0x + fossil backup, CO2 80": pick("fossil", 80, "base", k=1.0, n=0),
        "C1 cost-optimal mix, clean, base nuclear": pick("clean", 0, "base"),
        "C2 cost-optimal mix, clean, cheap nuclear": pick("clean", 0, "cheap"),
        "C3 cost-optimal mix, fossil allowed, CO2 80": pick("fossil", 80, "base"),
        "C4 cost-optimal mix, fossil allowed, CO2 200": pick("fossil", 200, "base"),
        "D0 today-like fossil: no VRE/nuclear, CO2 80": pick("fossil", 80, "base", k=0, n=0),
    }
    # A1 sized exactly to peak load (grid step would round 1.446x up to 1.5x)
    L, gw, gp, capw, capp = region_inputs(wind, pv, load, V.COUNTRIES)
    n_exact = L.max() / L.mean()
    a1 = evaluate(L, gw, gp, capw, capp, 0, n_exact, V.DEFAULT_WIND_SHARE, years, NUC["base"], backups("clean", 0))
    branches["A1 100% nuclear (n sized to peak load, no backup)"] = pd.Series(
        {"region": "Europe (copper plate)", "backup": "clean", "co2_price": 0, "nuclear_cost": "base"} | a1)
    out = pd.DataFrame(branches).T[["k", "nuclear_frac", "cost_EUR_per_MWh", "vre_EUR_per_MWh", "nuc_EUR_per_MWh",
                                     "backup_EUR_per_MWh", "backup_GW", "nuclear_cf", "co2_g_per_kWh",
                                     "curtailed_share", "backup_share", "land_km2", "spent_fuel_t_per_yr"]]
    out.to_csv(V.OUT / "decision_branches.csv")
    pd.set_option("display.width", 250)
    print(out.astype(float).round(2).to_string())


if __name__ == "__main__":
    main()
