#!/bin/bash
# Script seguro para macOS/Homebrew y PEP 668

# 1️⃣ Crear y activar entorno virtual
if [ ! -d ".venv" ]; then
    echo "⚙️ Creando entorno virtual .venv..."
    python3 -m venv .venv
fi
source .venv/bin/activate

# 2️⃣ Instalar paquetes solo en el venv
for pkg in flask requests; do
    if ! python3 -c "import $pkg" &>/dev/null; then
        echo "📦 Instalando $pkg en el venv..."
        python3 -m pip install "$pkg"
    fi
done

# 3️⃣ Exportar variables de entorno
export NASA_API_KEY='Pcx1Fpj9GRqBjWVTjfswsOda3OYs55vunr9H1gzk'
export FLASK_APP=app.py
export FLASK_ENV=development
export APP_PORT=8000

# 4️⃣ Arrancar Flask
echo "🚀 Iniciando Flask en http://127.0.0.1:${APP_PORT} ..."
python3 -m flask run --host=0.0.0.0 --port=${APP_PORT}