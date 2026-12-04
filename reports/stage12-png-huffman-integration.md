# Etapa 12 · Integración de recortes Huffman PNG

Base `7ce32e7` en `feat/stage12-png-huffman-integration`. El índice del worktree original coincide con HEAD. Git no permitió consultar el estado completo de ese directorio desde esta sesión. La copia de revisión se creó mediante un bundle de la rama y empezó con el árbol limpio. Se consultaron las cuatro entradas del reflog de `refs/stash`. La suite base en esta sesión pasó con 79 pruebas, incluida Poppler.

## Arquitectura y evidencia

`recover` detecta el formato y el registro despacha las estrategias. Las vías generales de PNG, single-IDAT y prefijo CRC conservan sus callbacks. El recorte stored usa el snapshot de bytes que el motor ya leyó y verificó con SHA-256. La estrategia nueva, `png-huffman-suffix`, utiliza ese mismo snapshot y llama al prototipo `recover_huffman(raw)`. Ambos adaptadores comparten la conversión al contrato `RecoveryArtifact`. No hay segunda lectura propia, referencia ni parser nuevo. Las rutas y los SHA-256 se escriben en `recovery_report.json`, y la estructura de cada PNG exportado se valida con el validador existente.

El sufijo se clasifica como `RECUPERACIÓN PARCIAL`. La evidencia contiene dimensiones, rango de filas de extremo final exclusivo, desplazamiento vertical, cantidad de píxeles, rangos de archivo con CRC coincidente, rango descomprimido, filtros y sus dependencias. `final_block` registra si Huffman es fijo o dinámico, el intervalo lógico dentro de zlib y los cero bytes de historial inicial. El rango comprimido se refiere al bloque completo y puede incluir bytes que participan en filas descartadas antes del primer filtro independiente. Los rangos respaldan el origen del recorte, pero su identidad de píxeles solo se afirma al contrastarlo con una referencia independiente.

Hay un candidato como máximo. Se mantienen las cotas del prototipo de 8 MiB para entrada y geometría descomprimida, 4.096 IDAT, 4.096 bloques y dos segundos de plazo cooperativo. Si faltan límites confiables, tablas completas, filas reconstruibles o historial necesario, la estrategia se abstiene. El Adler-32 del flujo original queda sin verificar aunque el recorte abre y tiene checksums nuevos válidos. El modelo recupera un bloque Huffman intacto posterior a una región dañada y deja fuera la recuperación dentro de un bloque Huffman corrupto.

## Ranking y pruebas

El ranking existente prioriza estructura y legibilidad, luego evidencia de integridad del contenedor. El recorte no eleva esa última señal porque su evidencia se limita a los rangos de origen. En igualdad de nivel, el respaldo CRC de las filas y la cobertura influyen en la selección. La prueba de reparación completa con un solo byte dañado conserva el candidato completo como preferido y el recorte Huffman como artefacto disponible. El registro conserva las vías stored y Huffman y no suma sus regiones. TXT, CSV, JSON, PDF y ZIP conservan el comportamiento de su suite.

Las tres pruebas nuevas verifican ambas tablas Huffman sobre bytes filtrados, coordenadas, hashes y CRC por intervalo. También cubren historial externo, límites dudosos, alteración de tablas, truncamiento y cotas de entrada, salida, recuento y tiempo. Se ejecutó además la CLI sobre una copia sintética. Resultado final de la suite: 82 aprobadas, cero fallidas, cero omitidas.

## Resultados emparejados

Los 104 casos coincidieron por SHA-256 de referencia y archivo dañado con el archivo de etapa 11. Los doce recortes exportados coincidieron byte por byte con los de etapa 11 y con el prototipo ejecutado de nuevo. Windows System.Drawing abrió los doce y dio cero píxeles discrepantes. Las veinte abstenciones de los grupos dirigidos y las 72 de la matriz histórica coincidieron con las causas archivadas. Los artefactos anteriores y su evidencia se mantuvieron idénticos al ejecutar el motor en modo etapa 10, con el nuevo callback desactivado.

| Grupo | Ensayos | Aperturas etapa 10 | Recortes nuevos | Filas exactas adicionales | Píxeles exactos adicionales |
|---|---:|---:|---:|---:|---:|
| Desarrollo | 16 | 16 | 6 | 1.948 | 2.083.072 |
| Validación | 16 | 16 | 6 | 1.948 | 2.083.072 |
| Histórico | 72 | 5 | 0 | 0 | 0 |

En validación se comprobaron 974 filas y 1.041.536 píxeles para cada tipo de Huffman. El ranking seleccionó el sufijo en cuatro casos de cada grupo, donde cubría más filas que el prefijo. Los dos recortes restantes de cada grupo siguieron disponibles y el prefijo más amplio conservó la selección. Las cifras adicionales miden los recortes respecto a la salida previa usando coordenadas y referencias sintéticas. Cada una de las cinco aperturas históricas conservó su candidato anterior.

| Grupo | Mediana prototipo aislado | Mediana etapa 10 | Mediana integrada | Pico Python integrado |
|---|---:|---:|---:|---:|
| Desarrollo | 0,516 ms | 1.956,162 ms | 2.123,777 ms | 24.084.428 bytes |
| Validación | 0,518 ms | 1.909,465 ms | 2.062,320 ms | 24.085.810 bytes |
| Histórico | 0,006 ms | 6,034 ms | 6,092 ms | 1.067.154 bytes |

El prototipo aislado alcanzó como máximo 8,401 ms y 4.851.173 bytes trazados en validación. Las medianas incluyen controles rápidos y las mediciones con trazado de memoria tienen coste propio. Los resultados por archivo quedan en `stage12-png-huffman-results.json`. Estas tasas corresponden a los fixtures medidos.

## Reproducción

Desde el laboratorio, apuntar `PYTHONPATH` a `src` de esta rama. Ejecutar `python -m unittest discover -s tests` desde el checkout. Después ejecutar `python scripts/run_stage12_png.py LAB PREVIO SALIDA`, usando para PREVIO la corrida de etapa 11 con `trials.json`, sus PNG dirigidos y recortes. SALIDA debe ser nueva bajo `LAB/experiments/runs`. Los dañados históricos se leen de `LAB/experiments/runs/stage7-general-v1/damaged`. Para descodificación independiente en Windows ejecutar `pwsh -File scripts/check_stage9_pixels.ps1 -Trials SALIDA/trials.json -Output SALIDA/pixels.json`. Si se mueve el laboratorio, regenerar las rutas absolutas del manifiesto previo mediante el runner de etapa 11 y comprobar los hashes contra su archivo versionado.

El runner mide el prototipo sobre bytes precargados y luego el motor con y sin la estrategia. El motor incluye lectura y exportación. Los picos corresponden a memoria trazada por Python durante cada ejecución. La comparación de píxeles se ejecuta aparte y cuenta coordenadas nuevas respecto al candidato previo, por lo que una fila superpuesta no se cuenta dos veces. Los binarios quedan en el laboratorio. Git conserva código, pruebas y resultados textuales.
