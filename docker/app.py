from flask import Flask, render_template, request
from flask_sqlalchemy import SQLAlchemy
import requests
import os
from datetime import datetime, timedelta
import math
import logging
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()

app = Flask(__name__, template_folder="templates")

# Configuración de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuración de la base de datos
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'postgresql://kosmos_app_user:secure_app_password@kosmos_postgres:5432/kosmos_app')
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
    diameter_min = db.Column(db.Float)
    diameter_max = db.Column(db.Float)
    is_hazardous = db.Column(db.Boolean)
    velocity = db.Column(db.Float)
    miss_distance = db.Column(db.Float)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# Crear las tablas al iniciar la aplicación
with app.app_context():
    db.create_all()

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
        return date_obj.strftime("%d-%m-%YYY")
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
        if request.method == "POST":
            date = request.form.get("date", "").strip()
            query_date = date
            if not validate_date(date):
                error = "Error. Usa el formato: DD-MM-AAAA"
            else:
                try:
                    date_obj = datetime.strptime(date, "%Y-%m-%d").date()
                    cached_neos = NeoObject.query.filter(
                        NeoObject.date == date_obj,
                        NeoObject.updated_at >= cache_expiry
                    ).all()
                    
                    if cached_neos:
                        logger.info(f"Using cached NEO data for {date}: {len(cached_neos)} objects")
                        results = [{
                            "name": neo.name,
                            "estimated_diameter": {
                                "kilometers": {
                                    "estimated_diameter_min": neo.diameter_min,
                                    "estimated_diameter_max": neo.diameter_max
                                }
                            },
                            "is_potentially_hazardous_asteroid": neo.is_hazardous,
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
                            existing_neo = NeoObject.query.filter_by(name=item.get("name"), date=date_obj).first()
                            if not existing_neo:
                                new_neo = NeoObject(
                                    name=item.get("name"),
                                    date=date_obj,
                                    diameter_min=item.get("estimated_diameter", {}).get("kilometers", {}).get("estimated_diameter_min", 0.0),
                                    diameter_max=item.get("estimated_diameter", {}).get("kilometers", {}).get("estimated_diameter_max", 0.0),
                                    is_hazardous=item.get("is_potentially_hazardous_asteroid", False),
                                    velocity=float(close_approach.get("relative_velocity", {}).get("kilometers_per_second", 0.0)),
                                    miss_distance=float(close_approach.get("miss_distance", {}).get("kilometers", 0.0))
                                )
                                db.session.add(new_neo)
                        db.session.commit()
                except requests.RequestException as e:
                    error = f"Error al consultar la API de la NASA: {e}"
                    logger.error(f"NEO API error: {e}")
                except Exception as e:
                    error = f"Error inesperado: {e}"
                    logger.error(f"Unexpected error in /neos: {e}")
                    db.session.rollback()
        else:
            date_obj = datetime.now().date()
            cached_neos = NeoObject.query.filter(
                NeoObject.date == date_obj,
                NeoObject.updated_at >= cache_expiry
            ).all()
            
            if cached_neos:
                logger.info(f"Using cached NEO data for {today}: {len(cached_neos)} objects")
                results = [{
                    "name": neo.name,
                    "estimated_diameter": {
                        "kilometers": {
                            "estimated_diameter_min": neo.diameter_min,
                            "estimated_diameter_max": neo.diameter_max
                        }
                    },
                    "is_potentially_hazardous_asteroid": neo.is_hazardous,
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
                    existing_neo = NeoObject.query.filter_by(name=item.get("name"), date=date_obj).first()
                    if not existing_neo:
                        new_neo = NeoObject(
                            name=item.get("name"),
                            date=date_obj,
                            diameter_min=item.get("estimated_diameter", {}).get("kilometers", {}).get("estimated_diameter_min", 0.0),
                            diameter_max=item.get("estimated_diameter", {}).get("kilometers", {}).get("estimated_diameter_max", 0.0),
                            is_hazardous=item.get("is_potentially_hazardous_asteroid", False),
                            velocity=float(close_approach.get("relative_velocity", {}).get("kilometers_per_second", 0.0)),
                            miss_distance=float(close_approach.get("miss_distance", {}).get("kilometers", 0.0))
                        )
                        db.session.add(new_neo)
                db.session.commit()
                query_date = today

    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Unexpected error in /neos: {e}")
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
        cached_news = NewsImage.query.filter(NewsImage.updated_at >= cache_expiry).order_by(NewsImage.date.desc()).all()
        
        if len(cached_news) >= items_per_page:
            logger.info(f"Using cached news data: {len(cached_news)} items")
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
        
        page_range = range(max(1, current_page - 2), min(total_pages + 1, current_page + 3))

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        logger.error(f"News API error: {e}")
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Unexpected error in /news: {e}")
        db.session.rollback()

    return render_template("news.html", news=news_data, error=error, 
                         current_page=current_page, total_pages=total_pages, page_range=page_range)

@app.route("/apod", endpoint="apod")
def apod():
    apod_data = None
    try:
        cache_expiry = datetime.utcnow() - timedelta(hours=24)
        cached_apod = ApodImage.query.filter(ApodImage.updated_at >= cache_expiry, 
                                            ApodImage.date == datetime.now().date()).first()
        
        if cached_apod:
            logger.info("Using cached APOD data")
            apod_data = {
                "title": cached_apod.title,
                "url": cached_apod.url,
                "date": format_date(cached_apod.date.strftime("%Y-%m-%d") if cached_apod.date else ""),
                "explanation": cached_apod.explanation
            }
        else:
            r = requests.get(NASA_APOD_URL, params={"api_key": NASA_API_KEY}, timeout=10)
            r.raise_for_status()
            apod_data = r.json()
            
            date_str = apod_data.get("date", "")
            try:
                date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
            except (ValueError, TypeError):
                date_obj = None
                
            apod_data["date"] = format_date(date_str)
            
            if apod_data.get("media_type") == "image":
                existing_apod = ApodImage.query.filter_by(url=apod_data["url"]).first()
                if not existing_apod:
                    new_apod = ApodImage(
                        title=apod_data.get("title", "Sin título"),
                        url=apod_data.get("url", ""),
                        date=date_obj,
                        explanation=apod_data.get("explanation", "")
                    )
                    db.session.add(new_apod)
                    db.session.commit()
        
    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        logger.error(f"APOD API error: {e}")
    except Exception as e:
        logger.error(f"Unexpected error in /apod: {e}")
        db.session.rollback()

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
        cached_cme = CmeEvent.query.filter(CmeEvent.updated_at >= cache_expiry, 
                                          CmeEvent.time >= start_date.date()).order_by(CmeEvent.time.desc()).all()
        
        if len(cached_cme) >= items_per_page:
            logger.info(f"Using cached CME data: {len(cached_cme)} items")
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
        logger.error(f"CME API error: {e}")
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Unexpected error in /space-weather: {e}")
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
        cached_apod = ApodImage.query.filter(
            ApodImage.updated_at >= cache_expiry,
            ApodImage.date >= start_date.date(),
            ApodImage.date <= end_date.date()
        ).order_by(ApodImage.date.desc()).all()
        
        if len(cached_apod) >= items_per_page:
            logger.info(f"Using cached APOD data: {len(cached_apod)} items")
            apod_data = [{
                "title": item.title,
                "url": item.url,
                "date": format_date(item.date.strftime("%Y-%m-%d") if item.date else ""),
                "explanation": item.explanation
            } for item in cached_apod[(current_page-1)*items_per_page:current_page*items_per_page]]
            total_items = len(cached_apod)
            total_pages = max(math.ceil(total_items / items_per_page), 1)
        else:
            params = {
                "start_date": start_date.strftime("%Y-%m-%d"),
                "end_date": end_date.strftime("%Y-%m-%d"),
                "api_key": NASA_API_KEY
            }
            r = requests.get(NASA_APOD_URL, params=params, timeout=10)
            r.raise_for_status()
            data = r.json() if isinstance(r.json(), list) else [r.json()]
            
            logger.info(f"APOD API response: {len(data)} items")
            
            all_apod_data = []
            for item in data:
                if item.get("media_type") == "image":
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
                    
                    existing_image = ApodImage.query.filter_by(url=apod_entry["url"]).first()
                    if not existing_image:
                        new_image = ApodImage(
                            title=apod_entry["title"],
                            url=apod_entry["url"],
                            date=date_obj,
                            explanation=apod_entry["explanation"]
                        )
                        db.session.add(new_image)
            
            db.session.commit()
            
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
        
        logger.info(f"Total images: {total_items}, Total pages: {total_pages}, Current page: {current_page}")

    except requests.RequestException as e:
        error = f"Error al consultar la API de la NASA: {e}"
        logger.error(f"APOD API error: {e}")
    except Exception as e:
        error = f"Error inesperado: {e}"
        logger.error(f"Unexpected error in /cosmic: {e}")
        db.session.rollback()

    return render_template("cosmic.html", apod_data=apod_data, error=error,
                         current_page=current_page, total_pages=total_pages, page_range=page_range, total_items=total_items)

@app.route("/object/<string:name>", endpoint="object_detail")
def object_detail(name):
    return f"Detalle del objeto: {name} (pendiente de implementar búsqueda avanzada)"

if __name__ == "__main__":
    port = int(os.getenv("APP_PORT", 8000))
    app.run(host="0.0.0.0", port=port, debug=(os.getenv("FLASK_ENV")=="development"))