# Etapa 9 · Recuperación posterior a un bloque almacenado dañado

Base `6852a3b`. La rama de revisión parte de un bundle del worktree de integración. La sesión tiene acceso de lectura a ese worktree. Los commits se hicieron en una copia local de la misma rama y los cuatro stashes permanecen en el repositorio original.

## Auditoría

`png_file.py` descomprime desde el inicio y puede conservar un prefijo previo a un error. `png_crc_prefix.py` exige un prefijo contiguo de IDAT con CRC válido y se detiene al perder esa evidencia. `png_single_idat.py` depende de una disposición mínima y de un flujo completo. El registro puede elegir un prefijo respaldado y no intenta reiniciar DEFLATE después del daño. Los fixtures de etapa 8 confirman esa vía de prefijos.

| Problema | Cuándo queda determinado |
|---|---|
| Cabecera zlib dañada | Con CRC y reparación única bajo un modelo acotado puede verificarse un candidato. Este prototipo exige una cabecera intacta. |
| Límites de bloques perdidos | Un IDAT puede partir un bloque en cualquier byte. La posición se deriva siguiendo una cadena de cabeceras almacenadas respaldadas por CRC desde el comienzo. Una cabecera dudosa detiene el recorrido. |
| Bloques almacenados | `LEN/NLEN` y el offset de la cabecera determinan cuántos bytes se saltan. Los bloques posteriores contienen bytes literales y no necesitan una ventana LZ77. |
| Huffman fijo o dinámico | El fijo aporta la tabla, pero necesita un punto de entrada conocido y puede referirse a la ventana anterior. El dinámico requiere además su tabla intacta. Los dos casos se verificaron como rechazos del prototipo. |
| Posición de filas | La suma de las longitudes debe igualar la geometría IHDR. Solo se exportan filas completas y se registra su posición original. |
| Filtros PNG | None y Sub pueden iniciar la región. Up, Average y Paeth requieren la fila anterior. Se descartan las filas iniciales que dependan del hueco. Una vez restablecida esa dependencia se conservan los cinco filtros. |

Referencias técnicas: [RFC 1951, §3.2](https://www.rfc-editor.org/rfc/rfc1951) y [PNG, filtrado y compresión](https://www.w3.org/TR/png-3/).

## Prototipo

`png_stored_suffix.recover(raw)` recibe solo los bytes dañados. Admite PNG mínimos de 8 bits sin entrelazar, con gris, RGB o RGBA, y un único flujo zlib entre los IDAT contiguos. Sigue un solo recorrido con cabeceras verificadas sobre los bytes originales. Si algún rango de un payload almacenado cae en un IDAT con CRC inválido, omite todo ese bloque. Conserva un sufijo después del último bloque omitido. Exige el fin de cadena, la geometría completa y el campo Adler en un IDAT con CRC válido. **El Adler global del original queda sin verificar** porque falta el payload. Los offsets de origen respaldan el recorte, mientras la identidad de los píxeles se mide aparte contra cada referencia con System.Drawing.

Hay un candidato como máximo, 8 MiB de entrada, 8 MiB de tamaño descomprimido declarado, 4.096 IDAT y 4.096 bloques. El plazo de dos segundos es cooperativo. Las llamadas nativas acotadas por tamaño terminan antes de la siguiente comprobación. Las cotas aplican solo al prototipo, separado del registro principal. No se buscan supuestas firmas de reinicio ni se rellena el hueco.

## Experimento

Primero se probó una mutación de un byte. En los tres casos objetivo la etapa 8 ya recuperaba la imagen completa, así que el incremento fue cero. El segundo ensayo alteró dos bytes del payload central. Se usaron semillas 9137–9139 para desarrollo y 10243–10245 para validación. En cada grupo se mantuvieron cinco controles de cabecera de bloque, cabecera zlib, Adler, último payload y un IDAT único. El flujo de la técnica usa bloques almacenados. Las pruebas unitarias también producen flujos fijos y dinámicos con zlib nivel 6 y comprueban el rechazo.

| Caso en cada grupo | Filas coincidientes de etapa 8 | Filas nuevas exactas | Píxeles nuevos exactos | Cobertura adicional |
|---|---:|---:|---:|---:|
| 384×256 RGB | 128 | 126 | 48.384 | 49,22 % |
| 1024×768 RGBA | 386 | 378 | 387.072 | 49,22 % |
| 1280×960 gris | 482 | 475 | 608.000 | 49,48 % |

El grupo de validación sumó **979 filas nuevas y 1.043.456 píxeles exactos adicionales**. Desarrollo alcanzó el mismo conteo con otros píxeles. Los recortes abrieron con System.Drawing y los píxeles se compararon en su coordenada original. Hubo cero discrepancias en los seis recortes y cero candidatos en los diez controles. Las resoluciones y los límites compartidos hacen que el segundo grupo valide el contenido, con generalización limitada a este diseño estructural.

En los **72** casos históricos, las entradas y las referencias coincidieron por SHA-256 con el registro de etapa 8. Los hashes de todos los candidatos seleccionados por el motor anterior coincidieron. Se mantuvieron **5/72** aperturas y el prototipo emitió **0** recortes. Rechazó 62 por framing IHDR, 9 por CRC IHDR y 1 por disposición de chunks. La auditoría de etapa 8 ya había encontrado daño dentro de DEFLATE en los 54 casos de más de un píxel.

El máximo observado fue de 45,634 ms y 12.210.833 bytes de pico Python en validación. En la matriz histórica, la abstención consumió como máximo 0,076 ms y 2.257 bytes bajo el mismo método de medición.

## Reproducción

Desde el checkout de etapa 9, configurar `PYTHONPATH=src` y ejecutar `python -m unittest discover -s tests`. Para cada grupo usar `python scripts/run_stage9_png.py . experiments/runs/RUN-NUEVO GRUPO`, con `GRUPO` igual a `development`, `validation` o `historical`. La matriz histórica necesita las 72 copias dañadas de etapa 7 y su `trials.csv` original. Para el fixture multi-IDAT usar la referencia de etapa 4 con el mismo SHA-256 registrado en etapa 8. El runner comprueba el hash de cada copia antes de evaluar.

Con PowerShell 7 en Windows ejecutar `scripts/check_stage9_pixels.ps1 -Trials experiments/runs/RUN-NUEVO/trials.json -Output experiments/runs/RUN-NUEVO/pixels.json`. El directorio de salida debe ser nuevo. Los JSON archivados guardan hashes, rangos, filtros, motivos de rechazo, métricas de píxeles y tiempo y pico Python medidos para el prototipo. El pico excluye System.Drawing, el motor base y la lectura del archivo.
