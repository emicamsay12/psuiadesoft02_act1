# GeckoTools 🦎

Dashboard de criptomonedas con portfolio personal, autenticación de usuarios y análisis de P&L en tiempo real. Datos proporcionados por la API pública de CoinGecko.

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
| Backend | Python 3.11 · Flask 3.1 |
| Base de datos | SQLite 3 (vía `sqlite3` estándar) |
| Autenticación | Flask-Login 0.6 · Werkzeug (bcrypt hashing) |
| Gráficos | Chart.js 4.4 (CDN) |
| Datos de mercado | [CoinGecko API](https://www.coingecko.com/en/api) (pública, sin clave) |
| Frontend | HTML5 · CSS3 (custom properties) · JavaScript ES2020 (vanilla) |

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

### Pasos

```bash
# 1. Clonar el repositorio
git clone https://github.com/tu-usuario/geckotools.git
cd geckotools

# 2. Crear y activar el entorno virtual
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# 3. Instalar dependencias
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

## Estructura del proyecto

```
geckotools/
├── app.py                  # Backend Flask: rutas, auth, API proxy, BD
├── geckotools.db           # Base de datos SQLite (generada en runtime)
├── requirements.txt        # Dependencias Python
├── templates/
│   ├── index.html          # Página de mercado
│   ├── portfolio.html      # Página de portfolio
│   ├── login.html          # Página de inicio de sesión
│   └── register.html       # Página de registro
└── static/
    ├── css/
    │   └── style.css       # Estilos globales con variables CSS (dark/light)
    └── js/
        ├── main.js         # Lógica de la página de mercado
        └── portfolio.js    # Lógica de la página de portfolio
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

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/top-cryptos` | Top 20 por capitalización |
| `GET` | `/api/chart/<coin_id>` | Precios históricos (30 d) |
| `GET` | `/api/search?query=` | Búsqueda de criptos |
| `GET` | `/api/prices?ids=` | Precios actuales de una lista de IDs |
| `GET` | `/api/portfolio/transactions` | Transacciones del usuario autenticado |
| `POST` | `/api/portfolio/transactions` | Registrar nueva transacción |

---

## Licencia

Este proyecto se distribuye bajo la licencia **MIT**. Consulta el archivo `LICENSE` para más detalles.

---

> Datos de mercado proporcionados por [CoinGecko](https://www.coingecko.com). Este proyecto no está afiliado a CoinGecko.
