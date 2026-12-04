# Etapa 8 · Filas PNG con respaldo de CRC

El bundle de etapa 7 pasó `git bundle verify`. La copia que contiene `f2f0970` pasó `git fsck --no-reflogs` y las 70 pruebas de su línea base. La rama de esta etapa, `feat/stage8-png-rows`, parte de ese commit. La suite actual tiene 71 pruebas.

## Auditoría de 72 ensayos

Cada referencia aporta 18 ensayos. Los conteos de mutaciones se solapan. El diagnóstico consulta las posiciones en la referencia para separar daños del contenedor de daños de compresión. La estrategia de recuperación recibe únicamente el archivo dañado.

| Referencia | Dimensiones | IDAT | Firma | Cuerpo IHDR | Longitud | Tipo | Campo CRC | Cabecera zlib | DEFLATE | Campo Adler | Sin IHDR utilizable con CRC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| sample | 1×1 | 1 | 13 | 15 | 17 | 16 | 14 | 11 | 13 | 11 | 12 |
| derived medium | 32×32 | 1 | 14 | 15 | 13 | 15 | 17 | 10 | 18 | 11 | 14 |
| multi IDAT | 96×64 | 4 | 15 | 17 | 16 | 15 | 16 | 9 | 18 | 11 | 12 |
| derived large | 160×160 | 1 | 13 | 16 | 15 | 15 | 15 | 11 | 18 | 13 | 15 |

En las tres referencias de más de un píxel, 30/54 cabeceras zlib eran inválidas incluso con la ubicación exacta de IDAT. Los 24 restantes fallaron al inflar DEFLATE desde su inicio. En la muestra 1×1 hubo cuatro discrepancias Adler tras inflar, un tamaño incorrecto y un filtro inválido. Ningún ensayo conservó íntegro el primer chunk IDAT. La matriz histórica cubre resoluciones pequeñas según estándares de imagen y patrones de sobrescritura dispersa. Las pruebas dirigidas añaden resoluciones mayores y daños localizados.

La etapa 7 ya repara ciertos bytes de tipo, longitud y cuerpo con evidencia de CRC, y valida el tamaño exacto de las filas cuando puede descomprimir. Su ruta de prefijos conserva la salida de llamadas incrementales previas a un error, que puede perder la última fila si la llamada siguiente coincide con el daño. `png_single_idat.py` requiere una disposición IHDR/IDAT/IEND específica, un CRC de IDAT que coincida y un flujo zlib completo. El registry distingue validación de salida de evidencia del origen. Un PNG nuevo puede abrirse aunque su prefijo siga siendo incierto.

## Estrategia

`png_crc_prefix.py` exige firma e IHDR originales con CRC válido, profundidad de ocho bits, imagen sin entrelazado y color gris, RGB, gris con alfa o RGBA. Procesa un solo flujo zlib formado por los IDAT contiguos desde el offset 33. Antes de entregar bytes al decodificador, comprueba el CRC de cada chunk sobre los bytes originales y se detiene en el primer límite dudoso. Escribe un recorte con las filas completas a partir de la fila cero. Los filtros None y Sub usan información de la fila actual. Up, Average y Paeth requieren además la fila anterior. Cada dependencia del recorte procede de filas conservadas. La cabecera del recorte y los checksums de salida se generan de nuevo. Los metadatos auxiliares quedan fuera, por lo que la prueba acredita muestras de píxel y no equivalencia de color gestionado.

El registro guarda el intervalo de filas, los offsets de los datos IDAT y el estado sin verificación Adler del flujo original. El candidato con prefijo respaldado se prefiere a un prefijo incierto dentro del mismo nivel de validación. Se conservan los candidatos anteriores. El CRC respalda la integridad del fragmento y deja abierta la posibilidad de colisiones. La identidad de píxeles se mide contra la referencia con un decodificador independiente. El código limita la entrada a 64 MiB, la geometría descomprimida de esta estrategia a 16 MiB y la inspección a 4.096 chunks IDAT.

La técnica no reinicia DEFLATE después de un hueco. Un límite IDAT puede caer en cualquier punto de DEFLATE y las referencias hacia atrás pueden cruzarlo. Un marcador aparente tampoco demuestra el estado de la ventana ni la posición de las filas. La reparación de cabecera zlib solo sería justificable si una alternativa acotada permitiera verificar el flujo con checksums originales, geometría y filtros. Si se pierde IHDR o falla el primer IDAT, la estrategia se abstiene.

## Resultados

En los 72 pares históricos coincidieron los SHA-256 de originales y dañados, los candidatos seleccionados y los conteos de apertura y legibilidad. Las dos versiones obtuvieron cinco imágenes 1×1 legibles con píxeles idénticos, incluida una salida con SHA-256 idéntico al archivo original. Cero casos mayores aportaron filas con respaldo del prefijo.

En las pruebas dirigidas se usaron tres semillas, niveles de compresión 1, 6 y 9, y los cinco filtros intercalados. Se ejecutaron 12 pares con hashes idénticos. Los tres casos con prefijo IDAT intacto produjeron estos resultados por comparación BGRA con Windows System.Drawing:

| Tamaño y formato | Filas exactas antes → después | Píxeles coincidentes después | Cobertura de la imagen |
|---|---:|---:|---:|
| 384×256 RGB | 110 → 111 | 42.624 | 43,36 % |
| 1024×768 RGBA | 304 → 305 | 312.320 | 39,71 % |
| 1280×960 gris | 418 → 419 | 536.320 | 43,65 % |

En total son 835 filas y 891.264 píxeles comprobados, con una ganancia de tres filas y 2.688 píxeles respecto de la etapa 7. Los nueve controles con un solo IDAT dañado, primer CRC dañado o geometría alterada conservaron los candidatos de la vía anterior y la nueva estrategia se abstuvo. El decodificador independiente abrió las 12 salidas seleccionadas de ambas versiones. Hubo cero falsos positivos entre las 835 filas con respaldo de CRC en este conjunto.

| Grupo | Mediana de tiempo antes → después | Mayor pico Python antes → después |
|---|---:|---:|
| Matriz histórica | 4,62 → 4,86 ms | 1.067.041 → 1.066.825 bytes |
| Pruebas dirigidas | 2,737 → 2,707 s | 20.218.761 → 20.218.745 bytes |

La mediana dirigida incluye nueve controles y oculta el coste de los tres casos que ejecutan ambas vías de recuperación. Esos tres pasaron de 0,622 / 7,338 / 2,746 s a 0,890 / 9,857 / 3,614 s con trazado de memoria activo. Los valores son mediciones observadas en esta máquina. La optimización de lectura eliminó una reserva anticipada de 64 MiB detectada en la primera implementación.

## Reproducción e integración

Ejecutar `scripts/run_stage8_png.py LAB SALIDA probes` y repetir en modo `historical`. LAB es la raíz del laboratorio y SALIDA debe ser un directorio nuevo bajo `experiments/runs`. Usar el mismo script con `PYTHONPATH` apuntando primero a `src` en `f2f0970` y luego a `src` en etapa 8. El modo histórico requiere las copias dañadas de la etapa 7. Si faltan, reproducirlas en un laboratorio separado con el evaluador de etapa 7 y las semillas documentadas allí. Verificar los hashes contra la matriz histórica.

Ejecutar `scripts/compare_stage8_pixels.ps1 -Lab LAB -Before TRIALS_7 -After TRIALS_8 -Output PIXELS_JSON` con PowerShell 7 en Windows. El script compara píxeles BGRA por coordenadas y distingue filas exactas de coincidencias parciales. `scripts/audit_stage8_png.py LAB AUDIT_JSON` reproduce la auditoría estructural. Las salidas nuevas se crean en rutas exclusivas y los JSON archivados incluyen tiempo y pico de `tracemalloc` por ensayo. Ese pico mide asignaciones Python durante recuperación y excluye la comparación externa.

Para importar el trabajo, usar `git bundle verify work/stage8-review.bundle` seguido de `git fetch work/stage8-review.bundle refs/heads/feat/stage8-png-rows:refs/heads/feat/stage8-png-rows` en la raíz del laboratorio. Esto requiere que el repositorio receptor ya tenga el historial hasta `f2f0970`. Si solo dispone de `65ad07a`, importar primero la rama de etapa 7 desde `work/stage7-review.bundle`. Revisar el diff `f2f0970..feat/stage8-png-rows` y ejecutar `python -m unittest discover -s tests` desde un checkout separado de la rama de revisión.
