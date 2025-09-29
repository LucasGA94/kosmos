from flask import Flask, render_template, request
import requests
import os
from datetime import datetime
import math

app = Flask(__name__, template_folder="templates")

# Leer la API key desde una variable de entorno
NASA_API_KEY = os.getenv("NASA_API_KEY")
if not NASA_API_KEY:
    raise ValueError("La variable de entorno NASA_API_KEY no está configurada. "
                     "Ejecuta: export NASA_API_KEY='tu_api_key_real'")

NASA_NEO_URL = "https://api.nasa.gov/neo/rest/v1/feed"
NASA_APOD_URL = f"https://api.nasa.gov/planetary/apod"

def validate_date(date_str):
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except Exception:
        return False

# --------------------
# Página principal / Búsqueda de NEOs
# --------------------
@app.route("/", methods=["GET", "POST"])
@app.route("/neos", methods=["GET", "POST"], endpoint="neos")
def neos():
    results = None
    error = None
    query_date = ""
    today = datetime.now().strftime("%Y-%m-%d")  # Fecha actual en formato YYYY-MM-DD

    if request.method == "POST":
        # Manejo del formulario (búsqueda de fecha específica)
        date = request.form.get("date", "").strip()
        query_date = date
        if not validate_date(date):
            error = "Error. Usa el formato: DD-MM-AAAA"
        else:
            params = {"start_date": date, "end_date": date, "api_key": NASA_API_KEY}
            try:
                r = requests.get(NASA_NEO_URL, params=params, timeout=10)
                r.raise_for_status()
                data = r.json()
                results = data.get("near_earth_objects", {}).get(date, [])
            except requests.RequestException as e:
                error = f"Error al consultar la API de la NASA: {e}"
    else:
        # Para GET, mostrar NEOs del día actual
        params = {"start_date": today, "end_date": today, "api_key": NASA_API_KEY}
        try:
            r = requests.get(NASA_NEO_URL, params=params, timeout=10)
            r.raise_for_status()
            data = r.json()
            results = data.get("near_earth_objects", {}).get(today, [])
            query_date = today  # Mostrar fecha actual en el input
        except requests.RequestException as e:
            error = f"Error al consultar la API de la NASA: {e}"

    return render_template("neos.html", results=results, error=error, query_date=query_date, today=today)

# --------------------
# Noticias NASA (Image/Video Library API)
# --------------------
@app.route("/news", endpoint="news")
def news():
    news_data = []
    error = None
    current_page = int(request.args.get("page", 1))  # Página actual desde la URL, default=1
    items_per_page = 10  # Mostrar 10 noticias por página
    try:
        # Llamada a la API con paginación
        current_year = datetime.now().year
        params = {
            "q": "space",
            "media_type": "image",
            "year_start": current_year,
            "year_end": current_year,
            "page": current_page
        }
        r = requests.get("https://images-api.nasa.gov/search", params=params, timeout=10)
        # Depuración (descomenta si necesitas inspeccionar):
        # print(f"URL: {r.url}")
        # print(f"Status: {r.status_code}")
        # print(f"Response: {r.json()}")
        r.raise_for_status()
        data = r.json()
        items = data.get("collection", {}).get("items", [])[:items_per_page]
        
        # Calcular total de páginas
        total_hits = data.get("collection", {}).get("metadata", {}).get("total_hits", 0)
        total_pages = math.ceil(total_hits / items_per_page)  # Corregido: items_per_page
        
        if not items:
            error = "No se encontraron noticias recientes para el año actual."
        else:
            for item in items:
                data = item.get("data", [{}])[0]
                links = item.get("links", [{}])
                image_url = links[0].get("href") if links else ""
                nasa_id = data.get("nasa_id", "")
                url = f"https://images.nasa.gov/details/{nasa_id}" if nasa_id else "#"

                news_data.append({
                    "title": data.get("title", "Sin título"),
                    "description": data.get("description", ""),
                    "url": url,
                    "image": image_url,
                    "date": data.get("date_created", "")
                })

        # Generar rango de páginas para mostrar (máximo 5 páginas alrededor de la actual)
        page_range = range(max(1, current_page - 2), min(total_pages + 1, current_page + 3))

    except requests.Timeout:
        error = "Tiempo de espera agotado al consultar la API de NASA."
    except requests.HTTPError as e:
        error = f"Error HTTP al consultar la API de NASA: {e}"
    except requests.RequestException as e:
        error = f"Error al consultar la API de NASA: {e}"

    return render_template("news.html", news=news_data, error=error, 
                         current_page=current_page, total_pages=total_pages, page_range=page_range)

# --------------------
# Foto del día APOD
# --------------------
@app.route("/apod", endpoint="apod")
def apod():
    apod_data = None
    try:
        r = requests.get(NASA_APOD_URL, params={"api_key": NASA_API_KEY}, timeout=10)
        r.raise_for_status()
        apod_data = r.json()
    except requests.RequestException:
        pass
    return render_template("apod.html", apod=apod_data)

# --------------------
# Detalle de objeto NEO
# --------------------
@app.route("/object/<string:name>", endpoint="object_detail")
def object_detail(name):
    return f"Detalle del objeto: {name} (pendiente de implementar búsqueda avanzada)"

# --------------------
if __name__ == "__main__":
    port = int(os.getenv("APP_PORT", 8000))
    app.run(host="0.0.0.0", port=port, debug=(os.getenv("FLASK_ENV")=="development"))