from flask import Flask, render_template, jsonify
import requests

app = Flask(__name__)

COINGECKO_URL = "https://api.coingecko.com/api/v3/coins/markets"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/top-cryptos")
def top_cryptos():
    params = {
        "vs_currency": "eur",
        "order": "market_cap_desc",
        "per_page": 20,
        "page": 1,
        "sparkline": False,
    }
    try:
        response = requests.get(COINGECKO_URL, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        return jsonify(data)
    except requests.exceptions.Timeout:
        return jsonify({"error": "La solicitud a CoinGecko ha tardado demasiado."}), 504
    except requests.exceptions.HTTPError as e:
        return jsonify({"error": f"Error HTTP: {e.response.status_code}"}), 502
    except requests.exceptions.RequestException as e:
        return jsonify({"error": "No se pudo conectar con la API de CoinGecko."}), 502
    except Exception:
        return jsonify({"error": "Error interno del servidor."}), 500


if __name__ == "__main__":
    app.run(debug=True)
