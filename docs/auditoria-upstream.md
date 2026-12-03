# Auditoría del upstream Nurgle's Gift

**Referencia fijada:** `RamsisDev/nurgles-gift`, rama `main`, commit `7c29794ab1fc7d33775da1eeaac93a1eba87bce7`, fechado 2026-10-29. Snapshot de primera etapa; repetir la verificación antes de un experimento posterior.

Archivos consultados: `README.md`, `CMakeLists.txt`, `libs/engine/include/corruptor_engine.hpp`, `libs/engine/src/corruptor_engine.cpp`, `libs/manager/include/file_manager.hpp`, `libs/manager/src/file_manager.cpp`, `apps/cli/main.cpp`, `apps/daemon/main.cpp`, `apps/daemon/monitor_logic.hpp`, `Makefile`. En este commit los dos archivos del daemon y el Makefile están vacíos. El árbol describe `tests/`, pero no hay `tests/CMakeLists.txt`; CMake deja `add_subdirectory(tests)` comentado y no registra pruebas.

## Algoritmo exacto

En `libs/engine/src/corruptor_engine.cpp:4-6`, la función no hace nada si `size == 0` o `density_ratio <= 0`. Para `mode == 1 && size > 64`, las líneas 8-12 escriben 64 bytes pseudoaleatorios sobre offsets 0 a 63. Esto es una sobrescritura explícita de encabezado.

En las líneas 14-22 calcula `m = floor(size × density_ratio)`, elige cada offset independientemente de una distribución uniforme entre `0` y `size-1`, y elige para cada visita un valor entre `0` y `255`. El muestreo es **con reemplazo**: posiciones repetidas vuelven a sobrescribirse. Por ello `m` es número de escrituras, no cantidad garantizada de posiciones distintas. La densidad manual no se valida en el motor; valores mayores que 1 generan más escrituras repetidas que bytes del archivo.

En `libs/manager/src/file_manager.cpp:42-43`, se crea un `std::mt19937` por archivo a partir del conteo de `high_resolution_clock`, convertido a `unsigned int` (semilla de 32 bits). No se persiste semilla ni estado. `low` configura densidad 0.1 y modo 0; `extreme` usa 0.6 y modo 1 (`apps/cli/main.cpp:23-30`). El encabezado extra de `extreme` solo ocurre con archivos mayores de 64 bytes y densidad positiva, por la salida temprana del motor.

## I/O, perfiles y discrepancias

`file_manager.cpp:19-40` abre en lectura-escritura; los archivos de tamaño positivo menor que 4096 se leen a un buffer y se vuelven a abrir con truncamiento para escribir (`:48-64`). Archivos de 4096 bytes o más usan `mmap` compartido (`:65-75`). El tamaño previsto se conserva, pero el flujo de escritura no comprueba `ofstream` después de escribir/cerrar; tampoco comprueba los resultados de `msync`, `munmap` ni `close`. `mmap` es POSIX, así que la afirmación README de Windows vía WSL es coherente y Windows nativo no lo es.

La documentación dice “0.0–1.0”, pero el CLI convierte con `stod` sin validar rango o consumo completo del argumento (`main.cpp:32-41`) y el motor tampoco limita densidad. Para rutas de directorio, el CLI recorre recursivamente y procesa cada archivo directamente (`:44-50`); el README menciona explícitamente que destruye in situ y no ofrece deshacer. El manager no crea respaldo. No ejecutamos el corruptor.

## Qué puede determinarse

- La salida permite observar offsets actuales, firmas que sobreviven, estructura, tamaño y valores de bytes.
- Sin original, máscara de cambios, semilla fiable y algoritmo/configuración conocidos, el archivo por sí solo no identifica de forma general qué posiciones cambiaron: una diferencia puede coincidir con un valor previo y un byte distinto no revela el byte anterior.
- Reproducir el PRNG no basta. La semilla por archivo deriva de un reloj no guardado; la secuencia también depende de llamadas a `uniform_int_distribution`, implementación de biblioteca estándar, arquitectura y número/orden de sorteos. Aunque se conociera la semilla y se reprodujera la secuencia, se conocerían los bytes **escritos**, no los bytes que se sobrescribieron.
- Si un byte fue sobrescrito por un valor elegido uniformemente, su valor anterior tiene 256 posibilidades compatibles, sin información lateral. La probabilidad de coincidencia accidental entre reemplazo y byte previo es 1/256 por último reemplazo, pero una coincidencia no localiza con certeza un cambio.
- La firma, checksum, redundancia del formato o una copia hermana pueden acotar o recuperar partes; la recuperación exacta solo se certifica comparando con una referencia exacta (por ejemplo SHA-256 y bytes).

Para `N` bytes y `m=floor(Nd)` sorteos uniformes con reemplazo, la cantidad esperada de offsets visitados por sorteos es `N × (1 − (1 − 1/N)^m)`. Con modo 1 y `N>64`, a ello se suman los 64 offsets iniciales; el total único esperado se calcula por separado para rangos `[0,64)` y `[64,N)`. No confundir escrituras con offsets distintos ni con diferencias observables.
