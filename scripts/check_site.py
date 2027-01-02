#!/usr/bin/env python3
"""Fail the build if required pages, datasets, or brand constraints are missing."""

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
CONTROLLED = [
    "https://www.turkscapital.com/adam-hochfelder",
    "https://www.turkscapital.com/data-centers",
    "https://adamcraighochfelder.com",
    "https://adamhochfelder.net",
    "https://www.linkedin.com/company/turks-capital-partners/",
]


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
    css = (ROOT / "css/site.css").read_text(encoding="utf-8")
    js = (ROOT / "js/tracker.js").read_text(encoding="utf-8")
    for blob, name in ((css, "css/site.css"), (js, "js/tracker.js"), (index, "index.html")):
        for stale in ("#f6f3ec", "#8d3d2f", "#1c3554", "rust"):
            if stale in blob.lower():
                raise SystemExit(f"stale color in {name}: {stale}")
    print("site check passed")


if __name__ == "__main__":
    main()
