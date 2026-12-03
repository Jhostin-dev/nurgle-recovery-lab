# Etapa 4 — optimización de recuperación y validación

**Fecha:** 3 de diciembre de 2026  
**Estado:** experimentos completados; matriz final `stage4-20261203-v2`.

## Resumen

Se conservaron el motor y los datos de etapas anteriores. La matriz v3 no se modificó. Se ampliaron los recuperadores de PNG, PDF y ZIP, se agregaron casos dirigidos con daño conocido y se compararon 324 ensayos sobre las mismas referencias, perfiles, repeticiones y bytes dañados usados en v3.

La ejecución v4 contiene 378 ensayos: 324 comparables con v3 y 54 ensayos sobre tres referencias sintéticas nuevas (PNG con varios IDAT, PDF con stream Flate y ZIP con descriptores de datos). No hubo errores de ejecución. Los 324 hashes de entrada dañada coinciden exactamente con v3. En las 378 filas, 147 candidatos fueron legibles, 130 se clasificaron como semánticamente útiles, 150 pasaron estructura y ninguno coincidió en SHA-256. Las pruebas automatizadas terminan con **43 pruebas aprobadas**.

La mejora en la matriz aleatoria es pequeña. En la comparación emparejada, las salidas legibles aumentaron en PDF de 1/54 a 2/54 y en ZIP de 2/54 a 3/54; PNG pasó de 0/54 a 1/54. Los casos dirigidos confirman que existe recuperación útil cuando sobreviven metadatos o bloques esenciales, pero no cambian el límite fundamental: los bytes sobrescritos no se deducen en general.

## Diagnóstico de fallos

### PNG

En la evidencia de v3 predominan `IEND chunk missing` (39 de 54 casos); también aparecen cabecera IHDR ausente o con CRC incorrecto, límites de chunks inutilizables, CRC de IDAT alterado y flujos zlib/scanlines incompletos. En muchos de esos casos se pierde el encuadre del contenedor o la secuencia comprimida necesaria para reconstruir píxeles. Un CRC malo aislado no implica pérdida de píxeles: los datos pueden seguir íntegros aunque el chunk no pase su checksum.

La implementación ahora separa validez del encuadre, CRC del chunk y decodificación de zlib. Puede recuperar límites con el siguiente chunk cuya CRC valide, reconstruir el tamaño fijo de IHDR con sus 13 bytes y CRC conservados, combinar varios IDAT y validar el Adler-32 al completar la descompresión. Se producen imágenes solo con filas completas. Si zlib se corta o falla, las filas de prefijo se marcan como **no verificadas** y no se presentan como píxeles originales autenticados.

En los casos dirigidos, se recuperaron todos los píxeles de la imagen de referencia (fidelidad de píxel 100 %) para: longitud de IHDR dañada, CRC del primer IDAT dañado y longitud del primer IDAT dañada. Los archivos reconstruidos pasan el validador del módulo y la descompresión/Adler; no se encontró un validador PNG externo independiente en el entorno, por lo que no se afirma una segunda validación de aplicación.

### PDF

Los fallos aleatorios suelen afectar `%%EOF`, `startxref`, el trailer o marcadores `endobj`; la corrupción también puede caer en streams comprimidos. La extracción de texto no demuestra que todos los objetos, fuentes, imágenes o referencias del documento estén intactos. Si los bytes de un stream se sobrescribieron, `/Length` no puede restaurar ese contenido; si solo falta `endobj` y un `/Length` directo acotado permanece, el stream puede localizarse con mayor confianza.

El parser ahora usa `/Length` directo con límites, registra completitud por objeto y no equipara la extracción con validez PDF. El texto accesible se conserva como un candidato `.txt`; también se puede reconstruir un PDF nuevo. `pdfinfo` de Poppler se usa cuando está instalado para validar candidatos PDF independientemente.

En el caso controlado con `endobj` dañado se extrajo el texto esperado con fidelidad textual 100 % y un candidato PDF reconstruido abrió con `pdfinfo`. Al dañar `xref`, se recuperó el texto y dos candidatos PDF pasaron `pdfinfo`. En la matriz emparejada, legibilidad subió de 1/54 a 2/54; validez estructural del módulo pasó de 5/54 a 6/54. La apertura externa por sí sola no certifica que el contenido sea completo.

### ZIP

La matriz de fallos registra principalmente directorio central/EOCD ausente o malformado (53 casos de diagnóstico). Otros fallos incluyen offsets o tamaños fuera de límites y metadatos del EOCD alterados. La corrupción de esos índices puede impedir que una biblioteca enumere el archivo, aunque los datos de una entrada permanezcan intactos. A la inversa, un nombre recuperable no acredita que el contenido pase CRC.

El recuperador intenta primero la metadata central validada y después un escaneo local acotado. Soporta descriptores de datos cuando longitudes, método, CRC y límites se pueden comprobar. Solo extrae entradas cuyo CRC/descompresión validan; los nombres de salida se aplanan y los límites de cantidad, tamaño y expansión siguen aplicándose. No reconstruye un ZIP completo si la información necesaria para sus índices no está disponible. `tar -tf` (libarchive) valida ZIPs reconstruidos cuando existe.

En tres daños dirigidos —firma local, registro central o directorio central— se rescataron las dos entradas sintéticas, 81 bytes en total, con 100 % de coincidencia del contenido de cada entrada y CRC verificado. Esto es recuperación completa del **contenido de esas entradas**, no restauración idéntica del contenedor ZIP. El candidato individual seleccionado contenía 48 de los 81 bytes esperados (59,26 %), por lo que el informe conserva ambas métricas y no las mezcla. En la matriz emparejada, legibilidad subió de 2/54 a 3/54; apertura y estructura del contenedor quedaron en 2/54.

## Comparación emparejada v3 → v4

Cada fila representa la misma referencia, perfil y repetición (54 casos por formato). “Abre” y “legible” se refieren al candidato elegido por la herramienta; estructura usa el validador del módulo. Hash exacto compara con referencia original. ZIP puede rescatar entradas aunque no produzca un contenedor ZIP válido.

| Formato | Candidato abre v3 → v4 | Legible v3 → v4 | Útil semánticamente v4 | Estructura v3 → v4 | SHA-256 idéntico v3 → v4 |
|---|---:|---:|---:|---:|---:|
| CSV | 39/54 → 39/54 | 39/54 → 39/54 | 28/54 | 39/54 → 39/54 | 0/54 → 0/54 |
| JSON | 48/54 → 48/54 | 48/54 → 48/54 | 42/54 | 48/54 → 48/54 | 0/54 → 0/54 |
| PDF | 5/54 → 6/54 | 1/54 → 2/54 | 2/54 | 5/54 → 6/54 | 0/54 → 0/54 |
| PNG | 0/54 → 1/54 | 0/54 → 1/54 | 1/54 | 0/54 → 1/54 | 0/54 → 0/54 |
| TXT | 54/54 → 54/54 | 54/54 → 54/54 | 54/54 | 54/54 → 54/54 | 0/54 → 0/54 |
| ZIP | 2/54 → 2/54 | 2/54 → 3/54 | 3/54 | 2/54 → 2/54 | 0/54 → 0/54 |

La matriz aleatoria muestra que los formatos de contenedor siguen dependiendo de bytes críticos: firma, longitud, trailer, xref, directorio central o stream comprimido. La mejora se ve más claramente en experimentos dirigidos donde se conoce qué campo se alteró y los datos esenciales sobreviven. Los porcentajes de fidelidad dependen de formato (píxeles, texto extraído, filas/celdas o contenido de entradas), por lo que no deben promediarse entre formatos.

## Métricas y validación

- **Apertura:** el candidato elegido pasa la comprobación de apertura aplicable.
- **Legibilidad:** contiene texto/valores/píxeles o entradas que el recuperador puede decodificar.
- **Utilidad semántica:** queda al menos contenido útil de acuerdo con el validador del formato; no equivale a completitud.
- **Estructura:** el candidato pasa las comprobaciones estructurales del módulo. `pdfinfo` y `tar` aportan validación independiente cuando el candidato sigue siendo PDF/ZIP.
- **Fidelidad:** se compara contenido decodificado contra la referencia sintética (texto, valores, píxeles o bytes de entradas). El campo representa contenido y no igualdad de todo el archivo.
- **SHA-256:** igualdad byte a byte con referencia. Ninguna recuperación de los 324 ensayos emparejados coincide con el original.
- **Rendimiento:** `elapsed_seconds` y `python_tracemalloc_peak_bytes` miden tiempo y pico de asignaciones Python. No son mediciones de RSS total ni incluyen necesariamente memoria de procesos externos.

No se trata “abrir” como sinónimo de recuperar. En particular, un PDF reconstruido puede abrir con texto incompleto y un ZIP puede ofrecer archivos extraídos aunque el contenedor no abra.

## Entorno C++ y reproducibilidad

La inspección del entorno encontró Python 3.15.2, uv 0.13.12 y Git 2.56.1. No se encontraron `cl`, `clang++`, `g++` ni CMake. Docker CLI existe, pero no hay daemon disponible. WSL devolvió `E_ACCESSDENIED`; no se cambiaron políticas ni ajustes para forzar su ejecución. No se compiló ni ejecutó el corruptor upstream. Todas las matrices son simulación Python y se etiquetan como tal.

La semilla iguala las decisiones deterministas implementadas en el simulador para poder repetir ensayos históricos; no garantiza la misma secuencia que el programa C++: `std::mt19937`, el seeding y `std::uniform_int_distribution` no son equivalentes por contrato al generador/selección de Python. La comparación v3/v4 demuestra igualdad de los bytes simulados, no equivalencia con upstream.

## Limitaciones y plan siguiente

1. Priorizar pruebas dirigidas de PNG donde se conserve la secuencia zlib, variando cortes dentro del DEFLATE para medir prefijos de filas verificadas frente a no verificadas. Añadir un lector externo aprobado en un entorno ya disponible para confirmar archivos reconstruidos.
2. Para PDF, añadir parsing incremental de xref/trailer y más filtros de streams con límites estrictos; seguir preservando la extracción de texto aunque el documento no se reconstruya.
3. Para ZIP, probar combinaciones de daño de EOCD, central records, local headers y descriptors; conservar recuperación por entrada y reportar CRC individual. Considerar reconstruir un nuevo contenedor solo cuando todos los campos requeridos estén verificados.
4. Ampliar corpus por tamaño y formato sin modificar fixtures históricos. Agregar análisis por perfil con intervalos de variación, pues tres repeticiones por celda no bastan para estimaciones estables.
5. Probar C++ únicamente en una VM o entorno desechable autorizado que ya esté disponible o provisionado expresamente; no cambiar la política actual del equipo.

## Artefactos

- Matriz y resumen: `experiments/runs/stage4-20261203-v2/summary.csv`, `trials.csv`.
- Comparación emparejada: `comparison-v3.csv` y `comparison-v3-expanded.csv`.
- Diagnósticos: `failure-diagnostics.csv`.
- Experimentos dirigidos: `targeted/targeted.csv`, con referencias, copias dañadas y candidatos bajo el mismo run.
- Manifiesto: `manifest.json`, incluye SHA-256 de las tres nuevas referencias.
- Código de ejecución: `scripts/run_stage4_matrix.py`, `scripts/run_stage4_targeted.py`, `scripts/compare_stage4_v3.py`.
- Recuperadores: `src/nurgle_recovery_lab/recovery/png_file.py`, `pdf_file.py`, `zip_file.py`.

Comandos para repetir pruebas y nuevas ejecuciones (usar un identificador nuevo para no sobrescribir resultados):

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python scripts/run_stage4_matrix.py --run-id stage4-repeat --trials 3
python scripts/run_stage4_targeted.py --run-id stage4-repeat
python scripts/compare_stage4_v3.py --run-id stage4-repeat
```
