# Motor inicial de recuperación

## Qué hace

- **TXT:** conserva el archivo si es UTF-8 legible. Si hay bytes inválidos o controles, extrae secuencias imprimibles y las separa con saltos de línea nuevos. El separador no se presenta como byte recuperado.
- **CSV:** conserva entrada válida tal cual. Si no parsea, rescata filas que se puedan leer con `csv.reader(strict=True)` y coincidan con el ancho más común, conservando su orden. Puede perder filas; CSV con campos multilínea no se repara en esta etapa.
- **JSON:** conserva JSON parseable tal cual. Si el documento está roto, extrae valores completos que el decodificador estándar puede parsear y los escribe en un array JSON nuevo. El contenedor y sus delimitadores son reconstruidos; los valores no se inventan. Se pierde la estructura de claves/objetos de origen.
- **Otros formatos:** no se genera una falsa salida reparada. PNG, PDF y ZIP solo se ejercitan con validadores de laboratorio en la matriz.

## Limitaciones

El muestreo aleatorio puede convertir bytes dañados en caracteres ASCII válidos. El detector no puede distinguirlos con certeza sin referencia. Un parseo exitoso significa que el archivo es estructuralmente legible según el parser usado, no que todo el contenido sea correcto. Las métricas de similitud de etapa 2 se calculan con originales sintéticos conocidos y no están disponibles para un archivo CTF sin referencia.

La matriz informa contenido TXT como bytes del archivo de referencia conservados en offset exacto; CSV como celdas de filas coincidentes; JSON como valores hoja coincidentes. Son denominadores distintos, descritos por campo, no se deben comparar como una única medida universal.
