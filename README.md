# U.S. AI Data Center Power & PJM Grid / Behind-the-Meter Natural Gas Tracker

**Live tracker:** https://data.turkscapital.com

Published by **[Turks Capital Partners](https://www.turkscapital.com/data-centers)**. Co-Founder and Principal: **[Adam Hochfelder](https://www.turkscapital.com/adam-hochfelder)**.

Turks Capital Partners is a privately held investment firm. We invest in and develop data centers and gas-powered digital infrastructure. We publish this tracker as an open research reference for investors, lenders, utilities, developers, journalists, and analysts who follow the power and natural gas supply behind U.S. AI data centers.

Dataset vintage: 2 January 2027. Last successful refresh: 2 January 2027 02:20 UTC.

## What the tracker covers

- **Regional grid markets:** PJM, ERCOT, MISO, SERC/Southeast, WECC, and SPP, with wholesale power and natural gas snapshots, large-load context, capacity or adequacy notes, and queue or study status.
- **PJM capacity auctions:** Base Residual Auction (BRA) RTO clearing prices from delivery year 2016/2017 through 2028/2029, with cleared UCAP and reserve margins.
- **PJM load forecast:** Summer peak forecasts and large-load adjustments from the PJM 2026 Long-Term Load Forecast.
- **ERCOT large loads:** Batch Zero eligibility verification results and earlier large-load tracking figures.
- **FERC and PJM co-location record:** A dated timeline of orders, complaints, and filings on large loads co-located at generating facilities.
- **Behind-the-meter natural gas calculator:** An engineering illustration that compares on-site gas-fired generation with grid power and capacity costs.

## Verified headline figures

| Figure | Value | Source |
| --- | --- | --- |
| PJM 2028/2029 BRA RTO clearing price | $325.00/MW-day | [PJM 2028/2029 BRA Results Report](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2028-2029/2028-2029-bra-results-report.pdf) (14 July 2026) |
| ERCOT Batch Zero qualified large load | 180,072 MW across 344 large loads | [ERCOT Batch Zero Verification and Audit Report, Table 1](https://www.ercot.com/files/docs/2026/12/10/Batch_Zero_Verification_and_Audit_Report_2026-12-10-.pdf) (10 December 2026) |
| Henry Hub monthly average, November 2026 | $3.03/MMBtu | [EIA Henry Hub Natural Gas Spot Price](https://www.eia.gov/dnav/ng/hist/RNGWHHDM.htm) (released 23 December 2026) |
| PJM 2036 summer peak forecast | 222,106 MW | [PJM 2026 Long-Term Load Forecast tables](https://www.pjm.com/-/media/DotCom/planning/res-adeq/load-forecast/2026-load-report-tables.xlsx) (14 January 2026; Table B-9 updated 6 February 2026) |

Every clearing price, queue statistic, forecast figure, and regulatory date comes from a public primary source. We do not fill unpublished regional statistics with estimates.

## Primary sources

| Series | Source | Vintage |
| --- | --- | --- |
| PJM BRA prices through 2026/2027 | [PJM 2026/2027 BRA Report, Table 2](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2026-2027/2026-2027-bra-report.pdf) | 22 July 2025 |
| PJM 2025/2026 locational prices | [PJM 2025/2026 BRA Report](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2025-2026/2025-2026-base-residual-auction-report.pdf) | Auction report |
| PJM 2027/2028 BRA | [PJM 2027/2028 BRA Report](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2027-2028/2027-2028-bra-report.pdf) | December 2025 |
| PJM 2028/2029 BRA | [PJM 2028/2029 BRA Report](https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2028-2029/2028-2029-bra-results-report.pdf) | 14 July 2026 |
| PJM load forecast | [2026 Load Forecast Report](https://www.pjm.com/-/media/DotCom/library/reports-notices/load-forecast/2026-load-report.pdf) and [tables](https://www.pjm.com/-/media/DotCom/planning/res-adeq/load-forecast/2026-load-report-tables.xlsx) | 14 January 2026; Table B-9 updated 6 February 2026 |
| PJM generation queue | [Interconnection Queue Update](https://www.pjm.com/-/media/DotCom/planning/services-requests/interconnection-state-level-statistics.pdf) | 18 November 2026 |
| ERCOT Batch Zero | [Verification and Audit Report](https://www.ercot.com/files/docs/2026/12/10/Batch_Zero_Verification_and_Audit_Report_2026-12-10-.pdf) | 10 December 2026 |
| ERCOT large-load tracking | [Senate testimony](https://www.ercot.com/files/docs/2026/07/29/ERCOT-Senate-July-29-Panel-1-Assessing-The-Grid.pdf) | 29 July 2026, figures as of June 2026 |
| Henry Hub monthly | [EIA Henry Hub history](https://www.eia.gov/dnav/ng/hist/RNGWHHDM.htm) | Released 23 December 2026 |
| Regional power and gas snapshot | [EIA Daily Prices](https://www.eia.gov/TodayinEnergy/prices.php) | 23 December 2026 |
| Henry Hub outlook and gas share of generation | [EIA STEO](https://www.eia.gov/outlooks/steo/) | 8 December 2026 |
| Heat rates | [EIA Table 8.2](https://www.eia.gov/electricity/annual/html/epa_08_02.html) | 2025 averages |
| FERC co-location orders | Linked in the timeline dataset | 1 November 2024 through 16 November 2026 |

## Open datasets

Each dataset is published as a static CSV and JSON file in [`data/`](data/), with source names, source URLs, and vintages on every record where applicable.

| Dataset | CSV | JSON | Contents |
| --- | --- | --- | --- |
| Regional markets | [regional-markets.csv](data/regional-markets.csv) | [regional-markets.json](data/regional-markets.json) | PJM, ERCOT, MISO, SERC/Southeast, WECC, and SPP comparison |
| PJM BRA clearing prices | [pjm-bra-clearing-prices.csv](data/pjm-bra-clearing-prices.csv) | [pjm-bra-clearing-prices.json](data/pjm-bra-clearing-prices.json) | RTO clearing price, cleared UCAP, and reserve margins, 2016/2017 to 2028/2029 |
| PJM load forecast | [pjm-load-forecast.csv](data/pjm-load-forecast.csv) | [pjm-load-forecast.json](data/pjm-load-forecast.json) | RTO summer peaks and load adjustments |
| ERCOT large loads | [ercot-large-loads.csv](data/ercot-large-loads.csv) | [ercot-large-loads.json](data/ercot-large-loads.json) | Batch Zero qualification results and tracking figures |
| FERC/PJM timeline | [ferc-pjm-timeline.csv](data/ferc-pjm-timeline.csv) | [ferc-pjm-timeline.json](data/ferc-pjm-timeline.json) | Dated co-location orders, complaints, and filings |
| EIA Henry Hub monthly | [eia-henry-hub-monthly.csv](data/eia-henry-hub-monthly.csv) | [eia-henry-hub-monthly.json](data/eia-henry-hub-monthly.json) | Monthly Henry Hub spot averages |
| EIA heat rates | [eia-heat-rates.csv](data/eia-heat-rates.csv) | [eia-heat-rates.json](data/eia-heat-rates.json) | 2025 average tested heat rates by prime mover |
| Source index | — | [sources.json](data/sources.json) | Index of primary sources and vintages |

Refresh the live datasets from EIA, PJM, and ERCOT with:

```bash
pip install -r requirements.txt
python3 scripts/refresh_live.py
```

A GitHub Action runs the same refresh twice daily and commits the updated JSON, CSV, and page vintages to `main`. Periodic publications keep their source as-of dates. The site-wide vintage is the timestamp of the last successful refresh.

## Behind-the-meter natural gas calculator methodology

The calculator estimates the levelized cost of on-site gas-fired generation for a data center load and compares it with grid energy and capacity costs. Heat-rate presets use EIA Table 8.2 2025 average tested heat rates: 7,535 Btu/kWh for combined cycle and 10,975 Btu/kWh for gas turbines. Capital cost, fixed and variable operating cost, delivered gas price, capacity factor, financing rate and term, and development timelines are user inputs. The full methodology is published at [https://data.turkscapital.com/methodology](https://data.turkscapital.com/methodology).

```text
Annual MWh        = MW × 8760 × capacity factor
MMBtu/MWh         = (Btu/kWh) / 1000
MMBtu/year        = Annual MWh × MMBtu/MWh
MMBtu/day         = MMBtu/year / 365
Bcf/year          = MMBtu/year / (1037 × 1000)
Fuel $/MWh        = MMBtu/MWh × gas $/MMBtu
CRF               = r(1+r)^n / ((1+r)^n − 1)
Capital $/MWh     = (capital $/kW × 1000 × CRF) / (8760 × capacity factor)
Fixed O&M $/MWh   = (fixed $/kW-year × 1000) / (8760 × capacity factor)
LCOE              = fuel + variable O&M + fixed O&M + capital
Capacity $/MWh    = ($/MW-day × 365) / (8760 × capacity factor)
Years saved       = max(0, grid wait years − BTM years)
```

The result is an engineering illustration for screening, not a project quote or an investment recommendation.

## Repository layout

```text
index.html              Tracker page: regional table, charts, calculator, timeline, citation
methodology.html        Sources, formulas, and limits
about.html              Publisher information
css/site.css            Turks Capital Partners trading-screen styling
js/tracker.js           Charts, ticker, kiosk mode, downloads, and calculator logic
data/                   Open CSV and JSON datasets
scripts/                Dataset build, static build, and site checks
```

## Run locally

```bash
npm run build
npm start
```

Then open `http://127.0.0.1:4173`. The build writes the static site to `public/`.

## Citation

> Turks Capital Partners. "U.S. AI Data Center Power & PJM Grid / Behind-the-Meter Natural Gas Tracker." Dataset vintage 2 January 2027. https://data.turkscapital.com. Primary sources: U.S. Energy Information Administration, PJM Interconnection, ERCOT, and the Federal Energy Regulatory Commission.

Underlying publications remain the work of EIA, PJM, ERCOT, and FERC. Please cite those primary sources together with this compilation.

## Limits

The EIA daily prices are a one-day snapshot. The PJM interconnection queue cited here is a generation queue, not a count of data center load requests. ERCOT's June 2026 tracking total and the December 2026 Batch Zero qualified total measure different populations. The calculator is an illustration, and its capital-cost and schedule inputs are supplied by the user.

## License

- **Code** (HTML, CSS, JavaScript, Python, and build scripts): [MIT License](LICENSE).
- **Data** (files in `data/`): [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). Please credit Turks Capital Partners and the underlying primary sources.
- Figures published by EIA, PJM, ERCOT, and FERC remain subject to the terms of those agencies.

## Publisher

- [Turks Capital Partners: Data Centers](https://www.turkscapital.com/data-centers)
- [Adam Hochfelder, Co-Founder and Principal](https://www.turkscapital.com/adam-hochfelder)
- [adamcraighochfelder.com](https://adamcraighochfelder.com)
- [adamhochfelder.net](https://adamhochfelder.net)
- [Turks Capital Partners on LinkedIn](https://www.linkedin.com/company/turks-capital-partners/)
