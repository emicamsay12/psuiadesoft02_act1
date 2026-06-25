"""
tests/test_ui.py — End-to-end UI tests using Selenium WebDriver.

A live Flask server is started in a background thread (module scope) with
the CoinGecko API monkeypatched so tests never require external network.
Each test gets a fresh headless Chrome instance (function scope).
"""
import os
import sqlite3
import tempfile
import threading
import time
import uuid

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

import app as flask_app


# ---------------------------------------------------------------------------
# Fixture data (same shape as real CoinGecko responses)
# ---------------------------------------------------------------------------

SAMPLE_COINS = [
    {
        "id": "bitcoin",
        "symbol": "btc",
        "name": "Bitcoin",
        "image": "",
        "current_price": 55_000.0,
        "market_cap": 1_080_000_000_000,
        "market_cap_rank": 1,
        "fully_diluted_valuation": None,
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
        "image": "",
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
    "prices":       [[1_700_000_000_000, 53_100.0], [1_700_086_400_000, 55_000.0]],
    "market_caps":  [[1_700_000_000_000, 1.04e12],  [1_700_086_400_000, 1.08e12]],
    "total_volumes": [[1_700_000_000_000, 2.8e10],  [1_700_086_400_000, 2.9e10]],
}

SAMPLE_SEARCH = {
    "coins": [
        {"id": "bitcoin", "name": "Bitcoin", "api_symbol": "bitcoin",
         "symbol": "BTC", "market_cap_rank": 1, "thumb": "", "large": ""},
    ]
}


def _mock_coingecko(url: str, params: dict):
    """Return local fixture data instead of calling the real API."""
    if "market_chart" in url:
        return SAMPLE_CHART
    if "search" in url:
        return SAMPLE_SEARCH
    return SAMPLE_COINS  # /coins/markets (top cryptos + prices endpoint)


# ---------------------------------------------------------------------------
# Live Flask server — one instance shared across the whole module
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def live_server():
    """
    Start the Flask application in a daemon thread on a random free port.
    CoinGecko calls are monkeypatched for deterministic responses.
    """
    from werkzeug.serving import make_server

    # Temp DB
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(db_fd)
    original_db = flask_app.DATABASE
    flask_app.DATABASE = db_path

    flask_app.app.config.update(
        TESTING=True,
        SECRET_KEY="ui-test-secret-key",
        WTF_CSRF_ENABLED=False,
    )
    with flask_app._cache_lock:
        flask_app._cache.clear()
    with flask_app.app.app_context():
        flask_app.init_db()

    # Patch CoinGecko
    original_cg = flask_app.coingecko_get
    flask_app.coingecko_get = _mock_coingecko

    # Start server on OS-assigned port
    server = make_server("127.0.0.1", 0, flask_app.app)
    port = server.socket.getsockname()[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    yield f"http://127.0.0.1:{port}"

    server.shutdown()
    flask_app.coingecko_get = original_cg
    flask_app.DATABASE = original_db
    for _ in range(8):
        try:
            os.unlink(db_path)
            break
        except PermissionError:
            time.sleep(0.15)


# ---------------------------------------------------------------------------
# Headless Chrome — fresh browser per test
# ---------------------------------------------------------------------------

_DRIVER_PATH: str | None = None


@pytest.fixture()
def driver():
    """
    Headless Chrome WebDriver.  ChromeDriver is downloaded once and
    cached for the test session via the module-level _DRIVER_PATH.
    """
    global _DRIVER_PATH
    if _DRIVER_PATH is None:
        _DRIVER_PATH = ChromeDriverManager().install()

    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1280,800")
    opts.add_argument("--disable-extensions")

    svc = Service(_DRIVER_PATH)
    drv = webdriver.Chrome(service=svc, options=opts)
    drv.set_page_load_timeout(20)
    yield drv
    drv.quit()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _wait(driver, timeout: int = 10) -> WebDriverWait:
    return WebDriverWait(driver, timeout)


def _has_class(driver, element_id: str, cls: str) -> bool:
    classes = driver.find_element(By.ID, element_id).get_attribute("class") or ""
    return cls in classes.split()


def _wait_table_loaded(driver):
    """Block until #crypto-table is visible (JS has rendered the data)."""
    _wait(driver).until(
        lambda d: "hidden" not in (
            d.find_element(By.ID, "crypto-table").get_attribute("class") or ""
        )
    )


def _register_user(driver, base_url: str, password: str = "UIPass123!") -> str:
    """Fill the registration form and submit; return the generated username."""
    username = f"ui_{uuid.uuid4().hex[:8]}"
    email    = f"{username}@example.com"
    driver.get(f"{base_url}/register")
    _wait(driver).until(EC.presence_of_element_located((By.ID, "username")))
    driver.find_element(By.ID, "username").send_keys(username)
    driver.find_element(By.ID, "email").send_keys(email)
    driver.find_element(By.ID, "password").send_keys(password)
    driver.find_element(By.ID, "confirm").send_keys(password)
    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
    _wait(driver).until(EC.url_contains("/portfolio"))
    return username


# ---------------------------------------------------------------------------
# 1. Home page — crypto table
# ---------------------------------------------------------------------------

class TestHomePage:

    def test_page_title_contains_geckotools(self, driver, live_server):
        driver.get(live_server)
        assert "GeckoTools" in driver.title

    def test_logo_is_visible(self, driver, live_server):
        driver.get(live_server)
        logo = _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "logo"))
        )
        assert "GeckoTools" in logo.text

    def test_crypto_table_appears_after_data_loads(self, driver, live_server):
        driver.get(live_server)
        _wait_table_loaded(driver)
        assert driver.find_element(By.ID, "crypto-table").is_displayed()

    def test_crypto_table_has_rows(self, driver, live_server):
        driver.get(live_server)
        _wait_table_loaded(driver)
        _wait(driver).until(
            lambda d: len(d.find_elements(By.CSS_SELECTOR, "#crypto-body tr")) > 0
        )
        rows = driver.find_elements(By.CSS_SELECTOR, "#crypto-body tr")
        assert len(rows) >= 2  # SAMPLE_COINS has 2 items

    def test_bitcoin_appears_in_table(self, driver, live_server):
        driver.get(live_server)
        _wait_table_loaded(driver)
        _wait(driver).until(
            lambda d: len(d.find_elements(By.CSS_SELECTOR, "#crypto-body tr")) > 0
        )
        body_text = driver.find_element(By.ID, "crypto-body").text
        assert "Bitcoin" in body_text

    def test_ethereum_appears_in_table(self, driver, live_server):
        driver.get(live_server)
        _wait_table_loaded(driver)
        _wait(driver).until(
            lambda d: len(d.find_elements(By.CSS_SELECTOR, "#crypto-body tr")) > 0
        )
        body_text = driver.find_element(By.ID, "crypto-body").text
        assert "Ethereum" in body_text

    def test_entrar_link_visible_when_not_logged_in(self, driver, live_server):
        driver.get(live_server)
        entrar = _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "btn-login"))
        )
        assert "Entrar" in entrar.text


# ---------------------------------------------------------------------------
# 2. Chart panel — opens on row click
# ---------------------------------------------------------------------------

class TestChartPanel:

    def test_chart_panel_is_hidden_on_load(self, driver, live_server):
        driver.get(live_server)
        _wait_table_loaded(driver)
        classes = driver.find_element(By.ID, "chart-panel").get_attribute("class") or ""
        assert "hidden" in classes

    def test_chart_panel_opens_after_row_click(self, driver, live_server):
        driver.get(live_server)
        _wait_table_loaded(driver)
        _wait(driver).until(
            lambda d: len(d.find_elements(By.CSS_SELECTOR, "#crypto-body tr")) > 0
        )
        # Click the coin-name cell (td[4]) — td[0]/td[1] stop propagation
        first_row = driver.find_elements(By.CSS_SELECTOR, "#crypto-body tr")[0]
        first_row.find_elements(By.TAG_NAME, "td")[4].click()
        _wait(driver).until(
            lambda d: "hidden" not in (
                d.find_element(By.ID, "chart-panel").get_attribute("class") or ""
            )
        )
        assert driver.find_element(By.ID, "chart-panel").is_displayed()

    def test_chart_coin_name_is_populated(self, driver, live_server):
        driver.get(live_server)
        _wait_table_loaded(driver)
        _wait(driver).until(
            lambda d: len(d.find_elements(By.CSS_SELECTOR, "#crypto-body tr")) > 0
        )
        first_row = driver.find_elements(By.CSS_SELECTOR, "#crypto-body tr")[0]
        first_row.find_elements(By.TAG_NAME, "td")[4].click()
        _wait(driver).until(
            lambda d: d.find_element(By.ID, "chart-coin-name").text.strip() != ""
        )
        name = driver.find_element(By.ID, "chart-coin-name").text
        assert len(name) > 0

    def test_chart_panel_closes_on_x_button(self, driver, live_server):
        driver.get(live_server)
        _wait_table_loaded(driver)
        _wait(driver).until(
            lambda d: len(d.find_elements(By.CSS_SELECTOR, "#crypto-body tr")) > 0
        )
        first_row = driver.find_elements(By.CSS_SELECTOR, "#crypto-body tr")[0]
        first_row.find_elements(By.TAG_NAME, "td")[4].click()
        # Wait until open
        _wait(driver).until(
            lambda d: "hidden" not in (
                d.find_element(By.ID, "chart-panel").get_attribute("class") or ""
            )
        )
        # Close
        driver.find_element(By.ID, "chart-close").click()
        _wait(driver).until(
            lambda d: "hidden" in (
                d.find_element(By.ID, "chart-panel").get_attribute("class") or ""
            )
        )


# ---------------------------------------------------------------------------
# 3. Search bar
# ---------------------------------------------------------------------------

class TestSearchBar:

    def test_search_input_is_present_and_visible(self, driver, live_server):
        driver.get(live_server)
        search = _wait(driver).until(
            EC.presence_of_element_located((By.ID, "search-input"))
        )
        assert search.is_displayed()

    def test_typing_triggers_dropdown(self, driver, live_server):
        driver.get(live_server)
        search = _wait(driver).until(
            EC.element_to_be_clickable((By.ID, "search-input"))
        )
        search.click()
        search.send_keys("bit")   # ≥3 chars activates the 500 ms debounce
        _wait(driver, timeout=5).until(
            lambda d: "hidden" not in (
                d.find_element(By.ID, "search-dropdown").get_attribute("class") or ""
            )
        )
        assert driver.find_element(By.ID, "search-dropdown").is_displayed()

    def test_search_results_contain_bitcoin(self, driver, live_server):
        driver.get(live_server)
        search = _wait(driver).until(
            EC.element_to_be_clickable((By.ID, "search-input"))
        )
        search.click()
        search.send_keys("bitcoin")
        _wait(driver, timeout=5).until(
            lambda d: "hidden" not in (
                d.find_element(By.ID, "search-dropdown").get_attribute("class") or ""
            )
        )
        dropdown_text = driver.find_element(By.ID, "search-dropdown").text
        assert "Bitcoin" in dropdown_text

    def test_escape_closes_dropdown(self, driver, live_server):
        driver.get(live_server)
        search = _wait(driver).until(
            EC.element_to_be_clickable((By.ID, "search-input"))
        )
        search.click()
        search.send_keys("bit")
        _wait(driver, timeout=5).until(
            lambda d: "hidden" not in (
                d.find_element(By.ID, "search-dropdown").get_attribute("class") or ""
            )
        )
        search.send_keys(Keys.ESCAPE)
        _wait(driver, timeout=3).until(
            lambda d: "hidden" in (
                d.find_element(By.ID, "search-dropdown").get_attribute("class") or ""
            )
        )

    def test_short_query_does_not_show_dropdown(self, driver, live_server):
        driver.get(live_server)
        search = _wait(driver).until(
            EC.element_to_be_clickable((By.ID, "search-input"))
        )
        search.click()
        search.send_keys("bt")   # only 2 chars — below threshold
        time.sleep(0.8)          # wait longer than debounce
        classes = driver.find_element(By.ID, "search-dropdown").get_attribute("class") or ""
        assert "hidden" in classes


# ---------------------------------------------------------------------------
# 4. Login page
# ---------------------------------------------------------------------------

class TestLoginPage:

    def test_login_page_title(self, driver, live_server):
        driver.get(f"{live_server}/login")
        assert "GeckoTools" in driver.title

    def test_username_field_present(self, driver, live_server):
        driver.get(f"{live_server}/login")
        field = _wait(driver).until(
            EC.presence_of_element_located((By.ID, "username"))
        )
        assert field.is_displayed()

    def test_password_field_present(self, driver, live_server):
        driver.get(f"{live_server}/login")
        _wait(driver).until(EC.presence_of_element_located((By.ID, "username")))
        assert driver.find_element(By.ID, "password").is_displayed()

    def test_submit_button_present(self, driver, live_server):
        driver.get(f"{live_server}/login")
        _wait(driver).until(EC.presence_of_element_located((By.ID, "username")))
        btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
        assert btn.is_displayed()

    def test_register_link_present(self, driver, live_server):
        driver.get(f"{live_server}/login")
        _wait(driver).until(EC.presence_of_element_located((By.ID, "username")))
        hrefs = [a.get_attribute("href") for a in driver.find_elements(By.TAG_NAME, "a")]
        assert any("/register" in (h or "") for h in hrefs)

    def test_wrong_credentials_show_error(self, driver, live_server):
        driver.get(f"{live_server}/login")
        _wait(driver).until(EC.presence_of_element_located((By.ID, "username")))
        driver.find_element(By.ID, "username").send_keys("ghost_user")
        driver.find_element(By.ID, "password").send_keys("wrongpass123")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        error = _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "auth-error"))
        )
        assert len(error.text) > 0

    def test_redirect_to_login_when_accessing_portfolio_unauthenticated(
        self, driver, live_server
    ):
        driver.get(f"{live_server}/portfolio")
        _wait(driver).until(EC.url_contains("/login"))
        assert "/login" in driver.current_url


# ---------------------------------------------------------------------------
# 5. Registration flow
# ---------------------------------------------------------------------------

class TestRegistrationFlow:

    def test_register_page_title(self, driver, live_server):
        driver.get(f"{live_server}/register")
        assert "GeckoTools" in driver.title

    def test_register_form_has_all_four_fields(self, driver, live_server):
        driver.get(f"{live_server}/register")
        _wait(driver).until(EC.presence_of_element_located((By.ID, "username")))
        for fid in ("username", "email", "password", "confirm"):
            assert driver.find_element(By.ID, fid).is_displayed(), f"Field #{fid} not visible"

    def test_successful_registration_redirects_to_portfolio(self, driver, live_server):
        _register_user(driver, live_server)
        assert "/portfolio" in driver.current_url

    def test_portfolio_page_renders_after_registration(self, driver, live_server):
        _register_user(driver, live_server)
        assert driver.find_element(By.TAG_NAME, "main").is_displayed()

    def test_short_password_stays_on_register_with_error(self, driver, live_server):
        driver.get(f"{live_server}/register")
        _wait(driver).until(EC.presence_of_element_located((By.ID, "username")))
        driver.find_element(By.ID, "username").send_keys("badpwuser")
        driver.find_element(By.ID, "email").send_keys("badpw@example.com")
        driver.find_element(By.ID, "password").send_keys("short")
        driver.find_element(By.ID, "confirm").send_keys("short")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        error = _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "auth-error"))
        )
        assert error.is_displayed()
        assert "/register" in driver.current_url

    def test_mismatched_passwords_show_error(self, driver, live_server):
        driver.get(f"{live_server}/register")
        _wait(driver).until(EC.presence_of_element_located((By.ID, "username")))
        driver.find_element(By.ID, "username").send_keys("mismatchuser")
        driver.find_element(By.ID, "email").send_keys("mismatch@example.com")
        driver.find_element(By.ID, "password").send_keys("ValidPass123!")
        driver.find_element(By.ID, "confirm").send_keys("DifferentPass!")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        error = _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "auth-error"))
        )
        assert error.is_displayed()


# ---------------------------------------------------------------------------
# 6. Portfolio button and header state after login
# ---------------------------------------------------------------------------

class TestHeaderAfterLogin:

    def test_portfolio_link_visible_before_login(self, driver, live_server):
        driver.get(live_server)
        link = _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "portfolio-header-btn"))
        )
        assert link.is_displayed()

    def test_username_shown_in_header_after_registration(self, driver, live_server):
        username = _register_user(driver, live_server)
        driver.get(live_server)   # go to home page while still logged in
        name_el = _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "header-username"))
        )
        assert name_el.text == username

    def test_logout_button_visible_after_login(self, driver, live_server):
        _register_user(driver, live_server)
        driver.get(live_server)
        btn = _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "btn-logout"))
        )
        assert btn.is_displayed()

    def test_entrar_button_absent_after_login(self, driver, live_server):
        _register_user(driver, live_server)
        driver.get(live_server)
        _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "header-username"))
        )
        assert len(driver.find_elements(By.CLASS_NAME, "btn-login")) == 0

    def test_full_register_logout_login_flow(self, driver, live_server):
        """Register → portfolio accessible → logout → login via form → portfolio again."""
        username = _register_user(driver, live_server)

        # 1. After registration we are on /portfolio — logout button must be there
        _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "btn-logout"))
        )
        driver.find_element(By.CLASS_NAME, "btn-logout").click()

        # 2. Redirected to index — login button is back
        _wait(driver).until(
            EC.presence_of_element_located((By.CLASS_NAME, "btn-login"))
        )
        assert driver.find_element(By.CLASS_NAME, "btn-login").is_displayed()

        # 3. Login with the same credentials
        driver.get(f"{live_server}/login")
        _wait(driver).until(EC.presence_of_element_located((By.ID, "username")))
        driver.find_element(By.ID, "username").send_keys(username)
        driver.find_element(By.ID, "password").send_keys("UIPass123!")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        # 4. Redirected back to portfolio
        _wait(driver).until(EC.url_contains("/portfolio"))
        assert "/portfolio" in driver.current_url
