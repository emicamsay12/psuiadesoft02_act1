import os
import re
import time
import sqlite3
import threading
from functools import wraps

import requests
from flask import (
    Flask, render_template, jsonify, request,
    redirect, url_for, flash, g,
)
from flask_login import (
    LoginManager, UserMixin, login_user,
    logout_user, login_required, current_user,
)
from werkzeug.security import generate_password_hash, check_password_hash

# ── App setup ────────────────────────────────────────────────────
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "GECKOTOOLS_SECRET", "change-me-in-production-use-env-var"
)

DATABASE = os.path.join(os.path.dirname(__file__), "geckotools.db")

# ── Flask-Login setup ─────────────────────────────────────────────
login_manager = LoginManager(app)
login_manager.login_view = "login_page"
login_manager.login_message = "Inicia sesi\u00f3n para acceder al portfolio."
login_manager.login_message_category = "info"

# ── CoinGecko constants ───────────────────────────────────────────
COINGECKO_URL        = "https://api.coingecko.com/api/v3/coins/markets"
COINGECKO_CHART_URL  = "https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
COINGECKO_SEARCH_URL = "https://api.coingecko.com/api/v3/search"

REQUEST_HEADERS = {
    "User-Agent": "geckotools/1.0 (educational project)",
    "Accept": "application/json",
}

# ── In-memory cache ───────────────────────────────────────────────
_cache: dict = {}
_cache_lock  = threading.Lock()

CACHE_TTL = {
    "top-cryptos": 60,
    "chart": 120,
    "search": 300,
}


def cache_get(key: str):
    with _cache_lock:
        entry = _cache.get(key)
        if entry and time.monotonic() < entry["expires_at"]:
            return entry["data"]
        return None


def cache_set(key: str, data, ttl: int):
    with _cache_lock:
        _cache[key] = {"data": data, "expires_at": time.monotonic() + ttl}


# ── Rate limiter ──────────────────────────────────────────────────
_MIN_INTERVAL       = 1.5
_RETRY_WAIT         = 10.0
_rate_limiter_lock  = threading.Lock()
_last_request_time  = [0.0]


def coingecko_get(url: str, params: dict):
    """Thread-safe, rate-limited CoinGecko wrapper. Retries once on 429."""
    with _rate_limiter_lock:
        wait = _MIN_INTERVAL - (time.monotonic() - _last_request_time[0])
        if wait > 0:
            time.sleep(wait)
        _last_request_time[0] = time.monotonic()

    def _do():
        return requests.get(url, params=params, headers=REQUEST_HEADERS, timeout=10)

    resp = _do()
    if resp.status_code == 429:
        time.sleep(_RETRY_WAIT)
        with _rate_limiter_lock:
            _last_request_time[0] = time.monotonic()
        resp = _do()
    if resp.status_code == 429:
        raise requests.exceptions.HTTPError("Rate limit (429)", response=resp)
    resp.raise_for_status()
    return resp.json()


def http_error_message(e: requests.exceptions.HTTPError) -> str:
    code = e.response.status_code if e.response is not None else 0
    if code == 429:
        return "Demasiadas solicitudes a CoinGecko. Espera unos segundos."
    if code in (502, 503, 504):
        return "CoinGecko no est\u00e1 disponible. Int\u00e9ntalo de nuevo."
    return f"Error de la API de CoinGecko (c\u00f3digo {code})."


# ── Database ──────────────────────────────────────────────────────
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE, detect_types=sqlite3.PARSE_DECLTYPES)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT    UNIQUE NOT NULL,
            email         TEXT    UNIQUE NOT NULL,
            password_hash TEXT    NOT NULL,
            created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            coin_id     TEXT    NOT NULL,
            coin_name   TEXT    NOT NULL,
            coin_symbol TEXT    NOT NULL,
            coin_image  TEXT    NOT NULL DEFAULT '',
            type        TEXT    NOT NULL CHECK(type IN ('buy','sell')),
            amount      REAL    NOT NULL CHECK(amount > 0),
            price       REAL    NOT NULL CHECK(price > 0),
            date        TEXT    NOT NULL,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_tx_user ON transactions(user_id);
    """)
    db.commit()
    db.close()


# Initialise DB on startup
with app.app_context():
    init_db()


# ── User model ────────────────────────────────────────────────────
class User(UserMixin):
    def __init__(self, id_, username, email):
        self.id       = id_
        self.username = username
        self.email    = email

    @staticmethod
    def get(user_id):
        db  = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        db.close()
        if row:
            return User(row["id"], row["username"], row["email"])
        return None

    @staticmethod
    def get_by_username(username):
        db  = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
        row = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        db.close()
        return row  # Return raw row to access password_hash


@login_manager.user_loader
def load_user(user_id):
    return User.get(int(user_id))


# ── Page routes ───────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/portfolio")
@login_required
def portfolio():
    return render_template("portfolio.html")


@app.route("/register", methods=["GET", "POST"])
def register_page():
    if current_user.is_authenticated:
        return redirect(url_for("portfolio"))

    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email    = request.form.get("email",    "").strip().lower()
        password = request.form.get("password", "")
        confirm  = request.form.get("confirm",  "")

        if not username or not email or not password:
            error = "Todos los campos son obligatorios."
        elif len(username) < 3 or len(username) > 32:
            error = "El nombre de usuario debe tener entre 3 y 32 caracteres."
        elif not re.match(r'^[a-zA-Z0-9_.-]+$', username):
            error = "El nombre de usuario solo puede contener letras, n\u00fameros, guiones y puntos."
        elif not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
            error = "El correo electr\u00f3nico no es v\u00e1lido."
        elif len(password) < 8:
            error = "La contrase\u00f1a debe tener al menos 8 caracteres."
        elif password != confirm:
            error = "Las contrase\u00f1as no coinciden."
        else:
            db = get_db()
            if db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
                error = "Ese nombre de usuario ya est\u00e1 en uso."
            elif db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
                error = "Ese correo electr\u00f3nico ya est\u00e1 registrado."
            else:
                pw_hash = generate_password_hash(password)
                cur = db.execute(
                    "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                    (username, email, pw_hash),
                )
                db.commit()
                user = User(cur.lastrowid, username, email)
                login_user(user)
                return redirect(url_for("portfolio"))

    return render_template("register.html", error=error)


@app.route("/login", methods=["GET", "POST"])
def login_page():
    if current_user.is_authenticated:
        return redirect(url_for("portfolio"))

    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        row = User.get_by_username(username)
        if row is None or not check_password_hash(row["password_hash"], password):
            error = "Nombre de usuario o contrase\u00f1a incorrectos."
        else:
            user = User(row["id"], row["username"], row["email"])
            remember = bool(request.form.get("remember"))
            login_user(user, remember=remember)
            next_page = request.args.get("next") or url_for("portfolio")
            # Safety: only allow relative redirects
            if not next_page.startswith("/"):
                next_page = url_for("portfolio")
            return redirect(next_page)

    return render_template("login.html", error=error)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))


# ── Portfolio API (auth required) ─────────────────────────────────
@app.route("/api/portfolio/transactions", methods=["GET"])
@login_required
def portfolio_transactions():
    db   = get_db()
    rows = db.execute(
        """SELECT id, coin_id, coin_name, coin_symbol, coin_image,
                  type, amount, price, date
           FROM transactions
           WHERE user_id = ?
           ORDER BY date DESC, created_at DESC""",
        (current_user.id,),
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/portfolio/transactions", methods=["POST"])
@login_required
def add_transaction():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "JSON requerido."}), 400

    coin_id     = str(data.get("coin_id",     "")).strip()
    coin_name   = str(data.get("coin_name",   "")).strip()
    coin_symbol = str(data.get("coin_symbol", "")).strip()
    coin_image  = str(data.get("coin_image",  "")).strip()
    tx_type     = str(data.get("type",        "")).strip()
    date_val    = str(data.get("date",        "")).strip()

    try:
        amount = float(data.get("amount", 0))
        price  = float(data.get("price",  0))
    except (TypeError, ValueError):
        return jsonify({"error": "Cantidad y precio deben ser n\u00fameros."}), 400

    if not coin_id or not coin_name or not coin_symbol:
        return jsonify({"error": "Datos de moneda incompletos."}), 400
    if tx_type not in ("buy", "sell"):
        return jsonify({"error": "Tipo debe ser 'buy' o 'sell'."}), 400
    if amount <= 0:
        return jsonify({"error": "La cantidad debe ser mayor que 0."}), 400
    if price <= 0:
        return jsonify({"error": "El precio debe ser mayor que 0."}), 400
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', date_val):
        return jsonify({"error": "Fecha inv\u00e1lida (YYYY-MM-DD)."}), 400
    if not re.match(r'^[a-z0-9][a-z0-9\-]*$', coin_id):
        return jsonify({"error": "ID de moneda no v\u00e1lido."}), 400

    db = get_db()

    # For sells: verify the user has enough balance
    if tx_type == "sell":
        rows = db.execute(
            "SELECT type, amount FROM transactions WHERE user_id = ? AND coin_id = ?",
            (current_user.id, coin_id),
        ).fetchall()
        held = sum(r["amount"] if r["type"] == "buy" else -r["amount"] for r in rows)
        if amount > held + 1e-9:
            return jsonify({
                "error": f"No puedes vender m\u00e1s de lo que tienes ({held:.8g} {coin_symbol.upper()})."
            }), 400

    db.execute(
        """INSERT INTO transactions
               (user_id, coin_id, coin_name, coin_symbol, coin_image, type, amount, price, date)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (current_user.id, coin_id, coin_name, coin_symbol,
         coin_image, tx_type, amount, price, date_val),
    )
    db.commit()
    return jsonify({"ok": True}), 201


# ── Market API (no auth required) ────────────────────────────────
@app.route("/api/top-cryptos")
def top_cryptos():
    cache_key = "top-cryptos"
    cached = cache_get(cache_key)
    if cached is not None:
        return jsonify(cached)

    params = {
        "vs_currency": "eur", "order": "market_cap_desc",
        "per_page": 20, "page": 1, "sparkline": False,
    }
    try:
        data = coingecko_get(COINGECKO_URL, params)
        cache_set(cache_key, data, CACHE_TTL["top-cryptos"])
        return jsonify(data)
    except requests.exceptions.Timeout:
        return jsonify({"error": "Tiempo de espera agotado."}), 504
    except requests.exceptions.HTTPError as e:
        return jsonify({"error": http_error_message(e)}), 502
    except requests.exceptions.RequestException:
        return jsonify({"error": "No se pudo conectar con CoinGecko."}), 502
    except Exception:
        return jsonify({"error": "Error interno del servidor."}), 500


@app.route("/api/chart/<coin_id>")
def chart(coin_id):
    days = request.args.get("days", "7")
    if days not in {"7", "30", "90"}:
        return jsonify({"error": "Par\u00e1metro 'days' no v\u00e1lido."}), 400

    cache_key = f"chart:{coin_id}:{days}"
    cached = cache_get(cache_key)
    if cached is not None:
        return jsonify(cached)

    url    = COINGECKO_CHART_URL.format(coin_id=coin_id)
    params = {"vs_currency": "eur", "days": days}
    try:
        data = coingecko_get(url, params)
        cache_set(cache_key, data, CACHE_TTL["chart"])
        return jsonify(data)
    except requests.exceptions.Timeout:
        return jsonify({"error": "Tiempo de espera agotado."}), 504
    except requests.exceptions.HTTPError as e:
        return jsonify({"error": http_error_message(e)}), 502
    except requests.exceptions.RequestException:
        return jsonify({"error": "No se pudo conectar con CoinGecko."}), 502
    except Exception:
        return jsonify({"error": "Error interno del servidor."}), 500


@app.route("/api/search")
def search():
    query = request.args.get("query", "").strip()
    if not query:
        return jsonify({"coins": []})

    cache_key = f"search:{query.lower()}"
    cached = cache_get(cache_key)
    if cached is not None:
        return jsonify({"coins": cached})

    try:
        data = coingecko_get(COINGECKO_SEARCH_URL, {"query": query})
        coins = [
            {
                "id": c["id"], "name": c["name"], "symbol": c["symbol"],
                "thumb": c.get("thumb", ""),
                "market_cap_rank": c.get("market_cap_rank"),
            }
            for c in data.get("coins", [])[:10]
        ]
        cache_set(cache_key, coins, CACHE_TTL["search"])
        return jsonify({"coins": coins})
    except requests.exceptions.Timeout:
        return jsonify({"error": "Tiempo de espera agotado."}), 504
    except requests.exceptions.HTTPError as e:
        return jsonify({"error": http_error_message(e)}), 502
    except requests.exceptions.RequestException:
        return jsonify({"error": "No se pudo conectar con CoinGecko."}), 502
    except Exception:
        return jsonify({"error": "Error interno del servidor."}), 500


@app.route("/api/prices")
def prices():
    ids_param = request.args.get("ids", "").strip()
    if not ids_param:
        return jsonify([])
    if not re.match(r'^[a-z0-9][a-z0-9\-]*(,[a-z0-9][a-z0-9\-]*)*$', ids_param):
        return jsonify({"error": "IDs no v\u00e1lidos."}), 400

    ids_list = ids_param.split(",")
    if len(ids_list) > 50:
        return jsonify({"error": "M\u00e1ximo 50 monedas."}), 400

    cache_key = f"prices:{','.join(sorted(ids_list))}"
    cached = cache_get(cache_key)
    if cached is not None:
        return jsonify(cached)

    params = {
        "vs_currency": "eur", "ids": ids_param,
        "order": "market_cap_desc", "sparkline": False,
    }
    try:
        data = coingecko_get(COINGECKO_URL, params)
        cache_set(cache_key, data, CACHE_TTL["top-cryptos"])
        return jsonify(data)
    except requests.exceptions.Timeout:
        return jsonify({"error": "Tiempo de espera agotado."}), 504
    except requests.exceptions.HTTPError as e:
        return jsonify({"error": http_error_message(e)}), 502
    except requests.exceptions.RequestException:
        return jsonify({"error": "No se pudo conectar con CoinGecko."}), 502
    except Exception:
        return jsonify({"error": "Error interno del servidor."}), 500


if __name__ == "__main__":
    app.run(debug=True)
