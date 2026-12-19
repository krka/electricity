# A 100% wind+solar Europe: residual load, storage and firmness (1980–2024 weather)

Run everything with `./run_all.sh`. Scripts are in `scripts/` (01 download → 02 prepare → 03 validate → 04 scenarios → 05 charts). All assumptions are labelled A1–A9 in `scripts/vre_lib.py` and L1 in `scripts/02_prepare.py`. Numbers come from `out/scenarios.csv`, `out/bands_summary.csv` and `out/storage_by_year.csv`.

## Data and checks
- **Load**: OPSD `time_series` 2020-10-06 (ENTSO-E actual load), 2015–2019, 17 countries (SE NO DK FI DE FR GB NL BE AT PL CZ CH ES PT IT IE), about 2,830 TWh/yr in total.
- **Weather**: Renewables.ninja national hourly capacity factors for 1980–2024 (MERRA-2, bias-corrected; wind = current fleet on+offshore; PV national). Licence CC BY-NC 4.0.
- **Load check**: OPSD 2019 annual load vs national statistics is within 1–4% for SE, NO, FR, ES, FI, DE and GB. IT is 8% low because ENTSO-E load excludes self-generation. NL 2015 is incomplete in OPSD. See `out/validation_load.csv`.
- **Weather check**: Ninja profiles vs actual OPSD generation 2015–19 give hourly correlations of 0.87–0.97 for wind in most countries (CH 0.67 and IT 0.72 are weaker) and 0.84–0.99 for PV. See `out/validation_ninja_corr.csv`.
- **Event check**: The worst European storage episode the model finds is 27 Nov – 18 Dec 2022, which matches the real Dunkelflaute that winter.

## Key assumptions
- **A1 Sizing**: Each country builds wind+solar so that its *45-year mean* output = overbuild × its mean load. Overbuild is 1.0 / 1.25 / 1.5 / 2.0.
- **A2 Mix**: The wind share of VRE energy is 70% by default (also 50% and 90%), the same in every country.
- **A3 Regions**: Isolated, Nordic and Europe cases use the *same* fleets. "Copper plate" only adds unlimited, lossless transmission.
- **A4 What's left out**: No hydro, nuclear, demand response, sector coupling or electrification growth.
- **L1 Load years**: The 2015–19 load shapes are recycled over the 45 weather years. This **loses the cold-and-still correlation**, so results are *optimistic* for Nordic and French winters.
- **A6 Storage efficiency**: Round-trip efficiency is 100% (ideal bound), 80% (battery / pumped hydro) or 40% (hydrogen). Charging comes only from surplus, and charge power is unlimited, so the energy figures are lower bounds.
- **A8 Battery band**: A load slice counts as battery-suitable only if no deficit run above it lasted more than 8 h in 45 years.
- **A9 Fossil-free screening costs**:

  | Technology | Fixed cost (€/kW-yr) | Variable cost (€/MWh) |
  |---|---|---|
  | Nuclear | 690 | 10 |
  | H2-CCGT | 110 | 180 |
  | H2-OCGT | 55 | 280 |

  The crossovers are 550 h (peaking vs mid-merit) and about 3,400 h (mid-merit vs baseload).

## Findings
1. **Exactly 1× is not a sensible target.** If wind+solar just match annual demand, ideal storage for Europe-17 is about **830 TWh** (Nordics about 125 TWh, SE 53 TWh). The drawdown lasts *decades* (7,500 days). That is the cumulative random walk of year-to-year weather, not a winter problem. With 80% or 40% efficient storage it cannot work at all. *Some overbuild or firm supply is structurally required.*
2. **Overbuild buys storage down steeply, paid in curtailment.**

   | Europe copper plate (70% wind) | 1.25× | 1.5× | 2× |
   |---|---|---|---|
   | Storage, lossless (TWh) | 98 | 39 | 9 |
   | Storage, 40% efficiency / H2 (TWh) | 129 | 51 | 12 |
   | Curtailed (TWh/yr) | 640 | 1,380 | 2,820 |

   At 1.5× and 2×, curtailment is roughly 50% and 100% of demand.
3. **Firm capacity needs barely fall with overbuild.** Peak residual load for Europe-17 is 350 GW at 1×, 294 GW at 1.5× and 248 GW at 2×. Mean load is 323 GW. Wind+solar adds energy, not firmness. Something has to stand behind about 75–90% of mean load. This is the core argument for pricing firmness separately.
4. **What kind of firm capacity, from screening curves.** At 1× the deficit side splits roughly into 95 GW battery-suitable, 86 GW peaking, 104 GW mid-merit and 66 GW baseload (>3,400 h/yr). At 1.5× the baseload band disappears: 95 GW battery-suitable, 113 GW peaking and 87 GW mid-merit. Two caveats:
   - The battery band delivers <1 TWh/yr. It shaves needles, not Dunkelflaute.
   - There is no "always-positive floor": residual load goes negative in every case.

   So baseload has a role only if VRE is *under*-built relative to demand, which fits your NEA plateau point: it is a trade-off, not a winner.
5. **Geographic spreading is worth a lot, but it doesn't solve winter.** At 1.5×, copper-plate Europe vs each country alone:
   - Storage: 39 vs 96 TWh (−59%).
   - Firm need: 294 vs 455 GW (−35%).

   For the Nordics alone: 17 vs 22 TWh, and 48 vs 67 GW. Even continent-wide, the worst spell (Dec 2022) is a 21-day drawdown with deficits on about 115 consecutive hours. Large weather systems cover the whole of Europe.
6. **Sweden and Nordic hydro in context.** A wind+solar-only Nordic system at 1.25–1.5× would need about 17–43 TWh of storage. That is a fraction of the ~120 TWh of Nordic reservoirs, and similar to Sweden's ~34 TWh. At 1× it would need ~124 TWh, about all of it. Caveat: reservoirs are filled by inflow, not by surplus power, and they are already used for dry years. The comparison shows *scale*, not spare capacity. Nordic hydro flexibility is a scarce shared asset, which supports your free-riding point.
7. **Batteries cannot cover seasonal or multi-week gaps.** Europe at 1.5× needs 39–51 TWh. That is 25–35 years of global battery production (~1.5 TWh/yr), against the 8-h battery band of <1 TWh/yr. Long-duration needs must come from hydro, hydrogen, firm plants or demand flexibility.
8. **Single-year studies mislead.** At 1.5×, storage sized on one weather year at a time gives a median of 12 TWh for Europe (range 4–39 TWh), vs 39 TWh over 45 years. The Nordics show a median of 5 TWh vs 17 TWh. You need multi-decade weather.
9. **The mix matters.** A higher wind share cuts northern storage a lot: Nordics at 1.5× need 39 / 17 / 7 TWh at 50 / 70 / 90% wind. Solar's seasonality is anti-correlated with northern demand.

## Comparison with the literature
- **Kittel, Roth & Schill (351 TWh, worst drought 1996/97)**: Our Europe numbers are lower (39–130 TWh at 1.25–1.5×). Reasons: we exclude electrification demand growth, use fixed overbuild instead of cost-optimal capacity, and lose the temperature-load link (L1). Their winter 1996/97 also appears among our bad episodes; Dec 1996 sets the drawdown in several cases.
- **Ruhnau & Qvist (multi-week deficit for Germany)**: For DE alone at 1.5×, the binding drawdown is about 61 days (Dec 1996), while the longest continuous deficit is 140 h (~6 days). This matches their point: individual scarcity periods are short, but they cluster into multi-week energy deficits.

## Limitations and next steps
- **Load model**: Add temperature-dependent load, e.g. regress load on ERA5/ninja temperature and rebuild 1980–2024. This is the most important fix, since it would *increase* winter needs.
- **Transmission**: Add a zonal model with real NTCs (PyPSA, SE1–SE4 + neighbours) between the "isolated" and "copper plate" bounds. This is the optional step in your brief; the residual series are already in `out/series.pkl`.
- **Hydro and storage power**: Add hydro inflow and storage power limits, and optimise capacities instead of fixed ratios.

## Wind across space (`scripts/09_wind_correlation.py`, charts 12–15)
Assumptions W1–W4 are in the script header. Wind only, national current-fleet profiles, aggregates weighted by the main scenario's capacities.

- **Correlation falls with distance.** It drops roughly as exp(−d/540 km). Neighbours move together (NL–BE 0.92, DE–NL 0.81). Beyond ~2,000 km it is essentially zero (SE–PT/ES/IT about −0.02). There is no useful *anti*-correlation, only independence. Bad weather does not push wind somewhere else; it just stops lining up.
- **Not all-or-nothing, but not "always wind somewhere" either.**
  - In the worst hour of 45 years, the *best* of the 17 countries still had a 10% capacity factor.
  - All 17 countries were never below 10% at the same time.
  - But for ~82 h/yr no country exceeds 25%, and for ~34 h/yr at least 12 of 17 countries are below 10%.
  - On average 8 of 17 countries are above 25% in a given hour.
- **Aggregation removes the deep zeros:**

  | Area | Lowest hourly CF | Hours/yr below 10% |
  |---|---|---|
  | DE | 0.1% | 2,150 |
  | SE | 0.8% | 350 |
  | Europe-17 | 4.1% | 148 |

  Variability (std/mean) falls from 0.74 (DE) to 0.41 (Europe).
- **It does not remove long, moderate lulls.**

  | Longest spell | Europe-17 | DE alone |
  |---|---|---|
  | Below 10% CF | 1.8 days | 6 days |
  | Below 20% CF (about ¾ of Europe's mean) | 18 days | 17 days |

  Continental weather regimes (blocking highs) last weeks. This is why the storage need in §2 is weeks long even on a copper plate.
- **Surplus is simultaneous, so exports rarely save it.** At 1.5× overbuild, ≥15 of 17 countries are in surplus at the same time for ~2,700 h/yr. Only 1–10% of any country's surplus falls in hours when Europe as a whole is short and could absorb it (SE 7%, DE 1%). What is left must be stored, used by flexible demand (electrolysis, heat, industry), or curtailed. Transmission mainly helps on the *deficit* side (§5); on the surplus side the problem is too much wind everywhere at once.
