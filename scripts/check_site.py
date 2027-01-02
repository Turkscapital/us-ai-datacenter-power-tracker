#!/usr/bin/env python3
"""Fail the build if required pages, datasets, or brand constraints are missing."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "index.html",
    "methodology.html",
    "about.html",
    "adam-hochfelder.html",
    "sources.html",
    "api.html",
    "embed.html",
    "feed.xml",
    "manifest.webmanifest",
    "441d70e1966b39ed68491cc768e23667.txt",
    "robots.txt",
    "sitemap.xml",
    "css/site.css",
    "js/tracker.js",
    "data/regional-markets.csv",
    "data/regional-markets.json",
    "data/pjm-bra-clearing-prices.csv",
    "data/pjm-bra-clearing-prices.json",
    "data/pjm-load-forecast.json",
    "data/ercot-large-loads.json",
    "data/ferc-pjm-timeline.json",
    "data/eia-henry-hub-monthly.json",
    "data/eia-heat-rates.json",
    "data/live-snapshot.json",
    "scripts/refresh_live.py",
    "og.jpg",
    "favicon.svg",
    "logo.png",
    "vercel.json",
    "scripts/build-public.js",
]
FORBIDDEN = [
    "adamhochfelder.com",
]
ISO_DATETIME = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)
DATE_FIELDS = ("dateCreated", "datePublished", "dateModified")
CONTROLLED = [
    "https://www.turkscapital.com/adam-hochfelder",
    "https://www.turkscapital.com/data-centers",
    "https://adamcraighochfelder.com",
    "https://adamhochfelder.net",
    "https://www.linkedin.com/company/turks-capital-partners/",
]


def jsonld_nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from jsonld_nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from jsonld_nodes(child)


def node_types(node):
    raw = node.get("@type")
    if isinstance(raw, list):
        return [str(item) for item in raw]
    if raw:
        return [str(raw)]
    return []


def check_structured_data():
    pages = sorted(ROOT.glob("*.html"))
    if not pages:
        raise SystemExit("no HTML pages found for structured-data checks")
    for path in pages:
        html = path.read_text(encoding="utf-8")
        blocks = re.findall(
            r'<script type="application/ld\+json">(.*?)</script>',
            html,
            flags=re.S,
        )
        for block in blocks:
            try:
                data = json.loads(block)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"invalid JSON-LD in {path.name}: {exc}") from exc
            for node in jsonld_nodes(data):
                types = node_types(node)
                if "Dataset" in types or "DataCatalog" in types:
                    name = node.get("name")
                    description = node.get("description")
                    if not isinstance(name, str) or not name.strip():
                        raise SystemExit(f"{path.name} {types} missing name")
                    if not isinstance(description, str) or not description.strip():
                        raise SystemExit(f"{path.name} {types} {name!r} missing description")
                    if not 50 <= len(description) <= 5000:
                        raise SystemExit(
                            f"{path.name} {types} {name!r} description length {len(description)} is outside 50-5000"
                        )
                for field in DATE_FIELDS:
                    if field not in node:
                        continue
                    value = node[field]
                    if not isinstance(value, str) or not ISO_DATETIME.match(value):
                        raise SystemExit(
                            f"{path.name} {field} must be a full ISO 8601 datetime with timezone, got {value!r}"
                        )


def main():
    missing = [name for name in REQUIRED if not (ROOT / name).exists()]
    if missing:
        raise SystemExit("missing: " + ", ".join(missing))

    texts = []
    for path in ROOT.rglob("*"):
        if path.suffix.lower() in {".html", ".js", ".md", ".json", ".txt", ".xml"} and ".git" not in path.parts:
            texts.append((path, path.read_text(encoding="utf-8")))

    for path, text in texts:
        for phrase in FORBIDDEN:
            if phrase.lower() in text.lower():
                raise SystemExit(f"forbidden phrase in {path}: {phrase}")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("Because ") or stripped.startswith("<p>Because "):
                raise SystemExit(f"sentence starts with Because in {path}")

    index = (ROOT / "index.html").read_text(encoding="utf-8")
    for url in CONTROLLED:
        if url not in index:
            raise SystemExit("controlled URL missing from index: " + url)
    if "gas-powered digital infrastructure" not in index:
        raise SystemExit("required phrase missing")
    if "<h1>Power &amp; Energy Tracker</h1>" not in index:
        raise SystemExit("homepage H1 missing")
    if "Underwriting natural gas-powered digital infrastructure. Clearing prices and queue stats from EIA, PJM, ERCOT, or FERC." not in index:
        raise SystemExit("homepage intro missing")
    if '<p class="meta">Published by <a href="https://www.turkscapital.com">Turks Capital Partners</a>.</p>' not in index:
        raise SystemExit("homepage byline missing")
    if "We publish this tracker so energy journalists" in index:
        raise SystemExit("old homepage intro remains")
    if index.count('href="https://www.turkscapital.com/adam-hochfelder">Adam Hochfelder, Co-Founder and Principal</a>') != 1:
        raise SystemExit("homepage body must contain exactly one Adam Hochfelder profile link")
    if "application/ld+json" not in index:
        raise SystemExit("JSON-LD missing")
    if "What changed" in index or 'class="changelog"' in index:
        raise SystemExit("changelog section must be removed from index.html")
    if "FERC and PJM co-location timeline" in index or 'class="timeline"' in index:
        raise SystemExit("FERC and PJM co-location timeline must be removed from index.html")
    if 'href="#pjm">PJM &amp; FERC</a>' not in index or 'id="pjm"' not in index:
        raise SystemExit("PJM and FERC nav must still point at the remaining PJM section")
    if "Latest EIA daily prices" not in index:
        raise SystemExit("regional table must label the latest EIA daily prices")
    for page in ("index.html", "api.html", "about.html", "methodology.html", "sources.html", "sitemap.xml"):
        text = (ROOT / page).read_text(encoding="utf-8")
        if "ferc-pjm-timeline" in text:
            raise SystemExit(page + " must not link the removed timeline dataset")
    snapshot = (ROOT / "data/live-snapshot.json").read_text(encoding="utf-8")
    if '"vintage_long"' not in snapshot or '"refreshed_at"' not in snapshot:
        raise SystemExit("live snapshot missing vintage fields")
    vintage_long = __import__("json").loads(snapshot)["vintage_long"]
    if f"Dataset vintage {vintage_long}" not in index:
        raise SystemExit("index vintage does not match live snapshot")
    if "27 December 2026" in index and vintage_long != "27 December 2026":
        raise SystemExit("stale hardcoded vintage remains on index.html")
    for page in ("index.html", "about.html", "methodology.html"):
        html = (ROOT / page).read_text(encoding="utf-8")
        if html.count('property="og:title"') != 1:
            raise SystemExit(page + " must contain exactly one og:title")
            raise SystemExit("unexpected branding in " + page)
    check_structured_data()
    css = (ROOT / "css/site.css").read_text(encoding="utf-8")
    js = (ROOT / "js/tracker.js").read_text(encoding="utf-8")
    for blob, name in ((css, "css/site.css"), (js, "js/tracker.js"), (index, "index.html")):
        for stale in ("#f6f3ec", "#8d3d2f", "#1c3554", "rust"):
            if stale in blob.lower():
                raise SystemExit(f"stale color in {name}: {stale}")
    print("site check passed")


if __name__ == "__main__":
    main()
