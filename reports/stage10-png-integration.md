# Etapa 10 · Integración de recortes PNG posteriores a daño DEFLATE

## Cierre de etapa 9

`6a0a584` es ancestro de `3820ea3`, el merge del PR #7 que contiene esta rama. Los tres microcommits aportaron un módulo Python, pruebas, dos scripts y dos informes. El diff de `6852a3b..6a0a584` no incluye binarios ni modifica matrices históricas. El PR de etapa 9 ya está integrado en `dev`. El asunto que habría correspondido al PR es «Recover CRC-backed PNG rows after damaged stored DEFLATE blocks».

El prototipo recibe bytes dañados mediante `recover(raw)`. El script de laboratorio usa el original al generar el par y al comprobar su hash y sus píxeles. La recuperación recibe el dañado, sin información de la referencia. El módulo estaba aislado del despacho de etapa 9 y declaraba que el Adler-32 original queda sin verificar.

## Despacho, clasificación y ranking

La CLI `recover` llama a `recover_candidates`. El registro detecta el formato y ejecuta sus estrategias independientes. Guarda cada artefacto en un directorio propio, valida el PNG recién emitido y registra los SHA-256 del origen dañado y de cada salida. Las estrategias anteriores siguen usando su callback de ruta. La nueva estrategia `png-stored-suffix` usa el mismo buffer que el registro acaba de hashear, sin segunda lectura propia. El parser DEFLATE, sus abstenciones y sus límites quedan en el módulo de etapa 9.

El sufijo es explícitamente `RECUPERACIÓN PARCIAL` incluso si su estructura abre correctamente. `artifact_scope` vale `partial-image`. Las dimensiones y `source_row_range` identifican un recorte de ancho completo. Los intervalos se expresan en base cero con extremo final exclusivo, por lo que la última fila inclusiva es `source_row_range[1] - 1`. Se registran el offset vertical, el número de filas y píxeles, los rangos de payload con CRC coincidente, el intervalo descomprimido, las cabeceras en coordenadas zlib y las dependencias de filtros.

Se conserva la tupla de ranking. La validez y legibilidad preceden a la evidencia de integridad del contenedor. El recorte lleva evidencia de filas respaldadas por CRC y mantiene `container_integrity_verified` en falso. Dentro de su nivel, el respaldo del CRC tiene prioridad frente a un prefijo incierto. Cuando la reparación anterior obtiene imagen completa respaldada por CRC y zlib, gana y el recorte adicional sigue disponible. El reporte selecciona un candidato y conserva todos los artefactos. La comparación experimental cuenta filas por coordenada para evitar duplicar regiones superpuestas.

Un checksum recalculado en el PNG exportado confirma su sintaxis y su integridad como salida. El CRC de los IDAT de origen respalda los rangos copiados y el Adler-32 del flujo dañado sigue sin verificar. La coincidencia exacta de píxeles es una medición separada que solo se hizo con las referencias sintéticas.

## Resultados comprobados

Python 3.11.18 ejecutó 77 pruebas: 77 aprobadas, 0 fallidas y 0 omitidas, incluida la prueba de Poppler. Las pruebas de integración cubren una recuperación completa que gana frente al recorte, acceso al archivo dañado sin referencia presente, límites, rechazos y trazabilidad. TXT, CSV, JSON, PDF y ZIP pasaron sus pruebas existentes.

| Grupo | Ensayos emparejados | Aperturas previas | Sufijos que abren | Filas exactas adicionales | Píxeles exactos adicionales |
|---|---:|---:|---:|---:|---:|
| Desarrollo | 8 | 8 | 3 | 979 | 1.043.456 |
| Validación | 8 | 8 | 3 | 979 | 1.043.456 |
| Histórico | 72 | 5 | 0 | 0 | 0 |

Se verificaron los SHA-256 de las 88 entradas y sus referencias contra los ensayos guardados. Coincidieron los seis recortes con el prototipo aislado byte por byte. System.Drawing confirmó cero píxeles discrepantes. Los diez controles dirigidos y los 72 casos históricos produjeron las mismas abstenciones del prototipo. Todos los candidatos de las estrategias anteriores conservaron sus hashes con y sin la nueva estrategia. En cada caso positivo el candidato seleccionado siguió siendo el prefijo con CRC, que cubría más filas. Las 979 filas por grupo se obtienen de los artefactos adicionales, sin contar dos veces las coordenadas recuperadas.

| Grupo | Mediana prototipo | Mediana etapa 8 | Mediana etapa 10 | Pico etapa 10 |
|---|---:|---:|---:|---:|
| Desarrollo | 0,958 ms | 2.309,281 ms | 2.297,725 ms | 26.313.524 bytes |
| Validación | 0,718 ms | 2.252,610 ms | 2.279,691 ms | 26.313.524 bytes |
| Histórico | 0,006 ms | 5,603 ms | 6,252 ms | 1.067.099 bytes |

Los tiempos del prototipo incluyen los rechazos rápidos. Cada medición de la etapa 8 usa el mismo motor con la estrategia nueva desactivada. Las medianas son mediciones locales y los picos corresponden a memoria trazada por Python. Los valores por ensayo están en `stage10-png-integration-results.json`.

## Cómo repetir la comprobación

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests
python scripts/run_stage10_png.py LAB PREVIO SALIDA validation
pwsh -File scripts/check_stage9_pixels.ps1 -Trials SALIDA/trials.json -Output SALIDA/pixels.json
```

Sustituye LAB por la raíz del laboratorio, PREVIO por el directorio de etapa 9 que contiene `trials.json` y los pares sintéticos, y SALIDA por una ruta nueva bajo `LAB/experiments/runs`. El directorio previo se conserva bajo `LAB/work`. Los grupos son `development`, `validation` y `historical`. Este último obtiene los PNG dañados de `LAB/experiments/runs/stage7-general-v1/damaged`. El comparador de píxeles usa Windows System.Drawing. Los tiempos y picos de Python se toman durante la recuperación, antes de la comparación independiente. El prototipo aislado se mide sobre bytes ya cargados. Las cifras del motor también incluyen el trabajo de las estrategias anteriores y la exportación.

`trials.json` de etapa 9 contiene rutas absolutas a las referencias del laboratorio. Al reproducir en otra ubicación, regenerar ese manifiesto con los scripts de etapa 9 y contrastar los hashes con los archivados antes de usarlo. Los artefactos y reportes de recuperación quedan en los directorios de salida locales. Git contiene código y evidencia textual.

El prototipo sigue limitado a PNG mínimos con bloques almacenados, límites de bloques con respaldo y una fila inicial independiente del hueco. Extenderlo a Huffman exigiría pruebas separadas sobre tablas, posicionamiento y dependencias de ventana. La fase siguiente puede mejorar el diagnóstico de abstención en el reporte, con la misma separación entre legibilidad y evidencia de origen.
