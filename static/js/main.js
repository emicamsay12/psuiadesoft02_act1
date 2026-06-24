/* â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
   Formatters
â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• */
const EUR = new Intl.NumberFormat("es-ES", {
  style: "currency",
  currency: "EUR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 6,
});

const EUR_COMPACT = new Intl.NumberFormat("es-ES", {
  style: "currency",
  currency: "EUR",
  notation: "compact",
  maximumFractionDigits: 2,
});

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

/* â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
   Theme
â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• */
const THEME_KEY   = "gt_theme";
const themeToggle = document.getElementById("theme-toggle");

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);

  const label = theme === "light" ? "Cambiar a modo oscuro" : "Cambiar a modo claro";
  themeToggle.title = label;
  themeToggle.setAttribute("aria-label", label);
}

themeToggle.addEventListener("click", () => {
  const next = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
  applyTheme(next);
  localStorage.setItem(THEME_KEY, next);
});

// Sync button label with the theme already applied by the inline anti-FOUC script
applyTheme(localStorage.getItem(THEME_KEY) || "dark");

/* â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
   Favorites & Sort
â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• */
const FAV_KEY   = "gt_favorites";
const favorites = new Set(JSON.parse(localStorage.getItem(FAV_KEY) || "[]"));
let   allCoins  = [];
let   sortKey   = "market_cap";
let   sortDir   = "desc";

function saveFavorites() {
  localStorage.setItem(FAV_KEY, JSON.stringify([...favorites]));
}

function toggleFavorite(coinId) {
  if (favorites.has(coinId)) { favorites.delete(coinId); }
  else                        { favorites.add(coinId);    }
  saveFavorites();
  renderTable();
}

function getSortFn() {
  const mul = sortDir === "asc" ? 1 : -1;
  return (a, b) => {
    let av, bv;
    switch (sortKey) {
      case "price":  av = a.current_price;                   bv = b.current_price;                   break;
      case "change": av = (a.price_change_percentage_24h ?? 0); bv = (b.price_change_percentage_24h ?? 0); break;
      default:       av = a.market_cap;                      bv = b.market_cap;
    }
    return mul * (av - bv);
  };
}

function updateSortArrows() {
  document.querySelectorAll("th.sortable").forEach((th) => {
    const arrow = th.querySelector(".sort-arrow");
    if (!arrow) return;
    if (th.dataset.sort === sortKey) {
      arrow.textContent = sortDir === "desc" ? "\u2193" : "\u2191";
      arrow.classList.add("active-sort");
    } else {
      arrow.textContent = "\u2195";
      arrow.classList.remove("active-sort");
    }
  });
}

function renderTable() {
  const sortFn    = getSortFn();
  const favCoins  = allCoins.filter((c) =>  favorites.has(c.id)).sort(sortFn);
  const restCoins = allCoins.filter((c) => !favorites.has(c.id)).sort(sortFn);
  const tbody     = document.getElementById("crypto-body");
  tbody.innerHTML = "";

  let idx = 0;
  favCoins.forEach((coin) => {
    const row = buildRow(coin, idx++);
    row.classList.add("is-fav");
    attachRowHandlers(row);
    tbody.appendChild(row);
  });

  if (favCoins.length > 0 && restCoins.length > 0) {
    const sep = document.createElement("tr");
    sep.className = "fav-separator";
    sep.innerHTML = '<td colspan="9"></td>';
    tbody.appendChild(sep);
  }

  restCoins.forEach((coin) => {
    const row = buildRow(coin, idx++);
    attachRowHandlers(row);
    tbody.appendChild(row);
  });

  // Restore compare checkbox states after re-render
  compareCoins.forEach((_, coinId) => {
    const row = document.querySelector(`tr[data-coin-id="${CSS.escape(coinId)}"]`);
    if (row) { const cb = row.querySelector(".compare-checkbox"); if (cb) cb.checked = true; }
  });

  // Restore active-row highlight
  if (currentCoinId) {
    const activeRow = document.querySelector(`tr[data-coin-id="${CSS.escape(currentCoinId)}"]`);
    if (activeRow) activeRow.classList.add("active-row");
  }

  syncAddCompareButton();
}

function attachRowHandlers(row) {
  row.querySelector(".fav-btn").addEventListener("click", (e) => {
    e.stopPropagation();
    toggleFavorite(row.dataset.coinId);
  });
  row.querySelector(".compare-checkbox").addEventListener("click", (e) => {
    e.stopPropagation();
    onCheckboxChange(row.querySelector(".compare-checkbox"), row);
  });
  row.addEventListener("click", () => onRowClick(row));
}

// Sort header click handlers (DOM is ready because script is at bottom of body)
document.querySelectorAll("th.sortable").forEach((th) => {
  th.addEventListener("click", () => {
    const key = th.dataset.sort;
    if (sortKey === key) {
      sortDir = sortDir === "desc" ? "asc" : "desc";
    } else {
      sortKey = key;
      sortDir = "desc";
    }
    updateSortArrows();
    renderTable();
  });
});

/* â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
   Table
â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• */
function buildRow(coin, index) {
  const change = coin.price_change_percentage_24h ?? 0;
  const isUp = change >= 0;
  const arrow = isUp ? "\u25b2" : "\u25bc";
  const changeClass = isUp ? "up" : "down";
  const isFav = favorites.has(coin.id);

  const tr = document.createElement("tr");
  tr.dataset.coinId = coin.id;
  tr.dataset.coinName = coin.name;
  tr.dataset.coinSymbol = coin.symbol;
  tr.dataset.coinImage = coin.image;

  tr.innerHTML = `
    <td class="col-fav">
      <button class="fav-btn${isFav ? " is-active" : ""}" aria-label="${isFav ? "Quitar de favoritos" : "A\u00f1adir a favoritos"}">${isFav ? "\u2605" : "\u2606"}</button>
    </td>
    <td class="col-check">
      <input type="checkbox" class="compare-checkbox" aria-label="Comparar ${escapeHtml(coin.name)}" />
    </td>
    <td class="rank">${coin.market_cap_rank ?? index + 1}</td>
    <td><img class="coin-icon" src="${escapeHtml(coin.image)}" alt="${escapeHtml(coin.name)}" loading="lazy" /></td>
    <td class="coin-name">${escapeHtml(coin.name)}</td>
    <td class="coin-symbol">${escapeHtml(coin.symbol)}</td>
    <td class="price">${EUR.format(coin.current_price)}</td>
    <td><span class="change ${changeClass}">${arrow} ${Math.abs(change).toFixed(2)}%</span></td>
    <td class="market-cap">${EUR_COMPACT.format(coin.market_cap)}</td>
  `;
  return tr;
}

async function loadCryptos() {
  const status = document.getElementById("status");
  const table  = document.getElementById("crypto-table");

  try {
    const response = await fetch("/api/top-cryptos");
    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.error || `Error ${response.status}`);
    }
    allCoins = await response.json();

    renderTable();
    updateSortArrows();

    status.classList.add("hidden");
    table.classList.remove("hidden");
  } catch (error) {
    status.textContent = `No se pudieron cargar los datos: ${error.message}`;
    status.classList.add("error");
  }
}

/* â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
   Single-coin chart
â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• */
let priceChart    = null;
let currentCoinId = null;
let currentDays   = 7;
let currentCoinMeta = null;   // { id, name, symbol, image } of the coin shown in the panel

const panel         = document.getElementById("chart-panel");
const chartCanvas   = document.getElementById("price-chart");
const chartLoader   = document.getElementById("chart-loader");
const chartError    = document.getElementById("chart-error");
const chartCoinName   = document.getElementById("chart-coin-name");
const chartCoinSymbol = document.getElementById("chart-coin-symbol");
const chartCoinIcon   = document.getElementById("chart-coin-icon");
const chartAddCompare = document.getElementById("chart-add-compare");

function showChartLoader() {
  chartLoader.classList.remove("hidden");
  chartError.classList.add("hidden");
  chartCanvas.classList.add("hidden");
}
function showChartError(msg) {
  chartLoader.classList.add("hidden");
  chartError.textContent = msg;
  chartError.classList.remove("hidden");
  chartCanvas.classList.add("hidden");
}
function showChartCanvas() {
  chartLoader.classList.add("hidden");
  chartError.classList.add("hidden");
  chartCanvas.classList.remove("hidden");
}

function destroyChart() {
  if (priceChart) { priceChart.destroy(); priceChart = null; }
}

function closeSinglePanel() {
  panel.classList.add("hidden");
  document.querySelectorAll("tbody tr.active-row").forEach((r) => r.classList.remove("active-row"));
  currentCoinId   = null;
  currentCoinMeta = null;
  destroyChart();
}

function labelsFromPrices(prices, days) {
  return prices.map(([ts]) => {
    const d = new Date(ts);
    return days <= 7
      ? d.toLocaleDateString("es-ES", { weekday: "short", day: "numeric" })
      : d.toLocaleDateString("es-ES", { day: "numeric", month: "short" });
  });
}

async function loadChart(coinId, days) {
  showChartLoader();
  try {
    const res = await fetch(`/api/chart/${encodeURIComponent(coinId)}?days=${days}`);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error || `Error ${res.status}`);
    }
    const data = await res.json();
    renderSingleChart(data.prices, days);
    showChartCanvas();
  } catch (err) {
    showChartError(`No se pudo cargar el grÃ¡fico: ${err.message}`);
  }
}

function renderSingleChart(prices, days) {
  const labels   = labelsFromPrices(prices, days);
  const values   = prices.map(([, p]) => p);
  const accent   = "#7c6af7";
  const accentBg = "rgba(124, 106, 247, 0.15)";

  if (priceChart) {
    priceChart.data.labels = labels;
    priceChart.data.datasets[0].data = values;
    priceChart.update();
    return;
  }

  priceChart = new Chart(chartCanvas, {
    type: "line",
    data: {
      labels,
      datasets: [{
        label: "Precio (â‚¬)",
        data: values,
        borderColor: accent,
        backgroundColor: accentBg,
        borderWidth: 2,
        fill: true,
        tension: 0.35,
        pointRadius: 0,
        pointHitRadius: 12,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#1a1d27",
          borderColor: "#2a2d3e",
          borderWidth: 1,
          titleColor: "#8892a4",
          bodyColor: "#e2e8f0",
          callbacks: { label: (ctx) => ` ${EUR.format(ctx.parsed.y)}` },
        },
      },
      scales: {
        x: {
          ticks: { color: "#8892a4", maxTicksLimit: 8, font: { size: 11 } },
          grid: { color: "rgba(255,255,255,0.04)" },
          border: { display: false },
        },
        y: {
          ticks: { color: "#8892a4", font: { size: 11 }, callback: (v) => EUR_COMPACT.format(v) },
          grid: { color: "rgba(255,255,255,0.06)" },
          border: { display: false },
        },
      },
    },
  });
}

function setActiveRow(row) {
  document.querySelectorAll("tbody tr.active-row").forEach((r) => r.classList.remove("active-row"));
  row.classList.add("active-row");
}

function setActiveDay(days) {
  panel.querySelectorAll(".day-btn").forEach((btn) =>
    btn.classList.toggle("active", Number(btn.dataset.days) === days)
  );
}

function openChartForCoin(coinId, coinName, coinSymbol, coinImage) {
  closeComparePanel();

  chartCoinName.textContent   = coinName;
  chartCoinSymbol.textContent = coinSymbol.toUpperCase();
  chartCoinIcon.src = coinImage;
  chartCoinIcon.alt = coinName;

  if (currentCoinId !== coinId) destroyChart();

  currentCoinId   = coinId;
  currentCoinMeta = { id: coinId, name: coinName, symbol: coinSymbol, image: coinImage };
  currentDays     = 7;
  setActiveDay(7);
  syncAddCompareButton();

  panel.classList.remove("hidden");
  panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
  loadChart(coinId, currentDays);
}

async function onRowClick(row) {
  const coinId = row.dataset.coinId;

  if (currentCoinId === coinId && !panel.classList.contains("hidden")) {
    closeSinglePanel();
    return;
  }

  setActiveRow(row);
  openChartForCoin(coinId, row.dataset.coinName, row.dataset.coinSymbol, row.dataset.coinImage);
}

panel.querySelectorAll(".day-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const days = Number(btn.dataset.days);
    if (days === currentDays || !currentCoinId) return;
    currentDays = days;
    setActiveDay(days);
    destroyChart();
    await loadChart(currentCoinId, days);
  });
});

document.getElementById("chart-close").addEventListener("click", closeSinglePanel);

// â”€â”€ Add-to-comparator button in single-coin panel â”€â”€
function syncAddCompareButton() {
  if (!currentCoinMeta) return;
  const inCompare = compareCoins.has(currentCoinMeta.id);
  const full      = !inCompare && compareCoins.size >= 3;
  chartAddCompare.textContent = inCompare ? "âœ“ En comparador" : "+ Comparar";
  chartAddCompare.classList.toggle("in-compare", inCompare);
  chartAddCompare.disabled = full;
  chartAddCompare.title    = full ? "MÃ¡ximo 3 criptos en el comparador" : "";
}

chartAddCompare.addEventListener("click", () => {
  if (!currentCoinMeta) return;
  const { id } = currentCoinMeta;

  if (compareCoins.has(id)) {
    // Remove from compare
    compareCoins.delete(id);
    // Uncheck table row checkbox if it exists
    const row = document.querySelector(`tr[data-coin-id="${CSS.escape(id)}"]`);
    if (row) {
      const cb = row.querySelector(".compare-checkbox");
      if (cb) cb.checked = false;
    }
  } else {
    if (compareCoins.size >= 3) return;
    compareCoins.set(id, { ...currentCoinMeta });
    // Sync table row checkbox if it exists
    const row = document.querySelector(`tr[data-coin-id="${CSS.escape(id)}"]`);
    if (row) {
      const cb = row.querySelector(".compare-checkbox");
      if (cb) cb.checked = true;
    }
  }

  updateCompareBar();
});

/* â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
   Compare chart
â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• */
const COMPARE_COLORS = [
  { border: "#7c6af7", bg: "rgba(124, 106, 247, 0.12)" },
  { border: "#f59e0b", bg: "rgba(245, 158, 11,  0.12)" },
  { border: "#22c55e", bg: "rgba(34,  197, 94,  0.12)" },
];

let compareChart = null;
let compareDays  = 30;
const compareCoins = new Map();   // id â†’ { id, name, symbol, image }

const comparePanel  = document.getElementById("compare-panel");
const compareCanvas = document.getElementById("compare-chart");
const compareLoader = document.getElementById("compare-loader");
const compareError  = document.getElementById("compare-error");
const compareBar    = document.getElementById("compare-bar");
const compareChips  = document.getElementById("compare-chips");
const compareBtn    = document.getElementById("compare-btn");
const compareHint   = document.getElementById("compare-hint");

function destroyCompareChart() {
  if (compareChart) { compareChart.destroy(); compareChart = null; }
}

function closeComparePanel() {
  comparePanel.classList.add("hidden");
  destroyCompareChart();
}

function setActiveCmpDay(days) {
  comparePanel.querySelectorAll(".cmp-day-btn").forEach((btn) =>
    btn.classList.toggle("active", Number(btn.dataset.days) === days)
  );
}

function onCheckboxChange(checkbox, row) {
  const coinId = row.dataset.coinId;

  if (checkbox.checked) {
    if (compareCoins.size >= 3) { checkbox.checked = false; return; }
    compareCoins.set(coinId, {
      id:     coinId,
      name:   row.dataset.coinName,
      symbol: row.dataset.coinSymbol,
      image:  row.dataset.coinImage,
    });
  } else {
    compareCoins.delete(coinId);
  }
  updateCompareBar();
}

function removeFromCompare(coinId) {
  compareCoins.delete(coinId);
  const row = document.querySelector(`tr[data-coin-id="${CSS.escape(coinId)}"]`);
  if (row) {
    const cb = row.querySelector(".compare-checkbox");
    if (cb) cb.checked = false;
  }
  updateCompareBar();
  if (!comparePanel.classList.contains("hidden")) {
    if (compareCoins.size < 2) closeComparePanel();
    else loadCompareChart();
  }
}

function updateCompareBar() {
  const count = compareCoins.size;

  if (count === 0) {
    compareBar.classList.add("hidden");
    document.body.classList.remove("compare-bar-open");
    return;
  }

  compareBar.classList.remove("hidden");
  document.body.classList.add("compare-bar-open");

  compareChips.innerHTML = "";
  compareCoins.forEach((coin) => {
    const chip = document.createElement("div");
    chip.className = "compare-chip";

    const img = document.createElement("img");
    img.src = coin.image;
    img.alt = coin.name;

    const label = document.createElement("span");
    label.textContent = coin.name;

    const removeBtn = document.createElement("button");
    removeBtn.className = "compare-chip-remove";
    removeBtn.setAttribute("aria-label", `Quitar ${coin.name}`);
    removeBtn.textContent = "âœ•";
    removeBtn.addEventListener("click", () => removeFromCompare(coin.id));

    chip.appendChild(img);
    chip.appendChild(label);
    chip.appendChild(removeBtn);
    compareChips.appendChild(chip);
  });

  if (count === 1) {
    compareHint.textContent = "Selecciona 1 o 2 criptos mÃ¡s";
    compareBtn.disabled = true;
  } else {
    compareHint.textContent = `${count} criptos seleccionadas`;
    compareBtn.disabled = false;
  }

  // Keep the chart-panel button in sync
  syncAddCompareButton();
}

function normalizePrices(prices) {
  const base = prices[0][1];
  return prices.map(([, p]) => parseFloat((((p - base) / base) * 100).toFixed(4)));
}

async function loadCompareChart() {
  compareLoader.classList.remove("hidden");
  compareError.classList.add("hidden");
  compareCanvas.classList.add("hidden");
  destroyCompareChart();

  const coins = [...compareCoins.values()];
  try {
    const results = await Promise.all(
      coins.map(async (coin) => {
        const res = await fetch(`/api/chart/${encodeURIComponent(coin.id)}?days=${compareDays}`);
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.error || `Error al cargar ${coin.name}`);
        }
        const data = await res.json();
        return { coin, prices: data.prices };
      })
    );

    renderCompareChart(results);
    compareLoader.classList.add("hidden");
    compareCanvas.classList.remove("hidden");
  } catch (err) {
    compareLoader.classList.add("hidden");
    compareError.textContent = `Error al cargar los datos: ${err.message}`;
    compareError.classList.remove("hidden");
  }
}

function renderCompareChart(results) {
  const labels = labelsFromPrices(results[0].prices, compareDays);

  const datasets = results.map(({ coin, prices }, i) => {
    const color = COMPARE_COLORS[i % COMPARE_COLORS.length];
    return {
      label: coin.name,
      data: normalizePrices(prices),
      borderColor: color.border,
      backgroundColor: color.bg,
      borderWidth: 2,
      fill: true,
      tension: 0.35,
      pointRadius: 0,
      pointHitRadius: 12,
    };
  });

  compareChart = new Chart(compareCanvas, {
    type: "line",
    data: { labels, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: {
          display: true,
          labels: { color: "#e2e8f0", usePointStyle: true, font: { size: 12 }, padding: 20 },
        },
        tooltip: {
          backgroundColor: "#1a1d27",
          borderColor: "#2a2d3e",
          borderWidth: 1,
          titleColor: "#8892a4",
          bodyColor: "#e2e8f0",
          callbacks: {
            label: (ctx) => {
              const sign = ctx.parsed.y >= 0 ? "+" : "";
              return ` ${ctx.dataset.label}: ${sign}${ctx.parsed.y.toFixed(2)}%`;
            },
          },
        },
      },
      scales: {
        x: {
          ticks: { color: "#8892a4", maxTicksLimit: 8, font: { size: 11 } },
          grid: { color: "rgba(255,255,255,0.04)" },
          border: { display: false },
        },
        y: {
          ticks: {
            color: "#8892a4",
            font: { size: 11 },
            callback: (v) => `${v >= 0 ? "+" : ""}${v.toFixed(1)}%`,
          },
          grid: { color: "rgba(255,255,255,0.06)" },
          border: { display: false },
        },
      },
    },
  });
}

compareBtn.addEventListener("click", async () => {
  closeSinglePanel();
  compareDays = 30;
  setActiveCmpDay(30);
  comparePanel.classList.remove("hidden");
  comparePanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
  await loadCompareChart();
});

comparePanel.querySelectorAll(".cmp-day-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const days = Number(btn.dataset.days);
    if (days === compareDays) return;
    compareDays = days;
    setActiveCmpDay(days);
    await loadCompareChart();
  });
});

document.getElementById("compare-panel-close").addEventListener("click", closeComparePanel);

document.getElementById("compare-clear").addEventListener("click", () => {
  compareCoins.clear();
  document.querySelectorAll(".compare-checkbox").forEach((cb) => (cb.checked = false));
  updateCompareBar();
  closeComparePanel();
});

/* â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
   Search
â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• */
const searchInput    = document.getElementById("search-input");
const searchDropdown = document.getElementById("search-dropdown");
const searchClear    = document.getElementById("search-clear");

let searchTimer = null;

searchInput.addEventListener("input", () => {
  const q = searchInput.value.trim();
  searchClear.classList.toggle("hidden", !q);
  clearTimeout(searchTimer);
  if (q.length < 3) { hideDropdown(); return; }
  searchTimer = setTimeout(() => fetchSearch(q), 500);
});

searchInput.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { hideDropdown(); searchInput.blur(); }
});

searchClear.addEventListener("click", () => {
  searchInput.value = "";
  searchClear.classList.add("hidden");
  hideDropdown();
  searchInput.focus();
});

document.addEventListener("click", (e) => {
  if (!e.target.closest(".search-bar-wrapper")) hideDropdown();
});

async function fetchSearch(q) {
  try {
    const res = await fetch(`/api/search?query=${encodeURIComponent(q)}`);
    const data = await res.json();
    if (!res.ok) {
      renderDropdownError(data.error || "Error al buscar. IntÃ©ntalo de nuevo.");
      return;
    }
    renderDropdown(data.coins || []);
  } catch {
    renderDropdownError("No se pudo conectar con el servidor.");
  }
}

function renderDropdownError(msg) {
  searchDropdown.innerHTML = "";
  const li = document.createElement("li");
  li.className = "search-no-results search-error";
  li.textContent = msg;
  searchDropdown.appendChild(li);
  searchDropdown.classList.remove("hidden");
}

function renderDropdown(coins) {
  searchDropdown.innerHTML = "";

  if (!coins.length) {
    const li = document.createElement("li");
    li.className = "search-no-results";
    li.textContent = "No se encontraron resultados";
    searchDropdown.appendChild(li);
    searchDropdown.classList.remove("hidden");
    return;
  }

  coins.forEach((coin) => {
    const li = document.createElement("li");
    li.setAttribute("role", "option");

    const img = document.createElement("img");
    img.className = "search-thumb";
    img.src = coin.thumb || "";
    img.alt = coin.name;

    const name = document.createElement("span");
    name.className = "search-result-name";
    name.textContent = coin.name;

    const symbol = document.createElement("span");
    symbol.className = "search-result-symbol";
    symbol.textContent = coin.symbol.toUpperCase();

    li.appendChild(img);
    li.appendChild(name);

    if (coin.market_cap_rank) {
      const rank = document.createElement("span");
      rank.className = "search-result-rank";
      rank.textContent = `#${coin.market_cap_rank}`;
      li.appendChild(rank);
    }

    li.appendChild(symbol);

    li.addEventListener("click", () => {
      hideDropdown();
      searchInput.value = "";
      searchClear.classList.add("hidden");
      openChartForCoin(coin.id, coin.name, coin.symbol, coin.thumb || "");
    });

    searchDropdown.appendChild(li);
  });

  searchDropdown.classList.remove("hidden");
}

function hideDropdown() {
  searchDropdown.classList.add("hidden");
  searchDropdown.innerHTML = "";
}


/* â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
   Boot
â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â• */
document.addEventListener("DOMContentLoaded", loadCryptos);


