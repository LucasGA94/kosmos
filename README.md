🌌 Kosmos — App de Objetos Interestelares (IaC + Docker + Ansible)

Kosmos es una aplicación web interactiva que muestra información sobre objetos cercanos a la Tierra (NEOs, Near Earth Objects) obtenida de la API oficial de la NASA.
El proyecto está diseñado como ejemplo práctico de Infraestructura como Código (IaC) utilizando Docker, Docker Compose y Ansible para la automatización del despliegue en entornos dev y prod.

📌 Tabla de contenido

Características

Tecnologías

Demo

Requisitos

Ejecución

Conectar PostgreSQL con pgAdmin

Editar HTML, CSS y contenido

Certificados locales (opcional)

Objetivo

🚀 Características principales

Consulta la API NEO de la NASA (usa DEMO_KEY por defecto).

Visualiza objetos cercanos a la Tierra por fecha.

Arquitectura basada en contenedores con Flask, PostgreSQL y pgAdmin.

Despliegue automatizado mediante Docker Compose.

Ansible prepara hosts y lanza despliegues según inventarios (dev / prod).

Estructura modular y escalable, fácil de mantener y ampliar.

🛰️ Tecnologías utilizadas

Backend: Flask (Python)

Base de datos: PostgreSQL

Gestión de BBDD: pgAdmin

Infraestructura: Docker, Docker Compose, Ansible

Frontend: HTML, CSS, JavaScript

IDE recomendado: Visual Studio Code (+ extensión Remote - Containers)

🎬 Demo

Visualiza información de NEOs en tiempo real y gestiona la base de datos desde contenedores Docker.

Ejecutar la app localmente:

docker-compose -f docker-compose.dev.yml up --build


App Flask: http://localhost:8000

pgAdmin: http://localhost:5050

(Opcional: agrega una captura o GIF de la app aquí para que el README sea más visual.)

⚙️ Requisitos previos

Docker

Docker Compose

Visual Studio Code

Extensión opcional: Remote - Containers

🧩 Ejecución del entorno de desarrollo

Desde la raíz del proyecto:

docker-compose -f docker-compose.dev.yml up --build


Esto levantará los contenedores de:

App Flask (puerto 8000)

PostgreSQL

pgAdmin (puerto 5050)

🗄️ Conectar a PostgreSQL desde pgAdmin

Abre pgAdmin
 y accede con:

Email: admin@local.com
Password: admin


Crear un nuevo servidor:

General → Name: Kosmos DB

Connection →

Host name/address: postgres (si usas Docker)
o localhost (si pgAdmin está fuera de Docker)

Port: 5432

Maintenance database: kosmos_app

Username: kosmos_app_user

Password: secure_app_password

Guarda y conéctate.

🎨 Editar HTML, CSS y contenido web

Abre el proyecto en VSCode.

Estructura relevante:

templates/ → Archivos HTML

static/ → CSS, JS, imágenes

Cambios:

Modifica CSS y HTML según necesites.

Guarda y recarga http://localhost:8000
.

Añade nuevos archivos en static/ o templates/ asegurándote de referenciarlos correctamente en Flask.

🔐 Certificados locales (opcional)
mkdir -p ./nginx/certs
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout ./nginx/certs/kosmos.key \
  -out ./nginx/certs/kosmos.crt


Esto permite probar HTTPS localmente.

🌠 Objetivo del proyecto

Kosmos sirve como ejemplo educativo para:

Desplegar aplicaciones web en contenedores usando Docker Compose.

Automatizar la preparación de hosts y despliegues con Ansible.

Integrar APIs públicas (NASA NEO API) en proyectos web.

Mostrar buenas prácticas de Infraestructura como Código (IaC) y modularidad en proyectos Python.
