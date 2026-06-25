# GeckoTools 🦎

Dashboard de criptomonedas con portfolio personal, autenticación de usuarios y análisis de P&L en tiempo real. Datos proporcionados por la API pública de CoinGecko.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-lightgrey?logo=flask)
![Tests](https://img.shields.io/badge/tests-153%20passed-brightgreen?logo=pytest)
![License](https://img.shields.io/badge/license-MIT-blue)

---

## Capturas de pantalla

| Mercado | Portfolio |
|--------|-----------|
| ![Mercado](docs/screenshots/market.png) | ![Portfolio](docs/screenshots/portfolio.png) |

| Login | Historial de transacciones |
|-------|---------------------------|
| ![Login](docs/screenshots/login.png) | ![Historial](docs/screenshots/historial.png) |

---

## Tecnologías

| Capa | Tecnología |
|------|-----------|
| Backend | Python 3.10+ · Flask 3.1 |
| Base de datos | SQLite 3 (vía `sqlite3` estándar) |
| Autenticación | Flask-Login 0.6 · Werkzeug (PBKDF2 hashing) |
| Gráficos | Chart.js 4.4 (CDN) |
| Datos de mercado | [CoinGecko API](https://www.coingecko.com/en/api) (pública, sin clave) |
| Frontend | HTML5 · CSS3 (custom properties) · JavaScript ES2020 (vanilla) |
| Testing | pytest · pytest-cov · Selenium 4 · webdriver-manager |

---

## Funcionalidades

### Mercado
- Tabla con las **top 20 criptomonedas** por capitalización: precio, variación 24 h, volumen, cap. de mercado.
- Columnas **ordenables** (ascendente / descendente) con un clic.
- **Buscador** con debounce que consulta CoinGecko en tiempo real.
- **Gráfico de precio histórico** de cualquier cripto (30 días).
- **Comparador** de hasta 2 monedas en el mismo gráfico.
- **Favoritos** persistentes en localStorage.
- Tema **oscuro / claro** con persistencia y sin flash al cargar (anti-FOUC).

### Autenticación
- Registro con validación: nombre de usuario (3–32 chars, alfanumérico), e-mail único, contraseña ≥ 8 chars.
- Login con opción "Recuérdame" (sesión persistente).
- Contraseñas almacenadas con hash seguro (Werkzeug / PBKDF2).
- Rutas de portfolio protegidas con `@login_required`.

### Portfolio
- **Registro de transacciones** buy / sell por cripto con cantidad, precio y fecha.
- Precios actuales consultados a CoinGecko en cada carga.
- **P&L Realizado** calculado con el método de **coste medio deslizante**: al vender, la ganancia se computa contra el coste medio en ese momento exacto.
- **P&L No Realizado** para las posiciones abiertas (precio actual vs. coste medio).
- **P&L Total** = realizado + no realizado.
- Variación de valor en las últimas **24 h** del portfolio completo.
- Gráfico **donut** de distribución del portfolio por valor actual.
- Activos con cantidad = 0 se ocultan automáticamente de la tabla pero su historial se conserva.

### Historial de transacciones
- Vista completa de **todas las operaciones** ordenadas por fecha (más recientes primero).
- Filtros por cripto y por tipo (Compras / Ventas).
- P&L individual por cada operación de venta.
- Barra de resumen: total invertido en compras, total obtenido en ventas, P&L realizado acumulado.

---

## Instalación

### Prerrequisitos
- Python 3.10 o superior
- `pip`
- Google Chrome (sólo necesario para los tests de UI con Selenium)

### Pasos

```bash
# 1. Clonar el repositorio
git clone https://github.com/tu-usuario/geckotools.git
cd geckotools

# 2. Crear y activar el entorno virtual
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

# 3. Instalar dependencias de la aplicación
pip install -r requirements.txt

# 4. Configurar la clave secreta (recomendado en producción)
# Windows PowerShell
$env:GECKOTOOLS_SECRET = "cambia-esto-por-una-clave-segura"

# macOS / Linux
export GECKOTOOLS_SECRET="cambia-esto-por-una-clave-segura"

# Si no se define la variable, la app usa una clave de desarrollo por defecto.

# 5. Ejecutar la aplicación
python app.py
```

La aplicación estará disponible en **http://localhost:5000**.

La base de datos `geckotools.db` se crea automáticamente en el directorio raíz del proyecto al iniciar por primera vez.

---

## Tests

El proyecto cuenta con **153 tests** organizados en tres niveles:

| Suite | Archivo | Tipo | Nº tests | Descripción |
|-------|---------|------|----------|-------------|
| Unitarios + API | `tests/test_api.py` | Unitario | 70 | Rutas Flask con CoinGecko mockeado |
| Integración | `tests/test_integration.py` | Integración | 49 | Flujos completos: registro, login, transacciones, P&L |
| UI (Selenium) | `tests/test_ui.py` | End-to-end | 34 | Navegador headless Chrome real |

### Requisitos para los tests

```bash
pip install -r requirements-test.txt
```

> Los tests de UI requieren **Google Chrome** instalado. El ChromeDriver se descarga automáticamente mediante `webdriver-manager`.

### Ejecutar los tests

**Suite completa (con cobertura):**
```bash
python run_tests.py
```

**Suite completa (sin reporte de cobertura, más rápido):**
```bash
python run_tests.py --no-cov
```

**Solo tests unitarios e integración (sin navegador):**
```bash
python -m pytest tests/test_api.py tests/test_integration.py -v
```

**Solo tests de UI:**
```bash
python -m pytest tests/test_ui.py -v
```

**Un test concreto:**
```bash
python -m pytest tests/test_api.py::TestPortfolioAPI::test_buy_transaction -v
```

**Con reporte de cobertura HTML:**
```bash
python -m pytest tests/test_api.py tests/test_integration.py --cov=app --cov-report=html
# Abre htmlcov/index.html en el navegador
```

---

## Estructura del proyecto

```
geckotools/
├── app.py                      # Backend Flask: rutas, auth, API proxy, BD
├── geckotools.db               # Base de datos SQLite (generada en runtime)
├── requirements.txt            # Dependencias de la aplicación
├── requirements-test.txt       # Dependencias adicionales para tests
├── run_tests.py                # Script auxiliar para ejecutar la suite completa
├── templates/
│   ├── index.html              # Página de mercado
│   ├── portfolio.html          # Página de portfolio (requiere login)
│   ├── login.html              # Inicio de sesión
│   └── register.html           # Registro de usuario
├── static/
│   ├── css/
│   │   └── style.css           # Estilos globales con variables CSS (dark/light)
│   └── js/
│       ├── main.js             # Lógica de la página de mercado
│       └── portfolio.js        # Lógica de la página de portfolio
└── tests/
    ├── __init__.py
    ├── conftest.py             # Fixtures compartidas: app, client, auth_client
    ├── test_api.py             # Tests unitarios de rutas y API proxy
    ├── test_integration.py     # Tests de integración: flujos end-to-end vía HTTP
    └── test_ui.py              # Tests de UI con Selenium (Chrome headless)
```

---

## Esquema de la base de datos

```sql
-- Usuarios
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    UNIQUE NOT NULL,
    email         TEXT    UNIQUE NOT NULL,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    DEFAULT (datetime('now'))
);

-- Transacciones del portfolio
CREATE TABLE transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    coin_id     TEXT    NOT NULL,   -- ID de CoinGecko (ej: "bitcoin")
    coin_name   TEXT    NOT NULL,
    coin_symbol TEXT    NOT NULL,
    coin_image  TEXT,
    type        TEXT    NOT NULL CHECK(type IN ('buy','sell')),
    amount      REAL    NOT NULL,
    price       REAL    NOT NULL,   -- Precio en EUR en el momento de la operación
    date        TEXT    NOT NULL,   -- YYYY-MM-DD
    created_at  TEXT    DEFAULT (datetime('now'))
);

CREATE INDEX idx_tx_user ON transactions(user_id);
```

---

## API interna

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| `GET` | `/api/top-cryptos` | No | Top 20 por capitalización (caché 5 min) |
| `GET` | `/api/chart/<coin_id>?days=N` | No | Precios históricos (por defecto 30 d) |
| `GET` | `/api/search?query=` | No | Búsqueda de criptos en CoinGecko |
| `GET` | `/api/prices?ids=` | No | Precios actuales de una lista de IDs |
| `GET` | `/api/portfolio/transactions` | Sí | Transacciones del usuario autenticado |
| `POST` | `/api/portfolio/transactions` | Sí | Registrar nueva transacción (buy/sell) |

---

## Licencia

Este proyecto se distribuye bajo la licencia **MIT**. Consulta el archivo `LICENSE` para más detalles.

---

> Datos de mercado proporcionados por [CoinGecko](https://www.coingecko.com). Este proyecto no está afiliado a CoinGecko.
