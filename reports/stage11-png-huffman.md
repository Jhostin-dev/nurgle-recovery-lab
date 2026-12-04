# Etapa 11 · Bloque Huffman final después de un hueco

Base `ed5a2c9`. El checkout solicitado estaba en `feat/stage11-png-huffman-research` y el índice coincidía con HEAD. Git no pudo inspeccionar el estado completo del worktree bajo los permisos de la sesión. Se creó una copia escribible de la misma rama desde un bundle de HEAD. Esa copia empezó limpia y pasó las 77 pruebas iniciales. Los cuatro stashes del repositorio original se consultaron por reflog.

## Auditoría y modelo de evidencia

La reparación de `png_file.py` parte de la geometría y del flujo zlib desde su inicio. `png_crc_prefix.py` comprueba los IDAT consecutivos hasta el primer CRC dudoso. La recuperación de etapa 9 recorre bloques almacenados, y la etapa 10 registra sus recortes como parciales. Sus pruebas cubren controles de cabecera, payload y checksum, además de coordenadas y prioridad de una salida completa. La ruta experimental de esta etapa queda fuera del registro.

| Estructura | Evidencia y dependencia |
|---|---|
| Almacenado | Cabecera alineada seguida de `LEN/NLEN`. Un payload defectuoso puede saltarse si su cabecera sigue respaldada y el tamaño encaja. |
| Huffman fijo | El formato define los códigos. La posición exacta del primer bit y la ventana LZ77 siguen siendo dependencias distintas. |
| Huffman dinámico | La propia cabecera codifica las longitudes de los códigos. zlib reconstruye y comprueba las tablas a partir de esos bytes. Si faltan bits o se pierde el límite inicial, se rechaza. |
| LZ77 | Una referencia puede alcanzar hasta 32 KiB previos, incluso cruzando bloques. Una ventana vacía acepta literales y referencias a bytes ya emitidos en el mismo bloque, y rechaza referencias fuera de ese historial. |
| Filas PNG | Las longitudes previas deben permitir calcular el offset de imagen. None y Sub pueden arrancar un recorte. Up, Average y Paeth necesitan la fila anterior. A partir de la primera fila reconstruible, se conservan los filtros originales. |

Los cortes IDAT son arbitrarios. El método deriva la posición desde la cabecera zlib y una cadena continua de bloques almacenados con cabeceras respaldadas por CRC. Los IDAT se concatenan y suministran procedencia, incluso cuando dividen el bloque Huffman. Véanse [RFC 1951 §3.2](https://www.rfc-editor.org/rfc/rfc1951) y [PNG §10](https://www.w3.org/TR/png-3/#compression).

## Experimento y alcance

`recover_huffman(raw)` reutiliza el recorrido acotado de la etapa 9. Tras omitir bytes de un bloque almacenado con payload dañado, exige un único bloque final fijo o dinámico completo. Prueba una sola decodificación raw con ventana inicial vacía, sin diccionario. Exige EOF exacto, tamaño esperado por IHDR y CRC de los IDAT que contienen el bloque y el campo Adler. El Adler-32 global sigue sin verificar. El recorte conserva las filas completas desde el primer filtro independiente. El reporte registra rangos comprimidos, coordenadas y filtros. El rango comprimido abarca todo el bloque, incluso cuando algunas filas iniciales decodificadas se descartan.

Este experimento cruza un daño en un bloque almacenado anterior para recuperar un bloque Huffman intacto. **La recuperación tras daño interno en un bloque Huffman sigue sin demostrarse.** El límite de salida de 8 MiB, 4.096 bloques y 4.096 IDAT se conserva, junto con un plazo cooperativo de dos segundos. El recuperador recibe únicamente los bytes dañados. La referencia se usa para fabricar el par y evaluar el resultado.

Los fixtures combinan RGB, RGBA y gris, con tres resoluciones y todos los filtros. Usan zlib nivel 6 para las colas. Las semillas base son 11501 y 11821 para desarrollo y validación, respectivamente. Cada grupo incluye seis colas comprimidas que usan patrones repetidos, ocho controles negativos (referencias externas, primeros bytes del bloque corruptos, límite anterior dañado y truncamiento) y dos casos de solo literales. Estos últimos produjeron varios bloques en las imágenes medianas y se rechazaron. Las pruebas unitarias más pequeñas demuestran el caso de literales de un solo bloque. Los controles externos se construyeron con un diccionario válido del prefijo y fallaron al probar la ventana vacía.

## Resultados

System.Drawing comparó los recortes en sus coordenadas originales. Las cifras adicionales cuentan filas completas que el candidato seleccionado de etapa 10 no recuperó. Para las seis salidas de validación:

| Dimensiones | Filas adicionales por variante fija/dinámica | Píxeles adicionales por variante |
|---|---:|---:|
| 384×256 RGB | 121 | 46.464 |
| 1024×768 RGBA | 378 | 387.072 |
| 1280×960 gris | 475 | 608.000 |
| Total de ambas variantes | 1.948 | 2.083.072 |

En desarrollo se obtuvieron los mismos conteos con otras semillas. Los doce recortes abrieron y dieron cero píxeles discrepantes. La etapa 10 ya producía candidatos legibles en los 16 casos de cada grupo; las ganancias corresponden a contenido posterior al hueco. El prototipo se abstuvo diez veces por grupo. En validación, el máximo fue 8,143 ms y 4.851.173 bytes trazados en Python, excluidas la carga de archivos, la evaluación base y la comparación externa.

En los 72 ensayos históricos coincidieron los hashes de originales, entradas dañadas y salidas seleccionadas de etapa 10. Se mantuvieron 5/72 aperturas. El prototipo se abstuvo en los 72 casos (62 por framing de IHDR, nueve por CRC de IHDR y uno por disposición de chunks). Los resultados dirigidos miden un diseño sintético común con semillas distintas y no estiman la tasa de recuperación de PNG arbitrarios.

## Reproducción

Configurar `PYTHONPATH` con el `src` de esta rama. Ejecutar `python -m unittest discover -s tests` desde su checkout. Para repetir el experimento ejecutar `python scripts/run_stage11_png.py LAB SALIDA` con LAB apuntando al laboratorio que contiene los 72 archivos en `experiments/runs/stage7-general-v1/damaged`. SALIDA debe ser un directorio nuevo bajo `LAB/experiments/runs`. Después ejecutar `pwsh -File scripts/check_stage9_pixels.ps1 -Trials SALIDA/trials.json -Output SALIDA/pixels.json`. El runner valida los hashes históricos de daño y salida. El archivo archivado incluye también la verificación de los hashes de las referencias frente a la etapa 8. La suite final dio 79 aprobadas, 0 fallidas y 0 omitidas.

La rama de revisión conserva commits separados para fixtures, prototipo, evaluación e informe. El bundle requiere `ed5a2c9`. Los PNG generados quedan en el laboratorio y los commits contienen solo código, pruebas y evidencia textual.
