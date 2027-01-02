(function () {
  const HOURS = 8760;
  const BTU_PER_CF = 1037;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const hubs = {
    henry: { label: "Henry Hub", price: 3.03, note: "EIA monthly average, November 2026, released December 23, 2026." },
    henryDaily: { label: "Henry Hub daily", price: 2.70, note: "Latest EIA daily price for Henry Hub. EIA publishes on business days." },
    tetco: { label: "TETCO-M3", price: 1.22, note: "Latest EIA daily price for TETCO-M3. EIA publishes on business days." },
    hsc: { label: "Houston Ship Channel", price: 2.01, note: "Latest EIA daily price for Houston Ship Channel. EIA publishes on business days." },
    chicago: { label: "Chicago Citygate", price: 2.03, note: "Latest EIA daily price for Chicago Citygate. EIA publishes on business days." },
    egs: { label: "Eastern Gas South / Dominion South", price: null, note: "The latest EIA daily prices do not publish this hub. Enter a delivered price." },
    tz5: { label: "Transco Zone 5", price: null, note: "The latest EIA daily prices do not publish this hub. Enter a delivered price." },
    waha: { label: "Waha", price: null, note: "The latest EIA daily prices do not publish Waha. Enter a delivered price." }
  };

  const architectures = {
    ccgt: { label: "Combined cycle", heatRate: 7535, note: "EIA Table 8.2, natural gas combined cycle, 2025 average tested heat rate." },
    aero: { label: "Aero-derivative simple cycle", heatRate: 10975, note: "Closest published class: EIA Table 8.2 natural gas turbine, 2025. Not an aero-derivative-only average." },
    recip: { label: "Reciprocating gas engines", heatRate: 8853, note: "EIA Table 8.2, natural gas internal combustion, 2025 average tested heat rate." },
    fuelcell: { label: "Fuel cells", heatRate: null, note: "EIA Table 8.2 does not publish a fuel-cell heat rate. Enter the project heat rate." }
  };

  const regions = {
    pjm: { gas: 1.22, power: 28.17, capacity: 325.00, wait: 690 / 365, label: "PJM" },
    ercot: { gas: 2.01, power: 14.50, capacity: 0, wait: null, label: "ERCOT" },
    miso: { gas: 2.03, power: 21.31, capacity: 0, wait: null, label: "MISO" },
    serc: { gas: 2.70, power: 23.50, capacity: 0, wait: null, label: "SERC / Southeast" },
    wecc: { gas: 2.95, power: 33.75, capacity: 0, wait: null, label: "WECC" },
    spp: { gas: null, power: null, capacity: 0, wait: null, label: "SPP" }
  };

  const regionKeys = {
    "PJM": "pjm",
    "ERCOT": "ercot",
    "MISO": "miso",
    "SERC / Southeast": "serc",
    "WECC": "wecc",
    "SPP": "spp"
  };

  function $(id) { return document.getElementById(id); }
  function num(id) {
    const value = Number($(id).value);
    return Number.isFinite(value) ? value : 0;
  }
  function money(value) {
    return value.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 2 });
  }
  function qty(value, digits) {
    return value.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });
  }

  function crf(rate, years) {
    if (years <= 0) return 0;
    if (rate === 0) return 1 / years;
    const growth = Math.pow(1 + rate, years);
    return (rate * growth) / (growth - 1);
  }

  function calculate() {
    if (!$("outAnnual")) return;
    const load = num("loadMw");
    const cf = num("capacityFactor") / 100;
    const heat = num("heatRate");
    const gas = num("gasPrice");
    const vom = num("vom");
    const fixed = num("fixedOm");
    const capex = num("capex");
    const wacc = num("wacc") / 100;
    const life = num("lifeYears");
    const gridWait = num("gridWait");
    const btmYears = num("btmYears");
    const gridPower = num("gridPower");
    const capacityPrice = num("capacityPrice");

    const annualMwh = load * HOURS * cf;
    const mmbtuPerMwh = heat / 1000;
    const fuelMmbtuYear = annualMwh * mmbtuPerMwh;
    const fuelMmbtuDay = fuelMmbtuYear / 365;
    const bcfYear = fuelMmbtuYear / (BTU_PER_CF * 1000);
    const fuelCost = mmbtuPerMwh * gas;
    const capital = cf > 0 ? (capex * 1000 * crf(wacc, life)) / (HOURS * cf) : 0;
    const fixedPerMwh = cf > 0 ? (fixed * 1000) / (HOURS * cf) : 0;
    const lcoe = fuelCost + vom + fixedPerMwh + capital;
    const capacityPerMwh = cf > 0 ? (capacityPrice * 365) / (HOURS * cf) : 0;
    const gridIllustrative = gridPower + capacityPerMwh;
    const yearsSaved = Math.max(0, gridWait - btmYears);
    const deferredMwh = annualMwh * yearsSaved;

    $("outAnnual").textContent = qty(annualMwh, 0) + " MWh";
    $("outFuelDay").textContent = qty(fuelMmbtuDay, 0) + " MMBtu/day";
    $("outBcf").textContent = qty(bcfYear, 2) + " Bcf/year";
    $("outFuelCost").textContent = money(fuelCost) + "/MWh";
    $("outLcoe").textContent = money(lcoe) + "/MWh";
    $("outGrid").textContent = money(gridIllustrative) + "/MWh";
    $("outSpread").textContent = money(gridIllustrative - lcoe) + "/MWh";
    $("outYears").textContent = qty(yearsSaved, 2) + " years";
    $("outDeferred").textContent = qty(deferredMwh, 0) + " MWh";
    $("hubNote").textContent = hubs[$("hubPreset").value].note;
    $("archNote").textContent = architectures[$("architecture").value].note;
  }

  function applyRegion() {
    const region = regions[$("region").value];
    if (region.power != null) $("gridPower").value = region.power;
    $("capacityPrice").value = region.capacity;
    if (region.wait != null) $("gridWait").value = region.wait.toFixed(2);
    if ($("region").value === "pjm") {
      $("hubPreset").value = "tetco";
      $("gasPrice").value = region.gas;
    } else if ($("region").value === "ercot") {
      $("hubPreset").value = "hsc";
      $("gasPrice").value = region.gas;
    } else if (region.gas != null) {
      $("gasPrice").value = region.gas;
    }
    calculate();
  }

  function applyHub() {
    const hub = hubs[$("hubPreset").value];
    if (hub.price != null) $("gasPrice").value = hub.price;
    calculate();
  }

  function applyArchitecture() {
    const arch = architectures[$("architecture").value];
    if (arch.heatRate != null) $("heatRate").value = arch.heatRate;
    calculate();
  }

  function drawChart() {
    const svg = $("braChart");
    if (!svg) return;
    const rows = Array.from(document.querySelectorAll("#braTable tbody tr")).map(function (tr) {
      return {
        year: tr.children[0].textContent,
        price: Number(tr.children[1].textContent.replace(/[^0-9.]/g, ""))
      };
    });
    const width = 920;
    const height = 340;
    const pad = { l: 52, r: 16, t: 18, b: 58 };
    const max = 400;
    const innerW = width - pad.l - pad.r;
    const innerH = height - pad.t - pad.b;
    const barW = innerW / rows.length;
    let marks = "";
    [0, 100, 200, 300, 400].forEach(function (tick) {
      const y = pad.t + innerH - (tick / max) * innerH;
      marks += '<line x1="' + pad.l + '" x2="' + (width - pad.r) + '" y1="' + y + '" y2="' + y + '" stroke="#2a2418"></line>';
      marks += '<text x="8" y="' + (y + 4) + '" font-size="13" font-family="IBM Plex Mono, monospace" fill="#9a8f74">' + tick + "</text>";
    });
    rows.forEach(function (row, index) {
      const h = (row.price / max) * innerH;
      const x = pad.l + index * barW + 6;
      const y = pad.t + innerH - h;
      const hot = row.price >= 269;
      marks += '<rect class="bra-bar" data-year="' + row.year + '" data-price="' + row.price + '" x="' + x + '" y="' + y + '" width="' + (barW - 12) + '" height="' + h + '" fill="' + (hot ? "#3dff8a" : "#c48400") + '"></rect>';
      marks += '<text x="' + (x + (barW - 12) / 2) + '" y="' + (height - 28) + '" text-anchor="middle" font-size="12" font-family="IBM Plex Mono, monospace" fill="#9a8f74" transform="rotate(-40 ' + (x + (barW - 12) / 2) + ' ' + (height - 28) + ')">' + row.year.slice(2) + "</text>";
    });
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    svg.innerHTML = marks;
    bindChartTips(svg);
  }

  function bindChartTips(svg) {
    let tip = $("chartTip");
    if (!tip) {
      tip = document.createElement("div");
      tip.id = "chartTip";
      tip.className = "chart-tooltip";
      document.body.appendChild(tip);
    }
    svg.querySelectorAll(".bra-bar").forEach(function (bar) {
      bar.addEventListener("mousemove", function (event) {
        tip.style.display = "block";
        tip.style.left = event.clientX + 12 + "px";
        tip.style.top = event.clientY + 12 + "px";
        tip.textContent = bar.getAttribute("data-year") + "  $" + Number(bar.getAttribute("data-price")).toFixed(2) + "/MW-day";
      });
      bar.addEventListener("mouseleave", function () { tip.style.display = "none"; });
    });
  }

  function sparkline(svg, values, color) {
    if (!svg || !values.length) return;
    const w = 220;
    const h = 36;
    const min = Math.min.apply(null, values);
    const max = Math.max.apply(null, values);
    const span = max - min || 1;
    const pts = values.map(function (v, i) {
      const x = (i / (values.length - 1 || 1)) * w;
      const y = h - 3 - ((v - min) / span) * (h - 6);
      return x.toFixed(1) + "," + y.toFixed(1);
    }).join(" ");
    svg.setAttribute("viewBox", "0 0 " + w + " " + h);
    svg.innerHTML = '<polyline fill="none" stroke="' + color + '" stroke-width="1.6" points="' + pts + '"></polyline>';
  }

  function animateCount(el) {
    const target = Number(el.getAttribute("data-count"));
    const digits = Number(el.getAttribute("data-digits") || "0");
    const prefix = el.getAttribute("data-prefix") || "";
    const suffix = el.getAttribute("data-suffix") || "";
    if (!Number.isFinite(target)) return;
    if (reduceMotion) {
      el.textContent = prefix + qty(target, digits) + suffix;
      return;
    }
    const start = performance.now();
    const dur = 1100;
    function frame(now) {
      const t = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = prefix + qty(target * eased, digits) + suffix;
      if (t < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
    setTimeout(function () {
      el.textContent = prefix + qty(target, digits) + suffix;
    }, dur + 80);
  }

  function sortTable(table, index, numeric) {
    const body = table.tBodies[0];
    const rows = Array.from(body.rows);
    const dir = table.dataset.sortDir === "asc" ? "desc" : "asc";
    table.dataset.sortDir = dir;
    rows.sort(function (a, b) {
      const av = a.children[index].textContent.trim();
      const bv = b.children[index].textContent.trim();
      if (numeric) {
        const an = av === "" || av === "—" ? null : Number(av.replace(/[^0-9.-]/g, ""));
        const bn = bv === "" || bv === "—" ? null : Number(bv.replace(/[^0-9.-]/g, ""));
        if (an == null && bn == null) return 0;
        if (an == null) return 1;
        if (bn == null) return -1;
        return dir === "asc" ? an - bn : bn - an;
      }
      return dir === "asc" ? av.localeCompare(bv) : bv.localeCompare(av);
    });
    rows.forEach(function (row) { body.appendChild(row); });
  }

  function filterRegions() {
    const query = $("regionFilter") ? $("regionFilter").value.trim().toLowerCase() : "";
    const selected = document.body.getAttribute("data-region") || "all";
    document.querySelectorAll("#regionTable tbody tr").forEach(function (row) {
      const name = row.children[0].textContent.trim();
      const key = regionKeys[name] || "";
      const regionOk = selected === "all" || key === selected;
      const textOk = query === "" || row.textContent.toLowerCase().indexOf(query) !== -1;
      row.hidden = !(regionOk && textOk);
    });
  }

  function bindDownloads() {
    document.querySelectorAll("[data-download]").forEach(function (button) {
      button.addEventListener("click", function () {
        const link = document.createElement("a");
        link.href = button.getAttribute("data-download");
        link.download = "";
        link.click();
      });
    });
  }

  function copyCitation() {
    const text = $("citationText").textContent;
    navigator.clipboard.writeText(text).then(function () {
      $("copyCite").textContent = "Copied";
    }).catch(function () {
      $("copyCite").textContent = "Select the citation and copy";
    });
  }

  function formatClock(date, timeZone) {
    return new Intl.DateTimeFormat("en-US", {
      timeZone: timeZone,
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false
    }).format(date);
  }

  function tickClocks() {
    const now = new Date();
    document.querySelectorAll("[data-clock]").forEach(function (el) {
      el.textContent = formatClock(now, el.getAttribute("data-clock"));
    });
    const stamp = $("localStamp");
    if (stamp) {
      stamp.textContent = now.toLocaleString("en-US", { hour12: false });
    }
  }

  function duplicateTicker() {
    const track = document.querySelector(".ticker-track");
    if (!track || track.dataset.cloned) return;
    track.innerHTML += track.innerHTML;
    track.dataset.cloned = "1";
  }

  function setRegion(key) {
    document.body.setAttribute("data-region", key);
    document.querySelectorAll("[data-region-btn]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", btn.getAttribute("data-region-btn") === key ? "true" : "false");
    });
    document.querySelectorAll(".node").forEach(function (node) {
      const match = key === "all" || node.getAttribute("data-region") === key;
      node.classList.toggle("dim", !match);
    });
    const readout = $("regionReadout");
    if (readout) {
      const source = document.querySelector('.node[data-region="' + key + '"]');
      if (key === "all" || !source) {
        readout.innerHTML = readout.getAttribute("data-default");
      } else {
        readout.innerHTML = source.getAttribute("data-readout");
      }
    }
    filterRegions();
  }

  const kioskPanels = [".kiosk-home", "#markets", "#calculator", "#pjm", "#about"];
  let kioskIndex = 0;
  let kioskTimer = null;

  function showKioskPanel(index) {
    kioskIndex = (index + kioskPanels.length) % kioskPanels.length;
    kioskPanels.forEach(function (sel) {
      document.querySelectorAll(sel).forEach(function (el) { el.classList.remove("kiosk-active"); });
    });
    const current = document.querySelector(kioskPanels[kioskIndex]);
    if (current) current.classList.add("kiosk-active");
    const label = $("kioskLabel");
    if (label) label.textContent = "Panel " + (kioskIndex + 1) + " / " + kioskPanels.length;
  }

  function setKiosk(on) {
    document.body.classList.toggle("kiosk", on);
    const btn = $("kioskBtn");
    if (btn) btn.setAttribute("aria-pressed", on ? "true" : "false");
    if (kioskTimer) {
      clearInterval(kioskTimer);
      kioskTimer = null;
    }
    if (on) {
      showKioskPanel(0);
      if (!reduceMotion) {
        kioskTimer = setInterval(function () { showKioskPanel(kioskIndex + 1); }, 9000);
      }
      if (document.documentElement.requestFullscreen) {
        document.documentElement.requestFullscreen().catch(function () {});
      }
    } else if (document.fullscreenElement && document.exitFullscreen) {
      document.exitFullscreen().catch(function () {});
    }
  }

  function toggleFullscreen() {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen().catch(function () {});
    } else if (document.exitFullscreen) {
      document.exitFullscreen().catch(function () {});
    }
  }

  function bindDesk() {
    tickClocks();
    setInterval(tickClocks, 1000);
    duplicateTicker();

    document.querySelectorAll("[data-count]").forEach(animateCount);
    document.querySelectorAll(".stat").forEach(function (stat) {
      stat.setAttribute("tabindex", "0");
      stat.addEventListener("click", function () { stat.classList.toggle("is-open"); });
      stat.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          stat.classList.toggle("is-open");
        }
      });
    });

    document.querySelectorAll("[data-region-btn]").forEach(function (btn) {
      btn.addEventListener("click", function () { setRegion(btn.getAttribute("data-region-btn")); });
    });
    document.querySelectorAll(".node").forEach(function (node) {
      node.addEventListener("click", function () { setRegion(node.getAttribute("data-region")); });
    });
    if ($("regionReadout") && !$("regionReadout").getAttribute("data-default")) {
      $("regionReadout").setAttribute("data-default", $("regionReadout").innerHTML);
    }
    setRegion("all");

    if ($("kioskBtn")) $("kioskBtn").addEventListener("click", function () {
      setKiosk(!document.body.classList.contains("kiosk"));
    });
    if ($("fullBtn")) $("fullBtn").addEventListener("click", toggleFullscreen);
    if ($("kioskNext")) $("kioskNext").addEventListener("click", function () { showKioskPanel(kioskIndex + 1); });
    if ($("kioskPrev")) $("kioskPrev").addEventListener("click", function () { showKioskPanel(kioskIndex - 1); });
    if ($("kioskExit")) $("kioskExit").addEventListener("click", function () { setKiosk(false); });

    document.addEventListener("keydown", function (event) {
      const tag = (event.target && event.target.tagName) || "";
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      if (event.key === "f" || event.key === "F") toggleFullscreen();
      if (event.key === "k" || event.key === "K") setKiosk(!document.body.classList.contains("kiosk"));
      if (event.key === "Escape" && document.body.classList.contains("kiosk")) setKiosk(false);
      if (document.body.classList.contains("kiosk") && event.key === "ArrowRight") showKioskPanel(kioskIndex + 1);
      if (document.body.classList.contains("kiosk") && event.key === "ArrowLeft") showKioskPanel(kioskIndex - 1);
    });
  }

  function drawDeskCharts(data) {
    if (data.bra) {
      sparkline($("sparkBra"), data.bra.rows.map(function (r) { return r.rto_clearing_price_usd_per_mw_day; }), "#3dff8a");
    }
    if (data.hh) {
      sparkline($("sparkHh"), data.hh.rows.map(function (r) { return r.henry_hub_usd_per_mmbtu; }), "#ffb000");
    }
    if (data.load) {
      sparkline($("sparkLoad"), data.load.rows.map(function (r) { return r.rto_summer_peak_mw; }), "#5ce1ff");
      const svg = $("loadMini");
      if (svg) {
        const values = data.load.rows.map(function (r) { return r.total_load_associated_with_adjustments_mw; });
        sparkline(svg, values, "#3dff8a");
        svg.setAttribute("class", "mini-chart");
      }
    }
    if (data.ercot) {
      const batch = data.ercot.rows.filter(function (r) {
        return r.as_of === "2026-12-10" && typeof r.mw === "number";
      }).map(function (r) { return r.mw; });
      sparkline($("sparkErcot"), batch, "#ffb000");
    }
  }

  function applyLiveSnapshot(snap) {
    if (!snap) return;
    if (snap.henry_hub) {
      hubs.henry.price = snap.henry_hub.latest_price;
      hubs.henry.note = "EIA monthly average, " + snap.henry_hub.latest_month + ", released " + snap.henry_hub.release_date + ".";
    }
    if (snap.henry_hub_daily) {
      hubs.henryDaily.price = snap.henry_hub_daily.price;
      hubs.henryDaily.note = "Latest EIA Henry Hub daily spot, " + snap.henry_hub_daily.date + ". EIA publishes on business days; the tracker picks up each new release automatically.";
    }
    const spots = snap.eia_prices && snap.eia_prices.spots;
    const traded = snap.eia_prices && snap.eia_prices.traded_date;
    const delivery = snap.eia_prices && (snap.eia_prices.delivery_date || snap.eia_prices.as_of);
    const eiaStamp = traded && delivery
      ? "Latest EIA daily price, traded " + traded + " for delivery " + delivery + ". EIA publishes on business days; the tracker picks up each new release automatically."
      : "Latest EIA daily price. EIA publishes on business days; the tracker picks up each new release automatically.";
    if (spots) {
      if (spots["Mid-Atlantic"]) {
        hubs.tetco.price = spots["Mid-Atlantic"].gas;
        hubs.tetco.note = eiaStamp + " Gas point: TETCO-M3.";
        regions.pjm.gas = spots["Mid-Atlantic"].gas;
        regions.pjm.power = spots["Mid-Atlantic"].power;
      }
      if (spots.Houston) {
        hubs.hsc.price = spots.Houston.gas;
        hubs.hsc.note = eiaStamp + " Gas point: Houston Ship Channel.";
        regions.ercot.gas = spots.Houston.gas;
        regions.ercot.power = spots.Houston.power;
      }
      if (spots.Midwest) {
        hubs.chicago.price = spots.Midwest.gas;
        hubs.chicago.note = eiaStamp + " Gas point: Chicago Citygate.";
        regions.miso.gas = spots.Midwest.gas;
        regions.miso.power = spots.Midwest.power;
      }
      if (spots.Louisiana) {
        regions.serc.gas = spots.Louisiana.gas;
        regions.serc.power = spots.Louisiana.power;
      }
      if (spots["Southern CA"]) {
        regions.wecc.gas = spots["Southern CA"].gas;
        regions.wecc.power = spots["Southern CA"].power;
      }
    }
    if (snap.bra && snap.bra.latest) {
      regions.pjm.capacity = snap.bra.latest.price;
    }
    if (snap.vintage_long) {
      document.querySelectorAll("[data-live-vintage]").forEach(function (el) {
        el.textContent = snap.vintage_long;
      });
    }
  }

  function loadDatasets() {
    const files = {
      bra: "/data/pjm-bra-clearing-prices.json",
      hh: "/data/eia-henry-hub-monthly.json",
      load: "/data/pjm-load-forecast.json",
      ercot: "/data/ercot-large-loads.json",
      markets: "/data/regional-markets.json",
      live: "/data/live-snapshot.json"
    };
    const entries = Object.keys(files);
    return Promise.all(entries.map(function (key) {
      return fetch(files[key]).then(function (res) { return res.json(); }).then(function (json) {
        return [key, json];
      }).catch(function () { return [key, null]; });
    })).then(function (pairs) {
      const data = {};
      pairs.forEach(function (pair) { data[pair[0]] = pair[1]; });
      return data;
    });
  }

  function startTracker(data) {
    applyLiveSnapshot(data && data.live);
    bindDesk();
    if ($("calculator")) {
      ["loadMw", "capacityFactor", "heatRate", "gasPrice", "vom", "fixedOm", "capex", "wacc", "lifeYears", "gridWait", "btmYears", "gridPower", "capacityPrice"].forEach(function (id) {
        $(id).addEventListener("input", calculate);
      });
      $("region").addEventListener("change", applyRegion);
      $("hubPreset").addEventListener("change", applyHub);
      $("architecture").addEventListener("change", applyArchitecture);
      applyArchitecture();
      applyRegion();
    }
    drawChart();
    const regionTable = $("regionTable");
    if (regionTable) {
      regionTable.querySelectorAll("th").forEach(function (th, index) {
        th.addEventListener("click", function () {
          sortTable(regionTable, index, th.classList.contains("num"));
        });
      });
      if ($("regionFilter")) $("regionFilter").addEventListener("input", filterRegions);
    }
    bindDownloads();
    if ($("copyCite")) $("copyCite").addEventListener("click", copyCitation);
    if ($("copyEmbed")) {
      $("copyEmbed").addEventListener("click", function () {
        const text = $("embedSnippet").textContent;
        navigator.clipboard.writeText(text).then(function () {
          $("copyEmbed").textContent = "Copied";
        }).catch(function () {
          $("copyEmbed").textContent = "Select the snippet and copy";
        });
      });
    }
    if (data) drawDeskCharts(data);
  }

  document.addEventListener("DOMContentLoaded", function () {
    loadDatasets().then(startTracker).catch(function () { startTracker(null); });
  });
})();
