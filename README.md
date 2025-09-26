# Kosmos - App de objetos interestelares (IaC + Docker + Ansible)

Proyecto de ejemplo que:
- Consulta la API NEO de la NASA (usando DEMO_KEY por defecto).
- Muestra objetos cercanos a la Tierra por fecha.
- Se despliega con Docker + Docker Compose.
- Ansible prepara hosts y lanza el despliegue (inventarios dev/prod).

## Quickstart (desarrollo local)

1. Clona el repo.
2. Copia el archivo `.env.dev` a `.env` si quieres:
   ```bash
   cp .env.dev .env

#FLASK_ENV=development APP_PORT=8000 python3 app.py