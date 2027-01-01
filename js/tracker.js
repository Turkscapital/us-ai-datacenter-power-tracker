(function () {
  const HOURS = 8760;
  const BTU_PER_CF = 1037;

  const hubs = {
    henry: { label: "Henry Hub", price: 3.03, note: "EIA monthly average, November 2026, released December 23, 2026." },
    henryDaily: { label: "Henry Hub daily", price: 2.70, note: "EIA Louisiana snapshot, December 23, 2026. Gas point: Henry Hub." },
    tetco: { label: "TETCO-M3", price: 1.22, note: "EIA Mid-Atlantic snapshot, December 23, 2026." },
    hsc: { label: "Houston Ship Channel", price: 2.01, note: "EIA Houston snapshot, December 23, 2026." },
    chicago: { label: "Chicago Citygate", price: 2.03, note: "EIA Midwest snapshot, December 23, 2026." },
    egs: { label: "Eastern Gas South / Dominion South", price: null, note: "EIA's December 23, 2026 daily snapshot does not publish this hub. Enter a delivered price." },
    tz5: { label: "Transco Zone 5", price: null, note: "EIA's December 23, 2026 daily snapshot does not publish this hub. Enter a delivered price." },
    waha: { label: "Waha", price: null, note: "EIA's December 23, 2026 daily snapshot does not publish Waha. Enter a delivered price." }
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
      marks += '<line x1="' + pad.l + '" x2="' + (width - pad.r) + '" y1="' + y + '" y2="' + y + '" stroke="rgba(62,224,197,0.16)"></line>';
      marks += '<text x="8" y="' + (y + 4) + '" font-size="13" font-family="IBM Plex Mono, monospace" fill="#8aa3b5">' + tick + "</text>";
    });
    rows.forEach(function (row, index) {
      const h = (row.price / max) * innerH;
      const x = pad.l + index * barW + 6;
      const y = pad.t + innerH - h;
      const hot = row.price >= 269;
      marks += '<rect class="chart-bar" data-tip="' + row.year + " · $" + row.price.toFixed(2) + '/MW-day" x="' + x + '" y="' + y + '" width="' + (barW - 12) + '" height="' + h + '" fill="' + (hot ? "#f0b429" : "#3ee0c5") + '"></rect>';
      marks += '<text x="' + (x + (barW - 12) / 2) + '" y="' + (height - 28) + '" text-anchor="middle" font-size="12" font-family="IBM Plex Mono, monospace" fill="#8aa3b5" transform="rotate(-40 ' + (x + (barW - 12) / 2) + ' ' + (height - 28) + ')">' + row.year.slice(2) + "</text>";
    });
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    svg.innerHTML = marks;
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
    const query = $("regionFilter").value.trim().toLowerCase();
    document.querySelectorAll("#regionTable tbody tr").forEach(function (row) {
      row.hidden = query !== "" && row.textContent.toLowerCase().indexOf(query) === -1;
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

  document.addEventListener("DOMContentLoaded", function () {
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
    if (window.TCPTracker && window.TCPTracker.bindChartTips) window.TCPTracker.bindChartTips();
    setTimeout(function () {
      if (window.TCPTracker && window.TCPTracker.bindChartTips) window.TCPTracker.bindChartTips();
    }, 400);
    const regionTable = $("regionTable");
    if (regionTable) {
      regionTable.querySelectorAll("th").forEach(function (th, index) {
        th.addEventListener("click", function () {
          sortTable(regionTable, index, th.classList.contains("num"));
        });
      });
      $("regionFilter").addEventListener("input", filterRegions);
    }
    bindDownloads();
    if ($("copyCite")) $("copyCite").addEventListener("click", copyCitation);
  });
})();
