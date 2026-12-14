# tokio-club-retention-pack

Repositorio del proyecto **Tokio Club** (entregable del Módulo 5 — *modern-work-environment* dentro del *capstone project*). Organiza en un proyecto reproducible la generación de datos, las auditorías, las consultas SQL y la documentación.

## Estructura del repositorio

```text
tokio-club-retention-pack/
├── README.md
├── .gitignore
├── data/          # CSV generados o pesados (no versionados en Git)
├── generators/    # Scripts de generación de la capa Tokio Club (sí versionados)
├── notebooks/     # Auditorías y análisis
└── sql/           # Consultas del modelo analítico

## Reproducibilidad y obtención de datos

Los ficheros `data/*.csv` **no se versionan** en el repositorio para evitar subir archivos pesados y mantener limpio el historial.

## Si los datos no están en el repo, ¿cómo los obtiene quien clona?

Quien clone el repositorio puede regenerar los datos de forma determinista ejecutando el script generador con su semilla fija:

** Semilla (`SEED`):** `44` (definida en `generators/generate_tokio_club.py`, con fecha de observación `2024-12-31`).

**Comando de regeneración:**
python generators/generate_tokio_club.py
