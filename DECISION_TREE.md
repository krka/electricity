# Decision tree: how to supply Europe (and the Nordics) without the weather deciding for us

The numbers below come from `scripts/06_system_cost.py` (VRE × nuclear × backup cost grid, 45 weather years) and `scripts/07_nordic_hydro.py` (Nordic hydro). Charts are `out/10_cost_surface_europe.png`, `out/11_branches_europe.png` and `out/09_nordic_hydro.png`. The tables are `out/decision_branches.csv`, `out/system_cost_grid.csv` and `out/nordic_hydro.csv`.

**Costs are €/MWh of load.** They cover generation and backup capacity and fuel. They exclude grid, storage, ancillary services and balancing.

## Cost assumptions (B1–B6, edit in `06_system_cost.py`)

| Item | Assumption |
|---|---|
| Onshore wind | €1,300/kW → €142/kW-yr (≈ €56/MWh at a 29% capacity factor) |
| Solar PV | €600/kW → €63/kW-yr |
| Nuclear, base | €8,000/kW → €690/kW-yr + €10/MWh (≈ €97/MWh at 90% capacity factor) |
| Nuclear, cheap | €5,000/kW → €475/kW-yr |
| Nuclear availability | 90% |
| Nuclear flexibility | **Load-follows freely to 0% (optimistic)** |
| Gas | €35/MWh fuel |
| Coal | €10/MWh fuel |
| CO₂ price | €80/t or €200/t |
| Clean backup | Hydrogen turbines with H₂ delivered at €100/MWh |
| Storage | None in the cost model. This understates the VRE branches somewhat, since batteries would shave the short peaks. |
| Transmission | Copper plate (unlimited) |
| Financing | 7% WACC for everything |

Load comes from the L1 assumption (see FINDINGS), so the cold-and-still correlation is missing and real winters would be harder.

```
Root: how do we cover load every hour of 45 weather years?
│
├── A. Firm-first: nuclear as the backbone
│   ├── A1  100% nuclear, sized to peak load ............ €141/MWh, capacity factor 60%
│   │        └─ Why so expensive: load peaks ~1.6× its mean, so a third of the fleet idles most of the year
│   ├── A2  Nuclear for ~mean load + H₂ peakers ......... €114/MWh (nuclear capacity factor 84%, 144 GW peakers)
│   │        └─ A3  same, cheap nuclear (€5,000/kW) ..... €85/MWh  ← nuclear cost decides this branch
│   └── Open questions: build rate (~400 GW of reactors ≈ 2.5× today's EU fleet),
│        fuel and waste (~7,000 t spent fuel/yr), siting and accident risk, cooling water in hot summers
│
├── B. VRE-max (today's direction): build ~1.5× load in wind+solar, then cover the misses with…
│   ├── B1  H₂ turbines only (fossil-free) .............. €107/MWh, 294 GW backup, 55% of VRE output curtailed
│   ├── B2  + nuclear as backup ......................... optimum is 0 nuclear: reactors idling 95% of the year don't pay
│   ├── B3  gas (+coal) at CO₂ €80 ...................... €102/MWh, 19 g/kWh (~95% CO₂ cut vs all-gas)
│   ├── B3' oil ......................................... same role as gas peakers, dearer fuel. Only as strategic reserve
│   ├── B3'' coal ....................................... loses to gas CCGT whenever CO₂ > ~€70/t. Comes back if CO₂ prices fall
│   ├── B4  hydro ....................................... only where it exists: see N below (Nordics ≫ rest of Europe)
│   ├── B5  storage: batteries for <8 h peaks, H₂ caverns/hydro for weeks (FINDINGS §2: 39–51 TWh at 1.5×)
│   ├── B6  demand flexibility / "as-available" products: not modelled; shaves exactly the peaking band
│   └── B7  less overbuild (1.0×) + gas ................. €85/MWh, but 63 g/kWh
│
├── C. Mixed: optimise wind+solar and nuclear together
│   ├── C1  fossil-free, base nuclear ................... €100/MWh at 0.75× VRE + 0.4× nuclear
│   │        └─ Plateau: anything from 0.5–1.25× VRE and 0–0.7× nuclear is within 5% (black line, chart 10)
│   ├── C2  fossil-free, cheap nuclear .................. €84/MWh at 0.25× VRE + 0.8× nuclear
│   ├── C3  gas allowed, CO₂ €80 ........................ €83/MWh, 108 g/kWh
│   └── C4  gas allowed, CO₂ €200 ....................... €93/MWh, 62 g/kWh
│
├── D. Reference: all-gas, no VRE, no nuclear, CO₂ €80 .. €104/MWh, 351 g/kWh
│
└── N. Nordics with their existing hydro (52 GW turbines, 120 TWh reservoirs, ~210 TWh/yr inflow)
    ├── hydro + VRE ≈ 0.5× load ......................... only ~11 GW / 28 h/yr left uncovered
    ├── dry years (inflow 170 TWh every year) ........... needs VRE ≈ 0.6× load for the same result
    └── Caveats: no SE1–SE4 transmission limits, no exports, existing nuclear ignored, greedy dispatch
```

## What the branches say

1. **100% nuclear is the expensive corner, not the efficient one (A1).** You can reason about it easily, but load varies, so a peak-sized fleet runs at a 60% capacity factor and costs about €141/MWh. Nuclear's economics depend on running flat out. Nuclear for roughly mean load plus cheap peakers (A2) is about €114/MWh. It still needs about 145 GW of something that runs a few hundred hours a year: the same firmness problem wind and solar have, only smaller.

2. **Nuclear doesn't fit as a gap filler behind high VRE (B2).** At 1.5× overbuild the cost-optimal nuclear capacity is zero. The residual peaks are tall and rare, and capital-heavy plants can't recover their cost in a few hundred hours. This is your cannibalization point from the other side: whichever technology runs second loses its hours.

3. **The cheap fossil-free system is a mix, and the optimum is flat (C1).** About €100/MWh, and a wide band of VRE/nuclear ratios is within 5%. This is the same result as the NEA study: the technology choice matters less than who carries the risk. Two things move the optimum a lot:
   - **Nuclear capex** (C1 → C2: the optimum swings from VRE-heavy to nuclear-heavy).
   - **Whether fossil backup is allowed** (C3).

4. **Fossil backup for VRE is cheap, so carbon policy is decisive (B3/B7/C3/C4).**
   - Gas covering 5% of the energy behind 1.5× VRE costs about €102/MWh at 19 g/kWh.
   - The cost-optimal fossil-allowed mix at CO₂ €80 is cheaper (€83) but emits 108 g/kWh.
   - Coal never wins above about €70/t.

   A fossil-free system costs about the same as all-gas at today's CO₂ prices (€100 vs €104). The extra cost of the last 5–20% of decarbonisation shows up in the backup line.

5. **Every branch still needs about 145–300 GW of rarely used firm capacity in Europe-17** (the backup_GW column), except A1, which overbuilds nuclear instead. An energy-only market doesn't pay for this. It is the core argument for firmness obligations or capacity products, whatever the mix.

6. **The Nordics are a special case (N).** Existing hydro plus wind+solar at about 0.5–0.6× of load covers the Nordic system almost entirely in this simplified model, even with a permanent dry-year inflow. In a copper-plate Europe, Nordic reservoirs are also the cheapest firmness on the continent. That is why neighbours free-ride on them, and why internal SE1–SE4 transmission and export rules matter more here than anywhere else.

## Environment and risk (not costed; rough indicators per year, Europe-17)

| Branch | CO₂ (g/kWh) | Land, km² (wind spacing, mostly co-usable) | Spent fuel (t HM/yr) | Main risk |
|---|---|---|---|---|
| A1 100% nuclear | 0 | ~0 | ~7,100 | Accident tail, proliferation, siting, build delays |
| B1 VRE 1.5× + H₂ | 0 | ~400,000 | 0 | Material/land use, H₂ supply chain, 294 GW backup |
| C1 optimal mix | 0 | ~200,000 | ~1,700 | Both, at moderate scale |
| B3 VRE + gas | 19 | ~400,000 | 0 | Gas import dependence (security of supply) |
| D all-gas | 351 | 0 | 0 | Climate, import dependence |

## Next analyses, by branch

- **A.** Add a minimum stable output for nuclear (~50%). The A2 and C1 nuclear numbers will drop.
- **B5.** Add storage to the cost model: an LP with batteries plus H₂ storage, e.g. PyPSA on the same series. VRE branches should get cheaper and less curtailed.
- **B6.** Add a flexible-demand block (an "as-available" product, e.g. 10% of load that can shift within a day or be curtailed at a price). Measure how much peaking GW it removes.
- **N.** Add zonal Nordic transmission (SE1–SE4, NO1–5, FI, DK + DE/PL/NL/Baltics) and real hydro inflow years. This is where the transmission-value question from your brief fits best.
- **All.** Add temperature-dependent load, which raises winter stress in every branch.

## Branch B5 in depth: soaking up surplus with storage (`scripts/10_storage_value.py`, chart 16)
**Setup:** Europe-17 copper plate. Pumped storage with power P (charge = discharge) and energy E is added to each VRE build, with greedy dispatch (no foresight). Whatever is still short is covered by H₂ turbines.

**Costs (S2):**

| Component | Cost |
|---|---|
| Pumps/turbines | €1,000/kW → €88/kW-yr |
| Reservoir, low | €5/kWh → €0.36/kWh-yr |
| Reservoir, mid | €20/kWh → €1.45/kWh-yr |
| Reservoir, high | €50/kWh → €3.6/kWh-yr |

| VRE build | No storage | Best storage (η 75%, reservoir €5/kWh) | Same at €20/kWh |
|---|---|---|---|
| 1.0× | €102/MWh | €92 (200 GW, 20 TWh) | €95 (200 GW, 5 TWh) |
| 1.25× | €102 | €92 (100–200 GW, 20 TWh) | €95 (100 GW, 5 TWh) |
| 1.5× | €107 | €102 (100 GW, 5 TWh) | €104 (100 GW, 5 TWh) |

1. **Yes, storing "free" surplus is worth it, even with big losses.** It cuts system cost by about 5–10%. At 40% round trip (H₂) it still pays, just less: 1.25×, 200 GW, 20 TWh at €5/kWh costs €94.5 vs €92 with pumped hydro. Your intuition holds: the energy itself is worth almost nothing, so losses matter much less than they would for normal storage.
2. **What costs money is the hole in the ground and the pumps, paid for by cycles.** A seasonal store that cycles once a year at €50/kWh costs €3,600 per MWh it delivers. Even at €5/kWh it is €360/MWh, more than the H₂ peaker it replaces. The value comes from stores of a few TWh that cycle 20–40 times a year, covering multi-day lulls. Fully seasonal (50 TWh) storage pays only if reservoirs are nearly free per kWh.
3. **With storage, the optimal overbuild drops** from about 1.5× to 1.0–1.25×. Storage and overbuild are substitutes, and storage is cheaper per avoided MWh of backup.
4. **Storage replaces backup *fuel*, not backup *capacity*.** At 1.0–1.25× the peak still needing H₂ turbines stays around 300–350 GW, because the worst hours come when the store has already run out. Only very large stores at 1.5× (50 TWh, 200 GW) cut it to about 95 GW. So firmness still has to be bought; storage just makes it run fewer hours. (Greedy dispatch understates this. A forward-looking optimiser would hold water back before forecast lulls.)
5. **Most of the surplus is still left over.** Even 200 GW of pumps absorbs only 150–420 TWh/yr of a 490–1,550 TWh/yr surplus. Soaking up the rest takes *flexible demand*, not more electricity storage:
   - Electrolysis producing hydrogen for industry (steel, ammonia, fuels), used as H₂ rather than turned back into power, so no reconversion loss.
   - District heating with heat pumps or electric boilers plus pit or tank thermal storage. Heat storage is very cheap per kWh, and Nordic district heating is a natural sink.
   - Flexible EV charging, data centres, process industry: the "as-available" product.

   Turbines are the expensive part of storage; these sinks need only the charging side.

**Where reservoirs can actually be built:**
- **Existing Nordic and Alpine hydro already does free "virtual pumping":** turbines simply stop during surplus and water is saved. The cheapest upgrades are more turbine GW on existing reservoirs and pumping between existing upper and lower reservoirs. Southern Norway has repeatedly been studied for on the order of 10–20 GW, which needs cables to the continent to be useful.
- **New large reservoirs need topography:** Alps, Norway, Iberia, Scotland, the Balkans. Flat DE, NL and PL have little. They also carry real land, ecology and acceptance costs that are not modelled here.
- **So "reservoirs across Europe" in practice means** reservoirs in the mountains plus transmission to the plains. Storage value and transmission value can't be judged separately. That is the zonal model from your brief.
