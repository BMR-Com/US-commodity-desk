# Consumer-side hedging: notes (as of 2026-12-04)

Backdrop from the sources: the 2026 Iran war pushed oil and jet sharply higher. US jet ran about $3.8-3.9/gal in Q3 2026, with Q4 guides of $4.55-4.85/gal. Henry Hub gas stayed cheap: CF paid $2.88/MMBtu in Q3, AGA sees HH below $3 in the near term, and storage is at its highest pre-winter level since 2016. Data rows are in consumers.csv.

## Gas buyers
- **LNG (the largest incremental forward buyers).** Cheniere and Venture Global buy feedgas at the US index and pass it through. SPA variable fees are indexed to Henry Hub (VG: at least 115% HH). They are ratable, price-insensitive buyers rather than fixed-price hedgers. Cheniere's 2027 output is ~52 of 56-58 MT long-term contracted, with only ~1 MT unsold. VG has contracted 99% of 2026 cargoes; its 2027 share is not disclosed. IPM deals buy gas on international indices.
- **LDCs.** These programs are structurally modest and approved by regulators:
  - Atmos targets 25-50% of winter purchases through financial hedges (23.8 Bcf for winter 2025-26).
  - NIPSCO's program is capped at 20% of annual GCA volume.
  - Columbia PA runs a 24-month rolling program covering ~20% of demand.
  - 75% of utilities in AGA's survey hedge some of their winter supply. Storage covers most of the rest.

  Total NiSource derivative volume edged down (81.8 vs 83.7 MMDth). The hedges aim at bill stability, not market timing. With record storage and sub-$3 HH, utilities show no sign of under-hedging into winter, and they have little reason to chase.
- **Generators.** These are hedged on output, not on gas cost:
  - Vistra: ~98% of 2027 hedged, 78% of 2028.
  - NRG: 2027 hedged 75% in ERCOT and 90% in PJM.

  Gas-fired generators that sell power forward are effectively long gas burn. Their hedges show up as forward power sales and gas purchases, but gas-price assumptions were not disclosed. NRG booked hedge losses on lower gas prices.
- **Industrials.** CF and Dow run small hedge books and mostly buy at floating prices. CF's derivative impact was about $0.01/MMBtu. Dow had 5.3 MMboe designated, down from 9.5.
- **Takeaway on gas.** The consumer side is lightly fixed-price hedged, and in a sub-$3 market that is by design. The natural forward or ratable buyers are LNG feedgas demand (index-linked) and generators' gas burn. Fixed-price buying by utilities is capped at roughly 20-50% of winter or annual volume.

## Oil and fuel buyers
- **US airlines are effectively unhedged into 2027.**
  - Southwest ended its program in 2025.
  - American's policy is not to hedge, and JetBlue held no hedges at 9/30/26.
  - United and Alaska disclose none.
  - Delta relies on its Trainer refinery, which hedges the crack spread rather than crude.

  These carriers are natural spot buyers. They pass costs on through fares and capacity cuts, not forward hedges.
- **European airlines are well hedged near term but thin for later 2027 and beyond:**

  | Airline | Near term | Later |
  |---|---|---|
  | Ryanair | 80% of FY27 at ~$67/bbl | 25% of FY28 at ~$95/bbl |
  | Lufthansa | ~86% of 2026 | >60% of 2027 (75% of H1) |
  | IAG | 71% of Q4-26 at $1,145/mt eff. | 2027 tapers 61% → 34% by quarter |
  | AF-KLM | 62% of Q4-26 | 54% of FY27 (up from 40% in July) |
  | easyJet | 69% of H1 FY27 at $803/mt | 54% of H2 FY27 at $898/mt; 32% of H1 FY28 |
  | Wizz | 82% of H2 F27 (collar $794-860/mt) | 41% of F28 (collar $900-1,009/mt) |

  Ratios for the far periods have been rising (AF-KLM, IAG, Lufthansa, Ryanair), and new hedges are going in at much higher levels. Airlines are layering in on dips, so they are a real source of forward buying for H2 2027 and 2028.
- **Cruise.** RCL is 53% hedged for 2027 at ~$405/mt and NCLH 42% at $559/mt; both swap books sit far below market. Carnival does not hedge.
- **Refiners.** Valero's book is near net-flat inventory and timing hedges (~129-131 Mbbl long and short), not directional.
- **Transport.** UPS, FedEx and UNP use fuel surcharges. UPS had no hedges at 9/30/26, and UNP over-recovered fuel costs in H1 2026.
- **Takeaway on oil.** For 2027 the consumer side is under-hedged in the US (about 0% at airlines, transport on surcharges, Carnival at 0%). In Europe it is moderately hedged, about 50-60% for 2027, falling to 25-40% for FY28. The likely forward buyers are European airlines extending cover on dips and RCL/NCLH topping up, while US carriers stay spot-exposed.

## Gaps
- No winter 2026-27 hedge percentages for Spire, ONE Gas, Southwest Gas, Dominion, Duke or Southern Company Gas. The Southern 10-Q is too long to parse and SWX documents did not render.
- No 2027 hedge figures for Constellation (in the 10-Q, not reviewed) or gas-price assumptions for VST/NRG/CEG.
- Nothing on Nutrien, LyondellBasell or NextDecade.
- No primary United statement. Alaska's hedge status is not in its Q3 10-Q.
- The Dow figures come from the Q1 10-Q.
- The IAG numbers are secondary, via Travel Extra.
- No Marathon or Phillips 66.
