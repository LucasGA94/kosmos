from flask import Flask, render_template, request
from flask_sqlalchemy import SQLAlchemy
import requests
import os
from datetime import datetime, timedelta
import math
import logging
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type
from sqlalchemy.exc import OperationalError
from sqlalchemy.sql import text
from flask_caching import Cache  # Importar Flask-Caching

# Cargar variables de entorno desde .env
load_dotenv()

# ---------------------
# Configuración app
# ---------------------
app = Flask(__name__, template_folder="templates")

# Configuración de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuración de la base de datos
default_db = 'postgresql://kosmos_app_user:secure_app_password@postgres:5432/kosmos_app'
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', default_db)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ---------------------
# Configuración de la Caché con Redis
# ---------------------
app.config['CACHE_TYPE'] = 'RedisCache'
app.config['CACHE_REDIS_HOST'] = 'redis'  # Nombre del servicio en docker-compose.dev.yml
app.config['CACHE_REDIS_PORT'] = 6379
app.config['CACHE_REDIS_DB'] = 0
app.config['CACHE_REDIS_PASSWORD'] = os.getenv('REDIS_PASSWORD')  # De .env
cache = Cache(app)

# ---------------------
# Modelos
# ---------------------
class ApodImage(db.Model):
    __tablename__ = 'apod_images'
    __table_args__ = {'schema': 'kosmos'}

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255))
    url = db.Column(db.Text)
    date = db.Column(db.Date)
    explanation = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class NewsImage(db.Model):
    __tablename__ = 'news_images'
    __table_args__ = {'schema': 'kosmos'}

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255))
    description = db.Column(db.Text)
    url = db.Column(db.Text, unique=True)
    image = db.Column(db.Text)
    date = db.Column(db.Date)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class CmeEvent(db.Model):
    __tablename__ = 'cme_events'
    __table_args__ = {'schema': 'kosmos'}

    id = db.Column(db.Integer, primary_key=True)
    time = db.Column(db.Date)
    speed = db.Column(db.String(50))
    type = db.Column(db.String(50))
    note = db.Column(db.Text)
    link = db.Column(db.Text, unique=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class NeoObject(db.Model):
    __tablename__ = 'neo_objects'
    __table_args__ = {'schema': 'kosmos'}

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255))
    date = db.Column(db.Date)
    diameter_min_meters = db.Column(db.Float)
    diameter_max_meters = db.Column(db.Float)
    is_hazardous = db.Column(db.Boolean)
    velocity = db.Column(db.Float)
    miss_distance = db.Column(db.Float)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# ---------------------
# Inicialización DB con reintentos
# ---------------------
@retry(stop=stop_after_attempt(5), wait=wait_fixed(5), retry=retry_if_exception_type(OperationalError))
def init_db():
    try:
        with app.app_context():
            logger.info("Intentando conectar a la base de datos y crear el schema 'kosmos'...")
            # Crear esquema si no existe
            with db.engine.begin() as conn:
                conn.execute(text("CREATE SCHEMA IF NOT EXISTS kosmos;"))
            # Crear tablas definidas por SQLAlchemy
            db.create_all()
            logger.info("Schema y tablas creadas (si no existían).")
    except OperationalError as e:
        logger.error(f"Error al conectar a la DB: {e}")
        raise

try:
    init_db()
except Exception as e:
    logger.error(f"Fallo al inicializar la DB después de reintentos: {e}")
    # No hacemos raise final para permitir que la app arranque y muestre errores en logs/plantillas
    # Si prefieres que falle al arrancar, descomenta la siguiente línea:
    # raise

# ---------------------
# Caché y constantes
# ---------------------
APOD_IN_MEMORY_CACHE = {'data': None, 'expiry': datetime.min}
CACHE_DURATION = timedelta(hours=24)

NASA_API_KEY = os.getenv("NASA_API_KEY", "DEMO_KEY")  # DEMO_KEY si no se proporciona
NASA_NEO_URL = "https://api.nasa.gov/neo/rest/v1/feed"
NASA_APOD_URL = "https://api.nasa.gov/planetary/apod"
NASA_DONKI_URL = "https://api.nasa.gov/DONKI/CME"

# ---------------------
# Utilidades
# ---------------------
def validate_date(date_str):
    if not date_str:
        return False
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except Exception:
        return False

def format_date(date_str):
    if not date_str:
        return ""
    try:
        if "T" in date_str:
            date_str = date_str.split("T")[0]
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        return date_obj.strftime("%d-%m-%Y")
    except (ValueError, TypeError):
        return date_str

# ---------------------
# Rutas
# ---------------------
@app.route("/", methods=["GET", "POST"])
@app.route("/neos", methods=["GET", "POST"], endpoint="neos")
@cache.cached(timeout=7200, query_string=True)
def neos():
    logger.info(f"Caché para NEOS: {'hit' if cache.get(request.url) else 'miss'}")
    results = None
    error = None
    query_date = ""
    today = datetime.now().strftime("%Y-%m-%d")

    try:
        cache_expiry = datetime.utcnow() - CACHE_DURATION
        if request.method == "POST":
            date = request.form.get("date", "").strip()
            query_date = date
            if not validate_date(date):
                error = "Error. Usa el formato: AAAA-MM-DD"
            else:
                date_obj = datetime.strptime(date, "%Y-%m-%d").date()
                cached_neos = NeoObject.query.filter(
                    NeoObject.date == date_obj,
                    NeoObject.updated_at >= cache_expiry
                ).all()
                if cached_neos:
                    logger.info(f"Usando cache DB para NEOs en {date}: {len(cached_neos)} objetos")
                    results = [{
                        "name": neo.name,
                        "date": date,
                        "diameter_min": neo.diameter_min_meters,
                        "diameter_max": neo.diameter_max_meters,
                        "is_potentially_hazardous_asteroid": neo.is_hazardous,
                        "velocity": neo.velocity,
                        "miss_distance": neo.miss_distance,
                        "close_approach_data": [{
                            "relative_velocity": {"kilometers_per_second": str(neo.velocity)},
                            "miss_distance": {"kilometers": str(neo.miss_distance)},
                            "close_approach_date": date
                        }]
                    } for neo in cached_neos]
                else:
                    params = {"start_date": date, "end_date": date, "api_key": NASA_API_KEY}
                    r = requests.get(NASA_NEO_URL, params=params, timeout=10)
                    r.raise_for_status()
                    data = r.json()
                    results = data.get("near_earth_objects", {}).get(date, [])
                    for item in results:
                        close_approach = item.get("close_approach_data", [{}])[0]
                        try:
                            velocity = float(close_approach.get("relative_velocity", {}).get("kilometers_per_second", 0.0) or 0.0)
                        except (ValueError, TypeError):
                            velocity = 0.0
                        try:
                            miss_distance = float(close_approach.get("miss_distance", {}).get("kilometers", 0.0) or 0.0)
                        except (ValueError, TypeError):
                            miss_distance = 0.0

                        existing_neo = NeoObject.query.filter_by(name=item.get("name"), date=date_obj).first()
                        if not existing_neo:
                            new_neo = NeoObject(
                                name=item.get("name"),
                                date=date_obj,
                                diameter_min_meters=item.get("estimated_diameter", {}).get("meters", {}).get("estimated_diameter_min", 0.0),
                                diameter_max_meters=item.get("estimated_diameter", {}).get("meters", {}).get("estimated_diameter_max", 0.0),
                                is_hazardous=item.get("is_potentially_hazardous_asteroid", False),
                                velocity=velocity,
                                miss_distance=miss_distance
                            )
                            db.session.add(new_neo)
                    try:
                        db.session.commit()
                        logger.info(f"Datos de NEOs para {date} guardados en la DB")
                    except Exception as e:
                        db.session.rollback()
                        logger.error(f"Error guardando NEOs: {e}")
        else:
            date_obj = datetime.now().date()
            cached_neos = NeoObject.query.filter(
                NeoObject.date == date_obj,
                NeoObject.updated_at >= cache_expiry
            ).all()
            if cached_neos:
                logger.info(f"Usando cache DB para NEOs hoy: {len(cached_neos)} objetos")
                results = [{
                    "name": neo.name,
                    "date": today,
                    "diameter_min": neo.diameter_min_meters,
                    "diameter_max": neo.diameter_max_meters,
                    "is_potentially_hazardous_asteroid": neo.is_hazardous,
                    "velocity": neo.velocity,
                    "miss_distance": neo.miss_distance,
                    "close_approach_data": [{
                        "relative_velocity": {"kilometers_per_second": str(neo.velocity)},
                        "miss_distance": {"kilometers": str(neo.miss_distance)},
                        "close_approach_date": today
                    }]
                } for neo in cached_neos]
            else:
                params = {"start_date": today, "end_date": today, "api_key": NASA_API_KEY}
                r = requests.get(NASA_NEO_URL, params=params, timeout=10)
                r.raise_for_status()
                data = r.json()
                results = data.get("near_earth_objects", {}).get(today, [])
                for item in results:
                    close_approach = item.get("close_approach_data", [{}])[0]
                    try:
                        velocity = float(close_approach.get("relative_velocity", {}).get("kilometers_per_second", 0.0) or 0.0)
                    except (ValueError, TypeError):
                        velocity = 0.0
                    try:
                        miss_distance = float(close_approach.get("miss_distance", {}).get("kilometers", 0.0) or 0.0)
                    except (ValueError, TypeError):
                        miss_distance = 0.0

                    existing_neo = NeoObject.query.filter_by(name=item.get("name"), date=date_obj).first()
                    if not existing_neo:
                        new_neo = NeoObject(
                            name=item.get("name"),
                            date=date_obj,
                            diameter_min_meters=item.get("estimated_diameter", {}).get("meters", {}).get("estimated_diameter_min", 0.0),
                            diameter_max_meters=item.get("estimated_diameter", {}).get("meters", {}).get("estimated_diameter_max", 0.0),
                            is_hazardous=item.get("is_potentially_hazardous_asteroid", False),
                            velocity=velocity,
                            miss_distance=miss_distance
                        )
                        db.session.add(new_neo)
                try:
                    db.session.commit()
                    logger.info(f"Datos de NEOs para {today} guardados en la DB")
                except Exception as e:
                    db.session.rollback()
                    logger.error(f"Error guardando NEOs: {e}")

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        logger.error(error)
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /neos: {e}")
        db.session.rollback()

    return render_template("neos.html", results=results, error=error, query_date=query_date, today=today)

@app.route("/news", endpoint="news")
@cache.cached(timeout=7200, query_string=True)
def news():
    logger.info(f"Caché para News: {'hit' if cache.get(request.url) else 'miss'}")
    news_data = []
    error = None
    current_page = int(request.args.get("page", 1))
    items_per_page = 10
    total_items = 0
    total_pages = 1
    page_range = range(1, 2)
    try:
        cache_expiry = datetime.utcnow() - CACHE_DURATION
        logger.info("Verificando caché para noticias...")
        
        cached_news_count = NewsImage.query.filter(NewsImage.updated_at >= cache_expiry).count()
        
        if cached_news_count > 0:
            logger.info(f"Usando cache DB para noticias: {cached_news_count} items")
            total_items = cached_news_count
            total_pages = max(math.ceil(total_items / items_per_page), 1)
            offset = (current_page - 1) * items_per_page
            
            news_from_db = NewsImage.query.filter(NewsImage.updated_at >= cache_expiry)\
                .order_by(NewsImage.date.desc()).limit(items_per_page).offset(offset).all()

            news_data = [{
                "title": item.title,
                "description": item.description,
                "url": item.url,
                "image": item.image,
                "date": format_date(item.date.strftime("%Y-%m-%d") if item.date else "")
            } for item in news_from_db]
        else:
            logger.info("No hay cache para noticias, consultando API de NASA images")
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
            total_items = int(total_hits or len(items))
            total_pages = max(math.ceil(total_items / items_per_page), 1)

            if not items:
                error = "No se encontraron noticias recientes para el año actual."
            else:
                for item in items:
                    d = item.get("data", [{}])[0]
                    links = item.get("links", [{}])
                    image_url = links[0].get("href") if links and isinstance(links, list) and links[0] else ""
                    nasa_id = d.get("nasa_id", "")
                    url = f"https://images.nasa.gov/details/{nasa_id}" if nasa_id else "#"

                    date_str = d.get("date_created", "")
                    try:
                        date_obj = datetime.strptime(date_str.split("T")[0], "%Y-%m-%d").date()
                    except (ValueError, TypeError):
                        date_obj = None

                    news_entry = {
                        "title": d.get("title", "Sin título"),
                        "description": d.get("description", ""),
                        "url": url,
                        "image": image_url,
                        "date": format_date(date_str)
                    }
                    news_data.append(news_entry)

                    existing_news = NewsImage.query.filter_by(url=url).first()
                    if not existing_news:
                        new_news = NewsImage(
                            title=news_entry["title"],
                            description=news_entry["description"],
                            url=news_entry["url"],
                            image=news_entry["image"],
                            date=date_obj
                        )
                        db.session.add(new_news)
                try:
                    db.session.commit()
                    logger.info("Noticias guardadas en DB.")
                except Exception as e:
                    db.session.rollback()
                    logger.error(f"Error guardando noticias: {e}")

        page_range = range(max(1, current_page - 2), min(total_pages + 1, current_page + 3))

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        logger.error(error)
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /news: {e}")
        db.session.rollback()

    return render_template("news.html", news=news_data, error=error,
                           current_page=current_page, total_pages=total_pages, page_range=page_range)

@app.route("/apod", endpoint="apod")
@cache.cached(timeout=7200)
def apod():
    logger.info(f"Caché para APOD: {'hit' if cache.get(request.url) else 'miss'}")
    apod_data = None
    error = None
    global APOD_IN_MEMORY_CACHE

    try:
        if APOD_IN_MEMORY_CACHE['data'] and datetime.utcnow() < APOD_IN_MEMORY_CACHE['expiry']:
            logger.info("APOD: usando cache en memoria")
            return render_template("apod.html", apod=APOD_IN_MEMORY_CACHE['data'], error=None)

        today_date = datetime.utcnow().date()
        cache_expiry_db = datetime.utcnow() - CACHE_DURATION
        cached_apod = ApodImage.query.filter(
            ApodImage.updated_at >= cache_expiry_db,
            ApodImage.date == today_date
        ).first()

        if cached_apod:
            logger.info("APOD: usando cache en DB")
            apod_data = {
                "title": cached_apod.title,
                "url": cached_apod.url,
                "media_type": "image",
                "explanation": cached_apod.explanation,
                "date": format_date(cached_apod.date.strftime("%Y-%m-%d") if cached_apod.date else "")
            }
        else:
            logger.info("APOD: consultando API de NASA")
            r = requests.get(NASA_APOD_URL, params={"api_key": NASA_API_KEY}, timeout=10)
            r.raise_for_status()
            api_data = r.json()
            apod_data = {
                "title": api_data.get("title", "Sin título"),
                "url": api_data.get("url", ""),
                "media_type": api_data.get("media_type", "image"),
                "explanation": api_data.get("explanation", ""),
                "date": format_date(api_data.get("date", ""))
            }

            try:
                date_str = api_data.get("date", "")
                try:
                    date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
                except (ValueError, TypeError):
                    date_obj = None

                if apod_data["media_type"] in ("image", "video"):
                    existing_apod = ApodImage.query.filter_by(date=date_obj).first()
                    if existing_apod:
                        existing_apod.title = apod_data["title"]
                        existing_apod.url = apod_data["url"]
                        existing_apod.explanation = apod_data["explanation"]
                    else:
                        new_apod = ApodImage(
                            title=apod_data["title"],
                            url=apod_data["url"],
                            date=date_obj,
                            explanation=apod_data["explanation"]
                        )
                        db.session.add(new_apod)
                    db.session.commit()
                    logger.info("APOD guardado en DB")
            except Exception as e:
                db.session.rollback()
                logger.error(f"Error guardando APOD: {e}")

        if apod_data:
            APOD_IN_MEMORY_CACHE['data'] = apod_data
            APOD_IN_MEMORY_CACHE['expiry'] = datetime.utcnow() + CACHE_DURATION
            logger.info("APOD: cache en memoria actualizada")

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        logger.error(error)
        return render_template("apod.html", apod=None, error=error)
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /apod: {e}")
        db.session.rollback()
        return render_template("apod.html", apod=None, error=error)

    return render_template("apod.html", apod=apod_data, error=None)

@app.route("/space-weather", methods=["GET", "POST"], endpoint="space_weather")
@cache.cached(timeout=7200, query_string=True)
def space_weather():
    logger.info(f"Caché para Space Weather: {'hit' if cache.get(request.url) else 'miss'}")
    cme_data = []
    error = None
    current_page = int(request.args.get("page", 1))
    items_per_page = 10
    total_items = 0
    total_pages = 1
    page_range = range(1, 2)
    try:
        cache_expiry = datetime.utcnow() - CACHE_DURATION
        start_date = datetime.utcnow() - timedelta(days=30)
        end_date = datetime.utcnow()

        cached_cme_count = CmeEvent.query.filter(
            CmeEvent.updated_at >= cache_expiry,
            CmeEvent.time >= start_date.date()
        ).count()

        if cached_cme_count > 0:
            logger.info(f"Usando cache DB para CME: {cached_cme_count} items")
            total_items = cached_cme_count
            total_pages = max(math.ceil(total_items / items_per_page), 1)
            offset = (current_page - 1) * items_per_page
            
            cached_cme = CmeEvent.query.filter(
                CmeEvent.updated_at >= cache_expiry,
                CmeEvent.time >= start_date.date()
            ).order_by(CmeEvent.time.desc()).limit(items_per_page).offset(offset).all()

            cme_data = [{
                "time": format_date(item.time.strftime("%Y-%m-%d") if item.time else ""),
                "speed": item.speed,
                "type": item.type,
                "note": item.note,
                "link": item.link
            } for item in cached_cme]
        else:
            logger.info("No hay cache para CME, consultando API de NASA")
            params = {
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "api_key": NASA_API_KEY
            }
            r = requests.get(NASA_DONKI_URL, params=params, timeout=10)
            r.raise_for_status()
            data = r.json() or []

            all_cme_data = []
            for item in data:
                date_str = item.get("startTime", "").split("T")[0] if item.get("startTime") else ""
                try:
                    date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
                except (ValueError, TypeError):
                    date_obj = None

                cme_entry = {
                    "time": format_date(date_str),
                    "speed": item.get("speed", "Sin datos"),
                    "type": item.get("type", "Sin tipo"),
                    "note": item.get("note", "Sin descripción"),
                    "link": item.get("link", "#")
                }
                all_cme_data.append(cme_entry)

                existing_cme = CmeEvent.query.filter_by(link=cme_entry["link"]).first()
                if not existing_cme:
                    new_cme = CmeEvent(
                        time=date_obj,
                        speed=cme_entry["speed"],
                        type=cme_entry["type"],
                        note=cme_entry["note"],
                        link=cme_entry["link"]
                    )
                    db.session.add(new_cme)
            try:
                db.session.commit()
                logger.info("CME guardados en DB")
            except Exception as e:
                db.session.rollback()
                logger.error(f"Error guardando CME: {e}")

            total_items = len(all_cme_data)
            total_pages = max(math.ceil(total_items / items_per_page), 1)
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
        logger.error(error)
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /space-weather: {e}")
        db.session.rollback()

    return render_template("space_weather.html", cme_data=cme_data, error=error,
                           current_page=current_page, total_pages=total_pages, page_range=page_range, total_items=total_items)

@app.route("/cosmic", endpoint="cosmic")
@cache.cached(timeout=7200, query_string=True)
def cosmic():
    logger.info(f"Caché para Cosmic: {'hit' if cache.get(request.url) else 'miss'}")
    apod_data = []
    error = None
    current_page = int(request.args.get("page", 1))
    items_per_page = 10
    total_items = 0
    total_pages = 1
    page_range = range(1, 2)
    try:
        cache_expiry = datetime.utcnow() - CACHE_DURATION
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=20)

        cached_apod_count = ApodImage.query.filter(
            ApodImage.updated_at >= cache_expiry,
            ApodImage.date >= start_date.date(),
            ApodImage.date <= end_date.date()
        ).count()

        if cached_apod_count > 0:
            logger.info(f"Usando cache DB para Cosmic: {cached_apod_count} items")
            total_items = cached_apod_count
            total_pages = max(math.ceil(total_items / items_per_page), 1)
            offset = (current_page - 1) * items_per_page

            cached_apod = ApodImage.query.filter(
                ApodImage.updated_at >= cache_expiry,
                ApodImage.date >= start_date.date(),
                ApodImage.date <= end_date.date()
            ).order_by(ApodImage.date.desc()).limit(items_per_page).offset(offset).all()
            
            apod_data = [{
                "title": item.title,
                "url": item.url,
                "date": format_date(item.date.strftime("%Y-%m-%d") if item.date else ""),
                "explanation": item.explanation
            } for item in cached_apod]
        else:
            logger.info("No hay cache para Cosmic, consultando API de NASA")
            params = {
                "start_date": start_date.strftime("%Y-%m-%d"),
                "end_date": end_date.strftime("%Y-%m-%d"),
                "api_key": NASA_API_KEY
            }
            r = requests.get(NASA_APOD_URL, params=params, timeout=10)
            r.raise_for_status()
            data = r.json()
            if isinstance(data, list):
                api_items = data
            else:
                api_items = [data]

            all_apod_data = []
            for item in api_items:
                if item.get("media_type") in ("image", "video"):
                    date_str = item.get("date", "")
                    try:
                        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
                    except (ValueError, TypeError):
                        date_obj = None

                    apod_entry = {
                        "title": item.get("title", "Sin título"),
                        "url": item.get("url", ""),
                        "date": format_date(date_str),
                        "explanation": item.get("explanation", "")
                    }
                    all_apod_data.append(apod_entry)

                    existing_image = ApodImage.query.filter_by(date=date_obj).first()
                    if not existing_image:
                        new_image = ApodImage(
                            title=apod_entry["title"],
                            url=apod_entry["url"],
                            date=date_obj,
                            explanation=apod_entry["explanation"]
                        )
                        db.session.add(new_image)
            try:
                db.session.commit()
                logger.info("APODs guardados en DB")
            except Exception as e:
                db.session.rollback()
                logger.error(f"Error guardando APODs: {e}")

            total_items = len(all_apod_data)
            total_pages = max(math.ceil(total_items / items_per_page), 1)
            start_index = (current_page - 1) * items_per_page
            end_index = start_index + items_per_page
            apod_data = all_apod_data[start_index:end_index]

            if not apod_data and total_items > 0:
                error = "No hay más imágenes en esta página."
            elif not all_apod_data:
                error = "No se encontraron imágenes para los últimos 20 días."

        page_range = range(max(1, current_page - 2), min(total_pages + 1, current_page + 3))
        logger.info(f"Total imágenes: {total_items}, Total páginas: {total_pages}, Página actual: {current_page}")

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        logger.error(error)
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /cosmic: {e}")
        db.session.rollback()

    return render_template("cosmic.html", apod_data=apod_data, error=error,
                           current_page=current_page, total_pages=total_pages, page_range=page_range, total_items=total_items)

@app.route("/object/<string:name>", endpoint="object_detail")
@cache.cached(timeout=86400)  # Caché más larga para detalles estáticos
def object_detail(name):
    try:
        neo = NeoObject.query.filter_by(name=name).first()
        if not neo:
            logger.warning(f"No se encontró el objeto: {name}")
            return render_template("object_detail.html", error=f"No se encontró el objeto: {name}", neo=None)
        neo_data = {
            "name": neo.name,
            "date": format_date(neo.date.strftime("%Y-%m-%d") if neo.date else ""),
            "diameter_min": neo.diameter_min_meters,
            "diameter_max": neo.diameter_max_meters,
            "is_hazardous": neo.is_hazardous,
            "velocity": neo.velocity,
            "miss_distance": neo.miss_distance
        }
        return render_template("object_detail.html", neo=neo_data, error=None)
    except Exception as e:
        logger.error(f"Error en /object/{name}: {e}")
        return render_template("object_detail.html", error=f"Error al cargar los detalles: {e}", neo=None)

# ---------------------
# Round Robin Health Check
# ---------------------
import socket

@app.route("/")
def home():
    return "✅ Flask funcionando correctamente"

@app.route("/instance")
def instance():
    hostname = socket.gethostname()
    return f"🛰️ Servidor: {hostname}"

# ---------------------
# Arranque
# ---------------------
if __name__ == "__main__":
    port = int(os.getenv("APP_PORT", 8000))
    debug_flag = os.getenv("FLASK_DEBUG", "0") in ("1", "true", "True")
    app.run(host="0.0.0.0", port=port, debug=debug_flag)