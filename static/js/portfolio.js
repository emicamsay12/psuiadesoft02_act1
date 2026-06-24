/* ================================================
   portfolio.js  —  GeckoTools Portfolio Page
   Transactions stored server-side via REST API.
================================================ */

/* ── Formatters ── */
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

/* ── Theme ── */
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

applyTheme(localStorage.getItem(THEME_KEY) || "dark");

/* ── Constants ── */
const DONUT_COLORS = [
  "#7c6af7","#f59e0b","#22c55e","#ef4444",
  "#06b6d4","#ec4899","#8b5cf6","#f97316",
  "#a3e635","#fb923c",
];

/* ── State ── */
let allTransactions   = [];   // raw rows from server
let portfolioDonut    = null;
let selectedCoin      = null; // { id, name, symbol, image }
let pfSearchTimer     = null;
let historialCoinId   = null;
let historialPriceMap = {};   // coinId -> CoinGecko market data

/* ── DOM refs ── */
const ptInvested       = document.getElementById("pt-invested");
const ptTotal          = document.getElementById("pt-total");
const ptPnl            = document.getElementById("pt-pnl");
const ptPnlPct         = document.getElementById("pt-pnl-pct");
const ptPnlRealized    = document.getElementById("pt-pnl-realized");
const ptPnlUnrealized  = document.getElementById("pt-pnl-unrealized");
const ptPnlUnrealPct   = document.getElementById("pt-pnl-unrealized-pct");
const ptDelta          = document.getElementById("pt-delta");
const ptDeltaPct       = document.getElementById("pt-delta-pct");
const ptCount          = document.getElementById("pt-count");
const portfolioStatus  = document.getElementById("portfolio-status");
const portfolioTable   = document.getElementById("portfolio-table");
const portfolioBody    = document.getElementById("portfolio-body");
const pfSearchInput    = document.getElementById("portfolio-search-input");
const pfDropdown       = document.getElementById("portfolio-search-dropdown");
const pfSelected       = document.getElementById("portfolio-selected");
const pfSelIcon        = document.getElementById("ps-icon");
const pfSelName        = document.getElementById("ps-name");
const pfSelSymbol      = document.getElementById("ps-symbol");
const pfSelClear       = document.getElementById("ps-clear");
const pfTxType         = document.getElementById("portfolio-tx-type");
const pfAmount         = document.getElementById("portfolio-amount");
const pfPrice          = document.getElementById("portfolio-price");
const pfDate           = document.getElementById("portfolio-date");
const pfAddBtn         = document.getElementById("portfolio-add-btn");
const pfAddError       = document.getElementById("portfolio-add-error");
const pfSearchCont     = document.getElementById("pf-search-container");
const historialModal   = document.getElementById("historial-modal");
const modalCoinIcon    = document.getElementById("modal-coin-icon");
const modalCoinName    = document.getElementById("modal-coin-name");
const modalBody        = document.getElementById("modal-body");
const modalTotalAmount = document.getElementById("modal-total-amount");
const modalAvgPrice    = document.getElementById("modal-avg-price");
const modalTotalCost   = document.getElementById("modal-total-cost");
const modalCurrentVal  = document.getElementById("modal-current-val");
const modalClose       = document.getElementById("modal-close");
// Historial section
const historialSection   = document.getElementById("historial-section");
const historialToggleBtn = document.getElementById("historial-toggle-btn");
const historialBody2     = document.getElementById("historial-body");
const historialEmpty     = document.getElementById("historial-empty");
const histFilterCoin     = document.getElementById("hist-filter-coin");
const histFilterType     = document.getElementById("hist-filter-type");
const histSumBuy         = document.getElementById("hist-sum-buy");
const histSumSell        = document.getElementById("hist-sum-sell");
const histSumPnl         = document.getElementById("hist-sum-pnl");

/* Set date default to today */
pfDate.value = new Date().toISOString().split("T")[0];

/* ── API helpers ── */
async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Error ${res.status}`);
  return data;
}

/* ── Portfolio search ── */
pfSearchInput.addEventListener("input", () => {
  const q = pfSearchInput.value.trim();
  clearTimeout(pfSearchTimer);
  if (q.length < 3) { hidePfDropdown(); return; }
  pfSearchTimer = setTimeout(() => fetchPfSearch(q), 500);
});

pfSearchInput.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { hidePfDropdown(); pfSearchInput.blur(); }
});

document.addEventListener("click", (e) => {
  if (!e.target.closest(".portfolio-search-wrapper")) hidePfDropdown();
});

async function fetchPfSearch(q) {
  try {
    const data = await apiFetch(`/api/search?query=${encodeURIComponent(q)}`);
    renderPfDropdown(data.coins || []);
  } catch { hidePfDropdown(); }
}

function renderPfDropdown(coins) {
  pfDropdown.innerHTML = "";
  if (!coins.length) {
    const li = document.createElement("li");
    li.className   = "search-no-results";
    li.textContent = "No se encontraron resultados";
    pfDropdown.appendChild(li);
    pfDropdown.classList.remove("hidden");
    return;
  }
  coins.forEach((coin) => {
    const li     = document.createElement("li");
    li.setAttribute("role", "option");
    const img    = document.createElement("img");
    img.className = "search-thumb"; img.src = coin.thumb || ""; img.alt = coin.name;
    const name   = document.createElement("span");
    name.className = "search-result-name"; name.textContent = coin.name;
    const symbol = document.createElement("span");
    symbol.className = "search-result-symbol"; symbol.textContent = coin.symbol.toUpperCase();
    li.appendChild(img); li.appendChild(name);
    if (coin.market_cap_rank) {
      const rank = document.createElement("span");
      rank.className = "search-result-rank";
      rank.textContent = `#${coin.market_cap_rank}`;
      li.appendChild(rank);
    }
    li.appendChild(symbol);
    li.addEventListener("click", () => selectPfCoin({
      id: coin.id, name: coin.name, symbol: coin.symbol, image: coin.thumb || "",
    }));
    pfDropdown.appendChild(li);
  });
  pfDropdown.classList.remove("hidden");
}

function hidePfDropdown() {
  pfDropdown.classList.add("hidden");
  pfDropdown.innerHTML = "";
}

function selectPfCoin(coin) {
  selectedCoin            = coin;
  pfSelIcon.src           = coin.image;
  pfSelIcon.alt           = coin.name;
  pfSelIcon.style.display = "";
  pfSelName.textContent   = coin.name;
  pfSelSymbol.textContent = coin.symbol.toUpperCase();
  pfSearchInput.value     = "";
  hidePfDropdown();
  pfSelected.classList.remove("hidden");
  pfSearchCont.classList.add("hidden");
  pfAmount.focus();
  updatePfAddBtn();
}

function clearPfSelection() {
  selectedCoin = null;
  pfSelIcon.src           = "";
  pfSelIcon.style.display = "none";
  pfSelected.classList.add("hidden");
  pfSearchCont.classList.remove("hidden");
  pfSearchInput.value = "";
  pfAmount.value      = "";
  pfPrice.value       = "";
  updatePfAddBtn();
  hidePfAddError();
}

pfSelClear.addEventListener("click", clearPfSelection);
pfAmount.addEventListener("input", updatePfAddBtn);
pfPrice.addEventListener("input", updatePfAddBtn);
pfTxType.addEventListener("change", updatePfAddBtn);

function updatePfAddBtn() {
  pfAddBtn.disabled = !(
    selectedCoin &&
    parseFloat(pfAmount.value) > 0 &&
    parseFloat(pfPrice.value)  > 0
  );
}

function showPfAddError(msg) {
  pfAddError.textContent = msg;
  pfAddError.classList.remove("hidden");
}

function hidePfAddError() {
  pfAddError.classList.add("hidden");
  pfAddError.textContent = "";
}

pfAddBtn.addEventListener("click", async () => {
  if (!selectedCoin) return;
  const type   = pfTxType.value;
  const amount = parseFloat(pfAmount.value);
  const price  = parseFloat(pfPrice.value);
  const date   = pfDate.value || new Date().toISOString().split("T")[0];

  if (!amount || amount <= 0) { showPfAddError("Introduce una cantidad v\u00e1lida mayor que 0."); return; }
  if (!price  || price  <= 0) { showPfAddError("Introduce un precio v\u00e1lido mayor que 0."); return; }

  hidePfAddError();
  pfAddBtn.disabled = true;
  pfAddBtn.textContent = "Guardando...";

  try {
    await apiFetch("/api/portfolio/transactions", {
      method: "POST",
      body: JSON.stringify({
        coin_id    : selectedCoin.id,
        coin_name  : selectedCoin.name,
        coin_symbol: selectedCoin.symbol,
        coin_image : selectedCoin.image,
        type, amount, price, date,
      }),
    });
    // Keep the selected coin so the user can register another transaction immediately.
    // Only clear amount and price fields.
    pfAmount.value = "";
    pfPrice.value  = "";
    pfDate.value   = new Date().toISOString().split("T")[0];
    hidePfAddError();
    updatePfAddBtn();
    await loadPortfolio();
  } catch (err) {
    showPfAddError(err.message);
  } finally {
    pfAddBtn.textContent = "Registrar";
    updatePfAddBtn();
  }
});

/* ── Calculations ── */
// Uses running average cost method: tracks cost basis as buys/sells happen
// so that realized P&L = (sell_price - avg_cost_at_sell) * sell_amount
function calcCoinStats(transactions, currentPrice) {
  // Sort chronologically so avg cost is computed in correct order
  const sorted = [...transactions].sort((a, b) =>
    a.date.localeCompare(b.date) || a.id - b.id
  );

  let holdingAmount = 0;
  let holdingCost   = 0; // total cost basis of current holdings
  let realizedPnl   = 0;
  let totalBuyAmount = 0;
  let totalBuyCost   = 0;

  sorted.forEach((tx) => {
    if (tx.type === "buy") {
      holdingAmount  += tx.amount;
      holdingCost    += tx.amount * tx.price;
      totalBuyAmount += tx.amount;
      totalBuyCost   += tx.amount * tx.price;
    } else {
      // sell: realize gain/loss at current avg cost
      const avgCost  = holdingAmount > 0 ? holdingCost / holdingAmount : 0;
      realizedPnl   += (tx.price - avgCost) * tx.amount;
      holdingCost   -= avgCost * tx.amount;
      holdingAmount -= tx.amount;
      // guard against floating-point drift below zero
      if (holdingAmount < 1e-12) { holdingAmount = 0; holdingCost = 0; }
    }
  });

  const totalAmount     = holdingAmount;
  const currentValue    = totalAmount * currentPrice;
  const unrealizedPnl   = holdingAmount > 0 ? currentValue - holdingCost : 0;
  const totalPnl        = realizedPnl + unrealizedPnl;
  // avgHoldingPrice: current cost basis per unit (useful for open positions)
  const avgHoldingPrice = holdingAmount > 0 ? holdingCost / holdingAmount : 0;
  // avgBuyPrice: historical average across ALL buys (for display)
  const avgBuyPrice     = totalBuyAmount > 0 ? totalBuyCost / totalBuyAmount : 0;
  const unrealizedPct   = holdingCost > 0 ? (unrealizedPnl / holdingCost) * 100 : 0;

  return {
    totalAmount, holdingCost, realizedPnl, unrealizedPnl, totalPnl,
    avgBuyPrice, avgHoldingPrice, currentValue, unrealizedPct,
    // aliases kept for compatibility
    netInvested: holdingCost,
    pnl: totalPnl,
    pnlPct: unrealizedPct,
  };
}

/* ── Load & render ── */
async function loadPortfolio() {
  portfolioStatus.textContent = "Cargando portfolio...";
  portfolioStatus.classList.remove("hidden", "error");
  portfolioTable.classList.add("hidden");

  try {
    allTransactions = await apiFetch("/api/portfolio/transactions");
  } catch (err) {
    portfolioStatus.textContent = `Error al cargar transacciones: ${err.message}`;
    portfolioStatus.classList.add("error");
    return;
  }

  if (!allTransactions.length) {
    renderPortfolioEmpty();
    updateHistorialFilters();
    renderHistorial();
    return;
  }

  // Collect unique coin IDs to fetch live prices
  const coinIds = [...new Set(allTransactions.map((t) => t.coin_id))];

  portfolioStatus.textContent = "Actualizando precios...";
  try {
    const coins = await apiFetch(`/api/prices?ids=${encodeURIComponent(coinIds.join(","))}`);
    historialPriceMap = {};
    coins.forEach((c) => (historialPriceMap[c.id] = c));
    renderPortfolio(coins);
    updateHistorialFilters();
    renderHistorial();
  } catch (err) {
    portfolioStatus.textContent = `Error al cargar precios: ${err.message}`;
    portfolioStatus.classList.add("error");
  }
}

function groupByCoin(transactions) {
  const map = new Map();
  transactions.forEach((tx) => {
    if (!map.has(tx.coin_id)) {
      map.set(tx.coin_id, {
        coin_id    : tx.coin_id,
        coin_name  : tx.coin_name,
        coin_symbol: tx.coin_symbol,
        coin_image : tx.coin_image,
        transactions: [],
      });
    }
    map.get(tx.coin_id).transactions.push(tx);
  });
  return [...map.values()];
}

function renderPortfolioEmpty() {
  portfolioStatus.textContent = "Tu portfolio est\u00e1 vac\u00edo. Registra tu primera transacci\u00f3n arriba.";
  portfolioStatus.classList.remove("hidden", "error");
  portfolioTable.classList.add("hidden");
  ptInvested.textContent        = EUR.format(0);
  ptTotal.textContent           = EUR.format(0);
  ptPnl.textContent             = "\u2014"; ptPnl.className = "stat-value";
  ptPnlPct.textContent          = "\u2014"; ptPnlPct.className = "stat-badge";
  ptPnlRealized.textContent     = "\u2014"; ptPnlRealized.className = "stat-value";
  ptPnlUnrealized.textContent   = "\u2014"; ptPnlUnrealized.className = "stat-value";
  ptPnlUnrealPct.textContent    = "\u2014"; ptPnlUnrealPct.className = "stat-badge";
  ptDelta.textContent           = "\u2014"; ptDelta.className = "stat-value";
  ptDeltaPct.textContent        = "\u2014"; ptDeltaPct.className = "stat-badge";
  ptCount.textContent           = "0";
  destroyDonut();
  document.getElementById("portfolio-donut-empty").style.display = "flex";
}

function destroyDonut() {
  if (portfolioDonut) { portfolioDonut.destroy(); portfolioDonut = null; }
}

function renderPortfolio(coinsFromApi) {
  const priceMap = {};
  coinsFromApi.forEach((c) => (priceMap[c.id] = c));

  const groups = groupByCoin(allTransactions);
  let totalRealizedPnl   = 0;
  let totalUnrealizedPnl = 0;
  let totalHoldingCost   = 0;
  let totalCurrentValue  = 0;
  let total24hDelta      = 0;

  // Compute stats for every group — always accumulate realized PnL even for fully-sold coins
  const allRows = groups.map((g) => {
    const coin = priceMap[g.coin_id];
    if (!coin) return null;
    const cp     = coin.current_price;
    const pct24h = coin.price_change_percentage_24h ?? 0;
    const stats  = calcCoinStats(g.transactions, cp);
    totalRealizedPnl += stats.realizedPnl;
    if (stats.totalAmount > 0) {
      const value24hAgo   = stats.currentValue / (1 + pct24h / 100);
      const delta24h      = stats.currentValue - value24hAgo;
      totalUnrealizedPnl += stats.unrealizedPnl;
      totalHoldingCost   += stats.holdingCost;
      totalCurrentValue  += stats.currentValue;
      total24hDelta      += delta24h;
    }
    return { ...g, currentPrice: cp, pct24h, ...stats };
  }).filter(Boolean);

  // Active rows (shown in table and donut)
  const rows = allRows
    .filter((r) => r.totalAmount > 0)
    .map((r) => ({
      ...r,
      delta24h: r.currentValue - r.currentValue / (1 + r.pct24h / 100),
    }));

  // No transactions could be priced at all
  if (!allRows.length) {
    renderPortfolioEmpty();
    return;
  }

  /* ── Summary ── */
  const totalPnl      = totalRealizedPnl + totalUnrealizedPnl;
  const isPnlUp       = totalPnl          >= 0;
  const isRealUp      = totalRealizedPnl  >= 0;
  const isUnrealUp    = totalUnrealizedPnl >= 0;
  const isUp24h       = total24hDelta     >= 0;
  const yesterday     = totalCurrentValue - total24hDelta;
  const pct24h        = yesterday > 0 ? (total24hDelta / yesterday) * 100 : 0;
  const unrealizedPct = totalHoldingCost > 0 ? (totalUnrealizedPnl / totalHoldingCost) * 100 : 0;
  const totalPnlPct   = totalHoldingCost > 0 ? (totalPnl / totalHoldingCost) * 100 : 0;

  ptInvested.textContent = EUR.format(totalHoldingCost);
  ptTotal.textContent    = EUR.format(totalCurrentValue);
  ptCount.textContent    = rows.length;

  ptPnlRealized.textContent = `${isRealUp ? "+" : ""}${EUR.format(totalRealizedPnl)}`;
  ptPnlRealized.className   = "stat-value " + (isRealUp ? "up" : "down");

  ptPnlUnrealized.textContent = `${isUnrealUp ? "+" : ""}${EUR.format(totalUnrealizedPnl)}`;
  ptPnlUnrealized.className   = "stat-value " + (isUnrealUp ? "up" : "down");
  ptPnlUnrealPct.textContent  = totalHoldingCost > 0
    ? `${isUnrealUp ? "+" : ""}${unrealizedPct.toFixed(2)}%` : "\u2014";
  ptPnlUnrealPct.className    = "stat-badge " + (isUnrealUp ? "up" : "down");

  ptPnl.textContent    = `${isPnlUp ? "+" : ""}${EUR.format(totalPnl)}`;
  ptPnl.className      = "stat-value " + (isPnlUp ? "up" : "down");
  ptPnlPct.textContent = totalHoldingCost > 0
    ? `${isPnlUp ? "+" : ""}${totalPnlPct.toFixed(2)}%` : "\u2014";
  ptPnlPct.className   = "stat-badge " + (isPnlUp ? "up" : "down");

  ptDelta.textContent    = `${isUp24h ? "+" : ""}${EUR.format(total24hDelta)}`;
  ptDelta.className      = "stat-value " + (isUp24h ? "up" : "down");
  ptDeltaPct.textContent = `${isUp24h ? "+" : ""}${pct24h.toFixed(2)}%`;
  ptDeltaPct.className   = "stat-badge " + (isUp24h ? "up" : "down");

  /* ── Donut ── */
  document.getElementById("portfolio-donut-empty").style.display = "none";
  const donutRows = rows.filter((r) => r.currentValue > 0);
  if (donutRows.length) {
    renderDonut(donutRows.map((r) => ({ name: r.coin_name, value: r.currentValue })));
  } else {
    document.getElementById("portfolio-donut-empty").style.display = "flex";
    destroyDonut();
  }

  /* ── Table rows ── */
  portfolioBody.innerHTML = "";

  if (!rows.length) {
    portfolioStatus.textContent = "No tienes posiciones abiertas. El historial de operaciones se conserva.";
    portfolioStatus.classList.remove("hidden", "error");
    portfolioTable.classList.add("hidden");
    return;
  }

  portfolioStatus.classList.add("hidden");
  portfolioTable.classList.remove("hidden");

  rows.forEach((row) => {
    const pnlUp = row.unrealizedPnl >= 0;
    const d24Up = row.pct24h        >= 0;
    const tr    = document.createElement("tr");

    // Cripto
    const nameTd = makeTd("");
    nameTd.className = "pf-name-cell";
    const imgEl = document.createElement("img");
    imgEl.className = "coin-icon"; imgEl.src = row.coin_image; imgEl.alt = row.coin_name;
    const nameSpan = document.createElement("span");
    nameSpan.className = "coin-name"; nameSpan.textContent = row.coin_name;
    nameTd.appendChild(imgEl); nameTd.appendChild(nameSpan);

    // Cantidad / Precio medio de coste actual
    const qtyTd = makeTd("");
    qtyTd.className = "pf-delta-cell";
    const amtSpan = document.createElement("span");
    amtSpan.className = "price";
    amtSpan.textContent = formatPfAmount(row.totalAmount, row.coin_symbol);
    const avgSpan = document.createElement("span");
    avgSpan.className = "pf-delta-eur";
    avgSpan.style.color = "var(--text-muted)";
    avgSpan.textContent = row.avgHoldingPrice > 0 ? `@ ${EUR.format(row.avgHoldingPrice)}` : "@ \u2014";
    qtyTd.appendChild(amtSpan); qtyTd.appendChild(avgSpan);

    // Precio actual
    const priceTd = makeTd(EUR.format(row.currentPrice));
    priceTd.className = "price";

    // Inversión neta
    const costTd = makeTd(EUR.format(row.netInvested));
    costTd.className = "price";

    // Valor actual
    const valTd = makeTd("");
    valTd.className = "price";
    const boldVal = document.createElement("strong");
    boldVal.textContent = EUR.format(row.currentValue);
    valTd.appendChild(boldVal);

    // P&L No Realizado (posición abierta)
    const pnlTd = makeTd("");
    pnlTd.className = "pf-delta-cell";
    const pnlEur = document.createElement("span");
    pnlEur.className = `change ${pnlUp ? "up" : "down"}`;
    pnlEur.textContent = `${pnlUp ? "+" : ""}${EUR.format(row.unrealizedPnl)}`;
    const pnlPctEl = document.createElement("span");
    pnlPctEl.className = `pf-delta-eur ${pnlUp ? "up" : "down"}`;
    pnlPctEl.textContent = row.holdingCost > 0
      ? `${pnlUp ? "+" : ""}${row.unrealizedPct.toFixed(2)}%`
      : "\u2014";
    pnlTd.appendChild(pnlEur); pnlTd.appendChild(pnlPctEl);

    // Var. 24h
    const d24Td = makeTd("");
    d24Td.className = "pf-delta-cell";
    const d24Badge = document.createElement("span");
    d24Badge.className = `change ${d24Up ? "up" : "down"}`;
    d24Badge.textContent = `${d24Up ? "\u25b2" : "\u25bc"} ${Math.abs(row.pct24h).toFixed(2)}%`;
    const d24Eur = document.createElement("span");
    d24Eur.className = `pf-delta-eur ${d24Up ? "up" : "down"}`;
    d24Eur.textContent = `${d24Up ? "+" : ""}${EUR.format(row.delta24h)}`;
    d24Td.appendChild(d24Badge); d24Td.appendChild(d24Eur);

    // Acciones
    const actTd = makeTd("");
    actTd.className = "pf-actions-cell";
    const histBtn = document.createElement("button");
    histBtn.className = "pf-hist-btn";
    histBtn.title = `Ver historial de ${row.coin_name}`;
    histBtn.setAttribute("aria-label", `Ver historial de ${row.coin_name}`);
    histBtn.textContent = "\u2261";
    histBtn.addEventListener("click", () => openHistorial(row.coin_id));
    actTd.appendChild(histBtn);

    [nameTd, qtyTd, priceTd, costTd, valTd, pnlTd, d24Td, actTd].forEach((td) => tr.appendChild(td));
    portfolioBody.appendChild(tr);
  });

  // Refresh historial if open
  if (!historialModal.classList.contains("hidden") && historialCoinId) {
    openHistorial(historialCoinId);
  }
}

function makeTd(text) {
  const td = document.createElement("td");
  td.textContent = text;
  return td;
}

function formatPfAmount(amount, symbol) {
  if (!amount || amount <= 0) return `0 ${symbol.toUpperCase()}`;
  const opts = amount % 1 === 0
    ? { minimumFractionDigits: 0, maximumFractionDigits: 0 }
    : { minimumFractionDigits: 2, maximumFractionDigits: 8 };
  return `${amount.toLocaleString("es-ES", opts)} ${symbol.toUpperCase()}`;
}

/* ── Historial modal ── */
function openHistorial(coinId) {
  historialCoinId = coinId;
  const coinTxs   = allTransactions.filter((t) => t.coin_id === coinId);
  if (!coinTxs.length) return;

  const first     = coinTxs[0];
  const coin      = historialPriceMap[coinId];
  const cp        = coin ? coin.current_price : 0;
  const stats     = calcCoinStats(coinTxs, cp);

  modalCoinIcon.src = first.coin_image; modalCoinIcon.alt = first.coin_name;
  modalCoinName.textContent    = first.coin_name;
  modalTotalAmount.textContent = formatPfAmount(stats.totalAmount, first.coin_symbol);
  modalAvgPrice.textContent    = stats.avgHoldingPrice > 0
    ? EUR.format(stats.avgHoldingPrice)
    : (stats.avgBuyPrice > 0 ? EUR.format(stats.avgBuyPrice) : "\u2014");
  modalTotalCost.textContent   = `${stats.realizedPnl >= 0 ? "+" : ""}${EUR.format(stats.realizedPnl)}`;
  modalTotalCost.className     = "modal-stat-value " + (stats.realizedPnl >= 0 ? "up" : "down");
  modalCurrentVal.textContent  = cp > 0 ? EUR.format(stats.currentValue) : "\u2014";

  modalBody.innerHTML = "";
  [...coinTxs]
    .sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id)
    .forEach((tx) => {
      const isBuy   = tx.type === "buy";
      const importe = tx.amount * tx.price;
      const tr      = document.createElement("tr");

      const dateTd    = makeTd(tx.date);
      const typeTd    = makeTd(isBuy ? "Compra" : "Venta");
      typeTd.className = isBuy ? "tx-type-buy" : "tx-type-sell";
      const amtTd     = makeTd(formatPfAmount(tx.amount, tx.coin_symbol));
      amtTd.className = "price";
      const priceTd   = makeTd(EUR.format(tx.price));
      priceTd.className = "price";
      const importeTd = makeTd(EUR.format(importe));
      importeTd.className = "price";
      if (!isBuy) importeTd.style.color = "var(--green)";

      [dateTd, typeTd, amtTd, priceTd, importeTd].forEach((td) => tr.appendChild(td));
      modalBody.appendChild(tr);
    });

  historialModal.classList.remove("hidden");
  document.body.style.overflow = "hidden";
}

function closeHistorial() {
  historialModal.classList.add("hidden");
  document.body.style.overflow = "";
  historialCoinId = null;
}

modalClose.addEventListener("click", closeHistorial);
historialModal.addEventListener("click", (e) => {
  if (e.target === historialModal) closeHistorial();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !historialModal.classList.contains("hidden")) closeHistorial();
});

/* ── Donut chart ── */
function renderDonut(rows) {
  const canvas   = document.getElementById("portfolio-donut");
  const labels   = rows.map((r) => r.name);
  const data     = rows.map((r) => r.value);
  const bgColors = DONUT_COLORS.slice(0, rows.length);

  if (portfolioDonut) {
    portfolioDonut.data.labels = labels;
    portfolioDonut.data.datasets[0].data = data;
    portfolioDonut.data.datasets[0].backgroundColor = bgColors;
    portfolioDonut.update();
    return;
  }

  portfolioDonut = new Chart(canvas, {
    type: "doughnut",
    data: {
      labels,
      datasets: [{
        data, backgroundColor: bgColors,
        borderWidth: 2, borderColor: "rgba(0,0,0,0.18)", hoverOffset: 6,
      }],
    },
    options: {
      responsive: true, maintainAspectRatio: true, cutout: "62%",
      plugins: {
        legend: {
          position: "right",
          labels: { color: "#e2e8f0", padding: 14, font: { size: 12 }, usePointStyle: true },
        },
        tooltip: {
          backgroundColor: "#1a1d27", borderColor: "#2a2d3e", borderWidth: 1,
          titleColor: "#8892a4", bodyColor: "#e2e8f0",
          callbacks: {
            label: (ctx) => {
              const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
              const pct   = total > 0 ? ((ctx.parsed / total) * 100).toFixed(1) : "0";
              return ` ${ctx.label}: ${EUR_COMPACT.format(ctx.parsed)} (${pct}%)`;
            },
          },
        },
      },
    },
  });
}

/* ════════════════════════════════════════════
   Transaction History Section
════════════════════════════════════════════ */

let sellPnlMap = new Map(); // txId -> realized pnl for that individual sell

/* Replay chronological tx history per coin to know avg cost at each sell moment */
function computeSellPnlMap() {
  sellPnlMap = new Map();
  const groups = groupByCoin(allTransactions);
  groups.forEach((g) => {
    const sorted = [...g.transactions].sort((a, b) =>
      a.date.localeCompare(b.date) || a.id - b.id
    );
    let holdingAmount = 0, holdingCost = 0;
    sorted.forEach((tx) => {
      if (tx.type === "buy") {
        holdingAmount += tx.amount;
        holdingCost   += tx.amount * tx.price;
      } else {
        const avgCost  = holdingAmount > 0 ? holdingCost / holdingAmount : 0;
        sellPnlMap.set(tx.id, (tx.price - avgCost) * tx.amount);
        holdingCost   -= avgCost * tx.amount;
        holdingAmount -= tx.amount;
        if (holdingAmount < 1e-12) { holdingAmount = 0; holdingCost = 0; }
      }
    });
  });
}

/* Rebuild the coin filter dropdown preserving current selection */
function updateHistorialFilters() {
  const current = histFilterCoin.value;
  const coins = [
    ...new Map(
      allTransactions.map((t) => [t.coin_id, { id: t.coin_id, name: t.coin_name }])
    ).values(),
  ].sort((a, b) => a.name.localeCompare(b.name));

  histFilterCoin.innerHTML = '<option value="">Todas las criptos</option>';
  coins.forEach((c) => {
    const opt = document.createElement("option");
    opt.value = c.id;
    opt.textContent = c.name;
    if (c.id === current) opt.selected = true;
    histFilterCoin.appendChild(opt);
  });
}

function renderHistorial() {
  computeSellPnlMap();

  const coinFilter = histFilterCoin.value;
  const typeFilter = histFilterType.value;

  let filtered = allTransactions;
  if (coinFilter) filtered = filtered.filter((t) => t.coin_id === coinFilter);
  if (typeFilter) filtered = filtered.filter((t) => t.type  === typeFilter);

  // Most recent first
  filtered = [...filtered].sort((a, b) =>
    b.date.localeCompare(a.date) || b.id - a.id
  );

  historialBody2.innerHTML = "";

  if (!filtered.length) {
    historialEmpty.classList.remove("hidden");
    histSumBuy.textContent  = EUR.format(0);
    histSumSell.textContent = EUR.format(0);
    histSumPnl.textContent  = EUR.format(0);
    histSumPnl.className    = "hist-sum-val";
    return;
  }
  historialEmpty.classList.add("hidden");

  let totalBuyCost     = 0;
  let totalSellProceed = 0;
  let totalRealizedPnl = 0;

  filtered.forEach((tx) => {
    const isBuy  = tx.type === "buy";
    const total  = tx.amount * tx.price;
    const pnl    = isBuy ? null : (sellPnlMap.get(tx.id) ?? null);

    if (isBuy)          totalBuyCost      += total;
    else                totalSellProceed  += total;
    if (pnl !== null)   totalRealizedPnl  += pnl;

    const tr = document.createElement("tr");

    // Fecha
    const dateTd = makeTd(tx.date);

    // Tipo
    const typeTd = makeTd(isBuy ? "Compra" : "Venta");
    typeTd.className = isBuy ? "tx-type-buy" : "tx-type-sell";

    // Cripto
    const coinTd = document.createElement("td");
    coinTd.className = "pf-name-cell";
    const img = document.createElement("img");
    img.className = "coin-icon"; img.src = tx.coin_image; img.alt = tx.coin_name;
    const nameEl = document.createElement("span");
    nameEl.className = "coin-name"; nameEl.textContent = tx.coin_name;
    coinTd.appendChild(img); coinTd.appendChild(nameEl);

    // Cantidad
    const amtTd = makeTd(formatPfAmount(tx.amount, tx.coin_symbol));
    amtTd.className = "price";

    // Precio unitario
    const priceTd = makeTd(EUR.format(tx.price));
    priceTd.className = "price";

    // Total operación
    const totalTd = makeTd(EUR.format(total));
    totalTd.className = "price";
    if (!isBuy) totalTd.style.color = "var(--green)";

    // P&L de la venta
    const pnlTd = document.createElement("td");
    pnlTd.className = "price";
    if (!isBuy && pnl !== null) {
      const isUp = pnl >= 0;
      pnlTd.textContent = `${isUp ? "+" : ""}${EUR.format(pnl)}`;
      pnlTd.classList.add(isUp ? "up" : "down");
    } else {
      pnlTd.textContent = "\u2014";
      pnlTd.style.color = "var(--text-muted)";
    }

    [dateTd, typeTd, coinTd, amtTd, priceTd, totalTd, pnlTd].forEach((td) => tr.appendChild(td));
    historialBody2.appendChild(tr);
  });

  // Summary bar
  histSumBuy.textContent  = EUR.format(totalBuyCost);
  histSumBuy.className    = "hist-sum-val";

  histSumSell.textContent = EUR.format(totalSellProceed);
  histSumSell.className   = "hist-sum-val up";

  const pnlUp = totalRealizedPnl >= 0;
  histSumPnl.textContent = `${pnlUp ? "+" : ""}${EUR.format(totalRealizedPnl)}`;
  histSumPnl.className   = `hist-sum-val ${pnlUp ? "up" : "down"}`;
}

/* Toggle historial section */
historialToggleBtn.addEventListener("click", () => {
  const isHidden = historialSection.classList.toggle("hidden");
  historialToggleBtn.textContent = isHidden ? "Ver historial" : "Ocultar historial";
  historialToggleBtn.classList.toggle("active", !isHidden);
  if (!isHidden) {
    historialSection.scrollIntoView({ behavior: "smooth", block: "start" });
  }
});

histFilterCoin.addEventListener("change", renderHistorial);
histFilterType.addEventListener("change", renderHistorial);

/* ── Boot ── */
document.addEventListener("DOMContentLoaded", loadPortfolio);
