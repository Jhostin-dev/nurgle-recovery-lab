# Etapa 14 · Confiabilidad de la recuperación

Rama `feat/stage14-recovery-hardening`, base `cdf0f2a` (PR #11). La sesión pudo comprobar la rama, el commit y el índice del worktree de integración. Git no permitió consultar su estado completo. Se trabajó en una copia limpia de esa rama creada desde un bundle.

## Causas raíz y cambios

- **Ranking PDF y ZIP.** En `registry.py`, la validez, legibilidad, integridad y cantidad de contenido precedían a la extensión. El ranking comparaba, por ejemplo, caracteres TXT con objetos PDF o miembros ZIP. La copia del PDF tampoco tenía una señal que distinguiera su comprobación básica de una comprobación de referencias. Ahora una copia PDF o ZIP elegible debe ser idéntica a la entrada y pasar las comprobaciones de su formato. Gana antes de aplicar la tupla anterior. Se conservan todos los artefactos y los empates se resuelven en el orden de emisión.
- **PDF.** `pdf_file.py` conserva el validador básico para mantener los artefactos. Para conceder prioridad comprueba un subconjunto clásico acotado con `startxref`, entradas de la tabla contra offsets y generaciones de los objetos, trailer, catálogo, árbol de páginas y streams delimitados y decodificados sin advertencias. Una copia débil sigue disponible con su evidencia, pero no recibe prioridad. La prioridad es una comprobación estructural local, sin garantía de identidad con un original desconocido.
- **ZIP.** `zip_file.py` conserva los controles de tamaño y CRC. Lee el directorio y las entradas de los mismos bytes que copia. Las rutas internas absolutas, de escape o con separadores de volumen bloquean la prioridad de la copia. Las extracciones siguen usando nombres aplanados.
- **CSV.** Python acepta NUL en campos CSV y una fila única siempre cumple la prueba de ancho uniforme. `csv_file.py` impide promover una entrada con NUL como copia completa y descarta filas con NUL durante el rescate. `registry.py` rechaza un candidato CSV con NUL aunque un extractor lo proponga. Los controles aceptan valores cero, campos vacíos, comas y saltos de línea entrecomillados. El archivo de ceros termina en abstención.
- **Confianza y CLI.** `registry.py` añade `forensic_confidence` al candidato y `recovery_outcome` al reporte. El primero separa alcance de copia o derivación, tipo de comprobación, rangos de origen, estructura y legibilidad. Una fila CSV reconstruida puede tener rangos y seguir con integridad no establecida. `reference_match` queda en `null` porque el motor carece de la referencia. La CLI conserva el mismo contrato y emite el reporte JSON ampliado. Las etiquetas anteriores permanecen disponibles. La etiqueta heredada de copia sin cambios expresa igualdad con la entrada y el chequeo básico del formato. Para saber qué comprobaciones respaldan la copia, consultar la evidencia adicional.

## Matriz emparejada

Se ejecutó el script de etapa 13 sin cambios. La salida base se reprodujo y los 36 pares coincidieron con el archivo histórico en SHA-256 de la referencia, entrada dañada, perfil y número de bytes modificados. Dos corridas posteriores produjeron el mismo JSON con SHA-256 `955deebac59cbe9745ccf8eb8c136cbd1488e3bc5a45a135cdc22dc4ebbdad21`.

| Formato | Casos | Algún candidato exacto | Selección exacta | Marcados legibles | Abstenciones |
|---|---:|---:|---:|---:|---:|
| PNG | 6 | 1 → 1 | 1 → 1 | 2 → 2 | 4 → 4 |
| PDF | 6 | 1 → 1 | 0 → 1 | 2 → 2 | 4 → 4 |
| ZIP | 6 | 1 → 1 | 0 → 1 | 2 → 2 | 4 → 4 |
| TXT | 6 | 1 → 1 | 1 → 1 | 5 → 5 | 1 → 1 |
| CSV | 6 | 1 → 1 | 1 → 1 | 5 → 4 | 1 → 2 |
| JSON | 6 | 1 → 1 | 1 → 1 | 4 → 4 | 2 → 2 |
| Total | 36 | 6 → 6 | 4 → 6 | 20 → 19 | 16 → 17 |

El PDF intacto retuvo los tres artefactos y el ZIP intacto retuvo sus tres. Los dos pasaron de seleccionar un TXT a seleccionar sus copias completas. El único cambio de legibilidad fue el CSV borrado. Los candidatos de los 33 casos restantes mantuvieron extensión, hash, selección y etiquetas del evaluador histórico. La exactitud de archivo completo sobre los dañados sigue en **0/30**.

## Pruebas y controles PNG

Python 3.11.18. Base: **84 aprobadas, 0 fallidas y 0 omitidas**. Después: **89 aprobadas, 0 fallidas y 0 omitidas**. Las cinco pruebas nuevas cubren PDF y ZIP válidos y dañados, determinismo, conservación de archivos, CLI, abstención CSV y campos legítimos. La suite de PNG mantuvo sus pruebas de prefijos CRC, sufijos almacenados y Huffman, filtros y procedencia. Se repitieron además los **72 PNG históricos** y se compararon los hashes de entrada y salida seleccionada con la etapa 12. Coincidieron todos los casos. Las cinco selecciones anteriores conservaron su hash y no hubo nuevos sufijos. El registro por caso está en `stage14-png-historical.json`.

## Reproducción y límites

```powershell
$env:PYTHONPATH = 'src'
New-Item -ItemType Directory -Path work -Force | Out-Null
python -B -m unittest discover -s tests
python -B scripts/run_stage13_matrix.py work/stage14-repeticion
python -B scripts/compare_stage14_matrix.py work/stage14-repeticion/results.json work/stage14-comparacion.json
```

Para repetir el control PNG, usar las copias locales de `experiments/runs/stage7-general-v1/damaged` y los casos `historical` de `reports/stage12-png-huffman-results.json`. Ejecutar `recover_candidates` con una salida nueva por caso y verificar `input_sha256` y el SHA-256 del candidato seleccionado frente a `damaged_sha256` y `selected_sha256`. Git conserva únicamente evidencia textual de etapa 14.

El chequeo PDF para prioridad cubre tablas clásicas con una subsección contigua, trailer sencillo y referencias básicas. Puede dejar fuera documentos válidos con tablas complejas, referencias incrementales y streams xref. Tampoco prueba la semántica completa de todos los objetos. En ZIP el CRC detecta cambios conforme a los checksums declarados, con las limitaciones de CRC-32. En CSV parseable, el motor desconoce si letras o cifras plausibles fueron sobrescritas. El rescate por líneas físicas tiene límites ante registros multilínea dañados.

Para una futura etapa 15, medir falsos positivos sobre PDF con referencias internas alteradas mediante un verificador independiente. Para CSV, ampliar la matriz con registros multilínea dañados y medir exactitud por campo. El trabajo de esta etapa termina con la comparación emparejada.
