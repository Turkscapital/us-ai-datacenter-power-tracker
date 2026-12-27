#!/usr/bin/env python3
"""Write versioned JSON and CSV datasets from verified primary-source figures."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
VINTAGE = "2026-12-27"

SOURCES = {
    "pjm_bra_2026": {
        "name": "PJM 2026/2027 Base Residual Auction Report, Table 2",
        "date": "2025-07-22",
        "url": "https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2026-2027/2026-2027-bra-report.pdf",
    },
    "pjm_bra_2025": {
        "name": "PJM 2025/2026 Base Residual Auction Report",
        "date": "2024-07-30",
        "url": "https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2025-2026/2025-2026-base-residual-auction-report.pdf",
    },
    "pjm_bra_2027": {
        "name": "PJM 2027/2028 Base Residual Auction Report",
        "date": "2025-12-17",
        "url": "https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2027-2028/2027-2028-bra-report.pdf",
    },
    "pjm_bra_2027_xlsx": {
        "name": "PJM 2027/2028 Base Residual Auction Results",
        "date": "2025-12-17",
        "url": "https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2027-2028/2027-2028-bra-results.xlsx",
    },
    "pjm_bra_2028": {
        "name": "PJM 2028/2029 Base Residual Auction Report",
        "date": "2026-07-14",
        "url": "https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2028-2029/2028-2029-bra-results-report.pdf",
    },
    "pjm_load_2026": {
        "name": "PJM 2026 Long-Term Load Forecast Report and tables",
        "date": "2026-01-14",
        "url": "https://www.pjm.com/-/media/DotCom/library/reports-notices/load-forecast/2026-load-report.pdf",
        "tables_url": "https://www.pjm.com/-/media/DotCom/planning/res-adeq/load-forecast/2026-load-report-tables.xlsx",
    },
    "pjm_load_2025": {
        "name": "PJM 2025 Long-Term Load Forecast Report",
        "date": "2025-01-24",
        "url": "https://www.pjm.com/-/media/DotCom/library/reports-notices/load-forecast/2025-load-report.pdf",
    },
    "pjm_cifp": {
        "name": "PJM Critical Issue Fast Path large-load problem statement",
        "date": "2025-10-01",
        "url": "https://www.pjm.com/-/media/DotCom/committees-groups/cifp-lla/2025/20251001/20251001-item-03---critical-issue-fast-path---large-load-additions---revised-problem-statement.pdf",
    },
    "pjm_queue": {
        "name": "PJM Interconnection Queue Update State-Level Statistics",
        "date": "2026-11-18",
        "url": "https://www.pjm.com/-/media/DotCom/planning/services-requests/interconnection-state-level-statistics.pdf",
    },
    "ercot_senate": {
        "name": "ERCOT Senate testimony, large load interconnection requests as of June 2026",
        "date": "2026-07-29",
        "url": "https://www.ercot.com/files/docs/2026/07/29/ERCOT-Senate-July-29-Panel-1-Assessing-The-Grid.pdf",
    },
    "ercot_batch": {
        "name": "ERCOT Batch Zero Eligibility Verification and Audit Report, Table 1",
        "date": "2026-12-10",
        "url": "https://www.ercot.com/files/docs/2026/12/10/Batch_Zero_Verification_and_Audit_Report_2026-12-10-.pdf",
    },
    "ercot_notice": {
        "name": "ERCOT Market Notice M-E121826-01",
        "date": "2026-12-18",
        "url": "https://www.ercot.com/services/comm/mkt_notices/M-E121826-01",
    },
    "eia_hh": {
        "name": "EIA Henry Hub Natural Gas Spot Price, monthly",
        "date": "2026-12-23",
        "url": "https://www.eia.gov/dnav/ng/hist/RNGWHHDM.htm",
    },
    "eia_daily": {
        "name": "EIA Today in Energy Daily Prices",
        "date": "2026-12-23",
        "url": "https://www.eia.gov/TodayinEnergy/prices.php",
    },
    "eia_steo": {
        "name": "EIA Short-Term Energy Outlook, December 2026",
        "date": "2026-12-08",
        "url": "https://www.eia.gov/outlooks/steo/",
    },
    "eia_heat": {
        "name": "EIA Electric Power Annual, Table 8.2, average tested heat rates",
        "date": "2026",
        "url": "https://www.eia.gov/electricity/annual/html/epa_08_02.html",
    },
    "eia_storage": {
        "name": "EIA Weekly Natural Gas Storage Report",
        "date": "2026-12-23",
        "url": "https://ir.eia.gov/ngs/ngs.html",
    },
}


def write_json(name, payload):
    path = DATA / name
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_csv(name, rows, fieldnames):
    path = DATA / name
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def bra_rows():
    # 2016/17 through 2026/27: PJM 2026/2027 BRA Report, Table 2.
    # 2027/28 and 2028/29: the auction reports for those delivery years.
    series = [
        ("2016/2017", 59.37, 169159.7, 20.7, 20.3, 5.5, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2017/2018", 120.00, 167003.7, 20.1, 19.7, 7.5, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2018/2019", 164.77, 166836.9, 20.2, 19.8, 10.9, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2019/2020", 100.00, 167305.9, 22.9, 22.4, 7.0, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2020/2021", 76.53, 165109.2, 23.9, 23.3, 7.0, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2021/2022", 140.00, 163627.3, 22.0, 21.5, 9.3, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2022/2023", 50.00, 144477.3, 21.1, 19.9, 3.9, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2023/2024", 34.13, 144870.6, 21.6, 20.3, 2.2, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2024/2025", 28.92, 147478.9, 21.7, 20.4, 2.2, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2025/2026", 269.92, 135684.0, 18.6, 18.5, 14.7, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2026/2027", 329.17, 134205.3, 18.9, 18.9, 16.1, "2026/2027 BRA Report, Table 2", SOURCES["pjm_bra_2026"]["url"]),
        ("2027/2028", 333.44, 134478.1, 14.4, None, 16.4, "2027/2028 BRA Report and results workbook", SOURCES["pjm_bra_2027"]["url"]),
        ("2028/2029", 325.00, 138317.8, 14.4, None, 16.4, "2028/2029 BRA Report", SOURCES["pjm_bra_2028"]["url"]),
    ]
    rows = []
    for year, price, mw, rpm, total, cost, source, url in series:
        rows.append(
            {
                "delivery_year": year,
                "rto_clearing_price_usd_per_mw_day": price,
                "cleared_ucap_mw": mw,
                "rpm_reserve_margin_pct": rpm,
                "total_reserve_margin_pct": total if total is not None else "",
                "cleared_mw_times_price_usd_billion": cost,
                "source": source,
                "source_url": url,
                "notes": notes_for(year),
            }
        )
    return rows


def notes_for(year):
    notes = {
        "2016/2017": "Table 2 notes that the 2016/2017 BRA includes the EKPC zone.",
        "2020/2021": "Beginning 2020/2021, cleared UCAP includes annual and matched seasonal Capacity Performance sell offers.",
        "2025/2026": "RTO price. BGE cleared at $466.35/MW-day and DOM at $444.26/MW-day. DOM zone included in RPM.",
        "2026/2027": "All modeled LDAs cleared at the $329.17/MW-day UCAP cap. Table 2 cleared UCAP is 134,205.3 MW. The same report's executive summary states 134,310.8 MW. EE removed from the market.",
        "2027/2028": "All LDAs cleared at the $333.44/MW-day cap. RPM installed reserve margin 14.4%, 5.6 percentage points below the 20% IRM. Total procured capacity including FRR was 6,516.6 MW UCAP below the RTO Reliability Requirement.",
        "2028/2029": "All LDAs cleared at the $325.00/MW-day cap. RPM installed reserve margin 14.4%. Total procured capacity including FRR was 6,831.3 MW UCAP below the RTO Reliability Requirement.",
    }
    return notes.get(year, "")


def load_rows():
    peaks = {
        2026: 156373,
        2027: 160451,
        2028: 165567,
        2029: 171530,
        2030: 183008,
        2031: 191017,
        2032: 198915,
        2033: 206084,
        2034: 211882,
        2035: 216872,
        2036: 222106,
        2037: 228100,
        2038: 232653,
        2039: 235913,
        2040: 238817,
        2041: 241416,
        2042: 243853,
        2043: 246229,
        2044: 248498,
        2045: 250760,
        2046: 253077,
    }
    above = {
        2026: 6403, 2027: 10785, 2028: 16242, 2029: 22290, 2030: 33707,
        2031: 41477, 2032: 48772, 2033: 55089, 2034: 59889, 2035: 63796,
        2036: 67370, 2037: 71831, 2038: 74809, 2039: 76329, 2040: 77450,
        2041: 78328, 2042: 79123, 2043: 79813, 2044: 80496, 2045: 81148,
        2046: 81810,
    }
    total_adj = {
        2026: 11469, 2027: 15856, 2028: 21280, 2029: 27361, 2030: 38805,
        2031: 46638, 2032: 53949, 2033: 60258, 2034: 65041, 2035: 68968,
        2036: 72599, 2037: 77020, 2038: 79974, 2039: 81519, 2040: 82648,
        2041: 83601, 2042: 84408, 2043: 85120, 2044: 85810, 2045: 86503,
        2046: 87186,
    }
    rows = []
    for year, peak in peaks.items():
        rows.append(
            {
                "year": year,
                "rto_summer_peak_mw": peak,
                "adjustments_above_embedded_mw": above.get(year, ""),
                "total_load_associated_with_adjustments_mw": total_adj.get(year, ""),
                "source": "PJM 2026 Long-Term Load Forecast tables B-1, B-9, and B-9b",
                "source_url": SOURCES["pjm_load_2026"]["tables_url"],
                "vintage": "2026-01-14; Table B-9 updated 2026-02-06",
            }
        )
    return rows


def regional_rows():
    return [
        {
            "region": "PJM",
            "market": "PJM Interconnection capacity and energy markets",
            "wholesale_power_usd_per_mwh": 28.17,
            "power_point": "Western Hub (PJM), EIA Mid-Atlantic day-ahead snapshot",
            "gas_usd_per_mmbtu": 1.22,
            "gas_point": "TETCO-M3, EIA Mid-Atlantic day-ahead snapshot",
            "price_vintage": "2026-12-23",
            "large_load_or_pipeline": "2026 forecast summer peak 156,373 MW in 2026 and 183,008 MW in 2030. Table B-9b total load associated with adjustments: 11,469 MW in 2026 and 38,805 MW in 2030.",
            "capacity_or_adequacy": "2028/2029 BRA RTO clearing price $325.00/MW-day. RPM installed reserve margin 14.4%.",
            "queue_or_study": "Generation queue as of 2026-11-18: 430 projects and 47.5 GW with agreements; 801 projects and 194.5 GW under study. Published cycle duration about 690 days. This is a generation interconnection queue, not a large-load queue.",
            "gas_context": "Appalachian production sits inside the PJM footprint. EIA's 2026-12-23 snapshot prices Mid-Atlantic gas at TETCO-M3, not at Eastern Gas South.",
            "source_urls": " | ".join(
                [
                    SOURCES["eia_daily"]["url"],
                    SOURCES["pjm_bra_2028"]["url"],
                    SOURCES["pjm_load_2026"]["tables_url"],
                    SOURCES["pjm_queue"]["url"],
                ]
            ),
        },
        {
            "region": "ERCOT",
            "market": "ERCOT energy-only market; large-load interconnection process",
            "wholesale_power_usd_per_mwh": 14.50,
            "power_point": "Houston Zone, EIA Houston day-ahead snapshot",
            "gas_usd_per_mmbtu": 2.01,
            "gas_point": "Houston Ship Channel, EIA Houston day-ahead snapshot",
            "price_vintage": "2026-12-23",
            "large_load_or_pipeline": "Batch Zero verification as of 2026-12-10: 344 large loads and 180,072 MW qualified; 18 loads and 11,237 MW disqualified. June 2026 tracking cited in July 29, 2026 Senate testimony: about 474 GW of large loads, of which data centers were 420,812 MW (90.2%).",
            "capacity_or_adequacy": "ERCOT does not operate a PJM-style capacity auction. Adequacy is an energy-market and reserve question.",
            "queue_or_study": "Batch Zero study report scheduled for 2027-10-08 in ERCOT's December 17, 2026 PUC presentation. Energization approvals for verified Base Load resumed 2026-12-18.",
            "gas_context": "Permian and Gulf Coast supply. EIA's 2026-12-23 Houston snapshot uses Houston Ship Channel, not Waha.",
            "source_urls": " | ".join(
                [
                    SOURCES["eia_daily"]["url"],
                    SOURCES["ercot_batch"]["url"],
                    SOURCES["ercot_senate"]["url"],
                    SOURCES["ercot_notice"]["url"],
                ]
            ),
        },
        {
            "region": "MISO",
            "market": "MISO energy and capacity construct",
            "wholesale_power_usd_per_mwh": 21.31,
            "power_point": "Illinois Hub (MISO), EIA Midwest day-ahead snapshot",
            "gas_usd_per_mmbtu": 2.03,
            "gas_point": "Chicago Citygate, EIA Midwest day-ahead snapshot",
            "price_vintage": "2026-12-23",
            "large_load_or_pipeline": "Not published in the cited primary sources for this vintage.",
            "capacity_or_adequacy": "No MISO capacity auction clearing price is included in this vintage.",
            "queue_or_study": "No MISO interconnection-queue wait time is included in this vintage.",
            "gas_context": "EIA Midwest snapshot pairs Chicago Citygate gas with Illinois Hub power.",
            "source_urls": SOURCES["eia_daily"]["url"],
        },
        {
            "region": "SERC / Southeast",
            "market": "Mostly bilateral Southeast markets; EIA publishes selected hub snapshots",
            "wholesale_power_usd_per_mwh": 23.50,
            "power_point": "Entergy, EIA Louisiana day-ahead snapshot. This is not a SERC-wide price.",
            "gas_usd_per_mmbtu": 2.70,
            "gas_point": "Henry Hub, EIA Louisiana day-ahead snapshot",
            "price_vintage": "2026-12-23",
            "large_load_or_pipeline": "Not published in the cited primary sources for this vintage.",
            "capacity_or_adequacy": "No single SERC capacity clearing price is published on the cited EIA, PJM, ERCOT, or FERC pages.",
            "queue_or_study": "No SERC-wide queue wait time is included in this vintage.",
            "gas_context": "Henry Hub is the U.S. benchmark and the gas point EIA uses for the Louisiana snapshot.",
            "source_urls": SOURCES["eia_daily"]["url"],
        },
        {
            "region": "WECC",
            "market": "Western interconnection; CAISO and bilateral hubs",
            "wholesale_power_usd_per_mwh": 33.75,
            "power_point": "SP-15 (CAISO), EIA Southern California day-ahead snapshot. NP-15 printed $51.00/MWh the same day.",
            "gas_usd_per_mmbtu": 2.95,
            "gas_point": "SoCal Border, EIA Southern California day-ahead snapshot. PG&E Citygate printed $3.54/MMBtu the same day.",
            "price_vintage": "2026-12-23",
            "large_load_or_pipeline": "Not published in the cited primary sources for this vintage.",
            "capacity_or_adequacy": "No WECC-wide capacity clearing price is included in this vintage.",
            "queue_or_study": "No WECC-wide queue wait time is included in this vintage.",
            "gas_context": "EIA publishes separate Southern California and Northern California snapshots.",
            "source_urls": SOURCES["eia_daily"]["url"],
        },
        {
            "region": "SPP",
            "market": "Southwest Power Pool",
            "wholesale_power_usd_per_mwh": "",
            "power_point": "EIA's 2026-12-23 select spot table does not publish an SPP hub.",
            "gas_usd_per_mmbtu": "",
            "gas_point": "EIA's 2026-12-23 select spot table does not publish an SPP gas hub.",
            "price_vintage": "2026-12-23",
            "large_load_or_pipeline": "Not published in the cited primary sources for this vintage.",
            "capacity_or_adequacy": "No SPP capacity clearing price is included in this vintage.",
            "queue_or_study": "No SPP queue wait time is included in this vintage.",
            "gas_context": "Use a delivered-gas price specific to the site. The calculator accepts a user-entered hub price.",
            "source_urls": SOURCES["eia_daily"]["url"],
        },
    ]


def ercot_rows():
    return [
        {
            "metric": "Qualified Batch Zero large loads",
            "count": 344,
            "mw": 180072,
            "as_of": "2026-12-10",
            "definition": "Large loads that passed Batch Zero eligibility verification, including energized large loads.",
            "source": SOURCES["ercot_batch"]["name"],
            "source_url": SOURCES["ercot_batch"]["url"],
        },
        {
            "metric": "Qualified Base Load",
            "count": 208,
            "mw": 72776,
            "as_of": "2026-12-10",
            "definition": "Sum of qualified Base Load pathways 9.2.1.1(1)(a) through (g) in Table 1.",
            "source": SOURCES["ercot_batch"]["name"],
            "source_url": SOURCES["ercot_batch"]["url"],
        },
        {
            "metric": "Qualified Studied Load",
            "count": 136,
            "mw": 107296,
            "as_of": "2026-12-10",
            "definition": "Studied load pathway 9.2.1.2(1).",
            "source": SOURCES["ercot_batch"]["name"],
            "source_url": SOURCES["ercot_batch"]["url"],
        },
        {
            "metric": "Disqualified Batch Zero large loads",
            "count": 18,
            "mw": 11237,
            "as_of": "2026-12-10",
            "definition": "12 Base Load and 6 Studied Load disqualifications in Table 1.",
            "source": SOURCES["ercot_batch"]["name"],
            "source_url": SOURCES["ercot_batch"]["url"],
        },
        {
            "metric": "Large loads tracked, June 2026",
            "count": "",
            "mw": 474000,
            "as_of": "2026-06",
            "definition": "ERCOT Senate testimony states ERCOT is tracking approximately 474 GW of large loads seeking interconnection. The same deck's 2033 total is 474.7 GW.",
            "source": SOURCES["ercot_senate"]["name"],
            "source_url": SOURCES["ercot_senate"]["url"],
        },
        {
            "metric": "Data-center share of June 2026 large-load tracking",
            "count": "",
            "mw": 420812,
            "as_of": "2026-06",
            "definition": "Data centers were 90.2% of tracked large-load MW, labeled 420,812 MW.",
            "source": SOURCES["ercot_senate"]["name"],
            "source_url": SOURCES["ercot_senate"]["url"],
        },
    ]


def timeline_rows():
    return [
        {
            "date": "2024-11-01",
            "actor": "FERC",
            "docket": "ER24-2172-000 and ER24-2172-001",
            "event": "FERC rejected amendments to the Susquehanna interconnection service agreement that would have increased co-located load from 300 MW to 480 MW.",
            "source_url": "https://www.ferc.gov/sites/default/files/2024-11/20241101-3061_er24-2172-000.pdf",
        },
        {
            "date": "2024-11-01",
            "actor": "FERC",
            "docket": "AD24-11-000",
            "event": "FERC convened a technical conference on large loads co-located at generating facilities.",
            "source_url": "https://www.ferc.gov/sites/default/files/2025-02/EL25-49-000.pdf",
        },
        {
            "date": "2024-11-22",
            "actor": "Constellation",
            "docket": "EL25-20-000",
            "event": "Constellation filed a complaint arguing that the PJM tariff lacked rules for generators seeking to serve co-located load.",
            "source_url": "https://www.ferc.gov/sites/default/files/2025-02/EL25-49-000.pdf",
        },
        {
            "date": "2025-02-20",
            "actor": "FERC",
            "docket": "EL25-49-000, AD24-11-000, EL25-20-000",
            "event": "FERC instituted a Section 206 show-cause proceeding and consolidated it with the technical conference and the Constellation complaint.",
            "source_url": "https://www.ferc.gov/news-events/news/ferc-orders-action-co-location-issues-related-data-centers-running-ai",
        },
        {
            "date": "2025-12-18",
            "actor": "FERC",
            "docket": "EL25-49-000 et al.",
            "event": "FERC found PJM's tariff unjust and unreasonable for co-located load and directed new transmission services, revised behind-the-meter generation rules, and compliance filings.",
            "source_url": "https://www.ferc.gov/news-events/news/fact-sheet-ferc-directs-nations-largest-grid-operator-create-new-rules-embrace",
        },
        {
            "date": "2026-02-23",
            "actor": "PJM",
            "docket": "ER26-1479-000 and EL25-49-000",
            "event": "PJM submitted its 60-day compliance filing proposing Firm Contract Demand and Non-Firm Contract Demand transmission service for co-located load.",
            "source_url": "https://www.pjm.com/-/media/DotCom/documents/ferc/filings/2026/20260223-el25-49-000.pdf",
        },
        {
            "date": "2026-06-18",
            "actor": "FERC",
            "docket": "EL25-49-002 et al.",
            "event": "FERC accepted PJM's compliance filing in part, set rates and terms for Interim NITS, Firm Contract Demand, and Non-Firm Contract Demand, and directed further compliance filings within 60 days.",
            "source_url": "https://www.ferc.gov/sites/default/files/2026-06/EL25-49-002_0.pdf",
        },
        {
            "date": "2026-08-17",
            "actor": "PJM",
            "docket": "ER26-1479-002",
            "event": "PJM filed a partial compliance response to the June 18, 2026 order, including Interim NITS provisions and a proposed July 1, 2028 effective date for those Interim NITS provisions.",
            "source_url": "https://www.pjm.com/pjmfiles/directory/etariff/FercDockets/9832/20260817-er26-1479-002.pdf",
        },
        {
            "date": "2026-11-16",
            "actor": "PJM",
            "docket": "ER27-531-000",
            "event": "PJM filed tariff revisions for co-located load and large loads, including Contract Demand Transmission Service, and requested a March 16, 2027 effective date for specified co-location provisions.",
            "source_url": "https://www.pjm.com/pjmfiles/directory/etariff/FercDockets/9997/20261116-er27-531-000.pdf",
        },
        {
            "date": "2026-12-10",
            "actor": "ERCOT",
            "docket": "Batch Zero verification",
            "event": "ERCOT filed the Batch Zero Eligibility Verification and Audit Report: 344 large loads and 180,072 MW qualified.",
            "source_url": SOURCES["ercot_batch"]["url"],
        },
        {
            "date": "2026-12-18",
            "actor": "ERCOT",
            "docket": "M-E121826-01",
            "event": "ERCOT resumed approval-to-energize processing for verified Base Load large loads that meet Planning Guide Section 9.6.",
            "source_url": SOURCES["ercot_notice"]["url"],
        },
    ]


def gas_rows():
    monthly = [
        ("2025-01", 4.13),
        ("2025-02", 4.19),
        ("2025-03", 4.12),
        ("2025-04", 3.42),
        ("2025-05", 3.12),
        ("2025-06", 3.02),
        ("2025-07", 3.20),
        ("2025-08", 2.91),
        ("2025-09", 2.97),
        ("2025-10", 3.19),
        ("2025-11", 3.79),
        ("2025-12", 4.26),
        ("2026-01", 7.72),
        ("2026-02", 3.62),
        ("2026-03", 3.04),
        ("2026-04", 2.77),
        ("2026-05", 2.94),
        ("2026-06", 3.15),
        ("2026-07", 2.89),
        ("2026-08", 2.78),
        ("2026-09", 2.95),
        ("2026-10", 2.99),
        ("2026-11", 3.03),
    ]
    rows = []
    for month, price in monthly:
        rows.append(
            {
                "month": month,
                "henry_hub_usd_per_mmbtu": price,
                "source": SOURCES["eia_hh"]["name"],
                "source_url": SOURCES["eia_hh"]["url"],
                "release_date": "2026-12-23",
            }
        )
    return rows


def main():
    DATA.mkdir(exist_ok=True)
    bra = bra_rows()
    load = load_rows()
    regional = regional_rows()
    ercot = ercot_rows()
    timeline = timeline_rows()
    gas = gas_rows()

    write_json(
        "pjm-bra-clearing-prices.json",
        {
            "dataset": "PJM Base Residual Auction RTO clearing prices",
            "vintage": VINTAGE,
            "unit": "USD per MW-day, UCAP, RTO",
            "rows": bra,
            "sources": [SOURCES["pjm_bra_2026"], SOURCES["pjm_bra_2027"], SOURCES["pjm_bra_2028"]],
        },
    )
    write_csv("pjm-bra-clearing-prices.csv", bra, list(bra[0].keys()))

    write_json(
        "pjm-load-forecast.json",
        {
            "dataset": "PJM RTO summer peak forecast and large-load adjustments",
            "vintage": VINTAGE,
            "rows": load,
            "notes": [
                "Summer peak values are non-coincident unrestricted peaks from Table B-1.",
                "Table B-9 adjustments above embedded were updated by PJM on 2026-02-06.",
                "Table B-9 and B-9b are large-load adjustments. PJM states that adjusted zones include data-center growth. The tables are not a pure data-center census.",
                "The 2025 forecast, cited separately, attributed about 30 GW of about 32 GW of peak-load growth from 2024 to 2030 to data centers.",
            ],
            "sources": [SOURCES["pjm_load_2026"], SOURCES["pjm_cifp"], SOURCES["pjm_load_2025"]],
        },
    )
    write_csv("pjm-load-forecast.csv", load, list(load[0].keys()))

    write_json(
        "regional-markets.json",
        {
            "dataset": "Regional power-market comparison",
            "vintage": VINTAGE,
            "rows": regional,
            "sources": [SOURCES["eia_daily"], SOURCES["pjm_bra_2028"], SOURCES["ercot_batch"], SOURCES["pjm_queue"]],
        },
    )
    write_csv("regional-markets.csv", regional, list(regional[0].keys()))

    write_json(
        "ercot-large-loads.json",
        {
            "dataset": "ERCOT large-load interconnection figures",
            "vintage": VINTAGE,
            "rows": ercot,
            "sources": [SOURCES["ercot_batch"], SOURCES["ercot_senate"], SOURCES["ercot_notice"]],
        },
    )
    write_csv("ercot-large-loads.csv", ercot, list(ercot[0].keys()))

    write_json(
        "ferc-pjm-timeline.json",
        {
            "dataset": "FERC and PJM co-location and large-load timeline",
            "vintage": VINTAGE,
            "rows": timeline,
        },
    )
    write_csv("ferc-pjm-timeline.csv", timeline, list(timeline[0].keys()))

    write_json(
        "eia-henry-hub-monthly.json",
        {
            "dataset": "EIA Henry Hub monthly average spot price",
            "vintage": VINTAGE,
            "unit": "USD per MMBtu",
            "rows": gas,
            "source": SOURCES["eia_hh"],
            "steo_december_2026": {
                "henry_hub_2025": 3.53,
                "henry_hub_2026_projected": 3.42,
                "henry_hub_2027_projected": 2.91,
                "natural_gas_share_of_generation_pct": {"2024": 42, "2025": 40, "2026": 40, "2027": 39},
                "source": SOURCES["eia_steo"],
            },
        },
    )
    write_csv("eia-henry-hub-monthly.csv", gas, list(gas[0].keys()))

    heat = [
        {"architecture": "Combined cycle", "prime_mover": "Combined Cycle", "heat_rate_btu_per_kwh": 7535, "year": 2025},
        {"architecture": "Gas turbine, including aero-derivative simple cycle as the closest published class", "prime_mover": "Gas Turbine", "heat_rate_btu_per_kwh": 10975, "year": 2025},
        {"architecture": "Reciprocating / internal combustion", "prime_mover": "Internal Combustion", "heat_rate_btu_per_kwh": 8853, "year": 2025},
    ]
    write_json(
        "eia-heat-rates.json",
        {
            "dataset": "EIA average tested heat rates, natural gas, full load, weighted by net summer capacity",
            "vintage": VINTAGE,
            "source": SOURCES["eia_heat"],
            "rows": heat,
            "fuel_cell_note": "EIA Table 8.2 does not publish a fuel-cell heat rate. The calculator leaves that heat rate for the user to enter.",
        },
    )
    write_csv("eia-heat-rates.csv", heat, list(heat[0].keys()))

    write_json("sources.json", {"vintage": VINTAGE, "sources": SOURCES})
    print("wrote datasets")


if __name__ == "__main__":
    main()
