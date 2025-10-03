terraform {
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
    postgresql = {
      source  = "cyrilgdn/postgresql"
      version = "~> 1.21"
    }
  }
}

provider "docker" {}

provider "postgresql" {
  host            = docker_container.postgres_container.network_data[0].ip_address
  port            = 5432
  username        = var.postgres_user
  password        = var.postgres_password
  database        = var.postgres_db
  sslmode         = "disable"
  connect_timeout = 15
}

variable "postgres_user" {
  description = "Usuario de PostgreSQL"
  type        = string
  default     = "kosmos_app_user"
}

variable "postgres_password" {
  description = "Contraseña de PostgreSQL"
  type        = string
  sensitive   = true
  default     = "secure_app_password"
}

variable "postgres_db" {
  description = "Nombre de la base de datos"
  type        = string
  default     = "kosmos_app"
}

resource "docker_network" "kosmos_network" {
  name = "kosmos_network"
}

resource "docker_volume" "postgres_data" {
  name = "postgres_data"
}

resource "docker_container" "postgres_container" {
  image = "postgres:15"
  name  = "kosmos_postgres"
  env = [
    "POSTGRES_USER=${var.postgres_user}",
    "POSTGRES_PASSWORD=${var.postgres_password}",
    "POSTGRES_DB=${var.postgres_db}"
  ]
  ports {
    internal = 5432
    external = 5432
  }
  networks_advanced {
    name = docker_network.kosmos_network.name
  }
  volumes {
    volume_name = docker_volume.postgres_data.name
    container_path = "/var/lib/postgresql/data"
  }
}

resource "postgresql_database" "kosmos_app_db" {
  name = var.postgres_db
}

resource "postgresql_schema" "kosmos_schema" {
  name = "kosmos"
}

resource "postgresql_table" "apod_images" {
  schema = postgresql_schema.kosmos_schema.name
  name   = "apod_images"
  columns = [
    { name = "id", type = "SERIAL PRIMARY KEY" },
    { name = "title", type = "VARCHAR(255)" },
    { name = "url", type = "TEXT" },
    { name = "date", type = "DATE" },
    { name = "explanation", type = "TEXT" },
    { name = "updated_at", type = "TIMESTAMP DEFAULT CURRENT_TIMESTAMP" }
  ]
}

resource "postgresql_table" "news_images" {
  schema = postgresql_schema.kosmos_schema.name
  name   = "news_images"
  columns = [
    { name = "id", type = "SERIAL PRIMARY KEY" },
    { name = "title", type = "VARCHAR(255)" },
    { name = "description", type = "TEXT" },
    { name = "url", type = "TEXT" },
    { name = "image", type = "TEXT" },
    { name = "date", type = "DATE" },
    { name = "updated_at", type = "TIMESTAMP DEFAULT CURRENT_TIMESTAMP" }
  ]
}

resource "postgresql_table" "cme_events" {
  schema = postgresql_schema.kosmos_schema.name
  name   = "cme_events"
  columns = [
    { name = "id", type = "SERIAL PRIMARY KEY" },
    { name = "time", type = "DATE" },
    { name = "speed", type = "VARCHAR(50)" },
    { name = "type", type = "VARCHAR(50)" },
    { name = "note", type = "TEXT" },
    { name = "link", type = "TEXT" },
    { name = "updated_at", type = "TIMESTAMP DEFAULT CURRENT_TIMESTAMP" }
  ]
}

resource "postgresql_table" "neo_objects" {
  schema = postgresql_schema.kosmos_schema.name
  name   = "neo_objects"
  columns = [
    { name = "id", type = "SERIAL PRIMARY KEY" },
    { name = "name", type = "VARCHAR(255)" },
    { name = "date", type = "DATE" },
    { name = "diameter_min", type = "FLOAT" },
    { name = "diameter_max", type = "FLOAT" },
    { name = "is_hazardous", type = "BOOLEAN" },
    { name = "velocity", type = "FLOAT" },
    { name = "miss_distance", type = "FLOAT" },
    { name = "updated_at", type = "TIMESTAMP DEFAULT CURRENT_TIMESTAMP" }
  ]
}

output "postgres_host" {
  value = docker_container.postgres_container.network_data[0].ip_address
}

output "postgres_db" {
  value = var.postgres_db
}

output "postgres_user" {
  value = var.postgres_user
}