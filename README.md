# Kosmos - App de objetos interestelares (IaC + Docker + Ansible)

Proyecto de ejemplo que:
- Consulta la API NEO de la NASA (usando DEMO_KEY por defecto).
- Muestra objetos cercanos a la Tierra por fecha.
- Se despliega con Docker + Docker Compose.
- Ansible prepara hosts y lanza el despliegue (inventarios dev/prod).

# Kosmos WebApp 🚀

Aplicación web **Kosmos** construida con **Flask**, **PostgreSQL** y **pgAdmin** en contenedores Docker. Permite consultar información de NEOs (Near Earth Objects) y gestionar datos mediante PostgreSQL.

---

# Requisitos

- [Docker](https://www.docker.com/get-started)  
- [Docker Compose](https://docs.docker.com/compose/install/)  
- [Visual Studio Code (VSC)](https://code.visualstudio.com/)  
- Extensión opcional: **Remote - Containers** en VSC

---

# Levantar los contenedores

Desde la raíz del proyecto donde está `docker-compose.dev.yml`:

```bash
docker-compose -f docker-compose.dev.yml up --build

#Conectar a PostgreSQL desde pgAdmin

- Abre pgAdmin en el navegador: http://localhost:5050

- Inicia sesión con las credenciales del contenedor:

Email	admin@local.com
Password	admin

- Añadir un servidor dentro de pgAdmin:

Haz clic derecho en Servers > Create > Server > General:

Name: Kosmos DB

- En la pestaña Connection:

Host name/address: postgres (nombre del servicio Docker)

Port: 5432

Maintenance database: kosmos_app

Username: kosmos_app_user

Password: secure_app_password

- Haz clic en Save y conecta.

# Si estás usando pgAdmin fuera de Docker, usa localhost como host en lugar de postgres.

- Editar HTML, CSS y añadir archivos desde VSCode

Abre la carpeta del proyecto en VSCode.

Carpetas importantes:

templates/ → archivos HTML

static/ → CSS, JS, imágenes

- Para modificar CSS:

Edita archivos en static/

Guarda cambios y recarga la página en http://localhost:8000

- Para modificar HTML:

Edita archivos en templates/

- Añadir nuevos archivos:

Puedes crear archivos nuevos en static/ o templates/

Asegúrate de referenciarlos correctamente en Flask

Recarga la web para ver los cambios automáticamente.

#Certificados

mkdir -p ./nginx/certs
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout ./nginx/certs/kosmos.key \
  -out ./nginx/certs/kosmos.crt
