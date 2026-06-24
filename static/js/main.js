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

function formatPrice(value) {
  return EUR.format(value);
}

function formatMarketCap(value) {
  return EUR_COMPACT.format(value);
}

function buildRow(coin, index) {
  const change = coin.price_change_percentage_24h ?? 0;
  const isUp = change >= 0;
  const arrow = isUp ? "▲" : "▼";
  const changeClass = isUp ? "up" : "down";

  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td class="rank">${index + 1}</td>
    <td><img class="coin-icon" src="${coin.image}" alt="${coin.name}" loading="lazy" /></td>
    <td class="coin-name">${coin.name}</td>
    <td class="coin-symbol">${coin.symbol}</td>
    <td class="price">${formatPrice(coin.current_price)}</td>
    <td><span class="change ${changeClass}">${arrow} ${Math.abs(change).toFixed(2)}%</span></td>
    <td class="market-cap">${formatMarketCap(coin.market_cap)}</td>
  `;
  return tr;
}

async function loadCryptos() {
  const status = document.getElementById("status");
  const table = document.getElementById("crypto-table");
  const tbody = document.getElementById("crypto-body");

  try {
    const response = await fetch("/api/top-cryptos");
    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.error || `Error ${response.status}`);
    }

    const coins = await response.json();

    tbody.innerHTML = "";
    coins.forEach((coin, i) => tbody.appendChild(buildRow(coin, i)));

    status.classList.add("hidden");
    table.classList.remove("hidden");
  } catch (error) {
    status.textContent = `No se pudieron cargar los datos: ${error.message}`;
    status.classList.add("error");
  }
}

document.addEventListener("DOMContentLoaded", loadCryptos);
