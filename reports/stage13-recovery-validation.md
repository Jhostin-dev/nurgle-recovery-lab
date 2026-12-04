# Etapa 13 · Primera matriz de recuperación

Se evaluó el registro de recuperación del commit base `9119562`, en `feat/stage13-recovery-validation`. El código de recuperación conserva el mismo árbol que la base. La evaluación añade un script, dos pruebas de regresión y un registro de resultados. Las 82 pruebas base pasaron antes del trabajo. La suite final aprobó 84, con cero fallos y cero omisiones en Python 3.11.18.

## Diseño reproducible

Una referencia sintética por formato y seis ensayos por referencia, para un total de 36. Las referencias cubren PNG con varios IDAT, PDF de una página con texto Flate, ZIP con dos miembros almacenados, TXT UTF-8 con CRLF y LF, CSV con un campo entrecomillado que contiene una coma, y JSON con varios objetos. Los originales y todas las entradas se escriben en un directorio nuevo bajo `work`. Los archivos históricos y los resultados de sesiones anteriores quedan fuera de esa carpeta.

- `clean` conserva el original intacto y comprueba que exista una salida exacta.
- `localized` sustituye un byte en la firma PNG, en `startxref` del PDF, en la firma del directorio final ZIP o dentro de una palabra, campo o valor UTF-8 en los formatos de texto.
- `low-a` y `low-b` ejecutan el simulador Python con densidad 0,1, modo 0 y semillas 13103 y 13109.
- `extreme` usa densidad 0,6, modo 1 y semilla 13121.
- `erased` sustituye todos los bytes por ceros y sirve de control negativo.

El motor recibe la ruta de la entrada del ensayo. El evaluador lee el original aparte para calcular su SHA-256. Recalcula el hash de cada salida desde disco, lo contrasta con el reporte y comprueba que el original y la entrada se conserven. Una copia exacta requiere el mismo SHA-256 que el archivo original completo. Se contabilizan por separado la copia exacta entre todos los candidatos y la exactitud del candidato seleccionado. «Legible» refleja el indicador interno del motor. «Abstención» significa que el registro no produjo candidatos.

## Resultados

| Formato | Casos | Algún candidato exacto | Selección exacta | Con candidato marcado legible | Abstenciones |
|---|---:|---:|---:|---:|---:|
| PNG | 6 | 1 | 1 | 2 | 4 |
| PDF | 6 | 1 | 0 | 2 | 4 |
| ZIP | 6 | 1 | 0 | 2 | 4 |
| TXT | 6 | 1 | 1 | 5 | 1 |
| CSV | 6 | 1 | 1 | 5 | 1 |
| JSON | 6 | 1 | 1 | 4 | 2 |
| Total | 36 | 6 | 4 | 20 | 16 |

Las seis coincidencias del archivo completo corresponden a los controles intactos. Hubo **0/30 recuperaciones exactas entre las entradas dañadas**. Todas las mutaciones localizadas produjeron candidatos marcados legibles. El PDF y ZIP intactos exportaron una copia exacta, pero el ranking eligió un TXT extraído en ambos casos.

| Formato | Perfiles con abstención |
|---|---|
| PNG, PDF, ZIP | `low-a`, `low-b`, `extreme`, `erased` |
| TXT | `erased` |
| CSV | `extreme` |
| JSON | `extreme`, `erased` |

El CSV completamente borrado produjo una copia de sus mismos bytes NUL, marcada por el motor como legible y estructuralmente válida. Es un falso positivo de legibilidad en este control y su SHA-256 difiere del original. El motivo interno de cada abstención queda fuera del alcance del reporte del registro, que enumera las estrategias ejecutadas y sus candidatos. Los indicadores internos se conservan tal como los devuelve el motor.

## Reproducción e interpretación

Desde el checkout de la rama, con Python 3.11:

```powershell
$env:PYTHONPATH = "src"
New-Item -ItemType Directory -Path work -Force | Out-Null
python -B -m unittest discover -s tests
python -B scripts/run_stage13_matrix.py work/stage13-matrix-nueva
```

El resultado por ensayo está en `reports/stage13-recovery-results.json`. Dos corridas produjeron JSON idéntico por SHA-256 (`0d299925fec2390ad98519a9fd1f57fe2ef95a21e127f9aa02a640ac39158222`). Las pruebas verifican además el rechazo de una salida cuyo hash declarado difiere de los bytes escritos y la protección contra sobrescritura. Los hashes de archivos comprimidos pueden depender de la versión de zlib. La matriz cubre fallos definidos sobre una referencia por formato. Sirve como línea base de exactitud del archivo completo. La utilidad parcial, la exactitud de miembros ZIP o de píxeles PNG, y las tasas sobre archivos reales quedan fuera de este ensayo.
