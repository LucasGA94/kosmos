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

# Cargar variables de entorno desde .env
load_dotenv()

app = Flask(__name__, template_folder="templates")

# Configuración de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuración de la base de datos
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'postgresql://kosmos_app_user:secure_app_password@postgres:5432/kosmos_app')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Modelos para las tablas de PostgreSQL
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
    url = db.Column(db.Text)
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
    link = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class NeoObject(db.Model):
    __tablename__ = 'neo_objects'
    __table_args__ = {'schema': 'kosmos'}
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255))
    date = db.Column(db.Date)
    diameter_min_meters = db.Column(db.Float)  # Cambiado a metros
    diameter_max_meters = db.Column(db.Float)  # Cambiado a metros
    is_hazardous = db.Column(db.Boolean)
    velocity = db.Column(db.Float)
    miss_distance = db.Column(db.Float)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# Función para inicializar la base de datos con reintentos
@retry(stop=stop_after_attempt(5), wait=wait_fixed(5), retry=retry_if_exception_type(OperationalError))
def init_db():
    try:
        with app.app_context():
            logger.info("Intentando conectar a la base de datos y crear el schema 'kosmos'...")
            
            # 1. Crear el esquema 'kosmos' si no existe
            # db.engine.begin() maneja la conexión y la transacción.
            with db.engine.begin() as connection:
                connection.execute(text("CREATE SCHEMA IF NOT EXISTS kosmos;"))
                logger.info("Schema 'kosmos' creado exitosamente (o ya existía).")
            
            # 2. Crear las tablas dentro del esquema 'kosmos'
            logger.info("Intentando crear tablas dentro del schema 'kosmos'...")
            db.create_all()
            logger.info("Tablas creadas exitosamente o ya existían.")
            
    except OperationalError as e:
        logger.error(f"Error al conectar a la base de datos: {e}")
        raise
# Ejecutar inicialización con reintentos
try:
    init_db()
except Exception as e:
    logger.error(f"Fallo al inicializar la base de datos después de reintentos: {e}")
    raise

# ===============================================
# CONFIGURACIÓN DE CACHÉ EN MEMORIA PARA APOD (Cambio A)
# ===============================================
APOD_IN_MEMORY_CACHE = {
    'data': None,
    'expiry': datetime.min
}
CACHE_DURATION = timedelta(hours=24) # Duración del caché en memoria y DB

# Leer la API key
NASA_API_KEY = os.getenv("NASA_API_KEY")
if not NASA_API_KEY:
    raise ValueError("La variable de entorno NASA_API_KEY no está configurada.")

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
    try:
        if "T" in date_str:
            date_str = date_str.split("T")[0]
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        return date_obj.strftime("%d-%m-%Y")
    except (ValueError, TypeError):
        return date_str

@app.route("/", methods=["GET", "POST"])
@app.route("/neos", methods=["GET", "POST"], endpoint="neos")
def neos():
    results = None
    error = None
    query_date = ""
    today = datetime.now().strftime("%Y-%m-%d")

    try:
        cache_expiry = datetime.utcnow() - timedelta(hours=24)
        logger.info(f"Verificando caché para NEOs con expiry: {cache_expiry}")
        if request.method == "POST":
            date = request.form.get("date", "").strip()
            query_date = date
            if not validate_date(date):
                error = "Error. Usa el formato: AAAA-MM-DD"
            else:
                try:
                    date_obj = datetime.strptime(date, "%Y-%m-%d").date()
                    cached_neos = NeoObject.query.filter(
                        NeoObject.date == date_obj,
                        NeoObject.updated_at >= cache_expiry
                    ).all()
                    
                    if cached_neos:
                        logger.info(f"Usando datos de caché para NEOs en {date}: {len(cached_neos)} objetos")
                        # --- INICIO DE CORRECCIÓN EN LA RECONSTRUCCIÓN DEL OBJETO ---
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
                        # --- FIN DE CORRECCIÓN EN LA RECONSTRUCCIÓN DEL OBJETO ---
                    else:
                        logger.info(f"No hay caché para {date}, consultando API de la NASA")
                        params = {"start_date": date, "end_date": date, "api_key": NASA_API_KEY}
                        r = requests.get(NASA_NEO_URL, params=params, timeout=10)
                        r.raise_for_status()
                        data = r.json()
                        results = data.get("near_earth_objects", {}).get(date, [])
                        
                        for item in results:
                            close_approach = item.get("close_approach_data", [{}])[0]
                            existing_neo = NeoObject.query.filter_by(name=item.get("name"), date=date_obj).first()
                            if not existing_neo:
                                new_neo = NeoObject(
                                    name=item.get("name"),
                                    date=date_obj,
                                    diameter_min_meters=item.get("estimated_diameter", {}).get("meters", {}).get("estimated_diameter_min", 0.0),
                                    diameter_max_meters=item.get("estimated_diameter", {}).get("meters", {}).get("estimated_diameter_max", 0.0),
                                    is_hazardous=item.get("is_potentially_hazardous_asteroid", False),
                                    velocity=float(close_approach.get("relative_velocity", {}).get("kilometers_per_second", 0.0)),
                                    miss_distance=float(close_approach.get("miss_distance", {}).get("kilometers", 0.0))
                                )
                                db.session.add(new_neo)
                        db.session.commit()
                        logger.info(f"Datos de NEOs para {date} guardados en la base de datos")
                except requests.RequestException as e:
                    error = f"Error al consultar la API de la NASA: {e}"
                    logger.error(f"Error en la API de NEOs: {e}")
                except Exception as e:
                    error = f"Error inesperado: {e}"
                    logger.error(f"Error inesperado en /neos: {e}")
                    db.session.rollback()
        else:
            date_obj = datetime.now().date()
            cached_neos = NeoObject.query.filter(
                NeoObject.date == date_obj,
                NeoObject.updated_at >= cache_expiry
            ).all()
            
            if cached_neos:
                logger.info(f"Usando datos de caché para NEOs en {today}: {len(cached_neos)} objetos")
                # --- INICIO DE CORRECCIÓN EN LA RECONSTRUCCIÓN DEL OBJETO ---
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
                # --- FIN DE CORRECCIÓN EN LA RECONSTRUCCIÓN DEL OBJETO ---
            else:
                logger.info(f"No hay caché para {today}, consultando API de la NASA")
                params = {"start_date": today, "end_date": today, "api_key": NASA_API_KEY}
                r = requests.get(NASA_NEO_URL, params=params, timeout=10)
                r.raise_for_status()
                data = r.json()
                results = data.get("near_earth_objects", {}).get(today, [])
                
                for item in results:
                    close_approach = item.get("close_approach_data", [{}])[0]
                    existing_neo = NeoObject.query.filter_by(name=item.get("name"), date=date_obj).first()
                    if not existing_neo:
                        new_neo = NeoObject(
                            name=item.get("name"),
                            date=date_obj,
                            diameter_min_meters=item.get("estimated_diameter", {}).get("meters", {}).get("estimated_diameter_min", 0.0),
                            diameter_max_meters=item.get("estimated_diameter", {}).get("meters", {}).get("estimated_diameter_max", 0.0),
                            is_hazardous=item.get("is_potentially_hazardous_asteroid", False),
                            velocity=float(close_approach.get("relative_velocity", {}).get("kilometers_per_second", 0.0)),
                            miss_distance=float(close_approach.get("miss_distance", {}).get("kilometers", 0.0))
                        )
                        db.session.add(new_neo)
                db.session.commit()
                logger.info(f"Datos de NEOs para {today} guardados en la base de datos")
                query_date = today

    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /neos: {e}")
        db.session.rollback()

    return render_template("neos.html", results=results, error=error, query_date=query_date, today=today)

@app.route("/news", endpoint="news")
def news():
    news_data = []
    error = None
    current_page = int(request.args.get("page", 1))
    items_per_page = 10
    try:
        cache_expiry = datetime.utcnow() - timedelta(hours=24)
        logger.info(f"Verificando caché para noticias con expiry: {cache_expiry}")
        cached_news = NewsImage.query.filter(NewsImage.updated_at >= cache_expiry).order_by(NewsImage.date.desc()).all()
        
        if len(cached_news) >= items_per_page:
            logger.info(f"Usando datos de caché para noticias: {len(cached_news)} items")
            news_data = [{
                "title": item.title,
                "description": item.description,
                "url": item.url,
                "image": item.image,
                "date": format_date(item.date.strftime("%Y-%m-%d") if item.date else "")
            } for item in cached_news[(current_page-1)*items_per_page:current_page*items_per_page]]
            total_items = len(cached_news)
            total_pages = max(math.ceil(total_items / items_per_page), 1)
        else:
            logger.info("No hay suficiente caché para noticias, consultando API de la NASA")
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
            total_pages = max(math.ceil(total_hits / items_per_page), 1)
            
            if not items:
                error = "No se encontraron noticias recientes para el año actual."
            else:
                for item in items:
                    data = item.get("data", [{}])[0]
                    links = item.get("links", [{}])
                    image_url = links[0].get("href") if links else ""
                    nasa_id = data.get("nasa_id", "")
                    url = f"https://images.nasa.gov/details/{nasa_id}" if nasa_id else "#"
                    
                    date_str = data.get("date_created", "")
                    try:
                        date_obj = datetime.strptime(date_str.split("T")[0], "%Y-%m-%d").date()
                    except (ValueError, TypeError):
                        date_obj = None
                    
                    news_entry = {
                        "title": data.get("title", "Sin título"),
                        "description": data.get("description", ""),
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
                
                db.session.commit()
                logger.info(f"Datos de noticias para el año {current_year} guardados en la base de datos")
        
        page_range = range(max(1, current_page - 2), min(total_pages + 1, current_page + 3))

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        logger.error(f"Error en la API de noticias: {e}")
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /news: {e}")
        db.session.rollback()

    return render_template("news.html", news=news_data, error=error, 
                         current_page=current_page, total_pages=total_pages, page_range=page_range)

@app.route("/apod", endpoint="apod")
def apod():
    apod_data = None
    global APOD_IN_MEMORY_CACHE # Cambio B: Declarar global para modificar el caché en memoria

    try:
        # 1. Verificar CACHÉ EN MEMORIA
        if APOD_IN_MEMORY_CACHE['data'] is not None and datetime.now() < APOD_IN_MEMORY_CACHE['expiry']:
            logger.info("APOD (single): Usando datos de caché en memoria.")
            # Si el caché en memoria es válido, retornar inmediatamente
            return render_template("apod.html", apod=APOD_IN_MEMORY_CACHE['data'])


        # 2. Si no está en memoria, verificar CACHÉ EN BASE DE DATOS
        today_date = datetime.now().date()
        cache_expiry_db = datetime.utcnow() - CACHE_DURATION
        
        logger.info(f"APOD (single): Verificando caché en DB con expiry: {cache_expiry_db}")
        
        cached_apod = ApodImage.query.filter(
            ApodImage.updated_at >= cache_expiry_db, 
            ApodImage.date == today_date
        ).first()
        
        if cached_apod:
            logger.info("APOD (single): Usando datos de caché de la DB.")
            # Reconstruir el objeto apod_data para la respuesta
            apod_data = {
                "title": cached_apod.title,
                "url": cached_apod.url,
                "media_type": "image", 
                "explanation": cached_apod.explanation
            }
        else:
            # 3. Si no está en DB, CONSULTAR API
            logger.info("APOD (single): No hay caché, consultando API de la NASA")
            r = requests.get(NASA_APOD_URL, params={"api_key": NASA_API_KEY}, timeout=10)
            r.raise_for_status()
            api_data = r.json()
            apod_data = api_data # Usar directamente los datos de la API para construir la respuesta

            # 4. GUARDAR O ACTUALIZAR EN DB
            date_str = apod_data.get("date", "")
            try:
                date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
            except (ValueError, TypeError):
                date_obj = None
                
            apod_data["date"] = format_date(date_str)
            
            # Solo guardamos imágenes en la tabla ApodImage y solo si es el tipo esperado
            if apod_data.get("media_type") in ("image", "video"): # APOD puede ser video
                # Buscar por fecha, que es el identificador único para el APOD diario
                existing_apod = ApodImage.query.filter_by(date=date_obj).first() 
                
                if existing_apod:
                    # Actualizar si ya existe para asegurar que 'updated_at' se refresque
                    existing_apod.title = apod_data.get("title", "Sin título")
                    existing_apod.url = apod_data.get("url", "")
                    existing_apod.explanation = apod_data.get("explanation", "")
                else:
                    # Insertar nuevo registro
                    new_apod = ApodImage(
                        title=apod_data.get("title", "Sin título"),
                        url=apod_data.get("url", ""),
                        date=date_obj,
                        explanation=apod_data.get("explanation", "")
                    )
                    db.session.add(new_apod)
                db.session.commit()
                logger.info(f"APOD (single): Datos para {date_str} guardados/actualizados en la base de datos")
            
        # 5. ACTUALIZAR CACHÉ EN MEMORIA (si obtuvimos datos)
        if apod_data:
            APOD_IN_MEMORY_CACHE['data'] = apod_data
            APOD_IN_MEMORY_CACHE['expiry'] = datetime.now() + CACHE_DURATION
            logger.info("APOD (single): Cache en memoria actualizado.")
        
    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        logger.error(f"Error en la API de APOD: {e}")
        return render_template("apod.html", apod=None, error=error)
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /apod: {e}")
        db.session.rollback()
        return render_template("apod.html", apod=None, error=error)

    return render_template("apod.html", apod=apod_data)


@app.route("/space-weather", methods=["GET", "POST"], endpoint="space_weather")
def space_weather():
    cme_data = []
    error = None
    current_page = int(request.args.get("page", 1))
    items_per_page = 10
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)

    try:
        cache_expiry = datetime.utcnow() - timedelta(hours=24)
        logger.info(f"Verificando caché para CME con expiry: {cache_expiry}")
        cached_cme = CmeEvent.query.filter(CmeEvent.updated_at >= cache_expiry, 
                                          CmeEvent.time >= start_date.date()).order_by(CmeEvent.time.desc()).all()
        
        if len(cached_cme) >= items_per_page:
            logger.info(f"Usando datos de caché para CME: {len(cached_cme)} items")
            cme_data = [{
                "time": format_date(item.time.strftime("%Y-%m-%d") if item.time else ""),
                "speed": item.speed,
                "type": item.type,
                "note": item.note,
                "link": item.link
            } for item in cached_cme[(current_page-1)*items_per_page:current_page*items_per_page]]
            total_items = len(cached_cme)
            total_pages = max(math.ceil(total_items / items_per_page), 1)
        else:
            logger.info("No hay suficiente caché para CME, consultando API de la NASA")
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
                date_str = item.get("startTime", "").split("T")[0]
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
            
            db.session.commit()
            logger.info(f"Datos de CME para {start_date} a {end_date} guardados en la base de datos")
            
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
        logger.error(f"Error en la API de CME: {e}")
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /space-weather: {e}")
        db.session.rollback()

    return render_template("space_weather.html", cme_data=cme_data, error=error,
                         current_page=current_page, total_pages=total_pages, page_range=page_range, total_items=total_items)

@app.route("/cosmic", endpoint="cosmic")
def cosmic():
    apod_data = []
    error = None
    current_page = int(request.args.get("page", 1))
    items_per_page = 10
    end_date = datetime.now()
    start_date = end_date - timedelta(days=20)

    try:
        cache_expiry = datetime.utcnow() - timedelta(hours=24)
        logger.info(f"Verificando caché para APOD (cosmic) con expiry: {cache_expiry}")
        cached_apod = ApodImage.query.filter(
            ApodImage.updated_at >= cache_expiry,
            ApodImage.date >= start_date.date(),
            ApodImage.date <= end_date.date()
        ).order_by(ApodImage.date.desc()).all()
        
        if len(cached_apod) >= items_per_page:
            logger.info(f"Usando datos de caché para APOD: {len(cached_apod)} items")
            apod_data = [{
                "title": item.title,
                "url": item.url,
                "date": format_date(item.date.strftime("%Y-%m-%d") if item.date else ""),
                "explanation": item.explanation
            } for item in cached_apod[(current_page-1)*items_per_page:current_page*items_per_page]]
            total_items = len(cached_apod)
            total_pages = max(math.ceil(total_items / items_per_page), 1)
        else:
            logger.info("No hay suficiente caché para APOD, consultando API de la NASA")
            params = {
                "start_date": start_date.strftime("%Y-%m-%d"),
                "end_date": end_date.strftime("%Y-%m-%d"),
                "api_key": NASA_API_KEY
            }
            r = requests.get(NASA_APOD_URL, params=params, timeout=10)
            r.raise_for_status()
            data = r.json() if isinstance(r.json(), list) else [r.json()]
            
            logger.info(f"Respuesta de la API de APOD: {len(data)} items")
            
            all_apod_data = []
            for item in data:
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
                    
                    existing_image = ApodImage.query.filter_by(date=date_obj).first() # Buscar por fecha
                    if not existing_image:
                        new_image = ApodImage(
                            title=apod_entry["title"],
                            url=apod_entry["url"],
                            date=date_obj,
                            explanation=apod_entry["explanation"]
                        )
                        db.session.add(new_image)
            
            db.session.commit()
            logger.info(f"Datos de APOD para {start_date} a {end_date} guardados en la base de datos")
            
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
        logger.error(f"Error en la API de APOD: {e}")
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Error inesperado en /cosmic: {e}")
        db.session.rollback()

    return render_template("cosmic.html", apod_data=apod_data, error=error,
                         current_page=current_page, total_pages=total_pages, page_range=page_range, total_items=total_items)

@app.route("/object/<string:name>", endpoint="object_detail")
def object_detail(name):
    try:
        neo = NeoObject.query.filter_by(name=name).first()
        if not neo:
            logger.warning(f"No se encontró el objeto: {name}")
            return render_template("object_detail.html", error=f"No se encontró el objeto: {name}", neo=None)
        logger.info(f"Cargando detalles para el objeto: {name}")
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

if __name__ == "__main__":
    port = int(os.getenv("APP_PORT", 8000))
    app.run(host="0.0.0.0", port=port, debug=(os.getenv("FLASK_ENV") == "development"))