(function () {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const tooltip = document.getElementById("tooltip");
  const clockEl = document.getElementById("liveClock");
  const kioskBtn = document.getElementById("kioskBtn");
  const fullBtn = document.getElementById("fullBtn");
  const regionDetail = document.getElementById("regionDetail");
  const tapeA = document.getElementById("tapeA");
  const tapeB = document.getElementById("tapeB");

  const regionMeta = {
    PJM: { id: "pjm", x: 667, y: 178, tone: "#3ee0c5" },
    ERCOT: { id: "ercot", x: 385, y: 294, tone: "#f0b429" },
    MISO: { id: "miso", x: 509, y: 163, tone: "#5aa7ff" },
    "SERC / Southeast": { id: "serc", x: 586, y: 258, tone: "#ff6b81" },
    WECC: { id: "wecc", x: 97, y: 201, tone: "#9af3e4" },
    SPP: { id: "spp", x: 406, y: 216, tone: "#c4b5fd" }
  };

  let datasets = {};
  let kioskTimer = null;
  let kioskIndex = 0;
  let kioskStarted = 0;
  const KIOSK_MS = 9000;

  function $(id) { return document.getElementById(id); }

  function showTip(evt, html) {
    if (!tooltip) return;
    tooltip.innerHTML = html;
    tooltip.classList.add("is-on");
    moveTip(evt);
  }
  function moveTip(evt) {
    if (!tooltip || !tooltip.classList.contains("is-on")) return;
    const x = Math.min(window.innerWidth - 300, evt.clientX + 14);
    const y = Math.min(window.innerHeight - 80, evt.clientY + 14);
    tooltip.style.left = x + "px";
    tooltip.style.top = y + "px";
  }
  function hideTip() {
    if (tooltip) tooltip.classList.remove("is-on");
  }

  function tickClock() {
    if (!clockEl) return;
    const now = new Date();
    const stamp = now.toLocaleString("en-US", {
      timeZone: "America/New_York",
      weekday: "short",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false
    });
    clockEl.textContent = stamp + " ET";
    clockEl.dateTime = now.toISOString();
  }

  function formatCount(value, decimals, prefix, suffix) {
    const n = Number(value);
    const body = n.toLocaleString("en-US", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals
    });
    return (prefix || "") + body + (suffix || "");
  }

  function animateCounts() {
    document.querySelectorAll("[data-count]").forEach(function (el) {
      const target = Number(el.getAttribute("data-count"));
      const decimals = Number(el.getAttribute("data-decimals") || "0");
      const prefix = el.getAttribute("data-prefix") || "";
      const suffix = el.getAttribute("data-suffix") || "";
      if (!Number.isFinite(target)) return;
      if (reduceMotion || /(?:\?|&)shot=1(?:&|$)/.test(location.search)) {
        el.textContent = formatCount(target, decimals, prefix, suffix);
        return;
      }
      const start = performance.now();
      const dur = 1100;
      function frame(now) {
        const t = Math.min(1, (now - start) / dur);
        const eased = 1 - Math.pow(1 - t, 3);
        el.textContent = formatCount(target * eased, decimals, prefix, suffix);
        if (t < 1) requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame);
      setTimeout(function () {
        el.textContent = formatCount(target, decimals, prefix, suffix);
      }, dur + 80);
    });
  }

  function sparkPath(values, width, height) {
    if (!values.length) return "";
    const min = Math.min.apply(null, values);
    const max = Math.max.apply(null, values);
    const span = max - min || 1;
    return values.map(function (v, i) {
      const x = (i / Math.max(1, values.length - 1)) * width;
      const y = height - ((v - min) / span) * (height - 4) - 2;
      return (i === 0 ? "M" : "L") + x.toFixed(1) + " " + y.toFixed(1);
    }).join(" ");
  }

  function drawSpark(svg, values, color) {
    if (!svg) return;
    const w = 220;
    const h = 36;
    svg.setAttribute("viewBox", "0 0 " + w + " " + h);
    svg.innerHTML = '<path d="' + sparkPath(values, w, h) + '" fill="none" stroke="' + color + '" stroke-width="1.8"></path>';
  }

  function fillTape(el, items) {
    if (!el) return;
    const html = items.map(function (item) {
      return '<span class="tape-item"><span class="tape-label">' + item.label + '</span> <b>' + item.value + "</b> <em>" + item.note + "</em></span>";
    }).join("");
    el.innerHTML = '<div class="tape-track">' + html + html + "</div>";
  }

  function lineChart(svg, values, labels, color) {
    if (!svg || !values.length) return;
    const w = 420;
    const h = 120;
    const pad = 8;
    const path = sparkPath(values, w - pad * 2, h - pad * 2);
    const shifted = path.replace(/([ML])([\d.]+) ([\d.]+)/g, function (_, cmd, x, y) {
      return cmd + (Number(x) + pad) + " " + (Number(y) + pad);
    });
    svg.setAttribute("viewBox", "0 0 " + w + " " + h);
    svg.innerHTML = '<path d="' + shifted + '" fill="none" stroke="' + color + '" stroke-width="2"></path>';
    if (labels && labels.length) {
      svg.innerHTML += '<text x="8" y="114" fill="#8aa3b5" font-size="10" font-family="IBM Plex Mono, monospace">' + labels[0] + " → " + labels[labels.length - 1] + "</text>";
    }
  }

  function renderMap(rows) {
    const svg = $("usMap");
    if (!svg) return;
    const outline = "M32.1 37.0 L33.5 58.1 L40.4 70.1 L41.7 113.7 L36.2 133.3 L39.0 157.4 L44.5 178.4 L62.4 196.5 L69.2 210.0 L88.5 244.6 L117.3 253.6 L136.6 276.2 L169.6 273.2 L220.4 294.2 L258.9 294.2 L282.3 286.7 L304.2 307.8 L329.0 329.3 L340.0 316.8 L352.3 316.8 L378.5 351.4 L407.3 375.4 L411.4 346.9 L421.1 337.8 L444.4 324.3 L456.8 318.3 L495.3 325.8 L520.0 328.8 L536.5 310.8 L577.7 318.3 L591.5 313.8 L608.0 330.3 L610.7 346.9 L621.7 373.9 L631.3 386.0 L645.1 386.0 L645.1 361.9 L639.6 337.8 L632.7 325.8 L627.2 303.2 L632.7 291.2 L635.5 282.2 L660.2 265.6 L675.3 253.6 L701.4 238.6 L708.3 229.6 L702.8 210.0 L701.4 205.5 L715.2 193.5 L713.8 187.4 L728.9 167.9 L728.9 155.9 L733.0 149.8 L756.4 145.3 L757.8 143.8 L783.9 137.8 L783.9 133.3 L775.7 119.8 L772.9 116.8 L781.1 107.7 L797.6 103.2 L811.4 98.7 L825.1 91.2 L825.1 86.7 L814.1 56.6 L794.9 52.1 L783.9 67.1 L763.3 88.2 L719.3 88.2 L701.4 103.2 L690.4 109.2 L660.2 113.7 L660.2 121.3 L661.6 119.8 L639.6 131.8 L623.1 140.8 L603.9 133.3 L612.1 118.3 L613.5 83.7 L598.4 76.1 L581.9 76.1 L580.5 65.6 L557.1 65.6 L536.5 58.1 L515.9 46.1 L502.2 58.1 L481.5 62.6 L443.1 28.0 L437.6 28.0 L55.5 28.0 L52.7 40.0 L32.1 37.0 Z";
    let marks = '<path d="' + outline + '" fill="rgba(62,224,197,0.06)" stroke="rgba(62,224,197,0.55)" stroke-width="1.6"></path>';
    marks += '<path d="M97 201 L406 216 L509 163 L667 178" fill="none" stroke="rgba(90,167,255,0.28)" stroke-dasharray="4 6"></path>';
    marks += '<path d="M385 294 L586 258" fill="none" stroke="rgba(240,180,41,0.22)" stroke-dasharray="3 5"></path>';
    rows.forEach(function (row) {
      const meta = regionMeta[row.region];
      if (!meta) return;
      const power = row.wholesale_power_usd_per_mwh === "" || row.wholesale_power_usd_per_mwh == null
        ? "n/a"
        : "$" + Number(row.wholesale_power_usd_per_mwh).toFixed(2);
      marks += '<g class="region-node" data-region="' + meta.id + '" transform="translate(' + meta.x + " " + meta.y + ')">';
      marks += '<circle class="pulse" r="10" fill="' + meta.tone + '" opacity="0.35"></circle>';
      marks += '<circle class="core" r="5.5" fill="' + meta.tone + '"></circle>';
      marks += '<text x="10" y="4" fill="#d7e8f2" font-size="11" font-family="IBM Plex Mono, monospace">' + row.region.split(" ")[0] + "</text>";
      marks += '<title>' + row.region + " · power " + power + "/MWh</title>";
      marks += "</g>";
    });
    svg.setAttribute("viewBox", "0 0 860 420");
    svg.innerHTML = marks;
    svg.querySelectorAll(".region-node").forEach(function (node) {
      function tipFor(evt) {
        const row = rows.find(function (r) { return regionMeta[r.region] && regionMeta[r.region].id === node.getAttribute("data-region"); });
        if (!row) return;
        const power = row.wholesale_power_usd_per_mwh === "" ? "not published" : "$" + Number(row.wholesale_power_usd_per_mwh).toFixed(2) + "/MWh";
        const gas = row.gas_usd_per_mmbtu === "" ? "not published" : "$" + Number(row.gas_usd_per_mmbtu).toFixed(2) + "/MMBtu";
        showTip(evt, "<b>" + row.region + "</b><br>Power " + power + "<br>Gas " + gas);
      }
      node.addEventListener("mouseenter", tipFor);
      node.addEventListener("mousemove", tipFor);
      node.addEventListener("mouseleave", hideTip);
      node.addEventListener("click", function () {
        selectRegion(node.getAttribute("data-region"));
      });
    });
  }

  function selectRegion(id) {
    const rows = (datasets.regions && datasets.regions.rows) || [];
    const row = rows.find(function (r) { return regionMeta[r.region] && regionMeta[r.region].id === id; });
    document.querySelectorAll(".chip").forEach(function (chip) {
      chip.classList.toggle("is-on", chip.getAttribute("data-region") === id || (id === "all" && chip.getAttribute("data-region") === "all"));
    });
    document.querySelectorAll(".region-node").forEach(function (node) {
      node.classList.toggle("is-active", node.getAttribute("data-region") === id);
    });
    document.querySelectorAll("#regionTable tbody tr").forEach(function (tr) {
      const name = tr.children[0].textContent.trim();
      const meta = regionMeta[name];
      tr.classList.toggle("is-dim", id !== "all" && (!meta || meta.id !== id));
      tr.hidden = false;
    });
    const filter = $("regionFilter");
    if (filter) {
      filter.value = id === "all" ? "" : (row ? row.region : "");
      filter.dispatchEvent(new Event("input"));
    }
    if (!regionDetail) return;
    if (!row || id === "all") {
      regionDetail.innerHTML = "<b>All published regions</b><p class='note'>Select a node or chip to inspect the EIA snapshot and any PJM or ERCOT figures published for that market. SPP has no hub price on the 23 December 2026 EIA select spot table.</p>";
      return;
    }
    const power = row.wholesale_power_usd_per_mwh === "" ? "Not published" : "$" + Number(row.wholesale_power_usd_per_mwh).toFixed(2) + "/MWh · " + row.power_point;
    const gas = row.gas_usd_per_mmbtu === "" ? "Not published" : "$" + Number(row.gas_usd_per_mmbtu).toFixed(2) + "/MMBtu · " + row.gas_point;
    regionDetail.innerHTML = "<b>" + row.region + "</b><p>" + row.market + "</p><p>Power: " + power + "</p><p>Gas: " + gas + "</p><p class='note'>" + row.large_load_or_pipeline + "</p>";
  }

  function bindFilters() {
    document.querySelectorAll(".chip").forEach(function (chip) {
      chip.addEventListener("click", function () {
        selectRegion(chip.getAttribute("data-region"));
      });
    });
  }

  function bindExpanders() {
    document.querySelectorAll("[data-expand]").forEach(function (panel) {
      panel.addEventListener("click", function (evt) {
        if (evt.target.closest("a, button, input, select")) return;
        panel.classList.toggle("is-open");
        const target = document.querySelector(panel.getAttribute("data-expand"));
        if (target) target.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
      });
    });
  }

  function kioskPanels() {
    return Array.from(document.querySelectorAll("[data-kiosk]"));
  }

  function setKioskPanel(index) {
    const panels = kioskPanels();
    if (!panels.length) return;
    kioskIndex = (index + panels.length) % panels.length;
    panels.forEach(function (panel, i) {
      panel.classList.toggle("is-live", i === kioskIndex);
    });
    const label = $("kioskLabel");
    if (label) label.textContent = panels[kioskIndex].getAttribute("data-kiosk-label") || ("Panel " + (kioskIndex + 1));
    kioskStarted = performance.now();
  }

  function kioskTick() {
    if (!document.body.classList.contains("kiosk")) return;
    const elapsed = performance.now() - kioskStarted;
    const bar = document.querySelector(".kiosk-progress span");
    if (bar) bar.style.width = Math.min(100, (elapsed / KIOSK_MS) * 100) + "%";
    if (elapsed >= KIOSK_MS) setKioskPanel(kioskIndex + 1);
    kioskTimer = requestAnimationFrame(kioskTick);
  }

  function enterKiosk() {
    document.body.classList.add("kiosk");
    setKioskPanel(0);
    if (kioskBtn) kioskBtn.textContent = "Exit kiosk";
    if (!reduceMotion) kioskTimer = requestAnimationFrame(kioskTick);
    const root = document.documentElement;
    if (root.requestFullscreen) root.requestFullscreen().catch(function () {});
  }

  function exitKiosk() {
    document.body.classList.remove("kiosk");
    kioskPanels().forEach(function (panel) { panel.classList.remove("is-live"); });
    if (kioskBtn) kioskBtn.textContent = "Kiosk";
    if (kioskTimer) cancelAnimationFrame(kioskTimer);
    if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen().catch(function () {});
  }

  function toggleFullscreen() {
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(function () {});
    } else if (document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(function () {});
    }
  }

  function bindKeys() {
    document.addEventListener("keydown", function (evt) {
      const tag = (evt.target && evt.target.tagName) || "";
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") {
        if (evt.key === "Escape") evt.target.blur();
        return;
      }
      if (evt.key === "f" || evt.key === "F") {
        evt.preventDefault();
        toggleFullscreen();
      } else if (evt.key === "k" || evt.key === "K") {
        evt.preventDefault();
        if (document.body.classList.contains("kiosk")) exitKiosk();
        else enterKiosk();
      } else if (evt.key === "Escape" && document.body.classList.contains("kiosk")) {
        exitKiosk();
      } else if (evt.key === "/" && $("regionFilter")) {
        evt.preventDefault();
        $("regionFilter").focus();
      } else if (evt.key >= "1" && evt.key <= "6") {
        const ids = ["deck", "markets", "calculator", "pjm", "about"];
        const el = $(ids[Number(evt.key) - 1]);
        if (el) el.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
      }
    });
  }

  function buildTapes() {
    const bra = (datasets.bra && datasets.bra.rows) || [];
    const hh = (datasets.hh && datasets.hh.rows) || [];
    const ercot = (datasets.ercot && datasets.ercot.rows) || [];
    const load = (datasets.load && datasets.load.rows) || [];
    const regions = (datasets.regions && datasets.regions.rows) || [];
    const lastBra = bra[bra.length - 1];
    const lastHh = hh[hh.length - 1];
    const peak2036 = load.find(function (r) { return r.year === 2036; });
    const batch = ercot.find(function (r) { return r.metric === "Qualified Batch Zero large loads"; });
    const dc = ercot.find(function (r) { return String(r.metric).indexOf("Data-center") === 0; });
    const tape1 = [];
    if (lastBra) tape1.push({ label: "PJM BRA 2028/29", value: "$" + Number(lastBra.rto_clearing_price_usd_per_mw_day).toFixed(2) + "/MW-day", note: "PJM 14 Jul 2026" });
    if (batch) tape1.push({ label: "ERCOT Batch Zero", value: Number(batch.mw).toLocaleString("en-US") + " MW", note: batch.count + " loads · 10 Dec 2026" });
    if (lastHh) tape1.push({ label: "Henry Hub " + lastHh.month, value: "$" + Number(lastHh.henry_hub_usd_per_mmbtu).toFixed(2) + "/MMBtu", note: "EIA monthly" });
    if (peak2036) tape1.push({ label: "PJM 2036 peak", value: Number(peak2036.rto_summer_peak_mw).toLocaleString("en-US") + " MW", note: "2026 Load Forecast" });
    if (dc) tape1.push({ label: "ERCOT DC tracking", value: Number(dc.mw).toLocaleString("en-US") + " MW", note: "June 2026 · 90.2%" });
    bra.slice(-4).forEach(function (row) {
      tape1.push({ label: "BRA " + row.delivery_year, value: "$" + Number(row.rto_clearing_price_usd_per_mw_day).toFixed(2), note: "UCAP" });
    });
    const tape2 = regions.map(function (row) {
      const power = row.wholesale_power_usd_per_mwh === "" ? "n/a" : "$" + Number(row.wholesale_power_usd_per_mwh).toFixed(2) + "/MWh";
      const gas = row.gas_usd_per_mmbtu === "" ? "n/a" : "$" + Number(row.gas_usd_per_mmbtu).toFixed(2) + "/MMBtu";
      return { label: row.region, value: power, note: "gas " + gas };
    });
    hh.slice(-8).forEach(function (row) {
      tape2.push({ label: "HH " + row.month, value: "$" + Number(row.henry_hub_usd_per_mmbtu).toFixed(2), note: "EIA" });
    });
    fillTape(tapeA, tape1);
    fillTape(tapeB, tape2);
  }

  function drawSeries() {
    const bra = (datasets.bra && datasets.bra.rows) || [];
    const hh = (datasets.hh && datasets.hh.rows) || [];
    const load = (datasets.load && datasets.load.rows) || [];
    drawSpark($("sparkBra"), bra.map(function (r) { return Number(r.rto_clearing_price_usd_per_mw_day); }), "#3ee0c5");
    drawSpark($("sparkHh"), hh.map(function (r) { return Number(r.henry_hub_usd_per_mmbtu); }), "#f0b429");
    drawSpark($("sparkLoad"), load.map(function (r) { return Number(r.rto_summer_peak_mw); }), "#5aa7ff");
    const ercot = (datasets.ercot && datasets.ercot.rows) || [];
    const bars = ["Qualified Base Load", "Qualified Studied Load", "Disqualified Batch Zero large loads"].map(function (name) {
      const row = ercot.find(function (item) { return item.metric === name; });
      return row ? Number(row.mw) : 0;
    });
    const svg = $("sparkErcot");
    if (svg && bars.some(Boolean)) {
      const max = Math.max.apply(null, bars) || 1;
      svg.setAttribute("viewBox", "0 0 220 36");
      svg.innerHTML = bars.map(function (v, i) {
        const h = (v / max) * 28;
        return '<rect x="' + (18 + i * 68) + '" y="' + (32 - h) + '" width="36" height="' + h + '" fill="#ff6b81"></rect>';
      }).join("");
    }
    lineChart($("hhChart"), hh.map(function (r) { return Number(r.henry_hub_usd_per_mmbtu); }), hh.map(function (r) { return r.month; }), "#f0b429");
    lineChart($("loadChart"), load.map(function (r) { return Number(r.rto_summer_peak_mw); }), load.map(function (r) { return String(r.year); }), "#5aa7ff");
  }

  function bindChartTips() {
    document.querySelectorAll("#braChart .chart-bar").forEach(function (bar) {
      bar.addEventListener("mousemove", function (evt) {
        showTip(evt, bar.getAttribute("data-tip") || "");
      });
      bar.addEventListener("mouseleave", hideTip);
    });
  }

  async function loadData() {
    const files = {
      regions: "/data/regional-markets.json",
      bra: "/data/pjm-bra-clearing-prices.json",
      load: "/data/pjm-load-forecast.json",
      ercot: "/data/ercot-large-loads.json",
      hh: "/data/eia-henry-hub-monthly.json",
      timeline: "/data/ferc-pjm-timeline.json"
    };
    const entries = await Promise.all(Object.keys(files).map(async function (key) {
      const res = await fetch(files[key]);
      if (!res.ok) throw new Error(files[key]);
      return [key, await res.json()];
    }));
    entries.forEach(function (pair) { datasets[pair[0]] = pair[1]; });
  }

  document.addEventListener("mousemove", moveTip);

  document.addEventListener("DOMContentLoaded", function () {
    tickClock();
    setInterval(tickClock, 1000);
    animateCounts();
    bindFilters();
    bindExpanders();
    bindKeys();
    if (kioskBtn) kioskBtn.addEventListener("click", function () {
      if (document.body.classList.contains("kiosk")) exitKiosk();
      else enterKiosk();
    });
    if (fullBtn) fullBtn.addEventListener("click", toggleFullscreen);
    document.addEventListener("fullscreenchange", function () {
      if (!document.fullscreenElement && document.body.classList.contains("kiosk") && fullBtn) {
        /* keep kiosk layout even if the user leaves native fullscreen */
      }
    });
    if (location.hash === "#kiosk") enterKiosk();
    if (!$("usMap")) return;
    loadData().then(function () {
      buildTapes();
      drawSeries();
      renderMap(datasets.regions.rows || []);
      selectRegion("all");
      bindChartTips();
    }).catch(function () {
      if (regionDetail) regionDetail.innerHTML = "<b>Dataset files unavailable</b><p class='note'>The published tables below still contain the source figures.</p>";
    });
    window.TCPTracker = { bindChartTips: bindChartTips };
  });
})();
