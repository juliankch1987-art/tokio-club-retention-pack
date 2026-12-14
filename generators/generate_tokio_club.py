"""
Tokio Club — capa de suscripción sobre Tokio Store (generador, v0).

Tokio Club es el programa de membresía de pago de Tokio Store. Esta capa es
ADITIVA: lee los ficheros REALES de Tokio Store (../dim_clientes.csv,
../fact_ventas.csv) en solo-lectura y escribe ficheros NUEVOS en esta carpeta.
No modifica ningún dato existente.

Cada fuente trae una suciedad inyectada a propósito y un defecto plantado que
usa un ejercicio del proyecto:

  - fact_membership.csv                 -> verdad de altas/bajas (retención mes 2)
  - fact_membership_active_snapshot.csv -> M2: survivorship (solo activos)
  - fact_experimento_club_onboarding.csv-> M3: contaminación A/B
  - dim_promocion.csv + fact_orden_promocion.csv -> M4: fan-out de JOIN
  - api_festivos_page1.json / _page2.json-> M7: campos ausentes + truncación

Integridad referencial garantizada:
  fact_membership.cliente_id      ⊆ dim_clientes.cliente_id
  fact_orden_promocion.orden_id   ⊆ fact_ventas.orden_id

Reproducible (semilla fija). Ejecutar:  python3 generate_tokio_club.py
"""

import json
import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

SEED = 44
OBSERVATION_END = date(2024, 12, 31)
HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.dirname(HERE)  # ../ (content/datasets/tokio-store)

rng = np.random.default_rng(SEED)

# --- Read the REAL Tokio Store files (read-only) ---------------------------
clientes = pd.read_csv(os.path.join(STORE, "dim_clientes.csv"), dtype=str, keep_default_na=False)
ventas = pd.read_csv(os.path.join(STORE, "fact_ventas.csv"), dtype=str, keep_default_na=False)

# Free-text region variants by country (for the cleaning sub-task).
REGION_VARIANTS = {
    "España": ["ES", "España", "Espana", "spain ", "ESP"],
    "México": ["MX", "México", "Mexico", "mexico ", "MEX"],
    "Argentina": ["AR", "Argentina", "argentina", "ARG"],
    "Colombia": ["CO", "Colombia", "colombia ", "COL"],
    "Chile": ["CL", "Chile", "chile", "CHL"],
}
PLANS = ["mensual", "anual"]
# Monthly churn hazards: the spike at month 2 is the business pain point.
CHURN_HAZARD = {1: 0.12, 2: 0.30, 3: 0.10, 4: 0.08}
CHURN_HAZARD_DEFAULT = 0.06


def messy_region(pais):
    """Free-text region label from the customer's country; ~5% null."""
    if rng.random() < 0.05 or pais not in REGION_VARIANTS:
        return ""
    return rng.choice(REGION_VARIANTS[pais])


def messy_channel(canal):
    """Acquisition channel inherited from the customer; ~5% null."""
    return "" if rng.random() < 0.05 else canal


def format_date_messy(d):
    """~10% of values in an ALTERNATE format, mixed into the same column."""
    roll = rng.random()
    if roll < 0.90:
        return d.isoformat()
    if roll < 0.94:
        return d.strftime("%d/%m/%Y")
    if roll < 0.97:
        return d.strftime("%-d %B %Y")
    return str((d - date(1899, 12, 30)).days)  # Excel serial


def add_months(d, months):
    idx = d.month - 1 + months
    return date(d.year + idx // 12, idx % 12 + 1, min(d.day, 28))


def parse_iso(s):
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# 1) fact_membership.csv  — members are a SUBSET of real customers
# ---------------------------------------------------------------------------
mem_rows = []
mid = 1
for c in clientes.itertuples(index=False):
    reg = parse_iso(c.fecha_registro)
    # Eligible to join the Club in 2024 and registered before joining.
    if reg is None or reg > OBSERVATION_END:
        continue
    if rng.random() > 0.66:   # ~66% of eligible customers become members -> non-round count
        continue

    lo = max(reg, date(2024, 1, 1))
    if lo > OBSERVATION_END:
        continue
    span = (OBSERVATION_END - lo).days
    fecha_alta = lo + timedelta(days=int(rng.integers(0, span + 1)))

    # Simulate tenure month by month using the churn hazards.
    tenure, churned = 0, False
    while True:
        if add_months(fecha_alta, tenure + 1) > OBSERVATION_END:
            break
        if rng.random() < CHURN_HAZARD.get(tenure + 1, CHURN_HAZARD_DEFAULT):
            churned, tenure = True, tenure + 1
            break
        tenure += 1

    if churned:
        estado = "cancelado"
        baja = min(add_months(fecha_alta, tenure), OBSERVATION_END)
    else:
        estado, baja = "activo", None

    mem_rows.append({
        "membership_id": f"M-{mid:06d}",
        "cliente_id": c.cliente_id,
        "plan": "mensual" if rng.random() < 0.7 else "anual",
        "fecha_alta": format_date_messy(fecha_alta),
        "estado": estado,
        "fecha_baja": format_date_messy(baja) if baja else "",
        "region": messy_region(c.pais),
        "canal_adquisicion": messy_channel(c.canal_adquisicion),
        # hidden real dates (dropped on save) for snapshot + verification
        "hlp_alta": fecha_alta,
        "hlp_baja": baja,
    })
    mid += 1

membership = pd.DataFrame(mem_rows)
public_cols = ["membership_id", "cliente_id", "plan", "fecha_alta", "estado",
               "fecha_baja", "region", "canal_adquisicion"]
membership[public_cols].to_csv(os.path.join(HERE, "fact_membership.csv"), index=False)

# 2) active snapshot (PLANTED DEFECT: churned members removed) ---------------
active = membership[membership["estado"] == "activo"]
active[["cliente_id", "plan", "fecha_alta", "region"]].to_csv(
    os.path.join(HERE, "fact_membership_active_snapshot.csv"), index=False)

# ---------------------------------------------------------------------------
# 3) fact_experimento_club_onboarding.csv — A/B with re-bucketing contamination
# ---------------------------------------------------------------------------
member_ids = membership["cliente_id"].tolist()
exp_ids = list(rng.choice(member_ids, size=min(4000, len(member_ids)), replace=False))
# Effect sized to stay clearly visible at this sample size; the lesson is
# detecting contamination, not fighting noise.
P_CONV = {"control": 0.41, "treatment": 0.53}
exp_rows = [{"user_id": cid,
             "variant": (v := "control" if rng.random() < 0.5 else "treatment"),
             "converted": bool(rng.random() < P_CONV[v])} for cid in exp_ids]
existing = {r["user_id"]: r["variant"] for r in exp_rows}
for cid in rng.choice(exp_ids, size=int(len(exp_ids) * 0.03), replace=False):
    other = "treatment" if existing[cid] == "control" else "control"
    exp_rows.append({"user_id": cid, "variant": other, "converted": bool(rng.random() < 0.25)})
experiment = pd.DataFrame(exp_rows).sample(frac=1.0, random_state=SEED).reset_index(drop=True)
experiment.to_csv(os.path.join(HERE, "fact_experimento_club_onboarding.csv"), index=False)

# ---------------------------------------------------------------------------
# 4) dim_promocion.csv + fact_orden_promocion.csv — JOIN fan-out
# ---------------------------------------------------------------------------
PROMOS = [
    ("PR01", "WELCOME10", "alta", 10), ("PR02", "BLACKFRIDAY", "estacional", 25),
    ("PR03", "VERANO15", "estacional", 15), ("PR04", "REFER5", "referido", 5),
    ("PR05", "ENVIOGRATIS", "envio", 0), ("PR06", "WINBACK20", "retencion", 20),
    ("PR07", "CLUB10", "club", 10), ("PR08", "FINDE8", "estacional", 8),
    ("PR09", "FIDELIDAD12", "retencion", 12), ("PR10", "PRIMERA50", "alta", 50),
]
dim_promocion = pd.DataFrame(PROMOS, columns=["promo_id", "codigo", "tipo", "descuento_pct"])
dim_promocion.to_csv(os.path.join(HERE, "dim_promocion.csv"), index=False)

orden_ids = ventas["orden_id"].drop_duplicates().tolist()
promo_ids = dim_promocion["promo_id"].tolist()
bridge_rows = []
for oid in orden_ids:
    if rng.random() < 0.30:
        continue  # 30% of orders have no promo
    roll = rng.random()
    n = 1 if roll < 0.60 else (2 if roll < 0.90 else 3)
    for pid in rng.choice(promo_ids, size=n, replace=False):
        bridge_rows.append({"orden_id": oid, "promo_id": pid})
fact_orden_promocion = pd.DataFrame(bridge_rows)
fact_orden_promocion.to_csv(os.path.join(HERE, "fact_orden_promocion.csv"), index=False)

# ---------------------------------------------------------------------------
# 5) api_festivos_page*.json — structurally-missing fields + truncation
# ---------------------------------------------------------------------------
FESTIVOS = {
    "ES": [("2024-01-01", "Año Nuevo"), ("2024-05-01", "Día del Trabajo"),
           ("2024-08-15", "Asunción"), ("2024-10-12", "Fiesta Nacional"), ("2024-12-25", "Navidad")],
    "MX": [("2024-02-05", "Constitución"), ("2024-09-16", "Independencia"),
           ("2024-11-20", "Revolución"), ("2024-12-25", "Navidad")],
    "AR": [("2024-05-25", "Revolución de Mayo"), ("2024-07-09", "Independencia"), ("2024-12-25", "Navidad")],
    "CO": [("2024-07-20", "Independencia"), ("2024-08-07", "Batalla de Boyacá"), ("2024-12-25", "Navidad")],
    "CL": [("2024-09-18", "Fiestas Patrias"), ("2024-09-19", "Día del Ejército"), ("2024-12-25", "Navidad")],
}
# This block uses its OWN generator (SEED_FESTIVOS), not the shared `rng`.
# Two reasons:
#   1) Isolation. It is the last consumer of randomness in the script, so giving
#      it a private stream leaves every other file byte-identical. The JSON pages
#      can be regenerated without touching membership, the A/B test or the promo
#      bridge -- and the figures already published for modules 2, 3, 4 and 6.
#   2) Determinism of the planted defect. The exercise
#      `exercise-tokio-api-festivos` promises exactly N records with a missing
#      `name` key among the pages that are actually delivered. Drawing that at
#      random meant the omissions could all land in page 3 (the one lost to the
#      429) and vanish from the published files -- which is what happened before.
#      Here the omissions are placed AFTER paging, on delivered records only.
SEED_FESTIVOS = 44
MISSING_NAME_COUNT = 3          # records delivered without the "name" key
rng_festivos = np.random.default_rng(SEED_FESTIVOS)

festivos = [{"country": pais, "date": d, "type": "public", "name": name}
            for pais, items in FESTIVOS.items() for d, name in items]
rng_festivos.shuffle(festivos)
total = len(festivos)
page_size = int(np.ceil(total / 3))
pages = [festivos[i:i + page_size] for i in range(0, total, page_size)]

# Page 3 is lost to a 429, so only pages 1-2 are delivered. Drop the "name" key
# from MISSING_NAME_COUNT of those delivered records (structural absence: the key
# is not there at all, which is NOT the same as name = null).
delivered = pages[0] + pages[1]
for pos in rng_festivos.choice(len(delivered), size=MISSING_NAME_COUNT, replace=False):
    delivered[pos].pop("name", None)

for idx in (0, 1):                       # page 3 lost to a 429 (truncation)
    with open(os.path.join(HERE, f"api_festivos_page{idx + 1}.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": {"page": idx + 1, "pages": len(pages), "total_count": total},
                   "results": pages[idx]}, f, ensure_ascii=False, indent=2)

# ---------------------------------------------------------------------------
# Verification — nothing is "done" until it runs and is checked
# ---------------------------------------------------------------------------
def mature(alta):
    return add_months(alta, 2) <= OBSERVATION_END


def retained_m2(alta, baja):
    return baja is None or baja > add_months(alta, 2)


print("=" * 66)
print("TOKIO CLUB — VERIFICATION (seed =", SEED, ")")
print("=" * 66)
print(f"miembros (fact_membership)        : {len(membership)}   <- no redondo, subset real")
print(f"  activos                         : {(membership.estado=='activo').sum()}")
print(f"  cancelados                      : {(membership.estado=='cancelado').sum()}")
print(f"snapshot activos                  : {len(active)}")
print(f"experimento (filas)               : {len(experiment)}")
print(f"dim_promocion / bridge            : {len(dim_promocion)} / {len(fact_orden_promocion)}")

print("\nIntegridad referencial (debe ser True / 0 huérfanos):")
fk1 = membership['cliente_id'].isin(set(clientes['cliente_id']))
fk2 = fact_orden_promocion['orden_id'].isin(set(ventas['orden_id']))
print(f"  fact_membership.cliente_id ⊆ dim_clientes : {fk1.all()} ({(~fk1).sum()})")
print(f"  fact_orden_promocion.orden_id ⊆ fact_ventas: {fk2.all()} ({(~fk2).sum()})")

print("\nNulos (%):")
for col in ["region", "canal_adquisicion"]:
    print(f"  fact_membership.{col:<18}: {(membership[col]=='').mean()*100:5.1f}")

print("\nM2 — survivorship en retención mes 2 (cohortes maduras alta ene–oct):")
mat = membership[membership['hlp_alta'].apply(mature)]
true_ret = np.mean([retained_m2(r.hlp_alta, r.hlp_baja) for r in mat.itertuples(index=False)]) * 100
act_ids = set(active['cliente_id'])
snap = mat[mat['cliente_id'].isin(act_ids)]
naive_ret = np.mean([retained_m2(r.hlp_alta, r.hlp_baja) for r in snap.itertuples(index=False)]) * 100
print(f"  NAIVE (snapshot activos): {naive_ret:5.1f}%  <- survivorship, demasiado alta")
print(f"  REAL  (historia completa): {true_ret:5.1f}%")

print("\nM4 — fan-out de JOIN (promociones):")
rev = pd.to_numeric(ventas['revenue'], errors='coerce')
correct = rev.sum()
joined = ventas.merge(fact_orden_promocion, on='orden_id', how='left')
fan = pd.to_numeric(joined['revenue'], errors='coerce').sum()
multi = (fact_orden_promocion.groupby('orden_id').size() >= 2).sum()
print(f"  revenue correcto (fact_ventas)   : {correct:>14,.2f} EUR")
print(f"  revenue con LEFT JOIN al bridge  : {fan:>14,.2f} EUR  (+{(fan/correct-1)*100:.1f}%)")
print(f"  pedidos con >=2 promociones      : {multi}")

print("\nM3 — contaminación A/B:")
both = experiment.groupby('user_id')['variant'].nunique()
nc = int((both > 1).sum())
naive = experiment.groupby('variant')['converted'].mean()
clean_ids = both[both == 1].index
clean = experiment[experiment['user_id'].isin(clean_ids)].groupby('variant')['converted'].mean()
print(f"  usuarios en ambos brazos: {nc} ({nc/experiment['user_id'].nunique()*100:.1f}%)")
print(f"  lift naive : +{(naive['treatment']-naive['control'])*100:.1f}pp | limpio: +{(clean['treatment']-clean['control'])*100:.1f}pp")

print("\nM7 — API festivos:")
delivered = len(pages[0]) + len(pages[1])
missing = sum(1 for r in pages[0] + pages[1] if "name" not in r)
print(f"  total_count={total}  recibidos(p1+p2)={delivered}  faltan={total-delivered} (429)")
print(f"  registros sin 'name': {missing}")
print("=" * 66)
