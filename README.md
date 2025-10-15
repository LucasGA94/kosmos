# Kósmos — Aplicación de Objetos Interestelares 🌌

[![Python](https://img.shields.io/badge/Python-3.10-blue)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-2.3-green)](https://flask.palletsprojects.com/)
[![Docker](https://img.shields.io/badge/Docker-Container-blue)](https://www.docker.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-blue)](https://www.postgresql.org/)
[![NASA API](https://img.shields.io/badge/NASA-API-lightgrey)](https://api.nasa.gov/)

**Kosmos** es una aplicación web interactiva desarrollada con Flask que consulta y visualiza información sobre objetos cercanos a la Tierra (NEO), imágenes astronómicas del día (APOD) y eventos de eyecciones de masa coronal (CME) utilizando las APIs de la NASA. La aplicación utiliza PostgreSQL como base de datos para almacenar datos y como caché para optimizar las consultas a la API, mejorando el rendimiento de la web.

## 🚀 Características principales

- **Consulta de NEOs**: Visualiza objetos cercanos a la Tierra por fecha, con detalles como nombre, diámetro estimado, velocidad, distancia de aproximación y si son potencialmente peligrosos.
- **Imágenes APOD**: Muestra la imagen astronómica del día de la NASA, incluyendo título, descripción y fecha, con soporte para consultas históricas.
- **Eventos CME**: Presenta información sobre eyecciones de masa coronal de los últimos 30 días, incluyendo velocidad, tipo y notas asociadas.
- **Almacenamiento en caché**: Utiliza PostgreSQL para almacenar datos obtenidos de las APIs, con un sistema de caché que actualiza los datos cada 24 horas para reducir consultas repetitivas a la NASA.
- **Interfaz web**: Interfaz amigable desarrollada con Flask, HTML, CSS y JavaScript para una experiencia de usuario fluida.
- **Despliegue con Docker**: Empaquetada en contenedores Docker para un despliegue sencillo y escalable.

## 🛠️ Tecnologías utilizadas

- **Backend**: Flask (Python 3.10)
- **Base de datos**: PostgreSQL
- **Frontend**: HTML, CSS, JavaScript
- **Infraestructura**: Docker, Docker Compose

## 🎬 Demo

Accede a la aplicación en [http://localhost:8000](http://localhost:8000) para explorar NEOs, imágenes APOD y eventos CME en tiempo real, con datos optimizados mediante el caché de PostgreSQL.

## ⚙️ Requisitos previos

- Docker
- Docker Compose
- Clave de API de la NASA (puedes usar `DEMO_KEY` para pruebas, pero se recomienda una clave personal para producción)

## 🧩 Ejecución del entorno de desarrollo

1. Clona el repositorio:
   ```bash
   git clone https://github.com/LucasGA94/kosmos.git
   cd kosmos