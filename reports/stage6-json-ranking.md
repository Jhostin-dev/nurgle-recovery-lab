# Stage 6 — Mejora en recuperación JSON y ranking de candidatos

**Fecha:** 3 de diciembre de 2026  
**Rama:** `feat/stage6-recovery-improvements`  
**Referencia base:** `stage6-final-v1` (commit `3e03279`)  
**Nueva corrida emparejada:** `experiments/runs/stage6-json-v1`

## Diagnóstico y cambios

1. **Alcance global de `seen_keys` en `recover_object_pairs` (`src/nurgle_recovery_lab/recovery/json_file.py`):**
   - Antes, `recover_object_pairs` usaba un único `seen_keys` global para todo el archivo y empaquetaba todos los pares en un solo objeto `{...}`. En archivos con arreglos de objetos homogéneos (`derived-json-medium.json`, `derived-json-large.json`), esto descartaba las claves repetidas de registros posteriores y podía mezclar claves supervivientes de registros distintos.
   - Ahora `_group_pairs_by_object` particiona los pares en un nuevo objeto cuando el intervalo entre pares contiene llaves `{` o `}` o cuando una clave ya aparece en el objeto actual. Si sobrevive un solo grupo, reconstruye `{...}`; si hay múltiples grupos, reconstruye una lista JSON `[{...}, ...]`, manteniendo `preserves_associations=True` únicamente dentro de fronteras verificadas y sin inventar valores ni estructuras faltantes.

2. **Ranking incondicional de `structured_content_preserved` (`src/nurgle_recovery_lab/recovery/registry.py`):**
   - Antes, `rank()` anteponía `structured_content_preserved` a `content_size` y `source_bytes_verified` dentro del mismo nivel de validez/legibilidad. Eso hacía que `json-object-pairs` con muy pocos pares (por ejemplo 2–58 unidades) desplazara a `json-values` con cientos de unidades válidas (hasta 1,044 unidades).
   - Ahora `rank()` calcula por nivel (`format_open_success is True`, `readable_content`, `container_integrity_verified`) el máximo de unidades (`max_units`) y bytes verificados (`max_bytes`), y solo otorga prioridad a `structured_content_preserved` cuando el candidato conserva al menos el **80%** de `max_units` o de `max_bytes` del mismo nivel. Ambos candidatos siguen guardándose en `candidates/`.

3. **Pruebas de regresión (`tests/test_stage6_json.py`):**
   - Se añadieron 3 pruebas que cubren registros múltiples con claves repetidas sin mezcla entre `{}` vecinos, partición por claves repetidas tras pérdida de llaves `{`/`}` e isolamento de objetos anidados, y selección de `json-values` sobre `json-object-pairs` cuando el candidato estructurado pierde la mayor parte del contenido.

## Comparación emparejada contra `stage6-final-v1`

La corrida `stage6-json-v1` (378 ensayos sintéticos) reutilizó las mismas referencias y semillas que `stage6-final-v1`. El SHA-256 en disco de las **378/378** entradas dañadas coincide exactamente entre ambas corridas.

### Métricas en JSON (54 ensayos)

| Métrica | `stage6-final-v1` | `stage6-json-v1` | Cambio |
|---|---:|---:|---:|
| Apertura exitosa (`opening_success`) | 48/54 | 48/54 | `0` |
| Legible (`readable_content`) | 48/54 | 48/54 | `0` |
| Útil semánticamente (`semantically_useful`) | 42/54 | 42/54 | `0` |
| Integridad estructural (`structural_integrity`) | 48/54 | 48/54 | `0` |
| Fidelidad mediana (entre 48 recuperados) | 2.1101% | **15.2545%** | **+13.14 pp** |
| Fidelidad promedio (entre 48 recuperados) | 9.8067% | **26.5860%** | **+16.78 pp** |
| SHA-256 idéntico al original | 0/54 | 0/54 | `0` |
| Ensayos con ganancia / pérdida de fidelidad | — | **25 ganancias / 0 pérdidas** | Sin pérdidas |

Desglose de fidelidad en JSON por referencia y perfil (`stage6-final-v1` → `stage6-json-v1`):

- **`derived-json-large.json`:** mediana `0.76% → 8.67%`, media `0.90% → 21.67%` (`18/18` útiles).
- **`derived-json-medium.json`:** mediana `2.76% → 15.17%`, media `3.20% → 23.45%` (`15/18` útiles).
- **`sample.json`:** mediana `25.00% → 37.50%`, media `30.77% → 37.50%` (`9/18` útiles).
- **`manual-005`:** mediana `5.52% → 66.20%`, media `16.19% → 66.79%`.
- **`low`:** mediana `5.52% → 45.45%`, media `16.35% → 44.47%`.
- **`manual-025`:** mediana `2.76% → 16.55%`, media `12.26% → 22.04%`.
- **`extreme`:** mediana `2.41% → 2.91%`, media `4.21% → 5.17%`.
- **`manual-090`:** mediana `0.69% → 0.83%`, media `2.48% → 2.65%`.
- **`manual-100`:** mediana `0.76% → 0.76%`, media `2.74% → 2.74%`.

### Verificación de no-regresión en los demás formatos (324 ensayos)

- **TXT, CSV, PNG y ZIP:** `0` diferencias en `opening_success`, `readable_content`, `semantically_useful`, `structural_integrity`, `fidelity_percent`, `zip_exact_entry_content_percent`, `candidate_count`, `selected_strategy` e `identical_sha256`.
- **PDF:** `0` cambios en `module_open_success`, `readable_content`, `semantically_useful`, `structural_integrity`, `fidelity_percent`, `candidate_count` y `selected_strategy`. Cinco ensayos (`derived-pdf-large.pdf` `low` t2/t3 y `manual-005` t1, `derived-pdf-medium.pdf` `manual-005` t1, `stage4-pdf-flate.pdf` `manual-005` t1) muestran `opening_success` `False → True` únicamente porque en este entorno PowerShell no está instalado Poppler `pdfinfo` (`external_validator_available=False`), por lo que el script de matriz recurrió a `module_open_success=True` (un falso positivo preexistente de `pdf_file.validate()` que corresponde abordar en la mejora de PDF).

## Validación y límites

- **Pruebas unitarias (`python -m unittest discover -s tests -v`):** **62 pruebas ejecutadas — 61 aprobadas, 1 omitida** (`test_pdfinfo_opens_synthetic_rebuild_when_tool_is_available`, por ausencia de `pdfinfo`).
- **Límites:** Si un delimitador `"key":` sufre daño en la comilla inicial o `:` (como ocurre tras bytes corruptos no delimitadores delante de `"case"` en `sample-json--manual-005--t1`), ni `json-values` ni `json-object-pairs` modifican la regla conservadora de frontera `BOUNDARY_CHARS`, para evitar falsos positivos dentro de cadenas truncadas. Si ambos delimitadores `}{` entre dos registros se pierden y la clave inicial del segundo registro también se daña, los campos restantes sin llave divisoria podrían quedar en el mismo grupo.
