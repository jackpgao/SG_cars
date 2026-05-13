const state = {
  data: null,
  rows: [],
  filtered: [],
  schedule: null,
  pollTimer: null,
  selectedLink: null,
  rangesInitialized: false,
};

const staticMode =
  location.hostname.endsWith("github.io") ||
  location.protocol === "file:" ||
  location.pathname.includes("/SG_cars/") ||
  new URLSearchParams(location.search).has("static");

const el = {
  runScrape: document.querySelector("#runScrape"),
  downloadCsv: document.querySelector("#downloadCsv"),
  downloadJson: document.querySelector("#downloadJson"),
  generatedAt: document.querySelector("#generatedAt"),
  jobStatus: document.querySelector("#jobStatus"),
  scheduleEnabled: document.querySelector("#scheduleEnabled"),
  scheduleHours: document.querySelector("#scheduleHours"),
  metricTotal: document.querySelector("#metricTotal"),
  metricBmw: document.querySelector("#metricBmw"),
  metricMini: document.querySelector("#metricMini"),
  metricAnnual: document.querySelector("#metricAnnual"),
  metricMileage: document.querySelector("#metricMileage"),
  metricDrops: document.querySelector("#metricDrops"),
  searchText: document.querySelector("#searchText"),
  watchlistFilter: document.querySelector("#watchlistFilter"),
  minYear: document.querySelector("#minYear"),
  minYearValue: document.querySelector("#minYearValue"),
  maxMileage: document.querySelector("#maxMileage"),
  maxMileageValue: document.querySelector("#maxMileageValue"),
  minCoe: document.querySelector("#minCoe"),
  minCoeValue: document.querySelector("#minCoeValue"),
  maxPrice: document.querySelector("#maxPrice"),
  maxPriceValue: document.querySelector("#maxPriceValue"),
  maxAnnual: document.querySelector("#maxAnnual"),
  maxAnnualValue: document.querySelector("#maxAnnualValue"),
  maxOwners: document.querySelector("#maxOwners"),
  sortBy: document.querySelector("#sortBy"),
  spaceChart: document.querySelector("#spaceChart"),
  spaceNote: document.querySelector("#spaceNote"),
  spaceSaveImage: document.querySelector("#spaceSaveImage"),
  spaceFullscreen: document.querySelector("#spaceFullscreen"),
  spaceStage: document.querySelector(".space-stage"),
  selectedCar: document.querySelector("#selectedCar"),
  scatterChart: document.querySelector("#scatterChart"),
  barChart: document.querySelector("#barChart"),
  scatterNote: document.querySelector("#scatterNote"),
  barNote: document.querySelector("#barNote"),
  rowCount: document.querySelector("#rowCount"),
  resultsBody: document.querySelector("#resultsBody"),
  logs: document.querySelector("#logs"),
  logCount: document.querySelector("#logCount"),
};

const charts = {
  space: echarts.init(el.spaceChart, null, { renderer: "canvas" }),
  scatter: echarts.init(el.scatterChart, null, { renderer: "canvas" }),
  bar: echarts.init(el.barChart, null, { renderer: "canvas" }),
};

const brandColors = {
  BMW: "#5e8cff",
  MINI: "#ff5470",
};

const chartTextColor = "#667085";
const chartAxisColor = "#b7c0cc";
const chartGridColor = "#e8edf4";
const spaceTextColor = "rgba(236, 241, 247, 0.78)";
const spaceAxisColor = "rgba(213, 222, 235, 0.46)";
const spaceGridColor = "rgba(213, 222, 235, 0.16)";
const tooltipStyle = {
  backgroundColor: "rgba(255, 255, 255, 0.96)",
  borderColor: "rgba(135, 146, 160, 0.28)",
  borderWidth: 1,
  padding: [10, 12],
  textStyle: {
    color: "#222833",
    fontSize: 12,
    lineHeight: 20,
  },
  extraCssText: "box-shadow:0 14px 36px rgba(15,23,42,.14);border-radius:8px;",
};

function money(value) {
  if (value === null || value === undefined || value === "") return "-";
  return `S$${Math.round(Number(value)).toLocaleString("en-SG")}`;
}

function km(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "-";
  return `${Math.round(Number(value)).toLocaleString("en-SG")} km`;
}

function compactMoney(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "-";
  return `S$${Math.round(Number(value) / 1000)}k`;
}

function priceChangeClass(row) {
  const change = Number(row.price_change_sgd || 0);
  if (change < 0) return "down";
  if (change > 0) return "up";
  return "flat";
}

function priceChangeLabel(row) {
  if (row.price_change_sgd === null || row.price_change_sgd === undefined) return "新";
  const change = Number(row.price_change_sgd || 0);
  if (!change) return "0";
  const sign = change > 0 ? "+" : "-";
  return `${sign}${compactMoney(Math.abs(change))}`;
}

function seenLabel(row) {
  const count = Number(row.seen_count || row.snapshot_count || 1);
  const firstSeen = row.first_seen_at ? String(row.first_seen_at).slice(0, 10) : "-";
  return `${firstSeen} · ${count} 次`;
}

function ownersNumber(value) {
  const match = String(value || "").match(/\d+/);
  return match ? Number(match[0]) : null;
}

function brandOf(row) {
  const text = `${row.watchlist || ""} ${row.model || ""}`.toUpperCase();
  if (text.includes("MINI")) return "MINI";
  if (text.includes("BMW")) return "BMW";
  return "其他";
}

function coeYears(row) {
  const months = Number(row.coe_months || 0);
  return months > 0 ? months / 12 : null;
}

function coeSphereSize(coeYearsValue) {
  return Math.max(8, Math.min(27, 7 + Math.sqrt(Number(coeYearsValue || 0)) * 6));
}

function yearAxisLabel(value) {
  const rounded = Math.round(Number(value));
  return Math.abs(Number(value) - rounded) < 0.01 ? String(rounded) : "";
}

function yearAxisBounds(points) {
  const years = points.map((row) => row.registration_year).filter(Boolean);
  const filterMin = Number(el.minYear.value || 2017);
  const sliderMax = Number(el.minYear.max || 2026);
  const dataMin = years.length ? Math.min(...years) : filterMin;
  const dataMax = years.length ? Math.max(...years) : filterMin;
  const min = Math.floor(Math.min(dataMin, filterMin));
  let max = Math.ceil(Math.max(dataMax, min + 1));
  max = Math.min(sliderMax, Math.max(max, min + 1));
  return { min, max };
}

function formatCoeFilter(value) {
  const number = Number(value || 0);
  if (!number) return "不限";
  return `${String(number).replace(/\.0$/, "")} 年+`;
}

function syncFilterLabels() {
  el.minYearValue.textContent = String(el.minYear.value);
  el.maxMileageValue.textContent = km(el.maxMileage.value);
  el.minCoeValue.textContent = formatCoeFilter(el.minCoe.value);
  el.maxPriceValue.textContent = Number(el.maxPrice.value) >= Number(el.maxPrice.max) ? "不限" : compactMoney(el.maxPrice.value);
  el.maxAnnualValue.textContent = Number(el.maxAnnual.value) >= Number(el.maxAnnual.max) ? "不限" : compactMoney(el.maxAnnual.value);
}

function configureRangeBounds() {
  const prices = state.rows.map((row) => row.price_sgd).filter(Boolean);
  const annuals = state.rows.map((row) => row.annualized_price_sgd).filter(Boolean);
  const mileages = state.rows.map((row) => row.mileage_km).filter((value) => value !== null && value !== undefined);
  const years = state.rows.map((row) => row.registration_year).filter(Boolean);

  const priceMax = Math.max(350000, Math.ceil(Math.max(...prices, 0) / 10000) * 10000);
  const annualMax = Math.max(70000, Math.ceil(Math.max(...annuals, 0) / 1000) * 1000);
  const mileageMax = Math.max(160000, Math.ceil(Math.max(...mileages, 0) / 5000) * 5000);
  const yearMax = Math.max(2026, Math.max(...years, 2026));

  el.maxPrice.max = String(priceMax);
  el.maxAnnual.max = String(annualMax);
  el.maxMileage.max = String(mileageMax);
  el.minYear.max = String(yearMax);

  if (!state.rangesInitialized) {
    el.maxPrice.value = String(priceMax);
    el.maxAnnual.value = String(annualMax);
    state.rangesInitialized = true;
  }
  syncFilterLabels();
}

function resizeCharts() {
  charts.space.resize();
  charts.scatter.resize();
  charts.bar.resize();
}

function resizeChartsSoon() {
  window.requestAnimationFrame(() => {
    resizeCharts();
    window.setTimeout(resizeCharts, 180);
  });
}

function downloadDataUrl(dataUrl, filename) {
  window.__lastSavedImageDataUrl = dataUrl;
  const link = document.createElement("a");
  link.href = dataUrl;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
}

function loadImage(dataUrl) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = reject;
    image.src = dataUrl;
  });
}

function drawPill(ctx, x, y, width, height, radius, fill, stroke) {
  ctx.beginPath();
  ctx.roundRect(x, y, width, height, radius);
  ctx.fillStyle = fill;
  ctx.fill();
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 1;
    ctx.stroke();
  }
}

function drawExportLegend(ctx, scale, width) {
  const right = width - 48 * scale;
  const y = 72 * scale;
  ctx.textAlign = "right";
  ctx.fillStyle = "rgba(236, 241, 247, 0.78)";
  ctx.font = `${12 * scale}px Inter, system-ui, sans-serif`;
  ctx.fillText(el.spaceNote.textContent || "", right, y);

  const legendY = y + 31 * scale;
  const miniX = right - 106 * scale;
  const bmwX = right - 52 * scale;
  for (const item of [
    { x: miniX, label: "MINI", color: brandColors.MINI },
    { x: bmwX, label: "BMW", color: brandColors.BMW },
  ]) {
    ctx.beginPath();
    ctx.arc(item.x, legendY - 4 * scale, 5 * scale, 0, Math.PI * 2);
    ctx.fillStyle = item.color;
    ctx.fill();
    ctx.textAlign = "left";
    ctx.fillStyle = "rgba(236, 241, 247, 0.78)";
    ctx.font = `${12 * scale}px Inter, system-ui, sans-serif`;
    ctx.fillText(item.label, item.x + 9 * scale, legendY);
  }
}

function drawExportCoeLegend(ctx, scale) {
  const x = 24 * scale;
  const y = 134 * scale;
  const height = 38 * scale;
  const width = 242 * scale;
  drawPill(ctx, x, y, width, height, height / 2, "rgba(255,255,255,0.12)", "rgba(255,255,255,0.18)");
  ctx.textAlign = "left";
  ctx.fillStyle = "#fff";
  ctx.font = `800 ${12 * scale}px Inter, system-ui, sans-serif`;
  ctx.fillText("COE 半径", x + 14 * scale, y + 24 * scale);
  const items = [
    { label: "2 年", r: 4, x: x + 90 * scale },
    { label: "5 年", r: 7, x: x + 138 * scale },
    { label: "8 年+", r: 11, x: x + 190 * scale },
  ];
  for (const item of items) {
    const cx = item.x;
    const cy = y + 19 * scale;
    const gradient = ctx.createLinearGradient(cx - item.r * scale, cy - item.r * scale, cx + item.r * scale, cy + item.r * scale);
    gradient.addColorStop(0, "#72a0ff");
    gradient.addColorStop(1, "#ff6179");
    ctx.beginPath();
    ctx.arc(cx, cy, item.r * scale, 0, Math.PI * 2);
    ctx.fillStyle = gradient;
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,0.42)";
    ctx.stroke();
    ctx.fillStyle = "rgba(236, 241, 247, 0.78)";
    ctx.font = `${11 * scale}px Inter, system-ui, sans-serif`;
    ctx.fillText(item.label, cx + (item.r + 7) * scale, y + 23 * scale);
  }
}

function drawExportSelectedCar(ctx, scale, width, height) {
  const row = selectedRow();
  if (!row) return;
  const x = 24 * scale;
  const boxHeight = 62 * scale;
  const y = height - boxHeight - 24 * scale;
  const boxWidth = width - 48 * scale;
  drawPill(ctx, x, y, boxWidth, boxHeight, 12 * scale, "rgba(255,255,255,0.13)", "rgba(255,255,255,0.18)");
  ctx.textAlign = "left";
  ctx.fillStyle = "#fff";
  ctx.font = `800 ${14 * scale}px Inter, system-ui, sans-serif`;
  ctx.fillText(row.model, x + 14 * scale, y + 25 * scale);
  ctx.fillStyle = "rgba(236, 241, 247, 0.78)";
  ctx.font = `${12 * scale}px Inter, system-ui, sans-serif`;
  const detail = `${row.price_display || money(row.price_sgd)} · 年化 ${money(row.annualized_price_sgd)} · 注册 ${row.registration_date || "-"} · ${row.mileage || km(row.mileage_km)} · COE ${row.coe_left || "-"}`;
  ctx.fillText(detail, x + 14 * scale, y + 45 * scale);
}

async function buildSpaceExportImage() {
  charts.space.resize();
  const rect = el.spaceStage.getBoundingClientRect();
  const chartDataUrl = charts.space.getDataURL({
    type: "png",
    pixelRatio: 2,
    backgroundColor: "#151927",
    excludeComponents: ["legend"],
  });
  const chartImage = await loadImage(chartDataUrl);
  const scale = 2;
  const width = Math.max(960, Math.round(rect.width)) * scale;
  const height = Math.max(570, Math.round(rect.height)) * scale;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  const bg = ctx.createLinearGradient(0, 0, width, height);
  bg.addColorStop(0, "#151927");
  bg.addColorStop(0.58, "#1f263a");
  bg.addColorStop(1, "#362740");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, width, height);
  ctx.drawImage(chartImage, 0, 0, width, Math.min(height, chartImage.height * (width / chartImage.width)));

  ctx.textAlign = "left";
  ctx.fillStyle = brandColors.MINI;
  ctx.font = `800 ${11 * scale}px Inter, system-ui, sans-serif`;
  ctx.fillText("3D VALUE SPACE", 24 * scale, 46 * scale);
  ctx.fillStyle = "#fff";
  ctx.font = `800 ${22 * scale}px Inter, system-ui, sans-serif`;
  ctx.fillText("年份 / 里程 / 价格", 24 * scale, 76 * scale);
  drawExportLegend(ctx, scale, width);
  drawExportCoeLegend(ctx, scale);
  drawExportSelectedCar(ctx, scale, width, height);
  return canvas.toDataURL("image/png");
}

async function saveSpaceImage() {
  try {
    const generatedAt = String(state.data?.generated_at || new Date().toISOString()).replace(/[:.]/g, "-");
    el.spaceSaveImage.disabled = true;
    const previousText = el.spaceSaveImage.textContent;
    el.spaceSaveImage.textContent = "生成中";
    const dataUrl = await buildSpaceExportImage();
    downloadDataUrl(dataUrl, `sporty-car-3d-value-space-${generatedAt}.png`);
    el.spaceSaveImage.textContent = previousText;
  } catch (error) {
    el.jobStatus.textContent = `保存图片失败：${error.message}`;
  } finally {
    el.spaceSaveImage.disabled = false;
    if (el.spaceSaveImage.textContent === "生成中") el.spaceSaveImage.textContent = "保存图";
  }
}

function setStatus(job) {
  if (!job) return;
  el.runScrape.disabled = staticMode || Boolean(job.running);
  if (staticMode) {
    el.jobStatus.textContent = "静态版";
  } else if (job.running) {
    el.jobStatus.textContent = "抓取中";
  } else if (job.last_error) {
    el.jobStatus.textContent = `错误：${job.last_error}`;
  } else {
    el.jobStatus.textContent = "就绪";
  }
  const lines = (job.logs || []).map((line) => `[${line.time}] ${line.message}`);
  el.logs.textContent = lines.join("\n");
  el.logCount.textContent = String(lines.length);
}

function setSchedule(schedule) {
  if (!schedule) return;
  state.schedule = schedule;
  el.scheduleEnabled.checked = Boolean(schedule.enabled);
  el.scheduleHours.value = schedule.interval_hours || 24;
}

async function fetchJson(url, options) {
  if (staticMode) {
    if (url === "/api/results") {
      const response = await fetch("data/latest.json", { cache: "no-store" });
      if (!response.ok) throw new Error(`Static data unavailable: ${response.status}`);
      return {
        data: await response.json(),
        job: { running: false, logs: [], last_error: null },
        schedule: { enabled: false, interval_hours: 24 },
      };
    }
    if (url === "/api/status") {
      return {
        job: { running: false, logs: [], last_error: null },
        schedule: { enabled: false, interval_hours: 24 },
      };
    }
    throw new Error("GitHub Pages 静态版不能执行抓取，请在本地运行 Python 服务。");
  }
  const response = await fetch(url, options);
  const payload = await response.json();
  if (!response.ok || payload.ok === false) {
    throw new Error(payload.error || `Request failed: ${response.status}`);
  }
  return payload;
}

function configureRuntimeMode() {
  if (!staticMode) return;
  el.runScrape.disabled = true;
  el.runScrape.title = "GitHub Pages 静态版不能执行抓取";
  el.downloadCsv.href = "data/latest_shortlist.csv";
  el.downloadJson.href = "data/latest.json";
  el.scheduleEnabled.disabled = true;
  el.scheduleHours.disabled = true;
}

async function loadResults() {
  const payload = await fetchJson("/api/results");
  state.data = payload.data;
  state.rows = payload.data?.shortlist || [];
  setStatus(payload.job);
  setSchedule(payload.schedule);
  configureRangeBounds();
  renderAll();
}

function populateWatchlistOptions() {
  const current = el.watchlistFilter.value;
  const names = [...new Set(state.rows.map((row) => row.watchlist))].sort();
  el.watchlistFilter.innerHTML = '<option value="">全部</option>';
  for (const name of names) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    el.watchlistFilter.append(option);
  }
  el.watchlistFilter.value = names.includes(current) ? current : "";
}

function applyFilters() {
  const search = el.searchText.value.trim().toLowerCase();
  const watchlist = el.watchlistFilter.value;
  const minYear = Number(el.minYear.value || 0);
  const maxMileage = Number(el.maxMileage.value || Infinity);
  const minCoeMonths = Number(el.minCoe.value || 0) * 12;
  const maxPrice = Number(el.maxPrice.value || Infinity);
  const maxAnnual = Number(el.maxAnnual.value || Infinity);
  const maxOwners = Number(el.maxOwners.value || Infinity);

  state.filtered = state.rows.filter((row) => {
    const modelText = `${row.model} ${row.query} ${row.watchlist}`.toLowerCase();
    if (search && !modelText.includes(search)) return false;
    if (watchlist && row.watchlist !== watchlist) return false;
    if ((row.registration_year || 0) < minYear) return false;
    if (row.mileage_km !== null && row.mileage_km !== undefined && row.mileage_km > maxMileage) return false;
    if ((row.coe_months || 0) < minCoeMonths) return false;
    if (row.price_sgd && row.price_sgd > maxPrice) return false;
    if (row.annualized_price_sgd && row.annualized_price_sgd > maxAnnual) return false;
    const owners = ownersNumber(row.owners);
    if (owners !== null && owners > maxOwners) return false;
    return true;
  });

  const sortBy = el.sortBy.value;
  state.filtered.sort((a, b) => {
    if (sortBy === "value") {
      return candidateScore(a) - candidateScore(b);
    }
    if (sortBy === "annualized") {
      return (a.annualized_price_sgd || Infinity) - (b.annualized_price_sgd || Infinity);
    }
    if (sortBy === "year") {
      return (b.registration_year || 0) - (a.registration_year || 0);
    }
    if (sortBy === "price") {
      return (a.price_sgd || Infinity) - (b.price_sgd || Infinity);
    }
    if (sortBy === "coe") {
      return (b.coe_months || 0) - (a.coe_months || 0);
    }
    return (a.mileage_km ?? Infinity) - (b.mileage_km ?? Infinity);
  });
}

function candidateScore(row) {
  const maxPrice = Number(el.maxPrice.max || 350000);
  const maxMileage = Number(el.maxMileage.max || 160000);
  const maxAnnual = Number(el.maxAnnual.max || 70000);
  const minYear = Number(el.minYear.min || 2017);
  const maxYear = Number(el.minYear.max || 2026);
  const price = Math.min(1.4, (row.price_sgd || maxPrice) / maxPrice);
  const mileage = Math.min(1.4, (row.mileage_km ?? maxMileage) / maxMileage);
  const annual = Math.min(1.4, (row.annualized_price_sgd || maxAnnual) / maxAnnual);
  const yearRange = Math.max(1, maxYear - minYear);
  const agePenalty = 1 - ((row.registration_year || minYear) - minYear) / yearRange;
  const coeBonus = Math.min(1, (row.coe_months || 0) / 120);
  return price * 0.34 + mileage * 0.24 + agePenalty * 0.26 + annual * 0.16 - coeBonus * 0.08;
}

function renderMetrics() {
  const rows = state.filtered;
  const bmw = rows.filter((row) => row.watchlist.includes("BMW")).length;
  const mini = rows.filter((row) => row.watchlist.includes("MINI")).length;
  const annualValues = rows.map((row) => row.annualized_price_sgd).filter(Boolean);
  const mileageValues = rows.map((row) => row.mileage_km).filter((value) => value !== null && value !== undefined);
  const drops = rows.filter((row) => Number(row.price_change_sgd || 0) < 0).length;
  el.metricTotal.textContent = String(rows.length);
  el.metricBmw.textContent = String(bmw);
  el.metricMini.textContent = String(mini);
  el.metricAnnual.textContent = annualValues.length
    ? money(annualValues.reduce((sum, value) => sum + value, 0) / annualValues.length)
    : "-";
  el.metricMileage.textContent = mileageValues.length
    ? km(mileageValues.reduce((sum, value) => sum + value, 0) / mileageValues.length)
    : "-";
  el.metricDrops.textContent = String(drops);
}

function renderTable() {
  const fragment = document.createDocumentFragment();
  for (const row of state.filtered) {
    const tr = document.createElement("tr");
    tr.dataset.link = row.link;
    if (row.link === state.selectedLink) tr.classList.add("selected-row");
    tr.innerHTML = `
      <td class="model-cell">${escapeHtml(row.model)}<br><span class="watch-pill">${escapeHtml(row.watchlist)}</span></td>
      <td class="num">${escapeHtml(row.price_display || money(row.price_sgd))}</td>
      <td class="num"><span class="price-change ${priceChangeClass(row)}">${escapeHtml(priceChangeLabel(row))}</span></td>
      <td class="num">${money(row.annualized_price_sgd)}</td>
      <td class="num">${escapeHtml(row.registration_date || "-")}</td>
      <td class="num">${escapeHtml(row.coe_left || "-")}</td>
      <td class="num">${escapeHtml(row.mileage || km(row.mileage_km))}</td>
      <td class="num">${escapeHtml(row.engine_capacity || "-")}</td>
      <td class="num">${escapeHtml(row.owners || "-")}</td>
      <td class="num">${escapeHtml(seenLabel(row))}</td>
      <td><a class="link-btn" href="${escapeHtml(row.link)}" target="_blank" rel="noreferrer">打开</a></td>
    `;
    tr.addEventListener("click", (event) => {
      if (event.target.closest("a")) return;
      selectCar(row);
    });
    fragment.append(tr);
  }
  el.resultsBody.replaceChildren(fragment);
  el.rowCount.textContent = `${state.filtered.length} 台`;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[char];
  });
}

function selectedRow() {
  if (!state.selectedLink) return null;
  return state.filtered.find((row) => row.link === state.selectedLink) || null;
}

function renderSelectedCar() {
  const row = selectedRow();
  if (!row) {
    el.selectedCar.classList.add("is-empty");
    el.selectedCar.innerHTML = "";
    return;
  }
  el.selectedCar.classList.remove("is-empty");
  el.selectedCar.innerHTML = `
    <div>
      <strong>${escapeHtml(row.model)}</strong>
      <small>
        ${escapeHtml(row.price_display || money(row.price_sgd))} · 年化 ${money(row.annualized_price_sgd)}
        · 注册 ${escapeHtml(row.registration_date || "-")} · ${escapeHtml(row.mileage || km(row.mileage_km))}
        · COE ${escapeHtml(row.coe_left || "-")}
        · 变化 ${escapeHtml(priceChangeLabel(row))}
        · 首次 ${escapeHtml(row.first_seen_at ? String(row.first_seen_at).slice(0, 10) : "-")}
      </small>
    </div>
    <a class="link-btn" href="${escapeHtml(row.link)}" target="_blank" rel="noreferrer">打开车源</a>
  `;
}

function selectCar(row, options = {}) {
  if (!row) return;
  state.selectedLink = row.link;
  for (const tr of el.resultsBody.querySelectorAll("tr")) {
    tr.classList.toggle("selected-row", tr.dataset.link === row.link);
  }
  renderSelectedCar();
  if (Number.isInteger(options.seriesIndex) && Number.isInteger(options.dataIndex)) {
    charts.space.dispatchAction({
      type: "showTip",
      seriesIndex: options.seriesIndex,
      dataIndex: options.dataIndex,
    });
  }
  if (options.scrollTable) {
    for (const tr of el.resultsBody.querySelectorAll("tr")) {
      if (tr.dataset.link === row.link) tr.scrollIntoView({ block: "center" });
    }
  }
}

function drawSpace() {
  const points = state.filtered.filter((row) => row.registration_year && row.mileage_km !== null && row.price_sgd);
  const yearBounds = yearAxisBounds(points);
  el.spaceNote.textContent = `${points.length} 台 · 球越大 COE 越长`;
  const seriesByBrand = {};
  for (const row of points) {
    const brand = brandOf(row);
    if (!seriesByBrand[brand]) seriesByBrand[brand] = [];
    const years = coeYears(row) || 0;
    seriesByBrand[brand].push({
      value: [row.registration_year, row.mileage_km, row.price_sgd, years, row.annualized_price_sgd || null],
      row,
      itemStyle: row.link === state.selectedLink ? { borderColor: "#17181c", borderWidth: 2 } : undefined,
    });
  }

  charts.space.setOption(
    {
      animationDuration: 450,
      color: Object.values(brandColors),
      legend: {
        top: 62,
        right: 18,
        itemWidth: 10,
        itemHeight: 10,
        textStyle: { color: spaceTextColor, fontSize: 12 },
      },
      tooltip: {
        ...tooltipStyle,
        trigger: "item",
        formatter: (params) => {
          const row = params.data.row;
          return [
            `<strong>${escapeHtml(row.model)}</strong>`,
            `品牌：${escapeHtml(brandOf(row))}`,
            `价格：${escapeHtml(row.price_display || money(row.price_sgd))}`,
            `变化：${escapeHtml(priceChangeLabel(row))}`,
            `历史低点：${money(row.lowest_price_sgd)}`,
            `年化：${money(row.annualized_price_sgd)}`,
            `注册：${escapeHtml(row.registration_date || "-")}`,
            `里程：${escapeHtml(row.mileage || km(row.mileage_km))}`,
            `COE：${escapeHtml(row.coe_left || "-")}`,
            `排量：${escapeHtml(row.engine_capacity || "-")}`,
          ].join("<br>");
        },
      },
      xAxis3D: {
        type: "value",
        name: "注册年份",
        min: yearBounds.min,
        max: yearBounds.max,
        interval: 1,
        nameTextStyle: { color: spaceTextColor },
        axisLabel: { formatter: yearAxisLabel, color: spaceTextColor, fontSize: 11 },
        axisLine: { lineStyle: { color: spaceAxisColor } },
        splitLine: { lineStyle: { color: spaceGridColor } },
      },
      yAxis3D: {
        type: "value",
        name: "里程 km",
        inverse: true,
        nameTextStyle: { color: spaceTextColor },
        axisLabel: { formatter: (value) => `${Math.round(value / 1000)}k`, color: spaceTextColor, fontSize: 11 },
        axisLine: { lineStyle: { color: spaceAxisColor } },
        splitLine: { lineStyle: { color: spaceGridColor } },
      },
      zAxis3D: {
        type: "value",
        name: "价格 S$",
        nameTextStyle: { color: spaceTextColor },
        axisLabel: { formatter: (value) => `${Math.round(value / 1000)}k`, color: spaceTextColor, fontSize: 11 },
        axisLine: { lineStyle: { color: spaceAxisColor } },
        splitLine: { lineStyle: { color: spaceGridColor } },
      },
      grid3D: {
        left: 0,
        right: 0,
        top: 0,
        bottom: 0,
        boxWidth: 172,
        boxDepth: 104,
        boxHeight: 86,
        environment: "#151927",
        axisLine: { lineStyle: { color: spaceAxisColor } },
        axisPointer: { lineStyle: { color: "rgba(255,255,255,0.52)" } },
        light: {
          main: { intensity: 1.05, shadow: false, alpha: 38, beta: 42 },
          ambient: { intensity: 0.62 },
        },
        viewControl: {
          projection: "perspective",
          alpha: 20,
          beta: 34,
          distance: 188,
          rotateSensitivity: 1.2,
          zoomSensitivity: 1.1,
          panSensitivity: 0.7,
        },
      },
      series: Object.entries(seriesByBrand).map(([brand, data]) => ({
        name: brand,
        type: "scatter3D",
        data,
        symbolSize: (value) => coeSphereSize(value[3]),
        itemStyle: {
          color: brandColors[brand] || "#11745b",
          opacity: 0.78,
        },
        emphasis: {
          label: {
            show: true,
            formatter: (params) => params.data.row.model,
            color: "#ffffff",
            fontWeight: 700,
          },
          itemStyle: { opacity: 0.95 },
        },
      })),
    },
    true
  );
}

function drawScatter() {
  const points = state.filtered.filter((row) => row.mileage_km !== null && row.price_sgd);
  el.scatterNote.textContent = `${points.length} 个点`;
  const seriesByWatchlist = {};
  for (const row of points) {
    if (!seriesByWatchlist[row.watchlist]) seriesByWatchlist[row.watchlist] = [];
    seriesByWatchlist[row.watchlist].push({
      value: [row.mileage_km, row.price_sgd, row.annualized_price_sgd || null, coeYears(row) || 0],
      row,
    });
  }
  charts.scatter.setOption(
    {
      animationDuration: 350,
      color: [brandColors.BMW, brandColors.MINI, "#2f8f78", "#b9842d"],
      grid: { left: 62, right: 24, top: 34, bottom: 48 },
      legend: { top: 0, right: 0, itemWidth: 9, itemHeight: 9, textStyle: { color: chartTextColor, fontSize: 12 } },
      tooltip: {
        ...tooltipStyle,
        trigger: "item",
        formatter: (params) => {
          const row = params.data.row;
          return [
            `<strong>${escapeHtml(row.model)}</strong>`,
            `价格：${escapeHtml(row.price_display)}`,
            `变化：${escapeHtml(priceChangeLabel(row))}`,
            `年化：${money(row.annualized_price_sgd)}`,
            `里程：${escapeHtml(row.mileage)}`,
            `注册：${escapeHtml(row.registration_date)}`,
            `COE：${escapeHtml(row.coe_left)}`,
            `车主：${escapeHtml(row.owners || "-")}`,
          ].join("<br>");
        },
      },
      xAxis: {
        type: "value",
        name: "里程",
        nameLocation: "middle",
        nameGap: 30,
        axisLine: { lineStyle: { color: chartAxisColor } },
        axisTick: { lineStyle: { color: chartAxisColor } },
        axisLabel: { color: chartTextColor, formatter: (value) => `${Math.round(value / 1000)}k` },
        splitLine: { lineStyle: { color: chartGridColor } },
      },
      yAxis: {
        type: "value",
        name: "价格",
        nameLocation: "middle",
        nameGap: 45,
        axisLine: { lineStyle: { color: chartAxisColor } },
        axisTick: { lineStyle: { color: chartAxisColor } },
        axisLabel: { color: chartTextColor, formatter: (value) => `${Math.round(value / 1000)}k` },
        splitLine: { lineStyle: { color: chartGridColor } },
      },
      series: Object.entries(seriesByWatchlist).map(([name, data]) => ({
        name,
        type: "scatter",
        data,
        symbolSize: (value) => Math.max(5, Math.min(13, 5 + value[3] * 0.8)),
        itemStyle: { opacity: 0.7 },
        emphasis: { focus: "series", itemStyle: { opacity: 0.95 } },
      })),
    },
    true
  );
}

function drawBars() {
  const counts = new Map();
  for (const row of state.filtered) {
    counts.set(row.watchlist, (counts.get(row.watchlist) || 0) + 1);
  }
  const entries = [...counts.entries()];
  el.barNote.textContent = `${entries.length} 组`;
  charts.bar.setOption(
    {
      animationDuration: 350,
      color: [brandColors.BMW],
      grid: { left: 116, right: 36, top: 34, bottom: 34 },
      tooltip: { ...tooltipStyle, trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(50, 111, 168, 0.08)" } } },
      xAxis: {
        type: "value",
        minInterval: 1,
        axisLine: { lineStyle: { color: chartAxisColor } },
        axisTick: { show: false },
        axisLabel: { color: chartTextColor },
        splitLine: { lineStyle: { color: chartGridColor } },
      },
      yAxis: {
        type: "category",
        data: entries.map(([name]) =>
          name.replace("MINI Cooper S / JCW 2.0", "MINI S / JCW").replace("BMW High-Power", "BMW High-Power")
        ),
        axisLabel: {
          color: chartTextColor,
          interval: 0,
        },
        axisLine: { lineStyle: { color: chartAxisColor } },
        axisTick: { show: false },
      },
      series: [
        {
          name: "候选",
          type: "bar",
          data: entries.map(([name, value]) => ({
            value,
            itemStyle: {
              color: name.includes("BMW") ? brandColors.BMW : brandColors.MINI,
              borderRadius: [0, 7, 7, 0],
            },
          })),
          label: { show: true, position: "right", fontWeight: 700, color: "#26303c" },
          barMaxWidth: 18,
        },
      ],
    },
    true
  );
}

function renderAll() {
  state.rows = state.data?.shortlist || [];
  el.generatedAt.textContent = state.data?.generated_at || "-";
  populateWatchlistOptions();
  syncFilterLabels();
  applyFilters();
  if (state.selectedLink && !state.filtered.some((row) => row.link === state.selectedLink)) {
    state.selectedLink = null;
  }
  renderMetrics();
  renderTable();
  renderSelectedCar();
  drawSpace();
  drawScatter();
  drawBars();
}

async function runScrape() {
  el.runScrape.disabled = true;
  el.jobStatus.textContent = "抓取中";
  startPolling();
  try {
    const payload = await fetchJson("/api/scrape", { method: "POST" });
    state.data = payload.data;
    state.rows = payload.data?.shortlist || [];
    setStatus(payload.job);
    setSchedule(payload.schedule);
    configureRangeBounds();
    renderAll();
  } catch (error) {
    el.jobStatus.textContent = `错误：${error.message}`;
  } finally {
    stopPolling();
    await loadResults();
  }
}

function startPolling() {
  stopPolling();
  state.pollTimer = setInterval(async () => {
    try {
      const payload = await fetchJson("/api/status");
      setStatus(payload.job);
    } catch {
      stopPolling();
    }
  }, 1200);
}

function stopPolling() {
  if (state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

async function saveSchedule() {
  const payload = {
    enabled: el.scheduleEnabled.checked,
    interval_hours: Number(el.scheduleHours.value || 24),
  };
  try {
    const result = await fetchJson("/api/schedule", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    setSchedule(result.schedule);
  } catch (error) {
    el.jobStatus.textContent = `自动抓取设置失败：${error.message}`;
  }
}

async function toggleSpaceFullscreen() {
  try {
    if (document.fullscreenElement === el.spaceStage) {
      await document.exitFullscreen();
    } else {
      await el.spaceStage.requestFullscreen();
    }
  } catch (error) {
    el.jobStatus.textContent = `全屏失败：${error.message}`;
  } finally {
    resizeChartsSoon();
  }
}

for (const input of [
  el.searchText,
  el.watchlistFilter,
  el.minYear,
  el.maxMileage,
  el.minCoe,
  el.maxPrice,
  el.maxAnnual,
  el.maxOwners,
  el.sortBy,
]) {
  input.addEventListener("input", renderAll);
}

charts.space.on("click", (params) => {
  if (params.data?.row) {
    selectCar(params.data.row, {
      seriesIndex: params.seriesIndex,
      dataIndex: params.dataIndex,
      scrollTable: true,
    });
  }
});

el.runScrape.addEventListener("click", runScrape);
el.spaceSaveImage.addEventListener("click", saveSpaceImage);
el.spaceFullscreen.addEventListener("click", toggleSpaceFullscreen);
document.addEventListener("fullscreenchange", () => {
  const active = document.fullscreenElement === el.spaceStage;
  el.spaceFullscreen.textContent = active ? "×" : "⛶";
  el.spaceFullscreen.title = active ? "退出全屏" : "全屏查看";
  el.spaceFullscreen.setAttribute("aria-label", active ? "退出 3D 图全屏" : "全屏查看 3D 图");
  resizeChartsSoon();
});
el.scheduleEnabled.addEventListener("change", saveSchedule);
el.scheduleHours.addEventListener("change", saveSchedule);
window.addEventListener("resize", resizeCharts);

configureRuntimeMode();
loadResults().catch((error) => {
  el.jobStatus.textContent = `读取失败：${error.message}`;
});
