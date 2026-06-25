"""
tests/test_api.py — Unit tests for GeckoTools API routes.

CoinGecko HTTP calls are mocked with unittest.mock so tests run
offline and deterministically.
"""
import json
from unittest.mock import MagicMock, patch

import pytest
import requests


# ---------------------------------------------------------------------------
# Shared fixture data (mirrors the real CoinGecko response shape)
# ---------------------------------------------------------------------------

SAMPLE_COINS = [
    {
        "id": "bitcoin",
        "symbol": "btc",
        "name": "Bitcoin",
        "image": "https://assets.coingecko.com/coins/images/1/large/btc.png",
        "current_price": 55_000.0,
        "market_cap": 1_080_000_000_000,
        "market_cap_rank": 1,
        "fully_diluted_valuation": 1_155_000_000_000,
        "total_volume": 28_000_000_000,
        "high_24h": 56_200.0,
        "low_24h": 54_100.0,
        "price_change_24h": 900.0,
        "price_change_percentage_24h": 1.66,
        "circulating_supply": 19_650_000,
        "total_supply": 21_000_000,
    },
    {
        "id": "ethereum",
        "symbol": "eth",
        "name": "Ethereum",
        "image": "https://assets.coingecko.com/coins/images/279/large/eth.png",
        "current_price": 2_850.0,
        "market_cap": 342_000_000_000,
        "market_cap_rank": 2,
        "fully_diluted_valuation": None,
        "total_volume": 14_500_000_000,
        "high_24h": 2_910.0,
        "low_24h": 2_790.0,
        "price_change_24h": -45.0,
        "price_change_percentage_24h": -1.55,
        "circulating_supply": 120_000_000,
        "total_supply": None,
    },
]

SAMPLE_CHART = {
    "prices": [
        [1_700_000_000_000, 53_100.0],
        [1_700_086_400_000, 54_300.0],
        [1_700_172_800_000, 55_000.0],
    ],
    "market_caps": [
        [1_700_000_000_000, 1.04e12],
        [1_700_086_400_000, 1.06e12],
        [1_700_172_800_000, 1.08e12],
    ],
    "total_volumes": [
        [1_700_000_000_000, 2.8e10],
        [1_700_086_400_000, 3.0e10],
        [1_700_172_800_000, 2.9e10],
    ],
}

SAMPLE_SEARCH = {
    "coins": [
        {
            "id": "bitcoin",
            "name": "Bitcoin",
            "api_symbol": "bitcoin",
            "symbol": "BTC",
            "market_cap_rank": 1,
            "thumb": "https://assets.coingecko.com/coins/images/1/thumb/btc.png",
            "large": "https://assets.coingecko.com/coins/images/1/large/btc.png",
        },
        {
            "id": "bitcoin-cash",
            "name": "Bitcoin Cash",
            "api_symbol": "bitcoin-cash",
            "symbol": "BCH",
            "market_cap_rank": 17,
            "thumb": "https://assets.coingecko.com/coins/images/780/thumb/bch.png",
            "large": "https://assets.coingecko.com/coins/images/780/large/bch.png",
        },
    ]
}


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _http_error(status_code: int) -> requests.exceptions.HTTPError:
    """Build a mocked HTTPError with the given status code."""
    mock_response = MagicMock()
    mock_response.status_code = status_code
    return requests.exceptions.HTTPError(str(status_code), response=mock_response)


# ---------------------------------------------------------------------------
# /api/top-cryptos
# ---------------------------------------------------------------------------

class TestTopCryptos:
    """Tests for the GET /api/top-cryptos endpoint."""

    def test_returns_200(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_COINS):
            resp = client.get("/api/top-cryptos")
        assert resp.status_code == 200

    def test_returns_json_content_type(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_COINS):
            resp = client.get("/api/top-cryptos")
        assert "application/json" in resp.content_type

    def test_returns_list(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_COINS):
            resp = client.get("/api/top-cryptos")
        data = json.loads(resp.data)
        assert isinstance(data, list)

    def test_list_length_matches_fixture(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_COINS):
            resp = client.get("/api/top-cryptos")
        data = json.loads(resp.data)
        assert len(data) == len(SAMPLE_COINS)

    def test_items_contain_required_fields(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_COINS):
            resp = client.get("/api/top-cryptos")
        for coin in json.loads(resp.data):
            assert "id" in coin
            assert "name" in coin
            assert "current_price" in coin
            assert "market_cap_rank" in coin

    def test_first_item_is_bitcoin(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_COINS):
            resp = client.get("/api/top-cryptos")
        data = json.loads(resp.data)
        assert data[0]["id"] == "bitcoin"

    def test_rate_limit_returns_502(self, client):
        with patch("app.coingecko_get", side_effect=_http_error(429)):
            resp = client.get("/api/top-cryptos")
        assert resp.status_code == 502
        assert "error" in json.loads(resp.data)

    def test_server_error_returns_502(self, client):
        with patch("app.coingecko_get", side_effect=_http_error(503)):
            resp = client.get("/api/top-cryptos")
        assert resp.status_code == 502

    def test_timeout_returns_504(self, client):
        with patch("app.coingecko_get",
                   side_effect=requests.exceptions.Timeout()):
            resp = client.get("/api/top-cryptos")
        assert resp.status_code == 504

    def test_connection_error_returns_502(self, client):
        with patch("app.coingecko_get",
                   side_effect=requests.exceptions.ConnectionError()):
            resp = client.get("/api/top-cryptos")
        assert resp.status_code == 502

    def test_response_is_cached_on_second_call(self, client):
        """CoinGecko should only be called once; subsequent calls use cache."""
        with patch("app.coingecko_get", return_value=SAMPLE_COINS) as mock_cg:
            client.get("/api/top-cryptos")
            client.get("/api/top-cryptos")
        assert mock_cg.call_count == 1


# ---------------------------------------------------------------------------
# /api/chart/<coin_id>
# ---------------------------------------------------------------------------

class TestChart:
    """Tests for the GET /api/chart/<coin_id> endpoint."""

    def test_bitcoin_returns_200(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_CHART):
            resp = client.get("/api/chart/bitcoin")
        assert resp.status_code == 200

    def test_response_contains_prices_key(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_CHART):
            resp = client.get("/api/chart/bitcoin")
        data = json.loads(resp.data)
        assert "prices" in data

    def test_prices_is_list(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_CHART):
            resp = client.get("/api/chart/bitcoin")
        assert isinstance(json.loads(resp.data)["prices"], list)

    def test_prices_entries_are_timestamp_value_pairs(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_CHART):
            resp = client.get("/api/chart/bitcoin")
        for entry in json.loads(resp.data)["prices"]:
            assert len(entry) == 2
            assert isinstance(entry[0], int)    # Unix ms timestamp
            assert isinstance(entry[1], float)  # price in EUR

    def test_response_contains_market_caps_and_volumes(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_CHART):
            resp = client.get("/api/chart/bitcoin")
        data = json.loads(resp.data)
        assert "market_caps" in data
        assert "total_volumes" in data

    @pytest.mark.parametrize("days", ["7", "30", "90"])
    def test_valid_days_params_return_200(self, client, days):
        with patch("app.coingecko_get", return_value=SAMPLE_CHART):
            resp = client.get(f"/api/chart/bitcoin?days={days}")
        assert resp.status_code == 200

    def test_invalid_days_param_returns_400(self, client):
        resp = client.get("/api/chart/bitcoin?days=999")
        assert resp.status_code == 400
        assert "error" in json.loads(resp.data)

    def test_days_param_not_a_number_returns_400(self, client):
        resp = client.get("/api/chart/bitcoin?days=all")
        assert resp.status_code == 400

    def test_nonexistent_coin_returns_502(self, client):
        with patch("app.coingecko_get", side_effect=_http_error(404)):
            resp = client.get("/api/chart/this-coin-does-not-exist")
        assert resp.status_code == 502
        assert "error" in json.loads(resp.data)

    def test_timeout_returns_504(self, client):
        with patch("app.coingecko_get",
                   side_effect=requests.exceptions.Timeout()):
            resp = client.get("/api/chart/bitcoin")
        assert resp.status_code == 504

    def test_chart_is_cached(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_CHART) as mock_cg:
            client.get("/api/chart/bitcoin?days=30")
            client.get("/api/chart/bitcoin?days=30")
        assert mock_cg.call_count == 1


# ---------------------------------------------------------------------------
# /api/search
# ---------------------------------------------------------------------------

class TestSearch:
    """Tests for the GET /api/search endpoint."""

    def test_no_query_returns_200(self, client):
        resp = client.get("/api/search")
        assert resp.status_code == 200

    def test_no_query_returns_empty_coins_list(self, client):
        resp = client.get("/api/search")
        assert json.loads(resp.data) == {"coins": []}

    def test_empty_query_string_does_not_call_coingecko(self, client):
        with patch("app.coingecko_get") as mock_cg:
            client.get("/api/search?query=")
        mock_cg.assert_not_called()

    def test_whitespace_only_query_returns_empty(self, client):
        resp = client.get("/api/search?query=   ")
        assert json.loads(resp.data) == {"coins": []}

    def test_valid_query_returns_200(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_SEARCH):
            resp = client.get("/api/search?query=bitcoin")
        assert resp.status_code == 200

    def test_valid_query_returns_coins_key(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_SEARCH):
            resp = client.get("/api/search?query=bitcoin")
        data = json.loads(resp.data)
        assert "coins" in data
        assert isinstance(data["coins"], list)

    def test_valid_query_results_are_non_empty(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_SEARCH):
            resp = client.get("/api/search?query=bitcoin")
        coins = json.loads(resp.data)["coins"]
        assert len(coins) > 0

    def test_results_contain_required_fields(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_SEARCH):
            resp = client.get("/api/search?query=bitcoin")
        for coin in json.loads(resp.data)["coins"]:
            assert "id" in coin
            assert "name" in coin
            assert "symbol" in coin
            assert "thumb" in coin

    def test_results_capped_at_10(self, client):
        """Route must limit results to 10 even if CoinGecko returns more."""
        many = {
            "coins": [
                {"id": f"coin-{i}", "name": f"Coin {i}",
                 "symbol": f"C{i}", "thumb": "", "market_cap_rank": i}
                for i in range(15)
            ]
        }
        with patch("app.coingecko_get", return_value=many):
            resp = client.get("/api/search?query=coin")
        assert len(json.loads(resp.data)["coins"]) <= 10

    def test_coingecko_error_returns_502(self, client):
        with patch("app.coingecko_get", side_effect=_http_error(503)):
            resp = client.get("/api/search?query=bitcoin")
        assert resp.status_code == 502
        assert "error" in json.loads(resp.data)

    def test_timeout_returns_504(self, client):
        with patch("app.coingecko_get",
                   side_effect=requests.exceptions.Timeout()):
            resp = client.get("/api/search?query=bitcoin")
        assert resp.status_code == 504

    def test_search_results_are_cached(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_SEARCH) as mock_cg:
            client.get("/api/search?query=bitcoin")
            client.get("/api/search?query=bitcoin")
        assert mock_cg.call_count == 1


# ---------------------------------------------------------------------------
# /api/prices
# ---------------------------------------------------------------------------

class TestPrices:
    """Tests for the GET /api/prices endpoint."""

    def test_no_ids_returns_empty_list(self, client):
        resp = client.get("/api/prices")
        assert resp.status_code == 200
        assert json.loads(resp.data) == []

    def test_valid_ids_returns_200(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_COINS):
            resp = client.get("/api/prices?ids=bitcoin,ethereum")
        assert resp.status_code == 200

    def test_valid_ids_returns_list(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_COINS):
            resp = client.get("/api/prices?ids=bitcoin,ethereum")
        data = json.loads(resp.data)
        assert isinstance(data, list)

    def test_single_id_returns_list(self, client):
        with patch("app.coingecko_get", return_value=SAMPLE_COINS[:1]):
            resp = client.get("/api/prices?ids=bitcoin")
        assert resp.status_code == 200
        assert isinstance(json.loads(resp.data), list)

    def test_invalid_id_format_returns_400(self, client):
        resp = client.get("/api/prices?ids=INVALID!!ID")
        assert resp.status_code == 400
        assert "error" in json.loads(resp.data)

    def test_too_many_ids_returns_400(self, client):
        ids = ",".join(f"coin-{i}" for i in range(51))
        resp = client.get(f"/api/prices?ids={ids}")
        assert resp.status_code == 400

    def test_coingecko_error_returns_502(self, client):
        with patch("app.coingecko_get", side_effect=_http_error(502)):
            resp = client.get("/api/prices?ids=bitcoin")
        assert resp.status_code == 502


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

class TestAuthRoutes:
    """Tests for /register, /login, /logout page routes."""

    def test_register_page_returns_200(self, client):
        assert client.get("/register").status_code == 200

    def test_login_page_returns_200(self, client):
        assert client.get("/login").status_code == 200

    def test_register_valid_data_redirects(self, client):
        resp = client.post("/register", data={
            "username": "brandnewuser",
            "email": "brandnew@example.com",
            "password": "securepass99",
            "confirm": "securepass99",
        }, follow_redirects=False)
        assert resp.status_code == 302

    def test_register_duplicate_username_shows_error(self, client, app):
        # Insert the user directly so no login session is created on the client
        import sqlite3
        import app as flask_app
        from werkzeug.security import generate_password_hash
        with sqlite3.connect(flask_app.DATABASE) as conn:
            conn.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                ("dupuser", "dup@example.com", generate_password_hash("pass1234!")),
            )
        # Now attempt to register the same username — should re-render form with error
        resp = client.post("/register", data={
            "username": "dupuser",
            "email": "dup2@example.com",
            "password": "pass1234!",
            "confirm": "pass1234!",
        })
        assert resp.status_code == 200
        assert "uso" in resp.data.decode("utf-8")

    def test_register_username_too_short_shows_error(self, client):
        resp = client.post("/register", data={
            "username": "ab",
            "email": "ab@example.com",
            "password": "pass1234!",
            "confirm": "pass1234!",
        })
        assert resp.status_code == 200
        assert "3 y 32" in resp.data.decode("utf-8")

    def test_register_password_too_short_shows_error(self, client):
        resp = client.post("/register", data={
            "username": "validname",
            "email": "v@example.com",
            "password": "short",
            "confirm": "short",
        })
        assert resp.status_code == 200
        assert "8" in resp.data.decode("utf-8")

    def test_register_password_mismatch_shows_error(self, client):
        resp = client.post("/register", data={
            "username": "matchuser",
            "email": "match@example.com",
            "password": "correct-pass",
            "confirm": "different-pass",
        })
        assert resp.status_code == 200
        assert "no coinciden" in resp.data.decode("utf-8")

    def test_login_wrong_credentials_shows_error(self, client):
        resp = client.post("/login", data={
            "username": "nobody",
            "password": "wrongpassword",
        })
        assert resp.status_code == 200
        assert "incorrectos" in resp.data.decode("utf-8")

    def test_portfolio_page_redirects_unauthenticated(self, client):
        resp = client.get("/portfolio", follow_redirects=False)
        assert resp.status_code == 302
        assert "/login" in resp.location

    def test_logout_redirects_unauthenticated_to_login(self, client):
        resp = client.get("/logout", follow_redirects=False)
        assert resp.status_code == 302


# ---------------------------------------------------------------------------
# Portfolio API — authentication guard
# ---------------------------------------------------------------------------

class TestPortfolioAuthGuard:
    """Verify that portfolio endpoints reject unauthenticated requests."""

    def test_get_transactions_unauthenticated_redirects(self, client):
        resp = client.get("/api/portfolio/transactions",
                          follow_redirects=False)
        assert resp.status_code == 302

    def test_post_transaction_unauthenticated_redirects(self, client):
        resp = client.post(
            "/api/portfolio/transactions",
            data=json.dumps({"coin_id": "bitcoin"}),
            content_type="application/json",
            follow_redirects=False,
        )
        assert resp.status_code == 302


# ---------------------------------------------------------------------------
# Portfolio API — authenticated CRUD
# ---------------------------------------------------------------------------

class TestPortfolioAPI:
    """Tests for GET/POST /api/portfolio/transactions (requires login)."""

    def test_get_transactions_returns_200(self, auth_client):
        resp = auth_client.get("/api/portfolio/transactions")
        assert resp.status_code == 200

    def test_get_transactions_returns_list(self, auth_client):
        resp = auth_client.get("/api/portfolio/transactions")
        assert isinstance(json.loads(resp.data), list)

    def test_get_transactions_initially_empty(self, auth_client):
        resp = auth_client.get("/api/portfolio/transactions")
        assert json.loads(resp.data) == []

    def test_add_buy_transaction_returns_201(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "bitcoin",
                "coin_name": "Bitcoin",
                "coin_symbol": "btc",
                "coin_image": "https://example.com/btc.png",
                "type": "buy",
                "amount": 0.5,
                "price": 55_000.0,
                "date": "2024-01-15",
            }),
            content_type="application/json",
        )
        assert resp.status_code == 201
        assert json.loads(resp.data).get("ok") is True

    def test_add_transaction_appears_in_list(self, auth_client):
        auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "ethereum",
                "coin_name": "Ethereum",
                "coin_symbol": "eth",
                "coin_image": "",
                "type": "buy",
                "amount": 2.0,
                "price": 2_500.0,
                "date": "2024-02-01",
            }),
            content_type="application/json",
        )
        txs = json.loads(auth_client.get("/api/portfolio/transactions").data)
        coin_ids = [t["coin_id"] for t in txs]
        assert "ethereum" in coin_ids

    def test_add_sell_within_holdings_returns_201(self, auth_client):
        # First buy some BTC
        auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "bitcoin", "coin_name": "Bitcoin",
                "coin_symbol": "btc", "coin_image": "",
                "type": "buy", "amount": 1.0,
                "price": 50_000.0, "date": "2024-01-01",
            }),
            content_type="application/json",
        )
        # Then sell part of it
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "bitcoin", "coin_name": "Bitcoin",
                "coin_symbol": "btc", "coin_image": "",
                "type": "sell", "amount": 0.5,
                "price": 60_000.0, "date": "2024-01-20",
            }),
            content_type="application/json",
        )
        assert resp.status_code == 201

    def test_sell_more_than_held_returns_400(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "bitcoin", "coin_name": "Bitcoin",
                "coin_symbol": "btc", "coin_image": "",
                "type": "sell", "amount": 9_999.0,
                "price": 55_000.0, "date": "2024-01-16",
            }),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "error" in json.loads(resp.data)

    def test_missing_coin_id_returns_400(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_name": "Bitcoin", "coin_symbol": "btc",
                "type": "buy", "amount": 1.0,
                "price": 55_000.0, "date": "2024-01-15",
            }),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_negative_amount_returns_400(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "bitcoin", "coin_name": "Bitcoin",
                "coin_symbol": "btc", "coin_image": "",
                "type": "buy", "amount": -1.0,
                "price": 55_000.0, "date": "2024-01-15",
            }),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_zero_price_returns_400(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "bitcoin", "coin_name": "Bitcoin",
                "coin_symbol": "btc", "coin_image": "",
                "type": "buy", "amount": 1.0,
                "price": 0, "date": "2024-01-15",
            }),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_invalid_type_returns_400(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "bitcoin", "coin_name": "Bitcoin",
                "coin_symbol": "btc", "coin_image": "",
                "type": "hodl", "amount": 1.0,
                "price": 55_000.0, "date": "2024-01-15",
            }),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_invalid_date_format_returns_400(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "bitcoin", "coin_name": "Bitcoin",
                "coin_symbol": "btc", "coin_image": "",
                "type": "buy", "amount": 1.0,
                "price": 55_000.0, "date": "15-01-2024",  # wrong format
            }),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_invalid_coin_id_chars_returns_400(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "INVALID COIN ID!", "coin_name": "Bad",
                "coin_symbol": "bad", "coin_image": "",
                "type": "buy", "amount": 1.0,
                "price": 100.0, "date": "2024-01-15",
            }),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_no_json_body_returns_400(self, auth_client):
        resp = auth_client.post(
            "/api/portfolio/transactions",
            data="not json",
            content_type="text/plain",
        )
        assert resp.status_code == 400

    def test_transaction_fields_in_response_list(self, auth_client):
        auth_client.post(
            "/api/portfolio/transactions",
            data=json.dumps({
                "coin_id": "bitcoin", "coin_name": "Bitcoin",
                "coin_symbol": "btc", "coin_image": "",
                "type": "buy", "amount": 0.25,
                "price": 48_000.0, "date": "2024-03-01",
            }),
            content_type="application/json",
        )
        txs = json.loads(auth_client.get("/api/portfolio/transactions").data)
        assert len(txs) > 0
        tx = txs[0]
        for field in ("id", "coin_id", "coin_name", "coin_symbol",
                      "type", "amount", "price", "date"):
            assert field in tx, f"Field '{field}' missing from transaction response"
