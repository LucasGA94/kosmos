# 🌌 Kosmos — App de Objetos Interestelares (IaC + Docker + Ansible) 🌌

[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://www.python.org/)  
[![Flask](https://img.shields.io/badge/Flask-2.3-green)](https://flask.palletsprojects.com/)  
[![Docker](https://img.shields.io/badge/Docker-Container-blue)](https://www.docker.com/)  
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-blue)](https://www.postgresql.org/)  

**Kosmos** es una aplicación web interactiva que muestra información sobre objetos cercanos a la Tierra (*NEOs*, *Near Earth Objects*) obtenida de la API oficial de la **NASA**.  
El proyecto combina buenas prácticas de **Infraestructura como Código (IaC)** con **Docker**, **Docker Compose** y **Ansible**, mostrando un despliegue reproducible para entornos *dev* y *prod*.  

---

## 📌 Tabla de contenido
- [Características](#características-principales)  
- [Tecnologías](#tecnologías-utilizadas)  
- [Demo](#demo)  
- [Requisitos](#requisitos-previos)  
- [Ejecución](#ejecución-del-entorno-de-desarrollo)  
- [Conectar PostgreSQL con pgAdmin](#conectar-a-postgresql-desde-pgadmin)  
- [Editar HTML, CSS y contenido](#editar-html-css-y-contenido-web)  
- [Añadir nuevos archivos](#añadir-nuevos-archivos)  
- [Certificados locales (opcional)](#certificados-locales-opcional)  
- [Objetivo](#objetivo-del-proyecto)

---

## 🚀 Características principales
- Consulta la **API NEO de la NASA** (usa `DEMO_KEY` por defecto).  
- Visualiza objetos cercanos a la Tierra por fecha.  
- Arquitectura basada en contenedores con **Flask**, **PostgreSQL** y **pgAdmin**.  
- Despliegue automatizado mediante **Docker Compose**.  
- **Ansible** prepara hosts y lanza despliegues según inventarios (`dev` / `prod`).  
- Estructura modular y escalable, fácil de mantener y ampliar.

---

## 🛰️ Tecnologías utilizadas
- **Backend:** Flask (Python)  
- **Base de datos:** PostgreSQL  
- **Gestión de BBDD:** pgAdmin  
- **Infraestructura:** Docker, Docker Compose, Ansible  
- **Frontend:** HTML, CSS, JavaScript  
- **IDE recomendado:** Visual Studio Code (+ extensión *Remote - Containers*)

---

## 🎬 Demo
> Visualiza información de NEOs en tiempo real y gestiona la base de datos desde contenedores Docker.  

- App Flask: [http://localhost:8000](http://localhost:8000)  
- pgAdmin: [http://localhost:5050](http://localhost:5050)  

*(Opcional: agrega una captura o GIF de la app aquí para que el README sea más visual.)*

---

## ⚙️ Requisitos previos
- Docker  
- Docker Compose  
- Visual Studio Code  
- Extensión opcional: Remote - Containers

---

## 🧩 Ejecución del entorno de desarrollo
Desde la raíz del proyecto:

```bash
docker-compose -f docker-compose.dev.yml up --build
