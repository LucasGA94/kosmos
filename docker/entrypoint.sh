#!/bin/bash
# Iniciar la aplicación según el entorno
if [ "$FLASK_ENV" = "development" ]; then
  echo "Arrancando en modo development..."
  python app.py
else
  echo "Arrancando en modo production..."
  gunicorn -w 4 -b 0.0.0.0:8000 app:app
fi