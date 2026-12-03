# Informe técnico — etapa 2

**Fecha:** 2026-12-03. **Run reproducible:** `stage2-seed20261203-v3`. La prueba de humo de CLI está en `recovered/cli-smoke-v3/`.

## Alcance y controles

- Se revisaron las 9 pruebas originales; continúan pasando. Se añadieron 12 pruebas de recuperación/simulación: **21 aprobadas** en total.
- Los 14 fixtures de etapa 1 conservaron sus hashes SHA-256; cero discrepancias.
- La matriz tiene **26 casos**: 14 fixtures de referencia más 12 derivados sintéticos que elevan el tamaño de TXT, CSV, JSON, PNG, PDF y ZIP. Cada perfil/caso tiene 3 repeticiones: **468 ensayos**.
- Perfiles: `low` 0.1, `extreme` 0.6 con modo de encabezado, y densidades manuales 0.05, 0.25, 0.9 y 1.0.
- Solo se escribió en subdirectorios del laboratorio: referencias copiadas/generadas, dañados y recuperados. El script rechaza reutilizar el ID de una corrida.
- No se ejecutó Nurgle's Gift C++. El entorno sigue sin compilador C++; la matriz mide un modelo Python de sorteos uniformes, determinista por semilla, no idéntico a la secuencia C++.

## Resultados principales

La tabla completa de 48 combinaciones formato/perfil, incluyendo posiciones únicas, diferencias efectivas, estructura, contenido, hash, tiempo y pico de asignación Python está en el [reporte de la matriz](../experiments/runs/stage2-seed20261203-v3/report.md); `results.json` y `summary.csv` contienen datos por ensayo y agregados.

| Formato / perfil | Bytes intactos mediana | Salida recuperada válida | Contenido de referencia recuperado | Observación |
|---|---:|---:|---:|---|
| TXT / low | 90.6% | 100% | 90.6% de bytes exactos | Los fragmentos se conservan como UTF-8 legible. |
| TXT / extreme | 54.8% | 100% | 54.8% de bytes exactos | Puede abrirse y leerse, aunque perdió más de 45% de bytes. |
| CSV / low | 90.7% | 66.7% | 34.7% de celdas | Se abrieron algunas salidas tras descartar filas rotas. |
| CSV / extreme | 53.7% | 33.3% | 0.0% de celdas en mediana | Que CSV parseara no significó que sobrevivieran valores originales. |
| JSON / low | 90.4% | 100% | 47.6% de valores hoja | El array reconstruido es JSON válido, pero perdió más de la mitad de valores esperados en mediana. |
| JSON / extreme | 54.7% | 100% | 2.8% de valores hoja | Ejemplo claro de archivo que abre con poco contenido útil. |
| PNG / PDF / ZIP | 51–91% aprox. | Sin módulo de recuperación | No aplica | Se midió la validez de daños; los módulos de reparación siguen pendientes. |

Ninguna salida coincidió en SHA-256 con su referencia (0 de 162). Esto no invalida que TXT/CSV/JSON abrieran: hash exacto y utilidad son criterios distintos. Sin embargo, no se etiqueta como completa una salida que no conserve todo el contenido medido.

Los derivados originales pasaron los validadores de laboratorio antes de corromperlos: PNG validó chunks/CRC y descompresión zlib; ZIP pasó CRC de entradas; PDF pasó la verificación reducida de cabecera, EOF y balance de objetos. El validador PDF no sustituye un parser de producción. La memoria medida es `tracemalloc` de Python, no RSS.

## Prueba de CLI

Entrada simulada TXT + referencia sintética: salida separada, estado `RECUPERACIÓN FUNCIONAL`, texto UTF-8 válido, **92.3%** de contenido byte a byte recuperado, 48/52 bytes esperados coincidentes, hash diferente. El detalle JSON está en `recovered/cli-smoke/`.

## Lectura de evidencia

- **TXT** es el caso más tolerante: extraer caracteres legibles produce un documento que se puede leer, pero caracteres ASCII corruptos pueden pasar inadvertidos como texto válido.
- **CSV** permite rescatar registros completos; perder el encabezado o filas y conservar un parseo no garantiza semántica correcta.
- **JSON** puede abrir al rescatar valores dentro de un array. Ese resultado sirve para rescatar texto/datos, pero ya no conserva el árbol objeto original ni todas sus asociaciones clave/valor.
- **PNG/PDF/ZIP** muestran un quiebre estructural con estas densidades; aún falta intentar restaurar chunks/cabeceras, recuperar objetos/texto PDF y rescatar entradas ZIP por separado.
- Las métricas de contenido solo son conocidas porque estos son fixtures sintéticos. Sobre un archivo de competencia sin referencia, el sistema informa observaciones, no un porcentaje inventado de bytes originales.

## Incidencia de ejecución

La primera corrida se detuvo cuando un ZIP sintético dañado produjo `BadZipFile`, que el validador aún no capturaba. La muestra parcial se preservó y quedó excluida. Tras corregir el manejo, las corridas `stage2-seed20261203-v2` y `stage2-seed20261203-v3` completaron los 468 ensayos; `v3` corresponde al código final de clasificación.

## Siguiente experimento

1. Cargar el binario upstream en un entorno POSIX/WSL con compilador disponible, revisar el build y correrlo solo contra copias sintéticas nuevas con registro de hashes antes/después.
2. Comparar distribución de offsets y número único de posiciones con la simulación, sin asumir que sus bytes pseudoaleatorios sean iguales.
3. Implementar inspección/reparación PNG por chunk, después extracción de texto/objetos PDF y recuperación ZIP por entrada; cada salida debe quedar separada y validarse con un lector de formato.
4. Añadir corpus CSV con campos multilínea, JSON anidado y TXT UTF-8 con errores en separadores; mantener golden references y pruebas de no sobrescritura.
