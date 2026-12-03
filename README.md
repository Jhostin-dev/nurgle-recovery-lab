# Nurgle Recovery Lab

Laboratorio de análisis forense y recuperación experimental para archivos sintéticos dañados. Las etapas 1 y 2 se conservan; la etapa 3 incorpora estrategias independientes para TXT, CSV, JSON, PNG, PDF y ZIP.

## Estado de la primera etapa

- Auditoría del corruptor contrastada contra el commit upstream `7c29794ab1fc7d33775da1eeaac93a1eba87bce7`.
- Analizador de solo lectura: firmas, tamaño, SHA-256, entropía, diversidad de bytes, proporción ASCII y algunas comprobaciones de contenedor.
- Fixtures sintéticos reproducibles con manifiesto SHA-256; solo se reemplazan al pasar `--force`.
- Pruebas con `unittest` y sin dependencias de terceros.
- El corruptor upstream no se ejecutó.

## Preparar y ejecutar

Requiere Python 3.11 o posterior. No se necesitan dependencias externas.

```powershell
python scripts/generate_fixtures.py
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python -m nurgle_recovery_lab.cli analyze fixtures/original/sample.png
```

También se puede instalar en un entorno virtual aislado: `uv venv` y `uv pip install -e .`; luego usar `nrl analyze <archivo>`. El analizador abre el objetivo en modo binario de lectura. Las comprobaciones son indicios, no prueba de daño ni de recuperación.

## Etapa 2: recuperación y simulación

El motor inicial recupera texto UTF-8 legible, filas CSV parseables y valores JSON completos. Siempre crea una salida nueva y rechaza sobrescribirla. JSON parcial se envuelve en un array JSON nuevo; delimitadores agregados se documentan como reconstruidos.

```powershell
python -m nurgle_recovery_lab.cli recover .\archivo_danado.json --out-dir .\recovered
```

La matriz es una **simulación Python del algoritmo**; no se compiló ni ejecutó Nurgle's Gift C++. Usa solo sintéticos dentro de `experiments/runs/`, conserva las copias dañadas y registra semillas:

```powershell
python scripts/run_stage2_experiments.py --run-id prueba-001 --trials 3 --seed 20261203
```

Cada corrida genera `run_manifest.json`, `results.json`, `summary.csv` y `report.md`. Resultados de referencia están en `experiments/runs/stage2-seed20261203-v3/`. Ver [motor de recuperación](docs/recuperacion-conservadora.md) y [informe de etapa 2](reports/etapa-2.md).

## Etapa 3: recuperación avanzada

- El registro de estrategias ejecuta módulos independientes y guarda candidatos/evidencias en carpetas nuevas; no sobrescribe las referencias ni entradas dañadas.
- TXT/CSV/JSON conservan fragmentos o valores completos de origen y no inventan bytes faltantes. JSON prioriza pares clave/valor cuando eso conserva asociaciones.
- PNG valida CRC, límites y scanlines; reescribe una imagen solo con filas completas decodificadas. PDF extrae cadenas de texto accesibles y puede producir un PDF nuevo de estructura reconstruida. ZIP valida entradas por CRC y extrae con nombres aplanados, límites de expansión y sin seguir rutas del archivo.
- La matriz ampliada de 324 ensayos está en `experiments/runs/stage3-20261203-v3/`. Es simulación Python, no comparación con la secuencia aleatoria C++.
- En Windows no se detectó compilador C++ y WSL devuelve `E_ACCESSDENIED`; por ello no se compiló ni ejecutó el programa upstream. Revisar [informe de etapa 3](reports/etapa-3.md) y la [matriz detallada](experiments/runs/stage3-20261203-v3/report.md).

Para repetir pruebas: `python -m unittest discover -s tests -v`. Para crear otra matriz, elegir un `--run-id` nuevo: `python scripts/run_stage3_matrix.py --run-id mi-corrida --trials 3`. El script rechaza reutilizar un directorio existente.

## Etapa 4: recuperación optimizada y validación independiente

La etapa 4 amplía la recuperación de PNG (framing de chunks, múltiples IDAT, CRC y prefijos zlib), PDF (longitud directa acotada de streams y validación opcional con Poppler `pdfinfo`) y ZIP (recuperación por entrada y descriptor, CRC y validación opcional con `tar`/libarchive). Toda reconstrucción se crea aparte. Las entradas ZIP se extraen solo después de validar sus límites y CRC, con nombres aplanados.

La matriz final está en `experiments/runs/stage4-20261203-v2/`: 378 ensayos sintéticos, de los cuales 324 reutilizan exactamente los casos v3 y 54 usan tres referencias nuevas. Los datos históricos v3 permanecen intactos. `targeted/targeted.csv` documenta daños localizados que demuestran qué puede recuperarse cuando los bytes de contenido sobreviven. Todas las corridas de v3 y v4 son simulaciones Python; el binario C++ upstream no se compiló ni ejecutó por falta de compilador y porque WSL no estaba disponible sin cambiar sus permisos.

Consulta el [informe de etapa 4](reports/etapa-4.md), el [resumen v4](experiments/runs/stage4-20261203-v2/summary.csv), los [ensayos detallados](experiments/runs/stage4-20261203-v2/trials.csv), la [comparación emparejada v3-v4](experiments/runs/stage4-20261203-v2/comparison-v3-expanded.csv) y los [casos dirigidos](experiments/runs/stage4-20261203-v2/targeted/targeted.csv).

Para repetir en un run-id nuevo, primero se crea la matriz (incluye referencias/casos); luego se ejecutan los casos dirigidos y el comparador. El directorio debe ser nuevo para preservar evidencia previa:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
python scripts/run_stage4_matrix.py --run-id stage4-repeat --trials 3
python scripts/run_stage4_targeted.py --run-id stage4-repeat
python scripts/compare_stage4_v3.py --run-id stage4-repeat
```

## Directorios

- `src/`: motor analítico, registro modular de estrategias, recuperadores y CLI.
- `tests/`: pruebas automatizadas unitarias.
- `fixtures/original/`: originales sintéticos de referencia y SHA-256.
- `experiments/`: diseños, copias sintéticas dañadas y resultados reproducibles.
- `reports/`: informes técnicos por etapa.
- `recovered/`: reconstrucciones escritas aparte de los originales.
- `docs/`: auditoría y límites forenses.
- `work/`: copias de trabajo temporales; nunca usar archivos personales.

## Límites esenciales

Cuando un byte se sobrescribe in situ y no queda copia, el valor previo no se puede deducir de manera general a partir del archivo resultante. Una firma válida o que el archivo abra no prueba igualdad con el original. La comparación exacta requiere una referencia conocida (hash o bytes originales). Ver [docs/auditoria-upstream.md](docs/auditoria-upstream.md) y [reports/etapa-1.md](reports/etapa-1.md).

## Control de versiones

El flujo de ramas, microcommits, exclusiones de Git y CI se describe en [docs/git-workflow.md](docs/git-workflow.md). GitHub Actions ejecuta las pruebas unitarias en cambios a `main` y `dev` y en pull requests dirigidos a `main`. No se configura ni publica un remoto hasta confirmar su URL exacta.
