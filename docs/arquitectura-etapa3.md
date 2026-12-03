# Arquitectura y límites de recuperación — etapa 3

## Coordinador de estrategias

`recovery.registry` separa el reconocimiento y la coordinación del código específico por formato. Cada módulo devuelve cero o más artefactos junto con evidencia; el coordinador guarda cada salida en una carpeta propia, valida el resultado independientemente y compara los candidatos. Para incorporar otro formato se registra una estrategia con sus extensiones y una función de recuperación.

La interfaz CLI limita entradas a directorios de laboratorio (`fixtures`, ejecuciones sintéticas, `recovered` y `work`) y salidas a `recovered`, ejecuciones o `work`. Comprueba rutas resueltas, rechaza enlaces simbólicos de entrada y abre salidas en modo exclusivo. Las funciones de los módulos pueden usarse desde código Python; las restricciones de directorio forman parte del coordinador/CLI, así que no se deben exponer a usuarios sin conservar esas comprobaciones.

La puntuación favorece candidatos que abren, conservan contenido legible, retienen integridad verificable del contenedor y preservan asociaciones estructuradas. No declara recuperación completa sin referencia original; un hash coincidente es evidencia más fuerte, pero la legibilidad puede ser el objetivo útil del CTF.

## Estrategias implementadas

| Formato | Evidencia comprobada | Acción conservadora | Límites principales |
|---|---|---|---|
| TXT | UTF‑8, caracteres imprimibles y rangos fuente | Conserva segmentos legibles sin rellenar huecos | Texto decodificable no demuestra significado ni contexto completo |
| CSV | Registros parseables y anchura consistente | Emite filas completas en CSV nuevo | Puede descartar una fila dañada; celdas recuperadas no demuestran que la fila original estuviera completa |
| JSON | Valores completos; pares clave/valor completos | Reconstruye envoltura JSON nueva | Los límites sintácticos pueden permitir valores válidos pero semánticamente parciales; se registra cada estrategia por separado |
| PNG | Firma, chunks, CRC, zlib, dimensiones y scanlines | Reescribe el contenedor a partir de filas completas | Solo admite PNG no entrelazado de 8 bits y filtros soportados; se omiten metadatos auxiliares en la salida reconstruida |
| PDF | Objetos indirectos simples, streams sin filtro o Flate, operadores `Tj`/`TJ` | Extrae texto y opcionalmente construye un PDF mínimo nuevo | No es un parser PDF completo: fuentes con mapas de caracteres, cifrado, filtros distintos, formularios, XRef complejos y layout quedan fuera |
| ZIP | Directorio, límites y lectura completa por entrada con CRC‑32 | Extrae cada entrada como archivo nuevo con nombre aplanado; recupera cabeceras locales cuando es posible | Rechaza ZIP64, multipartes, cifrado, filtros de compresión no admitidos y entradas con descriptor de datos en la ruta local |

## Seguridad de ZIP

El lector limita el archivo comprimido a 64 MiB, cada entrada a 16 MiB, expansión total a 64 MiB, cantidad de entradas a 5.000 y relación de expansión a 1.000. Inspecciona el conteo EOCD antes de materializar metadatos de entradas. Omite enlaces simbólicos, entradas cifradas y métodos de compresión no soportados. No concatena nombres de entrada a una ruta destino: los aplana y sanea. Cada entrada extraída se verifica por longitud y CRC‑32 antes de guardarse.

Los límites reducen riesgos de expansión y nombres hostiles, pero no hacen que un parser propio sea apto para analizar archivos ZIP arbitrarios sin supervisión. En el laboratorio se aceptan únicamente muestras sintéticas.

## Significado de las métricas

- **Apertura**: validación sintáctica/estructural específica del candidato. En PDF y otros formatos son verificaciones acotadas, no certificación de conformidad completa.
- **Legibilidad**: heurística de contenido visible o datos de entrada recuperables. TXT usa decodificación y densidad de caracteres; imagen requiere filas; PDF texto extraíble; ZIP contenido extraído.
- **Fidelidad**: comparación con referencia sintética conocida. TXT/PDF usan similitud de secuencia; CSV mide celdas exactas; JSON mide valores hoja; PNG compara píxeles decodificados; ZIP compara bytes por nombre de entrada. La similitud de secuencia es aproximada; porcentajes de formatos distintos no son directamente equivalentes.
- **Integridad estructural**: validación propia del módulo, separada de legibilidad y fidelidad.
- **Memoria**: pico de asignaciones Python informado por `tracemalloc`, no memoria residente total.

Un archivo que abre puede haber perdido contenido. Un archivo con hash distinto puede ser funcional. Un byte generado para reconstruir delimitadores/estructura no se etiqueta como byte original. El CTF acepta legibilidad, pero para afirmar recuperación exacta se requiere comparación de bytes o SHA‑256 contra una referencia conocida.

## Reproducción

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python scripts/run_stage3_matrix.py --run-id nuevo-run-id --trials 3
```

El runner solo simula las escrituras aleatorias en Python y escribe dentro de un directorio de ejecución nuevo. Python `random` usa la familia MT, pero no replica el sembrado ni `uniform_int_distribution` de C++; no se espera una secuencia idéntica. El runner no ejecuta el corruptor C++ upstream.
