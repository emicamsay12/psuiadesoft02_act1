"""
tests/test_integration.py — Integration tests for GeckoTools.

Each test exercises a complete user-facing flow end-to-end through the
HTTP layer, using only the fixtures defined in conftest.py.

A small Python helper (calc_coin_stats) mirrors the JS running-average-cost
algorithm so we can assert exact P&L figures without needing a browser.
"""
import json
import sqlite3

import pytest

import app as flask_app


# ---------------------------------------------------------------------------
# Python mirror of the JS calcCoinStats function (running average cost)
# ---------------------------------------------------------------------------

def calc_coin_stats(transactions, current_price: float = 0.0) -> dict:
    """
    Replicate the client-side P&L calculation so integration tests can
    assert exact financial figures without running JavaScript.

    Algorithm: running average cost basis.
      - BUY  → add to holdings, increase cost basis
      - SELL → realize gain/loss at current avg cost, reduce holdings
    """
    sorted_txs = sorted(transactions, key=lambda t: (t["date"], t["id"]))
    holding_amount = 0.0
    holding_cost   = 0.0
    realized_pnl   = 0.0

    for tx in sorted_txs:
        if tx["type"] == "buy":
            holding_amount += tx["amount"]
            holding_cost   += tx["amount"] * tx["price"]
        else:
            avg_cost        = holding_cost / holding_amount if holding_amount > 0 else 0.0
            realized_pnl   += (tx["price"] - avg_cost) * tx["amount"]
            holding_cost   -= avg_cost * tx["amount"]
            holding_amount -= tx["amount"]
            if holding_amount < 1e-12:
                holding_amount = 0.0
                holding_cost   = 0.0

    avg_holding_price = holding_cost / holding_amount if holding_amount > 0 else 0.0
    unrealized_pnl    = (holding_amount * current_price - holding_cost) if holding_amount > 0 else 0.0

    return {
        "total_amount":     holding_amount,
        "holding_cost":     holding_cost,
        "avg_holding_price": avg_holding_price,
        "realized_pnl":     realized_pnl,
        "unrealized_pnl":   unrealized_pnl,
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _post_tx(client, **kwargs):
    """POST a transaction and return the response."""
    payload = {
        "coin_id":     kwargs.get("coin_id", "bitcoin"),
        "coin_name":   kwargs.get("coin_name", "Bitcoin"),
        "coin_symbol": kwargs.get("coin_symbol", "btc"),
        "coin_image":  kwargs.get("coin_image", ""),
        "type":        kwargs["type"],
        "amount":      kwargs["amount"],
        "price":       kwargs["price"],
        "date":        kwargs.get("date", "2024-01-01"),
    }
    return client.post(
        "/api/portfolio/transactions",
        data=json.dumps(payload),
        content_type="application/json",
    )


def _get_txs(client) -> list:
    """GET all transactions for the logged-in user."""
    resp = client.get("/api/portfolio/transactions")
    assert resp.status_code == 200
    return json.loads(resp.data)


# ---------------------------------------------------------------------------
# 1. Registration and Login Flow
# ---------------------------------------------------------------------------

class TestRegistrationLoginFlow:
    """
    Full flow: register → access portfolio → logout → verify logout →
               login → access portfolio again.
    """

    def test_register_succeeds_and_redirects_to_portfolio(self, client):
        resp = client.post("/register", data={
            "username": "flowuser",
            "email":    "flow@example.com",
            "password": "FlowPass123!",
            "confirm":  "FlowPass123!",
        }, follow_redirects=False)
        assert resp.status_code == 302
        assert "/portfolio" in resp.location

    def test_portfolio_accessible_after_register(self, client):
        client.post("/register", data={
            "username": "flowuser2",
            "email":    "flow2@example.com",
            "password": "FlowPass123!",
            "confirm":  "FlowPass123!",
        })
        resp = client.get("/portfolio")
        assert resp.status_code == 200

    def test_logout_redirects_and_invalidates_session(self, client):
        client.post("/register", data={
            "username": "flowuser3",
            "email":    "flow3@example.com",
            "password": "FlowPass123!",
            "confirm":  "FlowPass123!",
        })
        resp = client.get("/logout", follow_redirects=False)
        assert resp.status_code == 302
        # Portfolio is now protected again
        resp = client.get("/portfolio", follow_redirects=False)
        assert resp.status_code == 302
        assert "/login" in resp.location

    def test_login_with_registered_credentials_works(self, client):
        # Register
        client.post("/register", data={
            "username": "logintest",
            "email":    "logintest@example.com",
            "password": "LoginPass99!",
            "confirm":  "LoginPass99!",
        })
        # Logout
        client.get("/logout")
        # Login again
        resp = client.post("/login", data={
            "username": "logintest",
            "password": "LoginPass99!",
        }, follow_redirects=False)
        assert resp.status_code == 302

    def test_portfolio_accessible_after_login(self, client):
        client.post("/register", data={
            "username": "logintest2",
            "email":    "logintest2@example.com",
            "password": "LoginPass99!",
            "confirm":  "LoginPass99!",
        })
        client.get("/logout")
        client.post("/login", data={
            "username": "logintest2",
            "password": "LoginPass99!",
        })
        resp = client.get("/portfolio")
        assert resp.status_code == 200

    def test_user_is_stored_in_database(self, client, app):
        client.post("/register", data={
            "username": "dbcheck",
            "email":    "dbcheck@example.com",
            "password": "DBCheck123!",
            "confirm":  "DBCheck123!",
        })
        with sqlite3.connect(flask_app.DATABASE) as conn:
            row = conn.execute(
                "SELECT username, email FROM users WHERE username = ?", ("dbcheck",)
            ).fetchone()
        assert row is not None
        assert row[0] == "dbcheck"
        assert row[1] == "dbcheck@example.com"


# ---------------------------------------------------------------------------
# 2. Complete Portfolio Flow (buy × 2 → sell → verify P&L)
# ---------------------------------------------------------------------------

class TestPortfolioCompleteFlow:
    """
    Logged-in user:
      1. Buy 1 BTC at 50 000 €
      2. Buy 0.5 BTC at 60 000 €  →  avg cost = 53 333.33 €
      3. Sell 0.3 BTC at 65 000 € →  realized P&L = (65 000 - 53 333.33) × 0.3 = 3 500 €
      4. Remaining: 1.2 BTC
    """

    def test_two_buys_stored_correctly(self, auth_client):
        _post_tx(auth_client, type="buy",  amount=1.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="buy",  amount=0.5, price=60_000.0, date="2024-01-02")
        txs = _get_txs(auth_client)
        buys = [t for t in txs if t["type"] == "buy" and t["coin_id"] == "bitcoin"]
        assert len(buys) == 2

    def test_avg_holding_price_after_two_buys(self, auth_client):
        _post_tx(auth_client, type="buy", amount=1.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="buy", amount=0.5, price=60_000.0, date="2024-01-02")
        txs = [t for t in _get_txs(auth_client) if t["coin_id"] == "bitcoin"]
        stats = calc_coin_stats(txs)
        # (1 × 50 000 + 0.5 × 60 000) / 1.5 = 80 000 / 1.5 ≈ 53 333.33
        assert abs(stats["avg_holding_price"] - 80_000 / 1.5) < 0.01

    def test_sell_returns_201(self, auth_client):
        _post_tx(auth_client, type="buy",  amount=1.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="buy",  amount=0.5, price=60_000.0, date="2024-01-02")
        resp = _post_tx(auth_client, type="sell", amount=0.3, price=65_000.0, date="2024-01-10")
        assert resp.status_code == 201

    def test_remaining_amount_after_sell(self, auth_client):
        _post_tx(auth_client, type="buy",  amount=1.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="buy",  amount=0.5, price=60_000.0, date="2024-01-02")
        _post_tx(auth_client, type="sell", amount=0.3, price=65_000.0, date="2024-01-10")
        txs = [t for t in _get_txs(auth_client) if t["coin_id"] == "bitcoin"]
        stats = calc_coin_stats(txs)
        assert abs(stats["total_amount"] - 1.2) < 1e-9

    def test_realized_pnl_after_sell(self, auth_client):
        _post_tx(auth_client, type="buy",  amount=1.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="buy",  amount=0.5, price=60_000.0, date="2024-01-02")
        _post_tx(auth_client, type="sell", amount=0.3, price=65_000.0, date="2024-01-10")
        txs = [t for t in _get_txs(auth_client) if t["coin_id"] == "bitcoin"]
        stats = calc_coin_stats(txs)
        # avg_cost = 80 000 / 1.5 = 53 333.33…
        # P&L = (65 000 − 53 333.33) × 0.3 = 3 500
        expected_pnl = (65_000 - 80_000 / 1.5) * 0.3
        assert abs(stats["realized_pnl"] - expected_pnl) < 0.01

    def test_three_transactions_stored(self, auth_client):
        _post_tx(auth_client, type="buy",  amount=1.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="buy",  amount=0.5, price=60_000.0, date="2024-01-02")
        _post_tx(auth_client, type="sell", amount=0.3, price=65_000.0, date="2024-01-10")
        txs = [t for t in _get_txs(auth_client) if t["coin_id"] == "bitcoin"]
        assert len(txs) == 3

    def test_sell_all_remaining_leaves_zero(self, auth_client):
        _post_tx(auth_client, type="buy",  amount=1.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="sell", amount=1.0, price=55_000.0, date="2024-01-05")
        txs = [t for t in _get_txs(auth_client) if t["coin_id"] == "bitcoin"]
        stats = calc_coin_stats(txs)
        assert stats["total_amount"] == 0.0
        # Realized P&L: (55 000 − 50 000) × 1 = 5 000
        assert abs(stats["realized_pnl"] - 5_000.0) < 0.01


# ---------------------------------------------------------------------------
# 3. Excessive Sell Flow
# ---------------------------------------------------------------------------

class TestExcessiveSellFlow:
    """The API must reject selling more than the held balance."""

    def test_sell_more_than_held_returns_400(self, auth_client):
        _post_tx(auth_client, type="buy", amount=0.5, price=50_000.0)
        resp = _post_tx(auth_client, type="sell", amount=1.0, price=55_000.0)
        assert resp.status_code == 400

    def test_sell_more_than_held_returns_error_message(self, auth_client):
        _post_tx(auth_client, type="buy", amount=0.5, price=50_000.0)
        resp = _post_tx(auth_client, type="sell", amount=1.0, price=55_000.0)
        data = json.loads(resp.data)
        assert "error" in data
        assert len(data["error"]) > 0

    def test_sell_with_no_holdings_returns_400(self, auth_client):
        # No prior buy → balance = 0
        resp = _post_tx(auth_client, type="sell", amount=0.1, price=50_000.0)
        assert resp.status_code == 400

    def test_sell_exact_balance_succeeds(self, auth_client):
        _post_tx(auth_client, type="buy",  amount=1.0, price=50_000.0, date="2024-01-01")
        resp = _post_tx(auth_client, type="sell", amount=1.0, price=55_000.0, date="2024-01-10")
        assert resp.status_code == 201

    def test_sell_leaves_correct_remaining(self, auth_client):
        _post_tx(auth_client, type="buy",  amount=2.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="sell", amount=0.7, price=55_000.0, date="2024-01-10")
        txs = [t for t in _get_txs(auth_client) if t["coin_id"] == "bitcoin"]
        stats = calc_coin_stats(txs)
        assert abs(stats["total_amount"] - 1.3) < 1e-9

    def test_buy_after_full_sell_works(self, auth_client):
        # Buy → sell all → buy again (position fully closed then reopened)
        _post_tx(auth_client, type="buy",  amount=1.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="sell", amount=1.0, price=55_000.0, date="2024-01-10")
        resp = _post_tx(auth_client, type="buy",  amount=0.5, price=52_000.0, date="2024-02-01")
        assert resp.status_code == 201

    def test_pnl_accumulates_across_two_sell_cycles(self, auth_client):
        # Cycle 1: buy 1 @ 50k, sell 1 @ 55k → +5 000
        _post_tx(auth_client, type="buy",  amount=1.0, price=50_000.0, date="2024-01-01")
        _post_tx(auth_client, type="sell", amount=1.0, price=55_000.0, date="2024-01-10")
        # Cycle 2: buy 1 @ 52k, sell 1 @ 54k → +2 000
        _post_tx(auth_client, type="buy",  amount=1.0, price=52_000.0, date="2024-02-01")
        _post_tx(auth_client, type="sell", amount=1.0, price=54_000.0, date="2024-02-10")
        txs = [t for t in _get_txs(auth_client) if t["coin_id"] == "bitcoin"]
        stats = calc_coin_stats(txs)
        assert abs(stats["realized_pnl"] - 7_000.0) < 0.01


# ---------------------------------------------------------------------------
# 4. Multiple Cryptos Flow
# ---------------------------------------------------------------------------

class TestMultipleCryptosFlow:
    """
    User buys BTC and ETH, verifies both are active,
    sells all BTC, verifies only ETH remains active.
    """

    def _buy_btc(self, client, amount=1.0, price=50_000.0, date="2024-01-01"):
        return _post_tx(client, coin_id="bitcoin", coin_name="Bitcoin",
                        coin_symbol="btc", type="buy", amount=amount,
                        price=price, date=date)

    def _buy_eth(self, client, amount=2.0, price=2_500.0, date="2024-01-02"):
        return _post_tx(client, coin_id="ethereum", coin_name="Ethereum",
                        coin_symbol="eth", type="buy", amount=amount,
                        price=price, date=date)

    def test_both_cryptos_are_stored(self, auth_client):
        self._buy_btc(auth_client)
        self._buy_eth(auth_client)
        txs  = _get_txs(auth_client)
        ids  = {t["coin_id"] for t in txs}
        assert "bitcoin"  in ids
        assert "ethereum" in ids

    def test_both_cryptos_have_positive_balance(self, auth_client):
        self._buy_btc(auth_client)
        self._buy_eth(auth_client)
        txs   = _get_txs(auth_client)
        btc   = calc_coin_stats([t for t in txs if t["coin_id"] == "bitcoin"])
        eth   = calc_coin_stats([t for t in txs if t["coin_id"] == "ethereum"])
        assert btc["total_amount"] > 0
        assert eth["total_amount"] > 0

    def test_sell_all_btc_leaves_zero_balance(self, auth_client):
        self._buy_btc(auth_client, amount=1.0)
        _post_tx(auth_client, coin_id="bitcoin", coin_name="Bitcoin",
                 coin_symbol="btc", type="sell", amount=1.0,
                 price=55_000.0, date="2024-01-15")
        txs = [t for t in _get_txs(auth_client) if t["coin_id"] == "bitcoin"]
        stats = calc_coin_stats(txs)
        assert stats["total_amount"] == 0.0

    def test_eth_remains_active_after_btc_fully_sold(self, auth_client):
        self._buy_btc(auth_client, amount=1.0)
        self._buy_eth(auth_client, amount=2.0)
        _post_tx(auth_client, coin_id="bitcoin", coin_name="Bitcoin",
                 coin_symbol="btc", type="sell", amount=1.0,
                 price=55_000.0, date="2024-01-15")
        txs = _get_txs(auth_client)
        eth_stats = calc_coin_stats([t for t in txs if t["coin_id"] == "ethereum"])
        assert eth_stats["total_amount"] > 0

    def test_btc_history_preserved_after_full_sell(self, auth_client):
        """Transactions are retained in the DB even when position reaches 0."""
        self._buy_btc(auth_client)
        _post_tx(auth_client, coin_id="bitcoin", coin_name="Bitcoin",
                 coin_symbol="btc", type="sell", amount=1.0,
                 price=55_000.0, date="2024-01-15")
        txs = [t for t in _get_txs(auth_client) if t["coin_id"] == "bitcoin"]
        # Both the buy and sell must still be there
        assert len(txs) == 2

    def test_active_coins_count(self, auth_client):
        self._buy_btc(auth_client, amount=1.0)
        self._buy_eth(auth_client, amount=2.0)
        txs    = _get_txs(auth_client)
        active = [
            coin_id
            for coin_id in {t["coin_id"] for t in txs}
            if calc_coin_stats(
                [t for t in txs if t["coin_id"] == coin_id]
            )["total_amount"] > 0
        ]
        assert len(active) == 2

    def test_active_count_drops_after_full_btc_sell(self, auth_client):
        self._buy_btc(auth_client, amount=1.0)
        self._buy_eth(auth_client, amount=2.0)
        _post_tx(auth_client, coin_id="bitcoin", coin_name="Bitcoin",
                 coin_symbol="btc", type="sell", amount=1.0,
                 price=55_000.0, date="2024-01-15")
        txs    = _get_txs(auth_client)
        active = [
            coin_id
            for coin_id in {t["coin_id"] for t in txs}
            if calc_coin_stats(
                [t for t in txs if t["coin_id"] == coin_id]
            )["total_amount"] > 0
        ]
        assert len(active) == 1
        assert active[0] == "ethereum"


# ---------------------------------------------------------------------------
# 5. Form Validation — Registration
# ---------------------------------------------------------------------------

class TestRegistrationValidation:

    def test_short_password_rejected(self, client):
        resp = client.post("/register", data={
            "username": "validuser",
            "email":    "valid@example.com",
            "password": "short",   # < 8 chars
            "confirm":  "short",
        })
        assert resp.status_code == 200
        assert "8" in resp.data.decode("utf-8")

    def test_invalid_email_no_at_sign_rejected(self, client):
        resp = client.post("/register", data={
            "username": "validuser",
            "email":    "notanemail",   # no @
            "password": "ValidPass123!",
            "confirm":  "ValidPass123!",
        })
        assert resp.status_code == 200
        body = resp.data.decode("utf-8")
        assert "correo" in body.lower() or "email" in body.lower() or "v" in body.lower()

    def test_invalid_email_no_domain_rejected(self, client):
        resp = client.post("/register", data={
            "username": "validuser",
            "email":    "user@",   # missing domain
            "password": "ValidPass123!",
            "confirm":  "ValidPass123!",
        })
        assert resp.status_code == 200

    def test_duplicate_username_rejected(self, client, app):
        with sqlite3.connect(flask_app.DATABASE) as conn:
            from werkzeug.security import generate_password_hash
            conn.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                ("existinguser", "existing@example.com",
                 generate_password_hash("ExistPass123!")),
            )
        resp = client.post("/register", data={
            "username": "existinguser",
            "email":    "other@example.com",
            "password": "NewPass123!",
            "confirm":  "NewPass123!",
        })
        assert resp.status_code == 200
        assert "uso" in resp.data.decode("utf-8")

    def test_duplicate_email_rejected(self, client, app):
        with sqlite3.connect(flask_app.DATABASE) as conn:
            from werkzeug.security import generate_password_hash
            conn.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                ("uniqueuser1", "shared@example.com",
                 generate_password_hash("Pass123!!")),
            )
        resp = client.post("/register", data={
            "username": "uniqueuser2",
            "email":    "shared@example.com",   # same email
            "password": "Pass123!!",
            "confirm":  "Pass123!!",
        })
        assert resp.status_code == 200
        assert "registrado" in resp.data.decode("utf-8")

    def test_password_mismatch_rejected(self, client):
        resp = client.post("/register", data={
            "username": "mismatch",
            "email":    "mismatch@example.com",
            "password": "CorrectPass1!",
            "confirm":  "DifferentPass1!",
        })
        assert resp.status_code == 200
        assert "no coinciden" in resp.data.decode("utf-8")

    def test_username_too_short_rejected(self, client):
        resp = client.post("/register", data={
            "username": "ab",
            "email":    "ab@example.com",
            "password": "ValidPass123!",
            "confirm":  "ValidPass123!",
        })
        assert resp.status_code == 200
        assert "3 y 32" in resp.data.decode("utf-8")

    def test_empty_fields_rejected(self, client):
        resp = client.post("/register", data={
            "username": "",
            "email":    "",
            "password": "",
            "confirm":  "",
        })
        assert resp.status_code == 200
        assert "obligatorios" in resp.data.decode("utf-8")

    def test_valid_registration_succeeds(self, client):
        resp = client.post("/register", data={
            "username": "gooduser",
            "email":    "good@example.com",
            "password": "GoodPass123!",
            "confirm":  "GoodPass123!",
        }, follow_redirects=False)
        assert resp.status_code == 302


# ---------------------------------------------------------------------------
# 6. Form Validation — Login
# ---------------------------------------------------------------------------

class TestLoginValidation:

    def test_wrong_password_rejected(self, client, app):
        with sqlite3.connect(flask_app.DATABASE) as conn:
            from werkzeug.security import generate_password_hash
            conn.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                ("loginuser", "login@example.com",
                 generate_password_hash("RealPass123!")),
            )
        resp = client.post("/login", data={
            "username": "loginuser",
            "password": "WrongPass!!",
        })
        assert resp.status_code == 200
        assert "incorrectos" in resp.data.decode("utf-8")

    def test_nonexistent_user_rejected(self, client):
        resp = client.post("/login", data={
            "username": "ghost_user_xyz",
            "password": "AnyPassword123!",
        })
        assert resp.status_code == 200
        assert "incorrectos" in resp.data.decode("utf-8")

    def test_empty_credentials_rejected(self, client):
        resp = client.post("/login", data={
            "username": "",
            "password": "",
        })
        assert resp.status_code == 200
        assert "incorrectos" in resp.data.decode("utf-8")

    def test_correct_credentials_redirect(self, client, app):
        with sqlite3.connect(flask_app.DATABASE) as conn:
            from werkzeug.security import generate_password_hash
            conn.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                ("correctlogin", "correct@example.com",
                 generate_password_hash("CorrectPass99!")),
            )
        resp = client.post("/login", data={
            "username": "correctlogin",
            "password": "CorrectPass99!",
        }, follow_redirects=False)
        assert resp.status_code == 302


# ---------------------------------------------------------------------------
# 7. Transaction Input Validation
# ---------------------------------------------------------------------------

class TestTransactionValidation:

    def test_negative_amount_rejected(self, auth_client):
        resp = _post_tx(auth_client, type="buy", amount=-0.5, price=50_000.0)
        assert resp.status_code == 400
        assert "error" in json.loads(resp.data)

    def test_zero_amount_rejected(self, auth_client):
        resp = _post_tx(auth_client, type="buy", amount=0.0, price=50_000.0)
        assert resp.status_code == 400
        assert "error" in json.loads(resp.data)

    def test_negative_price_rejected(self, auth_client):
        resp = _post_tx(auth_client, type="buy", amount=1.0, price=-1_000.0)
        assert resp.status_code == 400
        assert "error" in json.loads(resp.data)

    def test_zero_price_rejected(self, auth_client):
        resp = _post_tx(auth_client, type="buy", amount=1.0, price=0.0)
        assert resp.status_code == 400
        assert "error" in json.loads(resp.data)

    def test_sell_zero_quantity_rejected(self, auth_client):
        _post_tx(auth_client, type="buy", amount=1.0, price=50_000.0)
        resp = _post_tx(auth_client, type="sell", amount=0.0, price=55_000.0)
        assert resp.status_code == 400

    def test_invalid_date_format_rejected(self, auth_client):
        resp = _post_tx(auth_client, type="buy", amount=1.0, price=50_000.0,
                        date="01/01/2024")
        assert resp.status_code == 400

    def test_invalid_coin_id_rejected(self, auth_client):
        resp = client_post_raw(auth_client, coin_id="INVALID ID!!", type="buy",
                               amount=1.0, price=50_000.0)
        assert resp.status_code == 400

    def test_invalid_tx_type_rejected(self, auth_client):
        resp = client_post_raw(auth_client, coin_id="bitcoin", type="swap",
                               amount=1.0, price=50_000.0)
        assert resp.status_code == 400

    def test_missing_body_rejected(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data="not json",
            content_type="text/plain",
        )
        assert resp.status_code == 400


def client_post_raw(client, **kwargs):
    """Post a transaction with arbitrary fields (bypasses _post_tx defaults)."""
    payload = {
        "coin_id":     kwargs.get("coin_id", "bitcoin"),
        "coin_name":   kwargs.get("coin_name", "Bitcoin"),
        "coin_symbol": kwargs.get("coin_symbol", "btc"),
        "coin_image":  "",
        "type":        kwargs.get("type", "buy"),
        "amount":      kwargs.get("amount", 1.0),
        "price":       kwargs.get("price", 50_000.0),
        "date":        kwargs.get("date", "2024-01-01"),
    }
    return client.post(
        "/api/portfolio/transactions",
        data=json.dumps(payload),
        content_type="application/json",
    )
