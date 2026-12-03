# Informe técnico — etapa 1

**Fecha:** 2026-12-03. **Alcance:** inventario del entorno, auditoría del código upstream, analizador básico de solo lectura, fixtures y pruebas. No se ejecutó el corruptor ni se modificaron archivos de usuario.

## Entorno observado

- Windows PowerShell 7.6.9; Git 2.56.1; uv 0.13.12.
- Python ejecutable: CPython 3.15.2 en `C:\Users\jhost\AppData\Local\Python\bin\python.exe`.
- `cmake`, `g++` y `clang++` no están disponibles en PATH. WSL reporta acceso denegado en este entorno de ejecución.
- Clonar vía Git falló por falta de resolución de `github.com`; se consultaron páginas del repositorio y archivos raw en GitHub y se fijó el commit `7c29794ab1fc7d33775da1eeaac93a1eba87bce7`.

## Conclusión de recuperabilidad

El corruptor sustituye bytes sobre el archivo original y no guarda respaldo ni máscara. La recuperación exacta de los valores sobrescritos no es deducible en general. El PRNG puede producir una secuencia si se conocen semilla, implementación y llamadas exactas; eso solo reconstruye las sustituciones, no el contenido previo. Los bytes no afectados pueden conservar su valor, pero determinar cuáles offsets permanecieron intactos requiere referencia o evidencia independiente. Formatos con redundancia/CRC pueden permitir recuperación parcial o validar contenido; ningún indicador aislado certifica igualdad total.

## Implementación de esta etapa

`src/nurgle_recovery_lab/analyzer.py` lee de forma binaria y calcula SHA-256, histograma, entropía, valores distintos, ASCII imprimible y una vista del encabezado. Reconoce PNG, PDF, ZIP, JPEG, GIF y ELF por magic bytes; TXT/CSV/JSON son sugerencias por extensión. ZIP solo analiza directorio central sin descomprimir miembros. JSON/TXT/CSV tiene límite de 4 MiB para revisión sintáctica. Los hallazgos son heurísticos y no se escribe en el archivo objetivo.

Fixtures incluyen TXT, CSV, JSON, PNG mínimo válido, ZIP sintético, PDF de laboratorio, formato estructurado propio, y tamaños 0, 63, 64, 65, 4095, 4096, 4097. Se almacenan como originales y tienen manifiesto SHA-256. La creación se hace con `scripts/generate_fixtures.py`; la sobrescritura exige `--force`.

## Pruebas

Comando ejecutado: `python -m unittest discover -s tests -v` (con `PYTHONPATH=src`).

Resultado: **9 pruebas aprobadas, 0 fallidas**, en 0.020 s, Python 3.15.2. Casos: archivo vacío/hash, magic PNG, PDF, ZIP, JSON válido e inválido, entropía, no modificación del input y tamaño de bloque inválido.

## Límites pendientes

- La fuente fue verificada en GitHub pero no se pudo clonar en el espacio local por la restricción de red; se debe volver a consultar antes de usar futuras versiones.
- No hay compilador C++ disponible; no se construyó ni ejecutó código C++ upstream.
- Aún no se generan copias corruptas. Las pruebas de esta etapa solo miden el analizador sobre inputs sintéticos limpios.
- La firma/análisis estructural actual es básico; falta validación específica completa por formato y medición de memoria/tiempo sobre corpus.

## Próximos experimentos

1. Crear solo copias de laboratorio y preservar originales/manifiestos; introducir un corruptor experimental aislado, con semilla registrada y modo de salida a carpeta distinta.
2. Cubrir tamaños justo bajo/igual/sobre 64 y 4096, densidades 0, 0.1, 0.6, 1 y densidades fraccionarias pequeñas; probar selección con/sin reemplazo como modelos distintos.
3. Comparar por byte con referencia para medir bytes iguales, offsets con diferencias, precisión de regiones detectadas y SHA-256; registrar tamaño, tiempo y memoria.
4. Evaluar validez de PNG/ZIP/PDF mediante validadores dedicados, sin tratar éxito de apertura como recuperación exacta.
5. Probar reparación de encabezado en una copia y medir si recupera estructura, separándola de la puntuación de bytes exactos.
