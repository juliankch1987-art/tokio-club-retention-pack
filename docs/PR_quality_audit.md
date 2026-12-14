# Pull Request: `feat(audit): add survivorship bias audit notebook for Tokio Club`

- **Rama origen:** `feature/quality-audit` (auditoría ya integrada en `main` mediante `4bc184e`) / documentación de PR en `docs/pr-audit-notes`
- **Rama destino:** `main`

## Qué hace
Añade y documenta `notebooks/survivorship_audit.ipynb` para auditar la calidad de los datos de membresías de Tokio Club con fecha de corte al `2024-12-31`:
- Parsea fechas mixtas y números seriales de Excel (como `45365`) mediante `parsear_fecha`.
- Estandariza los valores de `region` y valida la integridad de los registros.
- Contrasta el *snapshot* de socios activos (`fact_membership_active_snapshot.csv`) frente al conjunto histórico completo (`fact_membership.csv`) para medir la retención real por cohortes.

## Qué encontró
- **Sesgo de supervivencia (*survivorship bias*):** `fact_membership_active_snapshot.csv` contiene únicamente **751** socios activos y excluye **571** cancelaciones (sobre **1.322** altas), lo que produce una retención artificialmente cercana al **100 %**.
- **Retención real:** al evaluar el histórico completo sobre las cohortes maduras de **enero a octubre de 2024**, la retención real a 2 meses se sitúa entre el **71 % y el 85 %**.

## Revisión (solicitada / auto-revisión)
Se solicita revisión (o registro de validación de calidad) sobre los siguientes puntos:
- [ ] Todas las celdas de `notebooks/survivorship_audit.ipynb` están ejecutadas en orden y muestran sus salidas.
- [ ] Los archivos CSV en `data/` permanecen excluidos de Git según `.gitignore` y el `README.md` documenta la regeneración determinista con `SEED = 44`.
- [ ] Las cifras de activos (751), bajas (571), altas (1.322) y retención real a 2 meses en cohortes Ene–Oct 2024 (71 %–85 %) son coherentes en el notebook y en la documentación.
