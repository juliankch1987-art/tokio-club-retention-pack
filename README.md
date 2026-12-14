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

## Notebook vs. Script: criterios de organización

* **Scripts (`.py` en `generators/`):** se usan para procesos deterministas, repetibles y automatizables —como `generators/generate_tokio_club.py` con `SEED = 44`— porque facilitan la ejecución reproducible desde terminal o pipelines, el control de cambios limpio en Git y la reutilización sin depender del orden interactivo de celdas.
* **Notebooks (`.ipynb` en `notebooks/`):** se usan para auditoría exploratoria, validación visual y narrativa analítica —como `notebooks/survivorship_audit.ipynb`—, ya que permiten combinar explicaciones en Markdown, código, tablas y salidas visibles paso a paso para diagnosticar problemas como el *survivorship bias*.
