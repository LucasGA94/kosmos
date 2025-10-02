from flask import Flask, render_template, request
import requests
import os
from datetime import datetime, timedelta
import math

app = Flask(__name__, template_folder="templates")

# Leer la API key desde una variable de entorno
NASA_API_KEY = os.getenv("NASA_API_KEY")
if not NASA_API_KEY:
    raise ValueError("La variable de entorno NASA_API_KEY no está configurada. "
                     "Ejecuta: export NASA_API_KEY='tu_api_key_real'")

NASA_NEO_URL = "https://api.nasa.gov/neo/rest/v1/feed"
NASA_APOD_URL = "https://api.nasa.gov/planetary/apod"
NASA_DONKI_URL = "https://api.nasa.gov/DONKI/CME"

def validate_date(date_str):
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except Exception:
        return False

def format_date(date_str):
    """Convierte una fecha de YYYY-MM-DD a DD-MM-YYYY."""
    try:
        # Si la fecha incluye parte de hora (formato ISO 8601), extrae solo YYYY-MM-DD
        if "T" in date_str:
            date_str = date_str.split("T")[0]
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        return date_obj.strftime("%d-%m-%Y")
    except (ValueError, TypeError):
        return date_str  # Devuelve la cadena original si no se puede parsear

# --------------------
# Página principal / Búsqueda de NEOs
# --------------------
@app.route("/", methods=["GET", "POST"])
@app.route("/neos", methods=["GET", "POST"], endpoint="neos")
def neos():
    results = None
    error = None
    query_date = ""
    today = datetime.now().strftime("%Y-%m-%d")

    if request.method == "POST":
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
        params = {"start_date": today, "end_date": today, "api_key": NASA_API_KEY}
        try:
            r = requests.get(NASA_NEO_URL, params=params, timeout=10)
            r.raise_for_status()
            data = r.json()
            results = data.get("near_earth_objects", {}).get(today, [])
            query_date = today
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
    current_page = int(request.args.get("page", 1))
    items_per_page = 10
    try:
        current_year = datetime.now().year
        params = {
            "q": "space",
            "media_type": "image",
            "year_start": current_year,
            "year_end": current_year,
            "page": current_page
        }
        r = requests.get("https://images-api.nasa.gov/search", params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
        items = data.get("collection", {}).get("items", [])[:items_per_page]
        
        total_hits = data.get("collection", {}).get("metadata", {}).get("total_hits", 0)
        total_pages = math.ceil(total_hits / items_per_page)
        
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
                    "date": format_date(data.get("date_created", ""))
                })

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
        apod_data["date"] = format_date(apod_data.get("date", ""))
    except requests.RequestException:
        pass
    return render_template("apod.html", apod=apod_data)

# --------------------
# Clima del Espacio (DONKI CME)
# --------------------
@app.route("/space-weather", methods=["GET", "POST"], endpoint="space_weather")
def space_weather():
    cme_data = []
    error = None
    current_page = int(request.args.get("page", 1))
    items_per_page = 10
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)

    try:
        params = {
            "startDate": start_date.strftime("%Y-%m-%d"),
            "endDate": end_date.strftime("%Y-%m-%d"),
            "api_key": NASA_API_KEY
        }
        r = requests.get(NASA_DONKI_URL, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
        
        all_cme_data = []
        for item in data:
            all_cme_data.append({
                "time": format_date(item.get("startTime", "Sin fecha").split("T")[0]),
                "speed": item.get("speed", "Sin datos"),
                "type": item.get("type", "Sin tipo"),
                "note": item.get("note", "Sin descripción"),
                "link": item.get("link", "#")
            })
        
        total_items = len(all_cme_data)
        total_pages = math.ceil(total_items / items_per_page)
        start_index = (current_page - 1) * items_per_page
        end_index = start_index + items_per_page
        cme_data = all_cme_data[start_index:end_index]
        
        if not cme_data and total_items > 0:
            error = "No hay más eventos en esta página."
        elif not all_cme_data:
            error = "No se encontraron eventos de eyecciones de masa coronal en los últimos 30 días."
        
        page_range = range(max(1, current_page - 2), min(total_pages + 1, current_page + 3))

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"

    return render_template("space_weather.html", cme_data=cme_data, error=error,
                         current_page=current_page, total_pages=total_pages, page_range=page_range, total_items=total_items)

# --------------------
# Eventos Cósmicos (APOD de los últimos 20 días)
# --------------------
@app.route("/cosmic", endpoint="cosmic")
def cosmic():
    apod_data = []
    error = None
    current_page = int(request.args.get("page", 1))
    items_per_page = 10
    end_date = datetime.now()
    start_date = end_date - timedelta(days=20)

    try:
        params = {
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d"),
            "api_key": NASA_API_KEY
        }
        r = requests.get(NASA_APOD_URL, params=params, timeout=10)
        r.raise_for_status()
        data = r.json() if isinstance(r.json(), list) else [r.json()]
        
        print(f"APOD API response: {len(data)} items")
        
        all_apod_data = []
        for item in data:
            if item.get("media_type") == "image":
                all_apod_data.append({
                    "title": item.get("title", "Sin título"),
                    "url": item.get("url", ""),
                    "date": format_date(item.get("date", "")),
                    "explanation": item.get("explanation", "")
                })
        
        total_items = len(all_apod_data)
        total_pages = math.ceil(total_items / items_per_page)
        start_index = (current_page - 1) * items_per_page
        end_index = start_index + items_per_page
        apod_data = all_apod_data[start_index:end_index]
        
        print(f"Total images: {total_items}, Total pages: {total_pages}, Current page: {current_page}")
        
        if not apod_data and total_items > 0:
            error = "No hay más imágenes en esta página."
        elif not all_apod_data:
            error = "No se encontraron imágenes para los últimos 20 días."
        
        page_range = range(max(1, current_page - 2), min(total_pages + 1, current_page + 3))

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        print(f"API error: {e}")

    return render_template("cosmic.html", apod_data=apod_data, error=error,
                         current_page=current_page, total_pages=total_pages, page_range=page_range, total_items=total_items)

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