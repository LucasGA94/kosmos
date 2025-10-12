#!/usr/bin/env bash
set -e

# Export port for frameworks that use it
export PORT=${APP_PORT:-8000}

# Si estamos en desarrollo, usar el servidor de Flask;
# en prod se espera que docker-compose override lance gunicorn.
if [ "${FLASK_ENV}" = "development" ]; then
  echo "Arrancando en modo development..."
  python app.py
else
  echo "Entrypoint: no se ha especificado comando; salir."
  exec "$@"
fi