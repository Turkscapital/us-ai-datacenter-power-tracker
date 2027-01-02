#!/usr/bin/env python3
"""Fetch authoritative public figures and rewrite tracker datasets and pages.

The site-wide vintage is the timestamp of this successful refresh. Periodic
publications keep their own as-of dates. Failed fetches keep the last good
value and never publish blanks or zeros in place of a previously published
figure.
"""

from __future__ import annotations

import csv
import json
import re
import ssl
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LOG_PATH = DATA / "refresh-log.json"
SNAPSHOT_PATH = DATA / "live-snapshot.json"

UA = "Mozilla/5.0 (compatible; TurksCapitalTracker/1.0; +https://data.turkscapital.com)"
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
MONTH_ABBR = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

EIA_PRICES = "https://www.eia.gov/todayinenergy/prices.php"
EIA_HH_MONTHLY = "https://www.eia.gov/dnav/ng/hist/RNGWHHDM.htm"
EIA_HH_DAILY = "https://www.eia.gov/dnav/ng/hist/rngwhhdd.htm"
EIA_STEO = "https://www.eia.gov/outlooks/steo/"
EIA_HEAT = "https://www.eia.gov/electricity/annual/html/epa_08_02.html"
FRED_HH_DAILY = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DHHNGSP"
PJM_QUEUE = "https://www.pjm.com/-/media/DotCom/planning/services-requests/interconnection-state-level-statistics.pdf"
PJM_RPM = "https://www.pjm.com/markets-and-operations/rpm"
PJM_LOAD_PROCESS = "https://www.pjm.com/planning/resource-adequacy-planning/load-forecast-dev-process"
ERCOT_BATCH = "https://www.ercot.com/files/docs/2026/12/10/Batch_Zero_Verification_and_Audit_Report_2026-12-10-.pdf"
ERCOT_DAM = "https://www.ercot.com/content/cdr/html/dam_spp.html"
ERCOT_RT = "https://www.ercot.com/content/cdr/html/real_time_spp.html"
ERCOT_LARGE_LOAD = "https://www.ercot.com/services/rq/large-load-integration/"

REGION_MAP = {
    "Mid-Atlantic": {
        "region": "PJM",
        "power_point": "Western Hub (PJM), EIA Mid-Atlantic day-ahead snapshot",
        "gas_point": "TETCO-M3, EIA Mid-Atlantic day-ahead snapshot",
    },
    "Houston": {
        "region": "ERCOT",
        "power_point": "Houston Zone, EIA Houston day-ahead snapshot",
        "gas_point": "Houston Ship Channel, EIA Houston day-ahead snapshot",
    },
    "Midwest": {
        "region": "MISO",
        "power_point": "Illinois Hub (MISO), EIA Midwest day-ahead snapshot",
        "gas_point": "Chicago Citygate, EIA Midwest day-ahead snapshot",
    },
    "Louisiana": {
        "region": "SERC / Southeast",
        "power_point": "Entergy, EIA Louisiana day-ahead snapshot. This is not a SERC-wide price.",
        "gas_point": "Henry Hub, EIA Louisiana day-ahead snapshot",
    },
    "Southern CA": {
        "region": "WECC",
        "power_point": "SP-15 (CAISO), EIA Southern California day-ahead snapshot.",
        "gas_point": "SoCal Border, EIA Southern California day-ahead snapshot.",
    },
}


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self._table = None
        self._row = None
        self._cell = None
        self._capture = False

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []
            self._capture = True

    def handle_endtag(self, tag):
        if tag in {"td", "th"} and self._capture:
            text = re.sub(r"\s+", " ", "".join(self._cell)).strip()
            self._row.append(text)
            self._cell = None
            self._capture = False
        elif tag == "tr" and self._row is not None:
            if self._row:
                self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None

    def handle_data(self, data):
        if self._capture and self._cell is not None:
            self._cell.append(data)


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso_date(dt):
    return dt.strftime("%Y-%m-%d")


def schema_datetime(dt):
    """Full ISO 8601 datetime with an explicit timezone, for JSON-LD date fields."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ZoneInfo("America/New_York")).isoformat(timespec="seconds")


def long_date(value):
    if isinstance(value, datetime):
        value = value.date()
    elif isinstance(value, str):
        value = datetime.strptime(value[:10], "%Y-%m-%d").date()
    return f"{value.day} {value.strftime('%B')} {value.year}"


def short_date(value):
    if isinstance(value, datetime):
        value = value.date()
    elif isinstance(value, str):
        value = datetime.strptime(value[:10], "%Y-%m-%d").date()
    return f"{value.day} {value.strftime('%b')} {value.year}"


def eia_dates(prices):
    prices = prices or {}
    delivery = prices.get("delivery_date") or prices.get("as_of")
    traded = prices.get("traded_date")
    return traded, delivery


def eia_latest_phrase(prices):
    traded, delivery = eia_dates(prices)
    if traded and delivery:
        core = (
            f"Latest EIA daily prices (traded {short_date(traded)} "
            f"for delivery {short_date(delivery)})"
        )
    elif delivery:
        core = f"Latest EIA daily prices for delivery {short_date(delivery)}"
    else:
        core = "Latest EIA daily prices"
    return (
        core
        + ". EIA publishes on business days; the tracker picks up each new release automatically."
    )


def eia_point_label(point, prices):
    traded, delivery = eia_dates(prices)
    if traded and delivery:
        stamp = f"traded {short_date(traded)} for delivery {short_date(delivery)}"
    elif delivery:
        stamp = f"delivery {short_date(delivery)}"
    else:
        stamp = "latest available release"
    return f"{point}, latest EIA daily price, {stamp}"


def ercot_day_label(value):
    text = str(value or "")
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return short_date(datetime.strptime(text[:10], fmt).strftime("%Y-%m-%d"))
        except ValueError:
            continue
    return text


def ercot_interval_label(interval):
    text = str(interval or "").strip()
    if text.isdigit() and len(text) == 4:
        return f"{text[:2]}:{text[2:]}"
    if text.isdigit() and len(text) <= 2:
        return f"hour ending {int(text)}"
    return text


def ercot_market_print(row, source_url):
    if not row or not positive(row.get("price")):
        return None
    if row.get("source_url") != source_url:
        return None
    if row.get("interval") == "EIA fallback":
        return None
    return row


def ercot_print_sentence(kind, row):
    bits = [
        f"ERCOT {kind} HB_HOUSTON {money(row['price'])}/MWh",
        f"operating day {ercot_day_label(row.get('oper_day'))}",
    ]
    interval = ercot_interval_label(row.get("interval"))
    if interval:
        bits.append(interval)
    if row.get("as_of_label"):
        bits.append(f"posted {row['as_of_label']}")
    return ", ".join(bits) + "."


def month_label(ym):
    year, month = ym.split("-")
    return f"{MONTHS[int(month) - 1]} {year}"


def money(value, digits=2):
    return f"${value:,.{digits}f}"


def qty(value, digits=0):
    return f"{value:,.{digits}f}"


def parse_number(text):
    if text is None:
        return None
    raw = str(text).strip().replace(",", "").replace("$", "")
    if raw in {"", "-", "--", "NA", "W", "—"}:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def positive(value):
    return value is not None and value > 0


def fetch(url, binary=False, retries=4, pause=3.0):
    last_error = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": UA,
                "Accept": "*/*",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=45, context=ssl.create_default_context()) as resp:
                payload = resp.read()
                if b"Access Denied" in payload[:400] or b"don't have permission" in payload[:500]:
                    raise urllib.error.URLError("access denied")
                return payload if binary else payload.decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(pause * (attempt + 1))
    raise RuntimeError(f"fetch failed for {url}: {last_error}")


def parse_tables(html):
    parser = TableParser()
    parser.feed(html)
    return parser.tables


def load_json(path, default=None):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_csv(path, rows, fieldnames):
    names = list(fieldnames)
    for row in rows:
        for key in row:
            if key not in names:
                names.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=names, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def record(log, name, status, detail):
    log.append({"source": name, "status": status, "detail": detail})
    print(f"[{status}] {name}: {detail}")


def parse_eia_prices(html):
    page_date = None
    match = re.search(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(20\d{2})",
        html,
    )
    if match:
        month = MONTHS.index(match.group(1)) + 1
        page_date = f"{match.group(3)}-{month:02d}-{int(match.group(2)):02d}"
    spots = {}
    for table in parse_tables(html):
        joined = " ".join(" ".join(row) for row in table)
        if "Select Spot Prices" not in joined or "Mid-Atlantic" not in joined:
            continue
        for row in table:
            if not row:
                continue
            region = row[0]
            if region in REGION_MAP or region in {"Northern CA", "New England", "New York City", "Southwest", "Northwest"}:
                gas = parse_number(row[1]) if len(row) > 1 else None
                power = parse_number(row[3]) if len(row) > 3 else None
                if positive(gas) or positive(power):
                    spots[region] = {"gas": gas, "power": power}
    if "Mid-Atlantic" not in spots or "Houston" not in spots:
        raise ValueError("EIA daily prices table missing Mid-Atlantic or Houston")
    if not positive(spots["Mid-Atlantic"]["power"]) or not positive(spots["Houston"]["power"]):
        raise ValueError("EIA daily prices parsed non-positive hub values")
    traded_date = None
    close = re.search(r"(\d{1,2})/(\d{1,2})/(\d{2})\s+Close", html)
    if close:
        traded_date = (
            f"20{int(close.group(3)):02d}-{int(close.group(1)):02d}-{int(close.group(2)):02d}"
        )
    if not page_date:
        raise ValueError("EIA daily prices page missing a delivery date")
    return {
        "as_of": page_date,
        "delivery_date": page_date,
        "traded_date": traded_date,
        "spots": spots,
        "source_url": EIA_PRICES,
    }


def parse_hh_monthly(html):
    release = None
    match = re.search(r"Release Date:\s*([0-9/]+)", html)
    if match:
        month, day, year = match.group(1).split("/")
        release = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
    rows = []
    for table in parse_tables(html):
        for row in table:
            if not row or not re.fullmatch(r"20\d{2}", row[0]):
                continue
            year = int(row[0])
            for idx, cell in enumerate(row[1:13], start=1):
                value = parse_number(cell)
                if value is None:
                    continue
                rows.append({"month": f"{year:04d}-{idx:02d}", "price": value})
    if len(rows) < 12:
        raise ValueError("Henry Hub monthly table parsed too few rows")
    return {"release_date": release, "rows": rows, "source_url": EIA_HH_MONTHLY}


def parse_hh_daily(html):
    release = None
    match = re.search(r"Release Date:\s*([0-9/]+)", html)
    if match:
        month, day, year = match.group(1).split("/")
        release = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
    latest = None
    week_re = re.compile(
        r"(20\d{2})\s+([A-Za-z]{3})-\s*(\d{1,2})\s+to\s+([A-Za-z]{3})?-\s*(\d{1,2})"
    )
    for table in parse_tables(html):
        for row in table:
            if not row:
                continue
            found = week_re.search(row[0].replace("  ", " "))
            if not found:
                continue
            year = int(found.group(1))
            start_month = MONTH_ABBR[found.group(2).lower()[:3]]
            start_day = int(found.group(3))
            start = datetime(year, start_month, start_day)
            values = [parse_number(cell) for cell in row[1:6]]
            for offset, value in enumerate(values):
                if value is None:
                    continue
                stamp = start + timedelta(days=offset)
                latest = {"date": stamp.strftime("%Y-%m-%d"), "price": value}
    if not latest or not positive(latest["price"]):
        raise ValueError("Henry Hub daily table had no latest print")
    latest["release_date"] = release
    latest["source_url"] = EIA_HH_DAILY
    return latest


def parse_fred_hh_daily(text):
    latest = None
    for line in text.splitlines()[1:]:
        if "," not in line:
            continue
        date, value = line.split(",", 1)
        price = parse_number(value)
        if price is None:
            continue
        latest = {"date": date.strip(), "price": price, "source_url": FRED_HH_DAILY, "release_date": date.strip()}
    if not latest or not positive(latest["price"]):
        raise ValueError("FRED Henry Hub daily series empty")
    return latest


def parse_steo(html):
    release = None
    stripped = re.sub(r"<[^>]+>", " ", html)
    stripped = stripped.replace("&nbsp;", " ")
    stripped = re.sub(r"\s+", " ", stripped)
    match = re.search(
        r"Release Date:\s*(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(20\d{2})",
        stripped,
    )
    if match:
        month = MONTHS.index(match.group(1)) + 1
        release = f"{match.group(3)}-{month:02d}-{int(match.group(2)):02d}"
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    hh = re.search(
        r"Natural gas spot price\s*\(dollars per million BTU\)\s*([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)",
        text,
        re.I,
    )
    share = re.search(
        r"Shares of U\.S\. electricity generation.*?Natural gas\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)",
        text,
        re.I,
    )
    if not hh or not share:
        raise ValueError("STEO overview table missing Henry Hub or gas share")
    years = re.search(r"Overview\s+(20\d{2})\s+(20\d{2})\s+(20\d{2}) projected\s+(20\d{2}) projected", text)
    year_labels = [years.group(i) for i in range(1, 5)] if years else ["2024", "2025", "2026", "2027"]
    return {
        "release_date": release,
        "source_url": EIA_STEO,
        "henry_hub": {year_labels[i]: float(hh.group(i + 1)) for i in range(4)},
        "gas_share_pct": {year_labels[i]: float(share.group(i + 1)) for i in range(4)},
        "label": f"EIA STEO, {long_date(release)}" if release else "EIA STEO",
    }


def parse_heat_rates(html):
    text = re.sub(r"<[^>]+>", " ", html)
    text = text.replace("&#39;", "'")
    text = re.sub(r"\s+", " ", text)
    year_match = re.findall(r"(20\d{2}) Steam Generator", text)
    if not year_match:
        raise ValueError("heat-rate table years missing")
    year = year_match[-1]
    block = text[text.rfind(f"{year} Steam Generator"):]
    gt = re.search(r"Gas Turbine -- [0-9,]+ ([0-9,]+)", block)
    ic = re.search(r"Internal Combustion -- [0-9,]+ ([0-9,]+)", block)
    cc = re.search(r"Combined Cycle W [0-9,]+ ([0-9,]+)", block)
    if not (gt and ic and cc):
        raise ValueError("heat-rate natural gas columns missing")
    values = {
        "combined_cycle": int(cc.group(1).replace(",", "")),
        "gas_turbine": int(gt.group(1).replace(",", "")),
        "internal_combustion": int(ic.group(1).replace(",", "")),
        "year": int(year),
    }
    if not all(positive(values[k]) for k in ("combined_cycle", "gas_turbine", "internal_combustion")):
        raise ValueError("heat-rate values were not positive")
    return values


def parse_pjm_queue(pdf_bytes):
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(pdf_bytes))
    text = "\n".join((page.extract_text() or "") for page in reader.pages[:4])
    as_of = None
    match = re.search(
        r"As of\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(20\d{2})",
        text,
    )
    if match:
        month = MONTHS.index(match.group(1)) + 1
        as_of = f"{match.group(3)}-{month:02d}-{int(match.group(2)):02d}"
    gw = re.findall(r"([0-9]+(?:\.[0-9]+)?)\s*GW", text)
    totals = re.search(r"Total\s+(\d+)\s+(\d+)", text)
    cycle = re.search(r"~?\s*(\d+)\s*days/Cycle", text)
    if len(gw) < 2 or not totals:
        raise ValueError("PJM queue PDF missing GW totals")
    agreements_gw = float(gw[0])
    study_gw = float(gw[1])
    if not positive(agreements_gw) or not positive(study_gw):
        raise ValueError("PJM queue GW values were not positive")
    return {
        "as_of": as_of,
        "agreements_gw": agreements_gw,
        "study_gw": study_gw,
        "agreements_projects": int(totals.group(1)),
        "study_projects": int(totals.group(2)),
        "cycle_days": int(cycle.group(1)) if cycle else 690,
        "source_url": PJM_QUEUE,
    }


def latest_bra_from_rpm(html):
    years = re.findall(r"rpm-auction-info/(20\d{2}-20\d{2})/[^\"']+bra-results\.xlsx", html, re.I)
    if not years:
        years = re.findall(r"(20\d{2}-20\d{2})-bra-results", html, re.I)
    if not years:
        raise ValueError("PJM RPM page listed no BRA results workbooks")
    latest = sorted(set(years))[-1]
    start, end = latest.split("-")
    delivery = f"{start}/{end}"
    base = f"https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/{latest}"
    return {
        "delivery_year": delivery,
        "xlsx_url": f"{base}/{latest}-bra-results.xlsx",
        "report_url": f"{base}/{latest}-bra-results-report.pdf",
        "report_url_alt": f"{base}/{latest}-bra-report.pdf",
    }


def parse_bra_xlsx(xlsx_bytes, delivery_year, source_url):
    import openpyxl

    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes), data_only=True)
    price = None
    cleared = None
    if "Summary" in wb.sheetnames:
        ws = wb["Summary"]
        seen_cleared_header = False
        for row in ws.iter_rows(values_only=True):
            label = str(row[0]).strip() if row and row[0] is not None else ""
            if label == "RTO" and price is None and isinstance(row[1], (int, float)):
                price = float(row[1])
            if "Sell Offers Cleared" in label or "Cleared [Equivalent" in label:
                seen_cleared_header = True
            if seen_cleared_header and label == "RTO" and isinstance(row[1], (int, float)):
                cleared = float(row[1])
                break
    if price is None and "BRA Resource Clearing Results" in wb.sheetnames:
        ws = wb["BRA Resource Clearing Results"]
        for row in ws.iter_rows(values_only=True):
            if row and str(row[0]).strip() == "RTO" and isinstance(row[3] if len(row) > 3 else None, (int, float)):
                price = float(row[3])
                break
    if not positive(price) or not positive(cleared):
        raise ValueError(f"BRA workbook missing RTO price or cleared UCAP for {delivery_year}")
    annual_billion = round(cleared * price * 365 / 1_000_000_000, 1)
    return {
        "delivery_year": delivery_year,
        "rto_clearing_price_usd_per_mw_day": round(price, 2),
        "cleared_ucap_mw": round(cleared, 1),
        "cleared_mw_times_price_usd_billion": annual_billion,
        "source_url": source_url,
    }


def parse_bra_report(pdf_bytes):
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(pdf_bytes))
    text = "\n".join((page.extract_text() or "") for page in reader.pages[:8])
    irm = None
    match = re.search(r"cleared at a ([0-9]+(?:\.[0-9]+)?)% Installed Reserve Margin", text, re.I)
    if match:
        irm = float(match.group(1))
    date = None
    match = re.search(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(20\d{2})",
        text,
    )
    if match:
        month = MONTHS.index(match.group(1)) + 1
        date = f"{match.group(3)}-{month:02d}-{int(match.group(2)):02d}"
    cap = None
    match = re.search(r"price cap of \$([0-9]+(?:\.[0-9]+)?)", text, re.I)
    if match:
        cap = float(match.group(1))
    return {"irm_pct": irm, "report_date": date, "cap": cap}


def latest_load_forecast_url(html):
    links = re.findall(
        r"https://www\.pjm\.com/-/media/DotCom/planning/res-adeq/load-forecast/(20\d{2})-load-report-tables\.xlsx",
        html,
    )
    rel = re.findall(r"/(?:-/media/DotCom/planning/res-adeq/load-forecast/)?(20\d{2})-load-report-tables\.xlsx", html)
    years = sorted({int(y) for y in links + rel})
    if not years:
        return 2026, "https://www.pjm.com/-/media/DotCom/planning/res-adeq/load-forecast/2026-load-report-tables.xlsx"
    year = years[-1]
    return year, f"https://www.pjm.com/-/media/DotCom/planning/res-adeq/load-forecast/{year}-load-report-tables.xlsx"


def parse_load_forecast(xlsx_bytes, year, url):
    import openpyxl

    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes), data_only=True)
    if "Table B1" not in wb.sheetnames:
        raise ValueError("load forecast workbook missing Table B1")

    def rto_series(sheet_name, start_year):
        ws = wb[sheet_name]
        header_years = []
        values = None
        for row in ws.iter_rows(values_only=True):
            cells = list(row)
            years = [c for c in cells if isinstance(c, int) and 2020 <= c <= 2060]
            if len(years) >= 10 and not header_years:
                header_years = years
            if cells and str(cells[0]).strip() == "PJM RTO":
                nums = [c for c in cells[1:] if isinstance(c, (int, float)) and float(c) >= 100]
                values = nums
                break
        if not header_years or not values:
            raise ValueError(f"{sheet_name} missing PJM RTO series")
        # B1 has metered/unrestricted columns before forecast years.
        if sheet_name == "Table B1":
            values = values[-len(header_years):]
        mapping = {}
        for idx, yr in enumerate(header_years):
            if idx < len(values) and values[idx] not in (None, ""):
                mapping[int(yr)] = int(round(float(values[idx])))
        if start_year not in mapping:
            raise ValueError(f"{sheet_name} missing {start_year}")
        return mapping

    peaks = rto_series("Table B1", year)
    above = rto_series("Table B9", year) if "Table B9" in wb.sheetnames else {}
    total_adj = rto_series("Table B9b", year) if "Table B9b" in wb.sheetnames else {}
    vintage = f"{year}-01-14"
    note = ""
    if "Table B9" in wb.sheetnames:
        for row in wb["Table B9"].iter_rows(max_row=8, values_only=True):
            joined = " ".join(str(c) for c in row if c)
            found = re.search(r"updated\s+(\d{1,2}/\d{1,2}/20\d{2})", joined, re.I)
            if found:
                month, day, yr = found.group(1).split("/")
                note = f"; Table B-9 updated {int(yr):04d}-{int(month):02d}-{int(day):02d}"
    rows = []
    for yr in sorted(peaks):
        rows.append(
            {
                "year": yr,
                "rto_summer_peak_mw": peaks[yr],
                "adjustments_above_embedded_mw": above.get(yr, ""),
                "total_load_associated_with_adjustments_mw": total_adj.get(yr, ""),
                "source": f"PJM {year} Long-Term Load Forecast tables B-1, B-9, and B-9b",
                "source_url": url,
                "vintage": vintage + note,
            }
        )
    if not rows or not positive(rows[0]["rto_summer_peak_mw"]):
        raise ValueError("load forecast rows empty")
    return {"year": year, "url": url, "rows": rows, "vintage": vintage + note}


def parse_ercot_batch(pdf_bytes, url):
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(pdf_bytes))
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    match = re.search(r"Total\s+(\d+)\s+([0-9,]+)\s+(\d+)\s+([0-9,]+)", text)
    if not match:
        raise ValueError("ERCOT Batch Zero PDF missing Table 1 totals")
    count = int(match.group(1))
    mw = int(match.group(2).replace(",", ""))
    disqualified = int(match.group(3))
    disqualified_mw = int(match.group(4).replace(",", ""))
    if count <= 0 or mw <= 0:
        raise ValueError("ERCOT Batch Zero totals were not positive")
    date = None
    found = re.search(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(20\d{2})",
        text,
    )
    if found:
        month = MONTHS.index(found.group(1)) + 1
        date = f"{found.group(3)}-{month:02d}-{int(found.group(2)):02d}"
    return {
        "count": count,
        "mw": mw,
        "disqualified": disqualified,
        "disqualified_mw": disqualified_mw,
        "as_of": date,
        "source_url": url,
    }


def parse_ercot_spp(html, hub="HB_HOUSTON"):
    tables = parse_tables(html)
    target = None
    for table in tables:
        if table and hub in table[0]:
            target = table
            break
    if not target:
        raise ValueError(f"ERCOT SPP table missing {hub}")
    idx = target[0].index(hub)
    last = None
    for row in target[1:]:
        if len(row) <= idx:
            continue
        price = parse_number(row[idx])
        if price is None:
            continue
        last = {
            "oper_day": row[0],
            "interval": row[1] if len(row) > 1 else "",
            "price": price,
        }
    if not last:
        raise ValueError(f"ERCOT SPP table had no {hub} prints")
    stamp = None
    found = re.search(r"Last (?:Updated|Date and Time):\s*([A-Za-z]{3}\s+\d{1,2},\s+20\d{2}\s+\d{1,2}:\d{2})", html)
    if found:
        stamp = found.group(1)
    last["as_of_label"] = stamp
    return last


def keep_or_update(previous, fetched, key_ok):
    if fetched is not None and key_ok(fetched):
        return fetched, True
    return previous, False


def fmt_price(value):
    if value is None or value == "":
        return "—"
    return f"{float(value):.2f}"


def regional_from_spots(previous_rows, spots, eia_prices, queue, bra, load, ercot, ercot_dam, ercot_rt):
    as_of = eia_prices.get("delivery_date") or eia_prices.get("as_of")
    traded, delivery = eia_dates(eia_prices)
    by_region = {row["region"]: dict(row) for row in previous_rows}
    latest_bra = bra["rows"][-1]
    peak_2036 = next((r for r in load["rows"] if r["year"] == 2036), load["rows"][-1])
    peak_2026 = next((r for r in load["rows"] if r["year"] == load["rows"][0]["year"]), load["rows"][0])
    peak_2030 = next((r for r in load["rows"] if r["year"] == 2030), None)
    adj_2030 = peak_2030["total_load_associated_with_adjustments_mw"] if peak_2030 else ""
    northern = spots.get("Northern CA", {})
    for eia_region, meta in REGION_MAP.items():
        spot = spots.get(eia_region)
        row = by_region.get(meta["region"], {"region": meta["region"]})
        if spot and positive(spot.get("power")):
            row["wholesale_power_usd_per_mwh"] = spot["power"]
        if spot and positive(spot.get("gas")):
            row["gas_usd_per_mmbtu"] = spot["gas"]
        point_names = {
            "PJM": ("Western Hub (PJM)", "TETCO-M3"),
            "ERCOT": ("Houston Zone", "Houston Ship Channel"),
            "MISO": ("Illinois Hub (MISO)", "Chicago Citygate"),
            "SERC / Southeast": ("Entergy", "Henry Hub"),
            "WECC": ("SP-15 (CAISO)", "SoCal Border"),
        }
        power_name, gas_name = point_names[meta["region"]]
        row["power_point"] = eia_point_label(power_name, eia_prices)
        row["gas_point"] = eia_point_label(gas_name, eia_prices)
        if meta["region"] == "SERC / Southeast":
            row["power_point"] += ". This is not a SERC-wide price."
        if meta["region"] == "WECC" and northern.get("power"):
            row["power_point"] += f". NP-15 printed ${northern['power']:.2f}/MWh on the same EIA release."
            if northern.get("gas"):
                row["gas_point"] += f". PG&E Citygate printed ${northern['gas']:.2f}/MMBtu on the same EIA release."
        if meta["region"] == "ERCOT":
            extras = []
            dam = ercot_market_print(ercot_dam, ERCOT_DAM)
            rt = ercot_market_print(ercot_rt, ERCOT_RT)
            if dam:
                extras.append(ercot_print_sentence("day-ahead", dam))
            if rt:
                extras.append(ercot_print_sentence("real-time", rt))
            if extras:
                row["power_point"] += ". " + " ".join(extras)
        row["price_vintage"] = as_of
        row["eia_traded_date"] = traded or ""
        row["eia_delivery_date"] = delivery or ""
        by_region[meta["region"]] = row

    pjm = by_region["PJM"]
    pjm["market"] = "PJM Interconnection capacity and energy markets"
    pjm["large_load_or_pipeline"] = (
        f"{peak_2026['year']} forecast summer peak {qty(peak_2026['rto_summer_peak_mw'])} MW in {peak_2026['year']}"
        + (f" and {qty(peak_2030['rto_summer_peak_mw'])} MW in 2030. Table B-9b total load associated with adjustments: "
           f"{qty(peak_2026['total_load_associated_with_adjustments_mw'])} MW in {peak_2026['year']} and {qty(adj_2030)} MW in 2030."
           if peak_2030 else ".")
    )
    pjm["capacity_or_adequacy"] = (
        f"{latest_bra['delivery_year']} BRA RTO clearing price ${latest_bra['rto_clearing_price_usd_per_mw_day']:.2f}/MW-day. "
        f"RPM installed reserve margin {latest_bra['rpm_reserve_margin_pct']}%."
    )
    pjm["queue_or_study"] = (
        f"Generation queue as of {queue['as_of']}: {queue['agreements_projects']} projects and {queue['agreements_gw']} GW with agreements; "
        f"{queue['study_projects']} projects and {queue['study_gw']} GW under study. Published cycle duration about {queue['cycle_days']} days. "
        "This is a generation interconnection queue, not a large-load queue."
    )
    pjm["gas_context"] = (
        "Appalachian production sits inside the PJM footprint. The latest EIA daily prices use TETCO-M3 for Mid-Atlantic gas, not Eastern Gas South."
    )
    pjm["source_urls"] = " | ".join([EIA_PRICES, bra["latest_report_url"], load["url"], PJM_QUEUE])

    ercot_row = by_region["ERCOT"]
    batch = next(r for r in ercot["rows"] if r["metric"] == "Qualified Batch Zero large loads")
    tracking = next((r for r in ercot["rows"] if "Data-center share" in r["metric"]), None)
    ercot_row["market"] = "ERCOT energy-only market; large-load interconnection process"
    extra = ""
    if tracking:
        extra = (
            f" June 2026 tracking cited in July 29, 2026 Senate testimony: about 474 GW of large loads, "
            f"of which data centers were {qty(tracking['mw'])} MW (90.2%)."
        )
    ercot_row["large_load_or_pipeline"] = (
        f"Batch Zero verification as of {batch['as_of']}: {batch['count']} large loads and {qty(batch['mw'])} MW qualified; "
        f"18 loads and 11,237 MW disqualified.{extra}"
    )
    ercot_row["capacity_or_adequacy"] = "ERCOT does not operate a PJM-style capacity auction. Adequacy is an energy-market and reserve question."
    ercot_row["queue_or_study"] = (
        "Batch Zero study report scheduled for 2027-10-08 in ERCOT's December 17, 2026 PUC presentation. "
        "Energization approvals for verified Base Load resumed 2026-12-18."
    )
    ercot_row["gas_context"] = "Permian and Gulf Coast supply. The latest EIA daily prices use Houston Ship Channel for Houston gas, not Waha."
    ercot_row["source_urls"] = " | ".join([EIA_PRICES, ERCOT_BATCH, "https://www.ercot.com/files/docs/2026/07/29/ERCOT-Senate-July-29-Panel-1-Assessing-The-Grid.pdf"])

    spp = by_region.get("SPP", {"region": "SPP"})
    spp["market"] = "Southwest Power Pool"
    spp["wholesale_power_usd_per_mwh"] = spp.get("wholesale_power_usd_per_mwh", "")
    spp["gas_usd_per_mmbtu"] = spp.get("gas_usd_per_mmbtu", "")
    spp["power_point"] = "The latest EIA daily prices select spot table does not publish an SPP hub."
    spp["gas_point"] = "The latest EIA daily prices select spot table does not publish an SPP gas hub."
    spp["price_vintage"] = as_of
    spp["eia_traded_date"] = traded or ""
    spp["eia_delivery_date"] = delivery or ""
    spp.setdefault("large_load_or_pipeline", "Not published in the cited primary sources for this vintage.")
    spp.setdefault("capacity_or_adequacy", "No SPP capacity clearing price is included in this vintage.")
    spp.setdefault("queue_or_study", "No SPP queue wait time is included in this vintage.")
    spp.setdefault("gas_context", "Use a delivered-gas price specific to the site. The calculator accepts a user-entered hub price.")
    spp["source_urls"] = EIA_PRICES
    by_region["SPP"] = spp

    order = ["PJM", "ERCOT", "MISO", "SERC / Southeast", "WECC", "SPP"]
    rows = []
    for name in order:
        row = by_region[name]
        row.setdefault("large_load_or_pipeline", "Not published in the cited primary sources for this vintage.")
        row.setdefault("capacity_or_adequacy", "Not included in this vintage.")
        row.setdefault("queue_or_study", "Not included in this vintage.")
        rows.append(row)
    return rows


def replace_vintage_strings(html, vintage_long, vintage_short, last_updated, date_modified):
    html = re.sub(r"Dataset vintage \d{1,2} [A-Za-z]+ 20\d{2}", f"Dataset vintage {vintage_long}", html)
    html = re.sub(r"dataset vintage \d{1,2} [A-Za-z]+ 20\d{2}", f"dataset vintage {vintage_long}", html)
    html = re.sub(r"vintage \d{1,2} [A-Za-z]+ 20\d{2}", f"vintage {vintage_long}", html)
    html = re.sub(
        r"Last updated <b>[^<]+</b>",
        f"Last updated <b>{last_updated}</b>",
        html,
    )
    html = re.sub(r'"dateModified":\s*"[^"]+"', f'"dateModified": "{date_modified}"', html)
    html = html.replace("27 December 2026 dataset vintage", f"{vintage_long} dataset vintage")
    html = html.replace("the 27 December 2026 dataset vintage", f"the {vintage_long} dataset vintage")
    return html


def replace_marked(html, name, inner):
    start = f"<!-- LIVE:{name} -->"
    end = f"<!-- /LIVE:{name} -->"
    i = html.find(start)
    j = html.find(end)
    if i < 0 or j < 0 or j < i:
        raise RuntimeError(f"missing LIVE marker {name}")
    return html[: i + len(start)] + "\n" + inner.strip() + "\n" + html[j:]


def strip_timeline(html):
    html = re.sub(
        r"\s*<h3>FERC and PJM co-location timeline</h3>.*?</ol>",
        "",
        html,
        count=1,
        flags=re.S,
    )
    html = re.sub(
        r'\s*<a class="btn secondary" href="/data/ferc-pjm-timeline\.(?:csv|json)" download>[^<]+</a>',
        "",
        html,
    )
    return html


def render_index(html, snap):
    html = strip_timeline(html)
    html = replace_vintage_strings(html, snap["vintage_long"], snap["vintage_short"], snap["last_updated_short"], snap["date_modified"])
    latest_bra = snap["bra"]["latest"]
    prior_bra = snap["bra"]["prior"]
    hh = snap["henry_hub"]
    spots = snap["eia_prices"]["spots"]
    as_of = snap["eia_prices"].get("delivery_date") or snap["eia_prices"]["as_of"]
    eia_phrase = eia_latest_phrase(snap["eia_prices"])
    traded, delivery = eia_dates(snap["eia_prices"])
    dam = ercot_market_print(snap.get("ercot_dam"), ERCOT_DAM)
    rt = ercot_market_print(snap.get("ercot_rt"), ERCOT_RT)
    queue = snap["queue"]
    load = snap["load"]
    ercot = snap["ercot"]
    steo = snap["steo"]
    daily = snap["henry_hub_daily"]

    eia_tip = eia_phrase
    dam_tip = ercot_print_sentence("day-ahead", dam) if dam else "ERCOT day-ahead HB_HOUSTON"
    rt_tip = ercot_print_sentence("real-time", rt) if rt else ""
    dam_item = ""
    if dam:
        dam_item = (
            f'<span class="ticker-item" title="{dam_tip}"><span class="sym">ERCOT DAM HOU</span>'
            f'<span class="px">{money(dam["price"])}</span><span>/MWh</span></span>'
        )
    rt_item = ""
    if rt:
        rt_item = (
            f'<span class="ticker-item" title="{rt_tip}"><span class="sym">ERCOT RT HOU</span>'
            f'<span class="px">{money(rt["price"])}</span><span>/MWh</span></span>'
        )
    ticker = f"""<div class="ticker-track">
      <span class="ticker-item up"><span class="sym">PJM BRA {latest_bra['delivery_year'][2:4]}/{latest_bra['delivery_year'][-2:]}</span><span class="px">{money(latest_bra['price'])}</span><span>/MW-day</span></span>
      <span class="ticker-item"><span class="sym">PJM BRA {prior_bra['delivery_year'][2:4]}/{prior_bra['delivery_year'][-2:]}</span><span class="px">{money(prior_bra['price'])}</span></span>
      <span class="ticker-item"><span class="sym">ERCOT BZ</span><span class="px">{qty(ercot['mw'])} MW</span><span>{ercot['count']} loads</span></span>
      {dam_item}
      {rt_item}
      <span class="ticker-item up"><span class="sym">HH {hh['latest_month_short']}</span><span class="px">{money(hh['latest_price'])}</span><span>/MMBtu</span></span>
      <span class="ticker-item"><span class="sym">HH DAILY</span><span class="px">{money(daily['price'])}</span></span>
      <span class="ticker-item" title="{eia_tip}"><span class="sym">PJM WH</span><span class="px">{money(spots['Mid-Atlantic']['power'])}</span><span>/MWh</span></span>
      <span class="ticker-item" title="{eia_tip}"><span class="sym">ERCOT HOU</span><span class="px">{money(spots['Houston']['power'])}</span><span>/MWh</span></span>
      <span class="ticker-item" title="{eia_tip}"><span class="sym">TETCO-M3</span><span class="px">{money(spots['Mid-Atlantic']['gas'])}</span></span>
      <span class="ticker-item" title="{eia_tip}"><span class="sym">HSC</span><span class="px">{money(spots['Houston']['gas'])}</span></span>
      <span class="ticker-item"><span class="sym">PJM 2036 PEAK</span><span class="px">{qty(load['peak_2036'])} MW</span></span>
      <span class="ticker-item"><span class="sym">PJM QUEUE STUDY</span><span class="px">{queue['study_gw']} GW</span></span>
      <span class="ticker-item"><span class="sym">GAS GEN SHARE</span><span class="px">{int(steo['gas_share_current'])}%</span><span>EIA STEO {steo['share_year']}</span></span>
    </div>"""
    html = replace_marked(html, "TICKER", ticker)

    stats = f"""<div class="stats">
        <div class="stat"><b class="count" data-count="{latest_bra['price']}" data-digits="2" data-prefix="$">{money(latest_bra['price'])}</b><span>PJM {latest_bra['delivery_year']} BRA RTO clearing price, $/MW-day. PJM, {long_date(latest_bra['report_date'])}.</span><svg class="spark" id="sparkBra" aria-hidden="true"></svg><div class="detail">Prior auction {prior_bra['delivery_year']} cleared at {money(prior_bra['price'])}/MW-day. 2024/2025 cleared at $28.92/MW-day.</div></div>
        <div class="stat"><b class="count" data-count="{ercot['mw']}" data-digits="0" data-suffix=" MW">{qty(ercot['mw'])} MW</b><span>ERCOT Batch Zero large loads qualified. ERCOT, {long_date(ercot['as_of'])}.</span><svg class="spark" id="sparkErcot" aria-hidden="true"></svg><div class="detail">{ercot['count']} qualified loads. June 2026 tracking cited 420,812 MW of data-center large load, a different population.</div></div>
        <div class="stat"><b class="count" data-count="{hh['latest_price']}" data-digits="2" data-prefix="$">{money(hh['latest_price'])}</b><span>Henry Hub monthly average, {month_label(hh['latest_month'])}, $/MMBtu. EIA, released {long_date(hh['release_date'])}.</span><svg class="spark" id="sparkHh" aria-hidden="true"></svg><div class="detail">{month_label(hh['prior_month'])} monthly average {money(hh['prior_price'])}. Latest daily print {money(daily['price'])} on {long_date(daily['date'])}.</div></div>
        <div class="stat"><b class="count" data-count="{load['peak_2036']}" data-digits="0" data-suffix=" MW">{qty(load['peak_2036'])} MW</b><span>PJM summer peak forecast for 2036. PJM {load['year']} Load Forecast, {load['vintage_label']}.</span><svg class="spark" id="sparkLoad" aria-hidden="true"></svg><div class="detail">{load['first_year']} summer peak forecast {qty(load['peak_first'])} MW. Table B-9b adjustment load {qty(load['adj_2036'])} MW in 2036.</div></div>
      </div>"""
    html = replace_marked(html, "STATS", stats)
    if '</div>\n    </div>\n\n    <div class="wrap desk-shell"' not in html and '<!-- /LIVE:STATS -->\n    </div>' not in html:
        html = html.replace("<!-- /LIVE:STATS -->", "<!-- /LIVE:STATS -->\n    </div>", 1)

    html = html.replace(
        'data-readout="<strong>PJM</strong>',
        'data-readout="<strong>PJM</strong>',
    )
    # Map readouts: replace the attribute value only, stopping at the closing quote.
    def set_readout(html, region, value):
        needle = f'data-region="{region}" data-readout="'
        i = html.find(needle)
        if i < 0:
            raise RuntimeError(f"missing map node {region}")
        j = html.find('"', i + len(needle))
        return html[: i + len(needle)] + value + html[j:]

    eia_stamp = (
        f"latest EIA daily price, traded {short_date(traded)} for delivery {short_date(delivery)}"
        if traded and delivery
        else "latest EIA daily price"
    )
    ercot_fresh = ""
    if dam:
        ercot_fresh += "<br>" + ercot_print_sentence("day-ahead", dam)
    if rt:
        ercot_fresh += "<br>" + ercot_print_sentence("real-time", rt)
    html = set_readout(html, "pjm", f"<strong>PJM</strong><br>Western Hub {money(spots['Mid-Atlantic']['power'])}/MWh · TETCO-M3 {money(spots['Mid-Atlantic']['gas'])}/MMBtu<br>{eia_stamp}<br>{latest_bra['delivery_year']} BRA {money(latest_bra['price'])}/MW-day<br>Queue {short_date(queue['as_of'])}: {queue['agreements_gw']} GW with agreements, {queue['study_gw']} GW under study")
    html = set_readout(html, "ercot", f"<strong>ERCOT</strong><br>Houston Zone {money(spots['Houston']['power'])}/MWh · Houston Ship Channel {money(spots['Houston']['gas'])}/MMBtu<br>{eia_stamp}<br>Batch Zero qualified {qty(ercot['mw'])} MW across {ercot['count']} loads{ercot_fresh}")
    html = set_readout(html, "miso", f"<strong>MISO</strong><br>Illinois Hub {money(spots['Midwest']['power'])}/MWh · Chicago Citygate {money(spots['Midwest']['gas'])}/MMBtu<br>{eia_stamp}<br>Large-load and queue figures are not published in this vintage.")
    html = set_readout(html, "serc", f"<strong>SERC / Southeast</strong><br>Entergy {money(spots['Louisiana']['power'])}/MWh · Henry Hub {money(spots['Louisiana']['gas'])}/MMBtu<br>{eia_stamp}<br>This is not a SERC-wide price. Large-load figures are not published in this vintage.")
    np15 = spots.get("Northern CA", {})
    html = set_readout(html, "wecc", f"<strong>WECC</strong><br>SP-15 {money(spots['Southern CA']['power'])}/MWh · SoCal Border {money(spots['Southern CA']['gas'])}/MMBtu<br>{eia_stamp}. NP-15 printed {money(np15.get('power') or 0)}/MWh on the same EIA release. Large-load figures are not published in this vintage.")
    html = set_readout(html, "spp", f"<strong>SPP</strong><br>The latest EIA daily prices select spot table does not publish an SPP hub.<br>Large-load figures are not published in this vintage.")

    readout_start = html.find('<div class="region-readout" id="regionReadout">')
    if readout_start >= 0:
        readout_end = html.find("</div>", readout_start)
        html = html[:readout_start] + f'<div class="region-readout" id="regionReadout"><strong>ALL MARKETS</strong><br>Select a node or region key. PJM and ERCOT carry published large-load figures. Other regions show the latest EIA daily prices, or a blank where EIA published no hub.</div>' + html[readout_end + 6:]

    blotter = f"""<table class="blotter">
            <thead><tr><th>Series</th><th class="num">Print</th></tr></thead>
            <tbody>
              <tr><td>PJM {latest_bra['delivery_year']} BRA</td><td class="num">{money(latest_bra['price'])}</td></tr>
              <tr><td>PJM RPM IRM</td><td class="num">{latest_bra['irm']}%</td></tr>
              <tr><td>PJM {load['first_year']} peak fcst</td><td class="num">{qty(load['peak_first'])} MW</td></tr>
              <tr><td>PJM queue under study</td><td class="num">{queue['study_gw']} GW</td></tr>
              <tr><td>ERCOT Batch Zero</td><td class="num">{qty(ercot['mw'])} MW</td></tr>
              <tr><td>Henry Hub {hh['latest_month_short']}</td><td class="num">{money(hh['latest_price'])}</td></tr>
              <tr><td>Henry Hub daily {short_date(daily['date'])}</td><td class="num">{money(daily['price'])}</td></tr>
              <tr><td>STEO gas share {steo['share_year']}</td><td class="num">{int(steo['gas_share_current'])}%</td></tr>
            </tbody>
          </table>"""
    html = replace_marked(html, "BLOTTER", blotter)

    comparison = (
        "The comparison uses the latest available EIA daily prices"
        + (
            f", traded {short_date(traded)} for delivery {short_date(delivery)}"
            if traded and delivery
            else ""
        )
        + ". EIA publishes on business days; the tracker picks up each new release automatically. "
        "PJM and ERCOT rows add primary queue, forecast, and auction figures. "
        "Where a comparable figure is not published by EIA, PJM, ERCOT, or FERC, the cell says so. "
        "We do not fill those cells with estimates."
    )
    html = re.sub(
        r"<p>The comparison uses .*?</p>",
        f"<p>{comparison}</p>",
        html,
        count=1,
    )

    markets = {row["region"]: row for row in snap["regional_rows"]}
    region_rows = []
    for name in ["PJM", "ERCOT", "MISO", "SERC / Southeast", "WECC", "SPP"]:
        row = markets[name]
        region_rows.append(
            "<tr>"
            f"<td>{name}</td>"
            f"<td class=\"num\">{fmt_price(row.get('wholesale_power_usd_per_mwh'))}</td>"
            f"<td>{row.get('power_point','')}</td>"
            f"<td class=\"num\">{fmt_price(row.get('gas_usd_per_mmbtu'))}</td>"
            f"<td>{row.get('gas_point','')}</td>"
            f"<td>{row.get('large_load_or_pipeline','')}</td>"
            f"<td>{row.get('capacity_or_adequacy','')}</td>"
            f"<td>{row.get('queue_or_study','')}</td>"
            "</tr>"
        )
    region_table = f"""<table id="regionTable">
            <caption>Click a column heading to sort. {eia_phrase} Republished by EIA from SNL Energy.</caption>
            <thead>
              <tr>
                <th>Region</th>
                <th class="num">Power $/MWh</th>
                <th>Power point</th>
                <th class="num">Gas $/MMBtu</th>
                <th>Gas point</th>
                <th>Large load / forecast</th>
                <th>Capacity / adequacy</th>
                <th>Queue / study</th>
              </tr>
            </thead>
            <tbody>
              {''.join(region_rows)}
            </tbody>
          </table>"""
    html = replace_marked(html, "REGION", region_table)
    source_label = "Latest EIA daily prices"
    if traded and delivery:
        source_label += f", traded {short_date(traded)} for delivery {short_date(delivery)}"
    html = re.sub(
        r"(?:EIA Daily Prices|Latest EIA daily prices), [^<]+",
        source_label,
        html,
        count=1,
    )
    html = html.replace(
        "2028-2029/2028-2029-bra-results-report.pdf\">PJM 2028/2029 BRA Report</a>",
        "2029-2030/2029-2030-bra-results-report.pdf\">PJM 2029/2030 BRA Report</a>",
    )

    wanted = {load["first_year"], load["first_year"] + 1, load["first_year"] + 2, load["first_year"] + 3, 2030, 2031, 2036, load["rows"][-1]["year"]}
    load_rows = []
    for row in load["rows"]:
        if row["year"] in wanted:
            load_rows.append(
                f"<tr><td>{row['year']}</td><td class=\"num\">{qty(row['rto_summer_peak_mw'])}</td>"
                f"<td class=\"num\">{qty(row['adjustments_above_embedded_mw']) if row['adjustments_above_embedded_mw'] != '' else '—'}</td>"
                f"<td class=\"num\">{qty(row['total_load_associated_with_adjustments_mw']) if row['total_load_associated_with_adjustments_mw'] != '' else '—'}</td></tr>"
            )
    load_table = f"""<caption>PJM RTO. Source: {load['year']} load forecast tables B-1, B-9, and B-9b.</caption>
            <thead>
              <tr>
                <th>Year</th>
                <th class="num">Summer peak MW</th>
                <th class="num">Adjustments above embedded MW</th>
                <th class="num">Total load associated with adjustments MW</th>
              </tr>
            </thead>
            <tbody>
              {''.join(load_rows)}
            </tbody>
          </table>"""
    html = replace_marked(html, "LOAD", load_table)

    html = re.sub(r'<option value="henry">Henry Hub, .*?</option>', f'<option value="henry">Henry Hub, {hh["latest_month_short"]}, {money(hh["latest_price"])}</option>', html, count=1)
    html = re.sub(r'<option value="henryDaily">Henry Hub daily, .*?</option>', f'<option value="henryDaily">Henry Hub daily, {money(daily["price"])}</option>', html, count=1)
    html = re.sub(r'<option value="tetco">TETCO-M3, .*?</option>', f'<option value="tetco">TETCO-M3, {money(spots["Mid-Atlantic"]["gas"])}</option>', html, count=1)
    html = re.sub(r'<option value="hsc">Houston Ship Channel, .*?</option>', f'<option value="hsc">Houston Ship Channel, {money(spots["Houston"]["gas"])}</option>', html, count=1)
    html = re.sub(r'<option value="chicago">Chicago Citygate, .*?</option>', f'<option value="chicago">Chicago Citygate, {money(spots["Midwest"]["gas"])}</option>', html, count=1)
    html = re.sub(r'(<input id="gasPrice"[^>]*value=")[^"]+"', r"\g<1>" + f"{spots['Mid-Atlantic']['gas']:.2f}" + '"', html, count=1)
    html = re.sub(r'(<input id="gridPower"[^>]*value=")[^"]+"', r"\g<1>" + f"{spots['Mid-Atlantic']['power']:.2f}" + '"', html, count=1)
    html = re.sub(r'(<input id="capacityPrice"[^>]*value=")[^"]+"', r"\g<1>" + f"{latest_bra['price']:.2f}" + '"', html, count=1)

    bra_intro = (
        f"PJM’s RTO Base Residual Auction cleared at $28.92/MW-day for 2024/2025 and at $269.92/MW-day for 2025/2026. "
        f"Later auctions cleared at or near the applicable price cap. The {latest_bra['delivery_year']} auction cleared "
        f"{qty(latest_bra['cleared_ucap'], 1)} MW UCAP at {money(latest_bra['price'])}/MW-day, with an RPM installed reserve margin of {latest_bra['irm']}%. "
        f"The {prior_bra['delivery_year']} auction cleared at {money(prior_bra['price'])}/MW-day."
    )
    html = re.sub(
        r"<p>PJM’s RTO Base Residual Auction cleared at \$28\.92/MW-day for 2024/2025.*?</p>",
        f"<p>{bra_intro}</p>",
        html,
        count=1,
        flags=re.S,
    )

    bra_rows_html = []
    for row in snap["bra"]["rows"]:
        highlight = ' class="highlight"' if row["delivery_year"] >= "2025/2026" else ""
        bra_rows_html.append(
            f"<tr{highlight}><td>{row['delivery_year']}</td>"
            f"<td class=\"num\">{row['rto_clearing_price_usd_per_mw_day']:.2f}</td>"
            f"<td class=\"num\">{row['cleared_ucap_mw']:,.1f}</td>"
            f"<td class=\"num\">{row['rpm_reserve_margin_pct']}%</td>"
            f"<td class=\"num\">{row['cleared_mw_times_price_usd_billion']}</td></tr>"
        )
    bra_table = f"""<table id="braTable">
            <caption>PJM RTO Base Residual Auction results. Cleared UCAP for 2026/2027 follows Table 2 (134,205.3 MW). The same report’s executive summary states 134,310.8 MW.</caption>
            <thead>
              <tr>
                <th>Delivery year</th>
                <th class="num">RTO price $/MW-day</th>
                <th class="num">Cleared UCAP MW</th>
                <th class="num">RPM reserve margin</th>
                <th class="num">Cleared MW × price, $ billion</th>
              </tr>
            </thead>
            <tbody>
              {''.join(bra_rows_html)}
            </tbody>
          </table>"""
    html = replace_marked(html, "BRA", bra_table)

    share_years = sorted(steo["gas_share_pct"])
    hh_intro = (
        f"EIA’s {long_date(steo['release_date'])} Short-Term Energy Outlook reports a {share_years[1]} Henry Hub average of "
        f"{money(steo['henry_hub'][share_years[1]])}/MMBtu and projects {money(steo['henry_hub'][share_years[2]])} for {share_years[2]} and "
        f"{money(steo['henry_hub'][share_years[3]])} for {share_years[3]}. The same outlook puts natural gas at {int(steo['gas_share_pct'][share_years[1]])}% of U.S. electricity generation in {share_years[1]} and "
        f"{int(steo['gas_share_pct'][share_years[2]])}% in {share_years[2]}, and {int(steo['gas_share_pct'][share_years[3]])}% in the {share_years[3]} projection. "
        f"<a href=\"https://www.eia.gov/outlooks/steo/\">EIA STEO</a>. Monthly averages below are from EIA’s Henry Hub history, released {long_date(hh['release_date'])}."
    )
    html = re.sub(
        r"<h3>Henry Hub monthly averages</h3>\s*<p>.*?</p>",
        f"<h3>Henry Hub monthly averages</h3>\n        <p>{hh_intro}</p>",
        html,
        count=1,
        flags=re.S,
    )

    years = sorted({row["month"][:4] for row in hh["rows"]})
    y1, y2 = years[-2], years[-1]
    hh_rows = []
    for month_idx, month_name in enumerate(MONTHS, start=1):
        left = next((r["henry_hub_usd_per_mmbtu"] for r in hh["rows"] if r["month"] == f"{y1}-{month_idx:02d}"), None)
        right = next((r["henry_hub_usd_per_mmbtu"] for r in hh["rows"] if r["month"] == f"{y2}-{month_idx:02d}"), None)
        hh_rows.append(
            f"<tr><td>{month_name}</td><td class=\"num\">{left if left is not None else '—'}</td>"
            f"<td>{month_name}</td><td class=\"num\">{right if right is not None else '—'}</td></tr>"
        )
    hh_table = f"""<caption>Henry Hub spot price, monthly average, $/MMBtu. Source: EIA.</caption>
            <thead><tr><th>Month</th><th class="num">{y1}</th><th>Month</th><th class="num">{y2}</th></tr></thead>
            <tbody>
              {''.join(hh_rows)}
            </tbody>
          </table>"""
    html = replace_marked(html, "HH", hh_table)
    return html


def render_embed(html, snap):
    latest_bra = snap["bra"]["latest"]
    hh = snap["henry_hub"]
    html = replace_vintage_strings(html, snap["vintage_long"], snap["vintage_short"], snap["last_updated_short"], snap["date_modified"])
    html = re.sub(r"<div><b>\$[0-9.]+</b><span>PJM .*?</span></div>",
                  f"<div><b>{money(latest_bra['price'])}</b><span>PJM {latest_bra['delivery_year']} BRA, $/MW-day</span></div>", html, count=1)
    html = re.sub(r"<div><b>[0-9,]+ MW</b><span>ERCOT Batch Zero qualified</span></div>",
                  f"<div><b>{qty(snap['ercot']['mw'])} MW</b><span>ERCOT Batch Zero qualified</span></div>", html, count=1)
    html = re.sub(r"<div><b>\$[0-9.]+</b><span>Henry Hub .*?</span></div>",
                  f"<div><b>{money(hh['latest_price'])}</b><span>Henry Hub {hh['latest_month_short']}, $/MMBtu</span></div>", html, count=1)
    html = re.sub(r"<div><b>[0-9,]+ MW</b><span>PJM 2036 summer peak forecast</span></div>",
                  f"<div><b>{qty(snap['load']['peak_2036'])} MW</b><span>PJM 2036 summer peak forecast</span></div>", html, count=1)
    return html


def render_feed(snap):
    updated = snap["refreshed_at"]
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Turks Capital Partners Power Tracker dataset refresh</title>
  <link href="https://data.turkscapital.com/feed.xml" rel="self"/>
  <link href="https://data.turkscapital.com/"/>
  <id>https://data.turkscapital.com/</id>
  <updated>{updated}</updated>
  <author><name>Turks Capital Partners</name></author>
  <entry>
    <title>Dataset refresh {snap['vintage_long']}</title>
    <link href="https://data.turkscapital.com/"/>
    <id>https://data.turkscapital.com/#refresh-{snap['date_modified']}</id>
    <updated>{updated}</updated>
    <summary>Automated refresh of EIA, PJM, ERCOT, and FERC figures. Dataset vintage {snap['vintage_long']}. Last successful refresh {snap['last_updated_long']}.</summary>
  </entry>
</feed>
"""


def update_sitemap(vintage_date):
    path = ROOT / "sitemap.xml"
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"<lastmod>[^<]+</lastmod>", f"<lastmod>{vintage_date}</lastmod>", text)
    path.write_text(text, encoding="utf-8")


def main():
    DATA.mkdir(exist_ok=True)
    now = utc_now()
    log = []
    previous = load_json(SNAPSHOT_PATH, {}) or {}
    prev_markets = load_json(DATA / "regional-markets.json", {"rows": []})
    prev_bra = load_json(DATA / "pjm-bra-clearing-prices.json", {"rows": []})
    prev_load = load_json(DATA / "pjm-load-forecast.json", {"rows": []})
    prev_ercot = load_json(DATA / "ercot-large-loads.json", {"rows": []})
    prev_hh = load_json(DATA / "eia-henry-hub-monthly.json", {"rows": []})
    prev_heat = load_json(DATA / "eia-heat-rates.json", {"rows": []})
    prev_sources = load_json(DATA / "sources.json", {"sources": {}})

    live_ok = 0

    # EIA daily prices
    eia_prices = previous.get("eia_prices")
    try:
        time.sleep(1.5)
        eia_prices = parse_eia_prices(fetch(EIA_PRICES))
        live_ok += 1
        record(log, "eia_daily_prices", "ok", f"as of {eia_prices['as_of']}")
    except Exception as exc:  # noqa: BLE001
        if not eia_prices:
            raise
        record(log, "eia_daily_prices", "kept", str(exc))

    # Henry Hub monthly
    hh_monthly = None
    try:
        time.sleep(1.5)
        parsed = parse_hh_monthly(fetch(EIA_HH_MONTHLY))
        hh_monthly = parsed
        live_ok += 1
        record(log, "eia_henry_hub_monthly", "ok", f"{parsed['rows'][-1]['month']} {parsed['rows'][-1]['price']}")
    except Exception as exc:  # noqa: BLE001
        record(log, "eia_henry_hub_monthly", "kept", str(exc))

    # Henry Hub daily
    hh_daily = previous.get("henry_hub_daily")
    try:
        time.sleep(1.5)
        hh_daily = parse_hh_daily(fetch(EIA_HH_DAILY))
        live_ok += 1
        record(log, "eia_henry_hub_daily", "ok", f"{hh_daily['date']} {hh_daily['price']}")
    except Exception as exc:  # noqa: BLE001
        try:
            hh_daily = parse_fred_hh_daily(fetch(FRED_HH_DAILY))
            live_ok += 1
            record(log, "eia_henry_hub_daily", "ok", f"FRED fallback {hh_daily['date']} {hh_daily['price']}")
        except Exception as exc2:  # noqa: BLE001
            if not hh_daily:
                raise
            record(log, "eia_henry_hub_daily", "kept", f"{exc}; {exc2}")

    # STEO
    steo = previous.get("steo_raw")
    try:
        time.sleep(1.5)
        steo = parse_steo(fetch(EIA_STEO))
        record(log, "eia_steo", "ok", f"released {steo['release_date']}")
    except Exception as exc:  # noqa: BLE001
        if not steo:
            # Seed from last published JSON block if present.
            block = prev_hh.get("steo_december_2026") or {}
            if block:
                steo = {
                    "release_date": (block.get("source") or {}).get("date") or "2026-12-08",
                    "source_url": EIA_STEO,
                    "henry_hub": {
                        "2024": 2.19,
                        "2025": block.get("henry_hub_2025", 3.53),
                        "2026": block.get("henry_hub_2026_projected", 3.42),
                        "2027": block.get("henry_hub_2027_projected", 2.91),
                    },
                    "gas_share_pct": {k: float(v) for k, v in (block.get("natural_gas_share_of_generation_pct") or {"2025": 40, "2026": 40, "2027": 39}).items()},
                    "label": "EIA STEO",
                }
            else:
                raise
        record(log, "eia_steo", "kept", str(exc))

    # Heat rates
    heat = None
    try:
        time.sleep(1.5)
        heat = parse_heat_rates(fetch(EIA_HEAT))
        record(log, "eia_heat_rates", "ok", f"{heat['year']} CC {heat['combined_cycle']}")
    except Exception as exc:  # noqa: BLE001
        record(log, "eia_heat_rates", "kept", str(exc))

    # PJM queue
    queue = previous.get("queue")
    try:
        queue = parse_pjm_queue(fetch(PJM_QUEUE, binary=True))
        record(log, "pjm_queue", "ok", f"as of {queue['as_of']} study {queue['study_gw']} GW")
    except Exception as exc:  # noqa: BLE001
        if not queue:
            queue = {
                "as_of": "2026-11-18",
                "agreements_gw": 47.5,
                "study_gw": 194.5,
                "agreements_projects": 430,
                "study_projects": 801,
                "cycle_days": 690,
                "source_url": PJM_QUEUE,
            }
        record(log, "pjm_queue", "kept", str(exc))

    # PJM BRA
    bra_rows = list(prev_bra.get("rows") or [])
    latest_report_url = "https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/2028-2029/2028-2029-bra-results-report.pdf"
    try:
        rpm_html = fetch(PJM_RPM)
        latest = latest_bra_from_rpm(rpm_html)
        latest_report_url = latest["report_url"]
        xlsx = fetch(latest["xlsx_url"], binary=True)
        parsed = parse_bra_xlsx(xlsx, latest["delivery_year"], latest["xlsx_url"])
        report_meta = {"irm_pct": None, "report_date": None, "cap": None}
        for report_url in (latest["report_url"], latest["report_url_alt"]):
            try:
                report_meta = parse_bra_report(fetch(report_url, binary=True))
                latest_report_url = report_url
                break
            except Exception:
                continue
        parsed["rpm_reserve_margin_pct"] = report_meta["irm_pct"] if report_meta["irm_pct"] is not None else (
            next((r.get("rpm_reserve_margin_pct") for r in bra_rows if r["delivery_year"] == parsed["delivery_year"]), "")
        )
        parsed["total_reserve_margin_pct"] = ""
        parsed["source"] = f"{parsed['delivery_year']} BRA results workbook"
        parsed["notes"] = (
            f"RTO clearing price from the PJM {parsed['delivery_year']} BRA results workbook."
            + (f" Report date {report_meta['report_date']}." if report_meta.get("report_date") else "")
        )
        parsed["report_date"] = report_meta.get("report_date") or ""
        replaced = False
        for idx, row in enumerate(bra_rows):
            if row["delivery_year"] == parsed["delivery_year"]:
                merged = dict(row)
                merged.update({k: v for k, v in parsed.items() if v not in (None, "")})
                bra_rows[idx] = merged
                replaced = True
                break
        if not replaced:
            bra_rows.append(
                {
                    "delivery_year": parsed["delivery_year"],
                    "rto_clearing_price_usd_per_mw_day": parsed["rto_clearing_price_usd_per_mw_day"],
                    "cleared_ucap_mw": parsed["cleared_ucap_mw"],
                    "rpm_reserve_margin_pct": parsed["rpm_reserve_margin_pct"],
                    "total_reserve_margin_pct": "",
                    "cleared_mw_times_price_usd_billion": parsed["cleared_mw_times_price_usd_billion"],
                    "source": parsed["source"],
                    "source_url": latest_report_url,
                    "notes": parsed["notes"],
                    "report_date": parsed.get("report_date") or "",
                }
            )
        record(log, "pjm_bra", "ok", f"{parsed['delivery_year']} {parsed['rto_clearing_price_usd_per_mw_day']}")
    except Exception as exc:  # noqa: BLE001
        if not bra_rows:
            raise
        record(log, "pjm_bra", "kept", str(exc))

    # Load forecast
    load_rows = list(prev_load.get("rows") or [])
    load_meta = {"year": 2026, "url": "https://www.pjm.com/-/media/DotCom/planning/res-adeq/load-forecast/2026-load-report-tables.xlsx", "vintage": "2026-01-14; Table B-9 updated 2026-02-06"}
    try:
        process_html = fetch(PJM_LOAD_PROCESS)
        year, url = latest_load_forecast_url(process_html)
        parsed = parse_load_forecast(fetch(url, binary=True), year, url)
        load_rows = parsed["rows"]
        load_meta = parsed
        record(log, "pjm_load_forecast", "ok", f"{year} tables, {len(load_rows)} years")
    except Exception as exc:  # noqa: BLE001
        if not load_rows:
            raise
        record(log, "pjm_load_forecast", "kept", str(exc))

    # ERCOT batch
    ercot_rows = list(prev_ercot.get("rows") or [])
    try:
        batch = parse_ercot_batch(fetch(ERCOT_BATCH, binary=True), ERCOT_BATCH)
        for row in ercot_rows:
            if row["metric"] == "Qualified Batch Zero large loads":
                row["count"] = batch["count"]
                row["mw"] = batch["mw"]
                if batch["as_of"]:
                    row["as_of"] = batch["as_of"]
            if row["metric"] == "Disqualified Batch Zero large loads":
                row["count"] = batch["disqualified"]
                row["mw"] = batch["disqualified_mw"]
        record(log, "ercot_batch_zero", "ok", f"{batch['count']} loads, {batch['mw']} MW")
    except Exception as exc:  # noqa: BLE001
        if not ercot_rows:
            raise
        record(log, "ercot_batch_zero", "kept", str(exc))

    # ERCOT DAM / RT
    ercot_dam = previous.get("ercot_dam")
    try:
        ercot_dam = parse_ercot_spp(fetch(ERCOT_DAM))
        ercot_dam["source_url"] = ERCOT_DAM
        live_ok += 1
        record(log, "ercot_dam_hb_houston", "ok", f"{ercot_dam['oper_day']} {ercot_dam['price']}")
    except Exception as exc:  # noqa: BLE001
        if not ercot_dam:
            spots = eia_prices["spots"]["Houston"]
            ercot_dam = {"oper_day": eia_prices["as_of"], "interval": "EIA fallback", "price": spots["power"], "source_url": EIA_PRICES}
        record(log, "ercot_dam_hb_houston", "kept", str(exc))

    ercot_rt = previous.get("ercot_rt")
    try:
        ercot_rt = parse_ercot_spp(fetch(ERCOT_RT))
        ercot_rt["source_url"] = ERCOT_RT
        live_ok += 1
        record(log, "ercot_rt_hb_houston", "ok", f"{ercot_rt['oper_day']} {ercot_rt['interval']} {ercot_rt['price']}")
    except Exception as exc:  # noqa: BLE001
        record(log, "ercot_rt_hb_houston", "kept", str(exc))

    if live_ok < 1:
        raise SystemExit("refresh aborted: no live source succeeded, vintage not updated")

    # Build Henry Hub monthly rows
    if hh_monthly:
        hh_rows = []
        for item in hh_monthly["rows"]:
            if item["month"] >= "2025-01":
                hh_rows.append(
                    {
                        "month": item["month"],
                        "henry_hub_usd_per_mmbtu": item["price"],
                        "source": "EIA Henry Hub Natural Gas Spot Price, monthly",
                        "source_url": EIA_HH_MONTHLY,
                        "release_date": hh_monthly["release_date"],
                    }
                )
        hh_release = hh_monthly["release_date"]
    else:
        hh_rows = prev_hh.get("rows") or []
        hh_release = (prev_hh.get("source") or {}).get("date") or "2026-12-30"
    if not hh_rows:
        raise SystemExit("Henry Hub monthly series missing")
    latest_hh = hh_rows[-1]
    prior_hh = hh_rows[-2]

    # Heat dataset
    if heat:
        heat_rows = [
            {"architecture": "Combined cycle", "prime_mover": "Combined Cycle", "heat_rate_btu_per_kwh": heat["combined_cycle"], "year": heat["year"]},
            {"architecture": "Gas turbine, including aero-derivative simple cycle as the closest published class", "prime_mover": "Gas Turbine", "heat_rate_btu_per_kwh": heat["gas_turbine"], "year": heat["year"]},
            {"architecture": "Reciprocating / internal combustion", "prime_mover": "Internal Combustion", "heat_rate_btu_per_kwh": heat["internal_combustion"], "year": heat["year"]},
        ]
        heat_year = heat["year"]
    else:
        heat_rows = prev_heat.get("rows") or []
        heat_year = (heat_rows[0]["year"] if heat_rows else 2025)

    latest_bra_row = bra_rows[-1]
    prior_bra_row = bra_rows[-2]
    batch_row = next(r for r in ercot_rows if r["metric"] == "Qualified Batch Zero large loads")
    peak_2036 = next(r for r in load_rows if r["year"] == 2036)
    first_load = load_rows[0]
    share_years = sorted(steo["gas_share_pct"])
    share_year = share_years[-2] if len(share_years) >= 2 else share_years[-1]
    # Prefer the current STEO year labeled as projected current year when available.
    if "2026" in steo["gas_share_pct"]:
        share_year = "2026"

    vintage_date = iso_date(now)
    vintage_long = long_date(now)
    vintage_short = short_date(now)
    last_updated_short = f"{vintage_short} {now.strftime('%H:%M')} UTC"
    last_updated_long = f"{vintage_long} {now.strftime('%H:%M')} UTC"

    regional_rows = regional_from_spots(
        prev_markets.get("rows") or [],
        eia_prices["spots"],
        eia_prices,
        queue,
        {"rows": bra_rows, "latest_report_url": latest_report_url},
        {"rows": load_rows, "url": load_meta.get("url")},
        {"rows": ercot_rows},
        ercot_dam,
        ercot_rt,
    )

    sources = prev_sources.get("sources") or {}
    sources["eia_daily"] = {"name": "EIA Today in Energy Daily Prices", "date": eia_prices["as_of"], "url": EIA_PRICES}
    sources["eia_hh"] = {"name": "EIA Henry Hub Natural Gas Spot Price, monthly", "date": hh_release, "url": EIA_HH_MONTHLY}
    sources["eia_hh_daily"] = {"name": "EIA Henry Hub Natural Gas Spot Price, daily", "date": hh_daily["date"], "url": hh_daily.get("source_url", EIA_HH_DAILY)}
    sources["eia_steo"] = {"name": steo.get("label") or "EIA Short-Term Energy Outlook", "date": steo["release_date"], "url": EIA_STEO}
    sources["eia_heat"] = {"name": "EIA Electric Power Annual, Table 8.2, average tested heat rates", "date": str(heat_year), "url": EIA_HEAT}
    sources["pjm_queue"] = {"name": "PJM Interconnection Queue Update State-Level Statistics", "date": queue["as_of"], "url": PJM_QUEUE}
    sources["pjm_bra_latest"] = {"name": f"PJM {latest_bra_row['delivery_year']} Base Residual Auction results", "date": latest_bra_row.get("report_date") or latest_bra_row.get("source", ""), "url": latest_report_url}
    sources["pjm_load_latest"] = {"name": f"PJM {load_meta.get('year', 2026)} Long-Term Load Forecast tables", "date": str(load_meta.get("vintage", "")), "url": load_meta.get("url")}
    sources["ercot_batch"] = {"name": "ERCOT Batch Zero Eligibility Verification and Audit Report, Table 1", "date": batch_row["as_of"], "url": ERCOT_BATCH}
    sources["ercot_dam"] = {"name": "ERCOT Day-Ahead Market Settlement Point Prices, HB_HOUSTON", "date": ercot_dam.get("oper_day"), "url": ERCOT_DAM}
    if ercot_rt:
        sources["ercot_rt"] = {"name": "ERCOT Real-Time Settlement Point Prices, HB_HOUSTON", "date": ercot_rt.get("oper_day"), "url": ERCOT_RT}

    snap = {
        "refreshed_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "date_modified": schema_datetime(now),
        "vintage": vintage_date,
        "vintage_long": vintage_long,
        "vintage_short": vintage_short,
        "last_updated_short": last_updated_short,
        "last_updated_long": last_updated_long,
        "eia_prices": eia_prices,
        "henry_hub_daily": hh_daily,
        "henry_hub": {
            "rows": hh_rows,
            "latest_month": latest_hh["month"],
            "latest_month_short": datetime.strptime(latest_hh["month"], "%Y-%m").strftime("%b%y").upper(),
            "latest_price": latest_hh["henry_hub_usd_per_mmbtu"],
            "prior_month": prior_hh["month"],
            "prior_price": prior_hh["henry_hub_usd_per_mmbtu"],
            "release_date": hh_release,
        },
        "steo_raw": steo,
        "steo": {
            "release_date": steo["release_date"],
            "henry_hub": steo["henry_hub"],
            "gas_share_pct": steo["gas_share_pct"],
            "share_year": share_year,
            "gas_share_current": steo["gas_share_pct"][share_year],
        },
        "queue": queue,
        "bra": {
            "rows": bra_rows,
            "latest": {
                "delivery_year": latest_bra_row["delivery_year"],
                "price": latest_bra_row["rto_clearing_price_usd_per_mw_day"],
                "cleared_ucap": latest_bra_row["cleared_ucap_mw"],
                "irm": latest_bra_row["rpm_reserve_margin_pct"],
                "report_date": latest_bra_row.get("report_date") or "2026-12-22",
            },
            "prior": {
                "delivery_year": prior_bra_row["delivery_year"],
                "price": prior_bra_row["rto_clearing_price_usd_per_mw_day"],
            },
        },
        "load": {
            "year": load_meta.get("year", 2026),
            "url": load_meta.get("url"),
            "vintage": load_meta.get("vintage"),
            "vintage_label": "14 January 2026" if str(load_meta.get("year", 2026)) == "2026" else str(load_meta.get("vintage")),
            "rows": load_rows,
            "first_year": first_load["year"],
            "peak_first": first_load["rto_summer_peak_mw"],
            "peak_2036": peak_2036["rto_summer_peak_mw"],
            "adj_2036": peak_2036["total_load_associated_with_adjustments_mw"],
        },
        "ercot": {"count": batch_row["count"], "mw": batch_row["mw"], "as_of": batch_row["as_of"]},
        "ercot_dam": ercot_dam,
        "ercot_rt": ercot_rt,
        "regional_rows": regional_rows,
        "sources": sources,
        "log": log,
    }

    # Guard against publishing blanks for headline live figures.
    for label, value in [
        ("PJM Western Hub", eia_prices["spots"]["Mid-Atlantic"]["power"]),
        ("Henry Hub monthly", latest_hh["henry_hub_usd_per_mmbtu"]),
        ("Henry Hub daily", hh_daily["price"]),
        ("Latest BRA", latest_bra_row["rto_clearing_price_usd_per_mw_day"]),
        ("ERCOT Batch Zero MW", batch_row["mw"]),
    ]:
        if not positive(float(value)):
            raise SystemExit(f"refusing to publish non-positive {label}: {value}")

    write_json(SNAPSHOT_PATH, snap)
    write_json(LOG_PATH, {"refreshed_at": snap["refreshed_at"], "live_ok": live_ok, "sources": log})

    write_json(
        DATA / "regional-markets.json",
        {
            "dataset": "Regional power-market comparison",
            "vintage": vintage_date,
            "price_as_of": eia_prices.get("delivery_date") or eia_prices["as_of"],
            "eia_traded_date": eia_prices.get("traded_date"),
            "eia_delivery_date": eia_prices.get("delivery_date") or eia_prices["as_of"],
            "eia_note": eia_latest_phrase(eia_prices),
            "rows": regional_rows,
            "sources": [sources["eia_daily"], sources.get("pjm_bra_latest"), sources.get("ercot_batch"), sources.get("pjm_queue")],
        },
    )
    write_csv(DATA / "regional-markets.csv", regional_rows, list(regional_rows[0].keys()))

    write_json(
        DATA / "pjm-bra-clearing-prices.json",
        {
            "dataset": "PJM Base Residual Auction RTO clearing prices",
            "vintage": vintage_date,
            "unit": "USD per MW-day, UCAP, RTO",
            "rows": bra_rows,
            "sources": [sources.get("pjm_bra_latest")],
        },
    )
    write_csv(DATA / "pjm-bra-clearing-prices.csv", bra_rows, list(bra_rows[0].keys()))

    write_json(
        DATA / "pjm-load-forecast.json",
        {
            "dataset": "PJM RTO summer peak forecast and large-load adjustments",
            "vintage": vintage_date,
            "publication_vintage": load_meta.get("vintage"),
            "rows": load_rows,
            "sources": [sources.get("pjm_load_latest")],
        },
    )
    write_csv(DATA / "pjm-load-forecast.csv", load_rows, list(load_rows[0].keys()))

    write_json(
        DATA / "ercot-large-loads.json",
        {
            "dataset": "ERCOT large-load interconnection figures",
            "vintage": vintage_date,
            "rows": ercot_rows,
            "sources": [sources.get("ercot_batch")],
        },
    )
    write_csv(DATA / "ercot-large-loads.csv", ercot_rows, list(ercot_rows[0].keys()))

    write_json(
        DATA / "eia-henry-hub-monthly.json",
        {
            "dataset": "EIA Henry Hub monthly average spot price",
            "vintage": vintage_date,
            "unit": "USD per MMBtu",
            "rows": hh_rows,
            "latest_daily": hh_daily,
            "source": sources["eia_hh"],
            "steo": {
                "release_date": steo["release_date"],
                "henry_hub": steo["henry_hub"],
                "natural_gas_share_of_generation_pct": steo["gas_share_pct"],
                "source": sources["eia_steo"],
            },
        },
    )
    write_csv(DATA / "eia-henry-hub-monthly.csv", hh_rows, list(hh_rows[0].keys()))

    write_json(
        DATA / "eia-heat-rates.json",
        {
            "dataset": "EIA average tested heat rates, natural gas, full load, weighted by net summer capacity",
            "vintage": vintage_date,
            "source": sources["eia_heat"],
            "rows": heat_rows,
            "fuel_cell_note": "EIA Table 8.2 does not publish a fuel-cell heat rate. The calculator leaves that heat rate for the user to enter.",
        },
    )
    write_csv(DATA / "eia-heat-rates.csv", heat_rows, list(heat_rows[0].keys()))
    write_json(DATA / "sources.json", {"vintage": vintage_date, "refreshed_at": snap["refreshed_at"], "sources": sources})

    pages = [
        "index.html",
        "about.html",
        "methodology.html",
        "sources.html",
        "api.html",
        "embed.html",
        "adam-hochfelder.html",
    ]
    for name in pages:
        path = ROOT / name
        html = path.read_text(encoding="utf-8")
        if name == "index.html":
            html = render_index(html, snap)
        elif name == "embed.html":
            html = render_embed(html, snap)
        else:
            html = replace_vintage_strings(html, vintage_long, vintage_short, last_updated_short, snap["date_modified"])
        path.write_text(html, encoding="utf-8")

    (ROOT / "feed.xml").write_text(render_feed(snap), encoding="utf-8")
    update_sitemap(vintage_date)

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme = re.sub(r"Dataset vintage: .*", f"Dataset vintage: {vintage_long}. Last successful refresh: {last_updated_long}.", readme)
    readme = re.sub(
        r'Dataset vintage \d{1,2} [A-Za-z]+ 20\d{2}',
        f"Dataset vintage {vintage_long}",
        readme,
    )
    (ROOT / "README.md").write_text(readme, encoding="utf-8")

    print(f"refresh complete: vintage {vintage_long}, last updated {last_updated_short}, live sources ok={live_ok}")


if __name__ == "__main__":
    main()
