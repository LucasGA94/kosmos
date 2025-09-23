from flask import Flask, render_template, request, redirect, url_for
import requests
import os
from datetime import datetime

app = Flask(__name__, template_folder="templates")

NASA_API_KEY = os.getenv("Pcx1Fpj9GRqBjWVTjfswsOda3OYs55vunr9H1gzk", "DEMO_KEY")
NASA_API_URL = "https://api.nasa.gov/neo/rest/v1/feed"

def validate_date(date_str):
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except Exception:
        return False

@app.route("/", methods=["GET", "POST"])
def index():
    results = None
    error = None
    query_date = ""
    if request.method == "POST":
        date = request.form.get("date", "").strip()
        query_date = date
        if not validate_date(date):
            error = "Formato de fecha inválido. Usa YYYY-MM-DD."
        else:
            params = {"start_date": date, "end_date": date, "api_key": NASA_API_KEY}
            try:
                r = requests.get(NASA_API_URL, params=params, timeout=10)
                r.raise_for_status()
                data = r.json()
                results = data.get("near_earth_objects", {}).get(date, [])
            except requests.RequestException as e:
                error = f"Error al consultar la API de la NASA: {e}"
    return render_template("index.html", results=results, error=error, query_date=query_date)

@app.route("/object/<string:name>")
def object_detail(name):
    # Búsqueda sencilla: pedimos la fecha y buscamos en la respuesta (está pensada para demo)
    # En una versión avanzada puedes indexar/guardar resultados y buscar por id
    return f"Detalle del objeto: {name} (pendiente de implementar búsqueda avanzada)"

if __name__ == "__main__":
    port = int(os.getenv("APP_PORT", 8000))
    app.run(host="0.0.0.0", port=port, debug=(os.getenv("FLASK_ENV")=="development"))