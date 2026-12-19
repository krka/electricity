"""Shared model code and ALL assumptions (labelled A1..A9). Imported by 04/05 scripts."""
import pathlib
from dataclasses import dataclass

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROC, OUT = ROOT / "data" / "processed", ROOT / "out"

COUNTRIES = ["SE", "NO", "DK", "FI", "DE", "FR", "GB", "NL", "BE", "AT",
             "PL", "CZ", "CH", "ES", "PT", "IT", "IE"]
NORDIC = ["SE", "NO", "DK", "FI"]
REGIONS = {"Europe (copper plate)": COUNTRIES, "Nordics (copper plate)": NORDIC}

# A1 Scenario: every country builds wind+solar so that its MEAN annual VRE output over the
#    whole 1980-2024 record = OVERBUILD x its mean annual load. Scaling uses the long-run
#    mean, not each year, so inter-annual variability is kept.
# A2 Wind share of VRE *energy* is the same in every country (default 70 %). Wind = Renewables.ninja
#    "current fleet" total on+offshore profile; PV = national profile. No new siting assumptions.
# A3 Regional cases use exactly the same per-country fleets as the isolated case; "copper plate"
#    only adds unlimited lossless transmission. Differences are purely from geographic smoothing.
# A4 No hydro, nuclear, demand response, sector coupling or imports from outside the 17 countries.
#    The Nordic case is deliberately artificial: it asks what storage a wind/solar-only Nordic
#    system would need, to compare with the hydro reservoirs it actually has.
# A5 Load: see 02_prepare.py ASSUMPTION L1 (2015-19 load shapes recycled over 45 weather years;
#    weather-load correlation lost -> optimistic in cold windless spells). Load held at 2015-19 level
#    (no electrification growth).
DEFAULT_OVERBUILD, DEFAULT_WIND_SHARE = 1.0, 0.7
OVERBUILDS = [1.0, 1.25, 1.5, 2.0]
WIND_SHARES = [0.5, 0.7, 0.9]
# A6 Storage round-trip efficiency applied on charging. 1.0 = ideal bound; 0.8 ~ batteries/pumped hydro;
#    0.4 ~ power-to-hydrogen-to-power.
EFFICIENCIES = [1.0, 0.8, 0.4]

# A7 Reference volumes for comparison.
SE_HYDRO_RESERVOIR_TWH = 34
NORDIC_HYDRO_RESERVOIR_TWH = 120
GLOBAL_BATTERY_PRODUCTION_TWH_PER_YR = 1.5   # ~1-2 TWh/yr cell production (2024-25)
BATTERY_MAX_GAP_H = 8                        # A8 slice is "battery-suitable" if no deficit run above it exceeds this


# A9 Screening-curve costs for FOSSIL-FREE firm capacity (EUR/kW-yr annualised fixed incl. FOM, EUR/MWh variable).
#    Nuclear: 8000 EUR/kW overnight, 7 % WACC, 60 y (CRF 0.071) + 120 FOM -> ~690; fuel+VOM 10.
#    H2-CCGT: 1000 EUR/kW, 7 %, 30 y + FOM -> ~110; H2 at 100 EUR/MWh_th / 57 % -> ~180.
#    H2-OCGT/engines: 500 EUR/kW -> ~55; 100 / 36 % -> ~280.
@dataclass(frozen=True)
class Tech:
    name: str
    fixed: float  # EUR/kW-yr
    var: float    # EUR/MWh


TECHS = [Tech("baseload (nuclear)", 690, 10), Tech("mid-merit (H2-CCGT)", 110, 180),
         Tech("peaking (H2-OCGT)", 55, 280)]


def crossover(a: Tech, b: Tech) -> float:
    """Hours/yr above which a (higher fixed) beats b."""
    return (a.fixed - b.fixed) * 1000 / (b.var - a.var)


H_BASE = crossover(TECHS[0], TECHS[1])   # ~3400 h
H_MID = crossover(TECHS[1], TECHS[2])    # ~550 h


def load_data():
    wind = pd.read_pickle(PROC / "cf_wind.pkl")
    pv = pd.read_pickle(PROC / "cf_pv.pkl")
    load = pd.read_pickle(PROC / "load_synth.pkl")
    return wind, pv, load


def vre_generation(wind, pv, load, overbuild, wind_share):
    """Per-country VRE MW series under A1/A2."""
    lbar = load.mean()
    return overbuild * lbar * (wind_share * wind / wind.mean() + (1 - wind_share) * pv / pv.mean())


def storage_need(residual_mw: np.ndarray, eff: float):
    """Minimum storage energy (MWh) to serve all deficits, charging only from surplus (A6).

    Lindley recursion D_t = max(0, D_{t-1} + x_t) with x = deficit - eff*surplus, where D is the
    depletion below full. Vectorised as D = S - min(0, cummin(S)), S = cumsum(x).
    Returns dict with storage MWh, spilled surplus MWh, depletion series, feasibility flag.
    """
    deficit = np.clip(residual_mw, 0, None)
    surplus = np.clip(-residual_mw, 0, None)
    x = deficit - eff * surplus
    s = np.cumsum(x, dtype="float64")
    d = s - np.minimum(0, np.minimum.accumulate(s))
    prev = np.concatenate([[0.0], d[:-1]])
    spilled_charge = np.clip(-(prev + x), 0, None)          # in storage-energy units
    feasible = x.mean() < 0 or eff == 1.0 and abs(x.mean()) < 1e-6 * deficit.mean()
    return {"storage_mwh": d.max(), "depletion": d, "spilled_mwh": spilled_charge.sum() / eff,
            "feasible": bool(feasible), "net_mean": x.mean()}


def longest_run(mask: np.ndarray):
    """Length (h) and start index of the longest run of True."""
    if not mask.any():
        return 0, -1
    m = np.concatenate([[0], mask.astype(np.int8), [0]])
    dm = np.diff(m)
    starts, ends = np.flatnonzero(dm == 1), np.flatnonzero(dm == -1)
    lens = ends - starts
    i = lens.argmax()
    return int(lens[i]), int(starts[i])


def episode_of_max(depletion: np.ndarray):
    """Start/end index of the drawdown that sets the storage requirement (last full -> emptiest)."""
    end = int(depletion.argmax())
    full = np.flatnonzero(depletion[:end] <= 0)
    start = int(full[-1]) + 1 if len(full) else 0
    return start, end


def bands(residual_mw: np.ndarray, years: float, n_levels=400):
    """Split the positive residual-load duration curve into horizontal bands (A8, A9).

    For each level y the slice [y, y+dy] runs h(y) = hours/yr with residual > y. Slice is:
      battery-suitable if the longest continuous run above y (over all years) <= BATTERY_MAX_GAP_H,
      else baseload if h >= H_BASE, mid-merit if h >= H_MID, else peaking.
    Returns DataFrame of levels and band label, plus capacity (MW) and energy (MWh/yr) per band.
    """
    top = residual_mw.max()
    if top <= 0:
        return pd.DataFrame(), {}
    levels = np.linspace(0, top, n_levels, endpoint=False)
    dy = top / n_levels
    rows = []
    for y in levels:
        above = residual_mw > y
        h = above.sum() / years
        run, _ = longest_run(above)
        if run <= BATTERY_MAX_GAP_H:
            band = "battery (short gaps)"
        elif h >= H_BASE:
            band = TECHS[0].name
        elif h >= H_MID:
            band = TECHS[1].name
        else:
            band = TECHS[2].name
        rows.append((y, h, run, band))
    df = pd.DataFrame(rows, columns=["level_mw", "hours_per_yr", "longest_run_h", "band"])
    floor = max(0.0, residual_mw.min())
    summary = {"always_positive_floor_mw": floor}
    for b, g in df.groupby("band"):
        summary[f"{b} | MW"] = len(g) * dy
        summary[f"{b} | MWh/yr"] = (g["hours_per_yr"] * dy).sum()
    return df, summary
