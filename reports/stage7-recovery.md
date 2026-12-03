# Etapa 7 · Recuperación forense

Base `65ad07a`, Python 3.11.18, Windows. La rama local de revisión parte de la etapa 6. Se comparó el código con `dev`, se verificaron los hashes de los tres stashes y se dejó `uv.lock` fuera del historial. La suite pasó de 65 a 70 pruebas.

## Auditoría de resultados históricos

| Corrida | Ensayos | TXT legible | CSV | JSON | PDF | PNG | ZIP |
|---|---:|---:|---:|---:|---:|---:|---:|
| Etapa 3 v3 | 324 | 54/54 | 39/54 | 48/54 | 1/54 | 0/54 | 2/54 |
| Etapa 4 v1 | 378 | 54/54 | 39/54 | 48/54 | 2/72 | 1/72 | 3/72 |
| Etapa 5 PNG | 378 | 54/54 | 39/54 | 48/54 | 2/72 | 1/72 | 7/72 |
| Etapa 6 final | 378 | 54/54 | 42/54 | 48/54 | 6/72 | 2/72 | 9/72 |
| Etapa 6 después de CRC | 378 | 54/54 | 42/54 | 48/54 | 6/72 | 5/72 | 9/72 |

En la última etapa 6, los diagnósticos PNG más frecuentes fueron ausencia de un chunk con CRC válido desde el offset 8 (40) e IHDR con CRC incorrecto (11). En PDF predominó el marcador EOF ausente (50), seguido de trailers y objetos incompletos. En ZIP aparecieron 55 EOCD ausentes o malformados, siete indicios de múltiples discos y cuatro discrepancias en el recuento central. Los diagnósticos son observaciones del parser.

TXT ya entrega fragmentos legibles en 54 casos, con una fidelidad mediana del 11.3329% según la similitud histórica. CSV pierde filas cuando falla la sintaxis o la decodificación y el rescate de prefijos cubre un subconjunto del dialecto sin comillas. JSON conserva el agrupamiento por fronteras de objeto y la regla de cobertura de etapa 6, con fidelidad mediana de 15.2545%. La etapa 7 concentra los cambios de motor medidos en PNG, PDF y ZIP.

## Cambios y pruebas dirigidas

- **PNG.** Se mantienen los límites declarados de IDAT cuando la alternativa de resincronización carece de CRC válido. Antes dos CRC consecutivos dañados podían hacer que el parser incorporara los encabezados intermedios al flujo zlib. El validador exige exactamente los bytes que determina IHDR. La descompresión incremental evita reservar unos 64 MiB para el buffer inicial de `flush()`.
- **PDF.** La búsqueda de `stream` queda dentro de su objeto. La longitud indirecta requiere una definición entera única y un `endstream` en el offset esperado. Las búsquedas de respaldo terminan en el siguiente objeto candidato. El parser trabaja con un subconjunto del formato y una coincidencia textual todavía puede resultar ambigua sin validar la tabla de referencias. Los identificadores repetidos se tratan como ambiguos para la resolución de longitud.
- **ZIP.** Tras fallar tamaño, CRC o descompresión, el escáner vuelve a buscar desde la firma fallida. El tamaño dudoso ya no le permite saltarse una entrada posterior. El escaneo conserva el límite de entradas y añade límites de intentos y de bytes comprimidos procesados para la ruta sin descriptor.

Las pruebas nuevas fallaron contra el motor anterior y pasaron con la corrección. El benchmark dirigido usa otras tres semillas independientes (12041, 13033, 17093). Sus nueve hashes dañados son iguales antes y después. PNG recuperó 3/3 filas exactas frente a 0/3. PDF pasó de 0/3 a 3/3 frases exactas atribuidas al objeto correcto. ZIP pasó de 0/3 a 3/3 miembros exactos. Cada resultado representa una unidad medida. El pico trazado del primer PNG dirigido pasó de 67,131,617 bytes tras la corrección de límites a 324,018 bytes tras optimizar el buffer.

## Matriz general

Se verificaron los hashes en disco en los 378 casos de ambas corridas. Se usaron las referencias, semillas y funciones de evaluación históricas. Las columnas cuentan ensayos salvo «candidatos», que cuenta artefactos.

| Formato | N | Candidatos | Abren | Legibles | Útiles | Válidos | SHA-256 del original |
|---|---:|---:|---:|---:|---:|---:|---:|
| TXT | 54 | 54 → 54 | 54 → 54 | 54 → 54 | 54 → 54 | 54 → 54 | 0 → 0 |
| CSV | 54 | 42 → 42 | 42 → 42 | 42 → 42 | 28 → 28 | 42 → 42 | 0 → 0 |
| JSON | 54 | 75 → 75 | 48 → 48 | 48 → 48 | 42 → 42 | 48 → 48 | 0 → 0 |
| PDF | 72 | 13 → 14 | 11 → 6* | 6 → 7 | 6 → 7 | 11 → 11 | 0 → 0 |
| PNG | 72 | 5 → 5 | 5 → 5 | 5 → 5 | 5 → 5 | 5 → 5 | 1 → 1 |
| ZIP | 72 | 33 → 95 | 7 → 7 | 9 → 9 | 9 → 9 | 7 → 7 | 0 → 0 |

*La matriz histórica no usó Poppler para los cinco casos que bajan en apertura. Al volver a probar sus cinco candidatos históricos con el mismo `pdfinfo` de la etapa 7, todos devolvieron código 1. El validador interno sigue aceptando algunos contenedores que rechaza Poppler. El caso adicional legible es `derived-pdf-large.pdf`, perfil `low`, ensayo 3. La fidelidad mediana del PDF entre candidatos evaluables pasó de 2.4386% a 5.7663%.

Windows System.Drawing abrió los cinco PNG de la matriz, todos de 1 × 1, y devolvió RGBA (255, 0, 0, 255). Los cinco tienen coincidencia de píxel en la métrica histórica y uno tiene SHA-256 idéntico al original. Como la matriz cargó el motor antes del cambio de buffer, se repitieron los 72 PNG con el motor final. Coincidieron todos los hashes de candidatos, sus selecciones y sus estados de validez y legibilidad.

ZIP produjo 50 entradas que coinciden en nombre y SHA-256 de contenido con la referencia, frente a 21 antes. De los 95 candidatos, 45 quedan sin confirmación por ese criterio. Una coincidencia CRC no confirma por sí sola los metadatos de nombre. La fidelidad del candidato seleccionado y las tasas por archivo se mantuvieron. Se usó `tar` para candidatos de tipo ZIP donde aplicaba y los parsers estándar de Python para CSV y JSON.

El resumen JSON registra las medianas de fidelidad, tiempo y pico trazado de cada formato. No se observaron descensos de fidelidad en los casos emparejados. Los tiempos mayores de la corrida actual incluyen evaluaciones con distintos validadores y variación de ejecución. El pico de `tracemalloc` mide asignaciones de Python, no el proceso completo ni la memoria de Poppler. No se generalizan las tasas fuera de estas muestras.

## Reproducción

Desde el repositorio, usando identificadores nuevos si ya existen las carpetas de resultados:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests
python scripts/run_stage4_matrix.py --run-id stage7-general-v1 --trials 3 --seed-run-id stage4-20261203-v1 --reuse-new-references-from stage4-20261203-v1
python scripts/compare_stage7.py stage7-general-v1
python scripts/check_stage7_png_replay.py
python scripts/run_stage7_probes.py experiments/runs/stage7-directed-v1/after.json
```

Para repetir la medición base de los casos dirigidos, apunta `PYTHONPATH` a `src` de una copia local en `65ad07a` y ejecuta el mismo script indicando un archivo de salida diferente. Los JSON incluyen el SHA-256 de las entradas y las semillas. Los CSV conservan los conteos y tiempos históricos por ensayo.

## Límites y siguientes experimentos

1. **PNG.** Medir candidatos de cabecera zlib con coincidencia simultánea de CRC del chunk, Adler-32, tamaño y filtros. Evaluar DEFLATE parcial con puntos de reinicio auténticos y dejar como inciertos los prefijos que solo decodifican.
2. **PDF.** Priorizar un chequeo independiente de `startxref`, catálogo y límites de stream, además de un ensayo de Flate truncado con evidencia de procedencia. El armador de PDF sigue produciendo documentos nuevos a partir del texto extraído.
3. **ZIP.** Comparar cobertura de entradas por archivo tras daños de EOCD y de descriptores. Registrar por separado nombres dudosos y cuerpos cuyo SHA-256 coincide.
4. **CSV, JSON y TXT.** Ampliar la validación independiente con UTF-8 y CSV multilínea, fronteras JSON anidadas y cortes CRLF. Medir fidelidad contra controles para evitar que una salida mayor desplace a un candidato más fiel.
