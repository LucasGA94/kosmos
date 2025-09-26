from flask import Flask, render_template, request
import requests
import os
from datetime import datetime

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
# Página principal / NEOs
# --------------------
@app.route("/", methods=["GET", "POST"])
@app.route("/neos", methods=["GET", "POST"], endpoint="neos")
def neos():
    results = None
    error = None
    query_date = ""
    if request.method == "POST":
        date = request.form.get("date", "").strip()
        query_date = date
        if not validate_date(date):
            error = "Error. Usa el formato: Año-Mes-Día."
        else:
            params = {"start_date": date, "end_date": date, "api_key": NASA_API_KEY}
            try:
                r = requests.get(NASA_NEO_URL, params=params, timeout=10)
                r.raise_for_status()
                data = r.json()
                results = data.get("near_earth_objects", {}).get(date, [])
            except requests.RequestException as e:
                error = f"Error al consultar la API de la NASA: {e}"
    return render_template("neos.html", results=results, error=error, query_date=query_date)

# --------------------
# Noticias NASA (Image/Video Library API)
# --------------------
# --------------------
# Noticias NASA (Image/Video Library API)
# --------------------
@app.route("/news", endpoint="news")
def news():
    news_data = []
    try:
        # Llamada a la API de imágenes de NASA
        r = requests.get("https://images-api.nasa.gov/search?q=news&media_type=image", timeout=10)
        r.raise_for_status()
        items = r.json().get("collection", {}).get("items", [])[:5]  # Tomamos solo las 5 primeras noticias

        for item in items:
            data = item.get("data", [{}])[0]             # Información de la noticia
            links = item.get("links", [{}])              # Posibles imágenes asociadas
            image_url = links[0].get("href") if links else ""  # URL de la imagen (si existe)
            nasa_id = data.get("nasa_id", "")
            url = f"https://images.nasa.gov/details/{nasa_id}" if nasa_id else "#"

            # Construimos el diccionario de la noticia con imagen
            news_data.append({
                "title": data.get("title", "Sin título"),
                "description": data.get("description", ""),
                "url": url,
                "image": image_url,                   # <-- Nueva línea para la imagen
                "date": data.get("date_created", "")
            })
    except requests.RequestException:
        # En caso de fallo de la API, devolvemos lista vacía
        pass

    # Renderizamos la plantilla pasando la lista de noticias
    return render_template("news.html", news=news_data)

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