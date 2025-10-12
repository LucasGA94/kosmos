from flask import Flask, render_template, request
import requests
import os
from datetime import datetime, timedelta
import math
import psycopg2
import json
from urllib.parse import urlencode

app = Flask(__name__, template_folder="templates", static_folder="static")

# Leer la API key desde una variable de entorno
NASA_API_KEY = os.getenv("NASA_API_KEY")
if not NASA_API_KEY:
    raise ValueError("La variable de entorno NASA_API_KEY no está configurada. "
                     "Ejecuta: export NASA_API_KEY='tu_api_key_real'")

# Configuración de la base de datos PostgreSQL
DB_HOST = os.getenv("DB_HOST", "db")
DB_NAME = os.getenv("DB_NAME", "nasa_cache")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
DB_PORT = os.getenv("DB_PORT", "5432")

# URLs de las APIs de NASA
NASA_NEO_URL = "https://api.nasa.gov/neo/rest/v1/feed"
NASA_APOD_URL = "https://api.nasa.gov/planetary/apod"
NASA_DONKI_URL = "https://api.nasa.gov/DONKI/CME"
NASA_IMAGE_SEARCH_URL = "https://images-api.nasa.gov/search"

# Conexión a la base de datos
def get_db_connection():
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            port=DB_PORT
        )
        return conn
    except psycopg2.Error as e:
        print(f"Error al conectar a la base de datos: {e}")
        return None

# Crear la tabla cache si no existe
def init_db():
    conn = get_db_connection()
    if not conn:
        print("No se pudo conectar a la base de datos para inicializarla")
        return
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS cache (
                    cache_key VARCHAR(255) PRIMARY KEY,
                    data JSONB NOT NULL,
                    expires_at TIMESTAMP NOT NULL
                );
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_cache_expires_at ON cache (expires_at);
            """)
            conn.commit()
    except psycopg2.Error as e:
        print(f"Error al inicializar la base de datos: {e}")
    finally:
        conn.close()

# Función para obtener datos del caché
def get_cached_data(cache_key):
    conn = get_db_connection()
    if not conn:
        return None
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT data FROM cache WHERE cache_key = %s AND expires_at > %s",
                (cache_key, datetime.now())
            )
            result = cur.fetchone()
            if result:
                return result[0]  # JSONB is already a Python dict
            return None
    except psycopg2.Error as e:
        print(f"Error al consultar el caché: {e}")
        return None
    finally:
        conn.close()

# Función para almacenar datos en el caché
def set_cached_data(cache_key, data):
    conn = get_db_connection()
    if not conn:
        return
    try:
        with conn.cursor() as cur:
            expires_at = datetime.now() + timedelta(hours=24)
            cur.execute(
                "INSERT INTO cache (cache_key, data, expires_at) VALUES (%s, %s, %s) "
                "ON CONFLICT (cache_key) DO UPDATE SET data = %s, expires_at = %s",
                (cache_key, json.dumps(data), expires_at, json.dumps(data), expires_at)
            )
            conn.commit()
    except psycopg2.Error as e:
        print(f"Error al guardar en el caché: {e}")
    finally:
        conn.close()

def validate_date(date_str):
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except Exception:
        return False

def format_date(date_str):
    """Convierte una fecha de YYYY-MM-DD a DD-MM-YYYY."""
    try:
        if "T" in date_str:
            date_str = date_str.split("T")[0]
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        return date_obj.strftime("%d-%m-%Y")
    except (ValueError, TypeError):
        return date_str

# Inicializar la base de datos al arrancar la aplicación
init_db()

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
            error = "Error. Usa el formato: YYYY-MM-DD"
        else:
            cache_key = f"neo_{date}"
            cached_data = get_cached_data(cache_key)
            if cached_data:
                results = cached_data.get("near_earth_objects", {}).get(date, [])
            else:
                params = {"start_date": date, "end_date": date, "api_key": NASA_API_KEY}
                try:
                    r = requests.get(NASA_NEO_URL, params=params, timeout=10)
                    r.raise_for_status()
                    data = r.json()
                    results = data.get("near_earth_objects", {}).get(date, [])
                    set_cached_data(cache_key, data)
                except requests.RequestException as e:
                    error = f"Error al consultar la API de la NASA: {e}"
    else:
        cache_key = f"neo_{today}"
        cached_data = get_cached_data(cache_key)
        if cached_data:
            results = cached_data.get("near_earth_objects", {}).get(today, [])
            query_date = today
        else:
            params = {"start_date": today, "end_date": today, "api_key": NASA_API_KEY}
            try:
                r = requests.get(NASA_NEO_URL, params=params, timeout=10)
                r.raise_for_status()
                data = r.json()
                results = data.get("near_earth_objects", {}).get(today, [])
                set_cached_data(cache_key, data)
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
        cache_key = f"news_{urlencode(params)}"
        cached_data = get_cached_data(cache_key)
        if cached_data:
            news_data = cached_data["news"]
            total_pages = cached_data["total_pages"]
            page_range = cached_data["page_range"]
        else:
            r = requests.get(NASA_IMAGE_SEARCH_URL, params=params, timeout=10)
            r.raise_for_status()
            data = r.json()
            items = data.get("collection", {}).get("items", [])[:items_per_page]
            
            total_hits = data.get("collection", {}).get("metadata", {}).get("total_hits", 0)
            total_pages = math.ceil(total_hits / items_per_page)
            
            if not items:
                error = "No se encontraron noticias recientes para el año actual."
            else:
                for item in items:
                    data_item = item.get("data", [{}])[0]
                    links = item.get("links", [{}])
                    image_url = links[0].get("href") if links else ""
                    nasa_id = data_item.get("nasa_id", "")
                    url = f"https://images.nasa.gov/details/{nasa_id}" if nasa_id else "#"
                    news_data.append({
                        "title": data_item.get("title", "Sin título"),
                        "description": data_item.get("description", ""),
                        "url": url,
                        "image": image_url,
                        "date": format_date(data_item.get("date_created", ""))
                    })
                page_range = range(max(1, current_page - 2), min(total_pages + 1, current_page + 3))
                set_cached_data(cache_key, {
                    "news": news_data,
                    "total_pages": total_pages,
                    "page_range": list(page_range)
                })

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"

    return render_template("news.html", news=news_data, error=error, 
                         current_page=current_page, total_pages=total_pages, page_range=page_range)

# --------------------
# Foto del día APOD
# --------------------
@app.route("/apod", endpoint="apod")
def apod():
    apod_data = None
    cache_key = "apod_today"
    cached_data = get_cached_data(cache_key)
    if cached_data:
        apod_data = cached_data
    else:
        try:
            r = requests.get(NASA_APOD_URL, params={"api_key": NASA_API_KEY}, timeout=10)
            r.raise_for_status()
            apod_data = r.json()
            apod_data["date"] = format_date(apod_data.get("date", ""))
            set_cached_data(cache_key, apod_data)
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

    cache_key = f"cme_{start_date.strftime('%Y-%m-%d')}_{end_date.strftime('%Y-%m-%d')}"
    cached_data = get_cached_data(cache_key)
    if cached_data:
        cme_data = cached_data["cme_data"]
        total_pages = cached_data["total_pages"]
        page_range = cached_data["page_range"]
        total_items = cached_data["total_items"]
    else:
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
            set_cached_data(cache_key, {
                "cme_data": cme_data,
                "total_pages": total_pages,
                "page_range": list(page_range),
                "total_items": total_items
            })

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

    cache_key = f"cosmic_{start_date.strftime('%Y-%m-%d')}_{end_date.strftime('%Y-%m-%d')}"
    cached_data = get_cached_data(cache_key)
    if cached_data:
        apod_data = cached_data["apod_data"]
        total_pages = cached_data["total_pages"]
        page_range = cached_data["page_range"]
        total_items = cached_data["total_items"]
    else:
        try:
            params = {
                "start_date": start_date.strftime("%Y-%m-%d"),
                "end_date": end_date.strftime("%Y-%m-%d"),
                "api_key": NASA_API_KEY
            }
            r = requests.get(NASA_APOD_URL, params=params, timeout=10)
            r.raise_for_status()
            data = r.json() if isinstance(r.json(), list) else [r.json()]
            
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
            
            if not apod_data and total_items > 0:
                error = "No hay más imágenes en esta página."
            elif not all_apod_data:
                error = "No se encontraron imágenes para los últimos 20 días."
            
            page_range = range(max(1, current_page - 2), min(total_pages + 1, current_page + 3))
            set_cached_data(cache_key, {
                "apod_data": apod_data,
                "total_pages": total_pages,
                "page_range": list(page_range),
                "total_items": total_items
            })

        except requests.RequestException as e:
            error = f"Error al consultar la API de la NASA: {e}"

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