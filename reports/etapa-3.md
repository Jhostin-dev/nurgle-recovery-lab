# Etapa 3 — validación y recuperación avanzada

## Resultado ejecutivo

La etapa 3 añade recuperación modular para TXT, CSV, JSON, PNG, PDF y ZIP, selección y validación separadas de candidatos, y límites de seguridad para extracción ZIP. Las **36 pruebas automatizadas pasan**. La matriz final ejecutó **324 ensayos sintéticos**: 18 referencias (tres tamaños por cada uno de seis formatos), seis perfiles y tres repeticiones.

No se encontró compilador C++ (`cmake`, `g++`, `clang++`, `clang-cl` o `cl`) en el entorno actual. WSL2 responde `E_ACCESSDENIED`. Por eso no se compiló ni ejecutó el corruptor upstream y no se compararon bytes entre el binario y el simulador. La matriz etiqueta el daño como **simulación Python**. El algoritmo documentado en [auditoría upstream](../docs/auditoria-upstream.md) usa sorteo uniforme con reemplazo. Python `random` también pertenece a la familia MT, pero su inicialización y `randrange` no equivalen a la combinación `std::mt19937`/`uniform_int_distribution`; igualar una semilla no garantiza idénticas posiciones ni bytes. El commit auditado en etapa 1 es una instantánea fijada, no una verificación del HEAD remoto actual.

## Matriz final

Los porcentajes agregan las medianas por referencia (3 tamaños por formato). «Abrir» significa pasar la validación del candidato implementada para ese formato; no equivale en todos los casos a probar una aplicación de usuario. La legibilidad usa la heurística del motor. Fidelidad es específica por formato y no es comparable directamente entre columnas. La tabla completa por muestra, tamaño, perfil, repetición, tiempo, pico de `tracemalloc`, hash y estrategia está en [summary.csv](../experiments/runs/stage3-20261203-v3/summary.csv); los ensayos individuales están en [trials.csv](../experiments/runs/stage3-20261203-v3/trials.csv).

| Formato | Perfil | Abrir | Legible | Fidelidad mediana | Estructura | Bytes intactos mediana |
|---|---|---:|---:|---:|---:|---:|
| TXT | low | 100% | 100% | 37.9% | 100% | 90.5% |
| TXT | extreme | 100% | 100% | 23.2% | 100% | 54.7% |
| TXT | manual-005 | 100% | 100% | 43.6% | 100% | 95.5% |
| CSV | low | 88.9% | 88.9% | 40.2% | 88.9% | 90.7% |
| CSV | extreme | 55.6% | 55.6% | 1.0% | 55.6% | 50.6% |
| CSV | manual-005 | 100% | 100% | 66.7% | 100% | 95.7% |
| JSON | low | 100% | 100% | 14.8% | 100% | 90.4% |
| JSON | extreme | 88.9% | 88.9% | 5.2% | 88.9% | 53.6% |
| JSON | manual-005 | 100% | 100% | 10.8% | 100% | 95.4% |
| PNG | low | 0% | 0% | n/a | 0% | 91.2% |
| PNG | extreme | 0% | 0% | n/a | 0% | 36.5% |
| PNG | manual-005 | 0% | 0% | n/a | 0% | 95.3% |
| PDF | low | 22.2% | 0% | 25.3% | 22.2% | 90.8% |
| PDF | extreme | 0% | 0% | n/a | 0% | 44.7% |
| PDF | manual-005 | 33.3% | 11.1% | 21.0% | 33.3% | 95.3% |
| ZIP | low | 0% | 11.1% | 0% | 0% | 90.6% |
| ZIP | extreme | 0% | 0% | n/a | 0% | 49.7% |
| ZIP | manual-005 | 11.1% | 11.1% | 51.4% | 11.1% | 95.1% |

Ningún candidato de esta matriz coincidió por SHA‑256 con su referencia. Esto no invalida una salida legible, pero confirma que el motor todavía no demuestra recuperación exacta en estos ensayos. Se cotejaron los SHA‑256 del manifiesto de etapa 2: **26/26 referencias permanecen intactas**. La métrica de fidelidad de PDF usa similitud aproximada del texto; ZIP compara bytes de entrada; PNG compara píxeles exactos; CSV cuenta celdas exactas; JSON compara valores hoja; TXT compara secuencias de caracteres. La memoria reportada es el pico de asignaciones Python, no el RSS.

## Hallazgos por formato

- **TXT:** es el formato más resistente del corpus: los fragmentos de UTF‑8 imprimible se conservan incluso con mucho daño. Los resultados de apertura/legibilidad son heurísticos; se debe revisar que el texto tenga sentido para el reto.
- **CSV:** a 5% de densidad los candidatos pasaron la estructura en todas las referencias; en perfiles altos cayó fidelidad y varias filas no se pudieron rescatar. Se corrige el parsing de campos citados con saltos de línea.
- **JSON:** los valores recuperados permiten reconstruir JSON válido frecuentemente, pero un array sintácticamente válido puede perder contexto. Cuando hay pares completos, el coordinador prefiere conservar las asociaciones objeto.
- **PNG:** en esta matriz ningún PNG dañado produjo filas completas. Los fixtures de etapa 2 tienen un único bloque IDAT comprimido y el daño aleatorio golpea la cabecera o el stream; si el zlib se rompe no se adivinan píxeles. Pruebas unitarias sí verifican CRC reparable y reconstrucción exacta de filas en una muestra controlada. PNG limpio se copia como candidato verificado.
- **PDF:** el parser es un subconjunto conservador y recupera algunos strings `Tj`/`TJ`; el daño a objetos, streams o XRef limita mucho el rescate. Puede construir un PDF nuevo, con layout reconstruido, desde texto ASCII recuperado. Una prueba independiente con `pdfinfo` abre el PDF sintético generado; la matriz no ejecuta un lector PDF externo para cada caso.
- **ZIP:** se rescatan entradas individuales solo si header, tamaño, descompresión y CRC pasan. Se protegen nombres de salida y expansión. Un ZIP con directorio central recuperable puede pasar como contenedor; si la cabecera central queda dañada, la exploración local solo acepta entradas completas con tamaños explícitos, no descriptor de datos.

## Arquitectura y seguridad

El coordinador selecciona módulos por extensión/firma, corre estrategias separadas, conserva cada candidato y evidencia, valida salidas y elige el mejor según apertura, legibilidad, integridad verificable, contenido y estructura preservada. Los candidatos quedan dentro de una carpeta separada. No se sobrescribe la fuente. ZIP está limitado a 64 MiB comprimidos, 16 MiB por entrada, 64 MiB expandidos, 5.000 entradas y ratio de expansión 1.000; rechaza ZIP64, cifrado, enlaces simbólicos y métodos no admitidos. Las rutas internas se aplanan y sanea antes de escribir.

El parser PDF no es una implementación completa del estándar. Los validadores PNG/PDF/ZIP y sus métricas son evidencias acotadas, no garantías universales. Un informe mantiene separado dato fuente, reconstrucción estructural y contenido inferido; el motor no completa texto faltante con conjeturas.

## Corridas retenidas

Se conservan las tres corridas para trazabilidad. `stage3-20261203-v1` se **supersedió**: nombres base compartidos causaron colisiones entre muestras (90 casos). `v2` no tuvo colisiones, pero su validador de apertura de CSV no manejaba de la misma forma los registros citados; al alinearlo con el motor, se ejecutó `v3`. **Usar `v3` como resultado final.** Las corridas anteriores no se borraron.

## Siguiente etapa recomendada

1. Obtener un entorno POSIX aprobado con compilador y ejecutar el upstream solo sobre otra copia sintética. Guardar comando, commit, semilla disponible (si la versión permite fijarla), hashes y diferencias respecto al simulador.
2. Aumentar cobertura con PNG en varios bloques IDAT, filtros/formatos admitidos, y daños aislados a CRC frente a stream.
3. Probar PDF con un parser externo permitido y ampliar fixtures a streams comprimidos/font maps, manteniendo una etiqueta clara de extracción parcial.
4. ZIP: agregar fixtures con directorio central dañado, descriptor de datos y ZIP64 (esperado: rechazo seguro de ZIP64), y evaluar rescate local de entradas.
5. Mejorar medidas semánticas de TXT/CSV/JSON con corpus de referencia y separar contenido útil de solo estructura válida; validar que la herramienta objetivo del CTF realmente abre los candidatos.

## Reproducción

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python scripts/run_stage3_matrix.py --run-id nueva-corrida --trials 3
```

El runner rechaza un `run-id` ya existente y solo escribe resultados bajo `experiments/runs/`.
