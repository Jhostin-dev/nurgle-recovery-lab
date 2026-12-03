# Etapa 2 — matriz simulada `stage2-seed20261203-v2`

- Muestras: 26 (14 fixtures originales más 12 derivados sintéticos).
- Ensayos: 468 (3 repeticiones por muestra y perfil).
- Motor: simulación Python de sorteos uniformes; **no se ejecutó el binario C++ upstream** y la secuencia no es idéntica a `std::mt19937` de C++.
- Cada referencia fue copiada o generada en `references/`; las muestras dañadas y salidas están en subdirectorios separados.
- `reference_content_recovery_percent` usa bytes fuente iguales a referencia para TXT, filas/celdas para CSV y valores hoja para JSON. Es una métrica de laboratorio; sin referencia no se puede calcular.
- Validación PNG: firma, chunks/CRC y descompresión zlib; ZIP: directorio y CRC sobre corpus sintético acotado; PDF: cabecera, EOF y balance de objetos (no parser completo).
- La memoria es pico de asignaciones Python (`tracemalloc`), no RSS del proceso.

| Formato | Perfil | Ensayos | Tamaño mediano | Bytes intactos mediana | Válidos dañados | Válidos recuperados | Bytes fuente correctos | Contenido ref. | Clase C/F/P/NR/NI | SHA-256 | Tiempo mediano (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| .bin | extreme | 21 | 65 | 54.2% | 0.0% | n/a | n/a | n/a | 0/0/0/0/21 | 0/0 | 0.0018 |
| .bin | low | 21 | 65 | 90.6% | 0.0% | n/a | n/a | n/a | 0/0/0/0/21 | 0/0 | 0.0019 |
| .bin | manual-005 | 21 | 65 | 95.2% | 0.0% | n/a | n/a | n/a | 0/0/0/0/21 | 0/0 | 0.0017 |
| .bin | manual-025 | 21 | 65 | 78.2% | 0.0% | n/a | n/a | n/a | 0/0/0/0/21 | 0/0 | 0.0018 |
| .bin | manual-090 | 21 | 65 | 41.0% | 0.0% | n/a | n/a | n/a | 0/0/0/0/21 | 0/0 | 0.0017 |
| .bin | manual-100 | 21 | 65 | 36.9% | 0.0% | n/a | n/a | n/a | 0/0/0/0/21 | 0/0 | 0.0021 |
| .csv | extreme | 9 | 470 | 53.7% | 0.0% | 33.3% | 1.3% | 0.0% | 0/3/2/4/0 | 0/9 | 0.0037 |
| .csv | low | 9 | 470 | 90.7% | 0.0% | 66.7% | 47.3% | 34.7% | 0/6/3/0/0 | 0/9 | 0.0052 |
| .csv | manual-005 | 9 | 470 | 95.2% | 11.1% | 66.7% | 66.8% | 60.5% | 0/6/3/0/0 | 0/9 | 0.0041 |
| .csv | manual-025 | 9 | 470 | 78.0% | 0.0% | 66.7% | 13.8% | 4.1% | 0/6/2/1/0 | 0/9 | 0.0038 |
| .csv | manual-090 | 9 | 470 | 40.6% | 0.0% | 33.3% | 0.0% | 0.0% | 0/3/1/5/0 | 0/9 | 0.0035 |
| .csv | manual-100 | 9 | 470 | 36.4% | 0.0% | 44.4% | 0.0% | 0.0% | 0/4/0/5/0 | 0/9 | 0.0031 |
| .json | extreme | 9 | 1122 | 54.7% | 0.0% | 100.0% | 1.4% | 2.8% | 0/9/0/0/0 | 0/9 | 0.0056 |
| .json | low | 9 | 1122 | 90.4% | 0.0% | 100.0% | 37.7% | 47.6% | 0/9/0/0/0 | 0/9 | 0.0063 |
| .json | manual-005 | 9 | 1122 | 95.2% | 0.0% | 100.0% | 59.3% | 70.3% | 0/9/0/0/0 | 0/9 | 0.0060 |
| .json | manual-025 | 9 | 1122 | 78.0% | 0.0% | 88.9% | 11.0% | 16.1% | 0/8/0/1/0 | 0/9 | 0.0058 |
| .json | manual-090 | 9 | 1122 | 39.9% | 0.0% | 55.6% | 0.1% | 0.6% | 0/5/0/4/0 | 0/9 | 0.0060 |
| .json | manual-100 | 9 | 1122 | 37.4% | 0.0% | 55.6% | 0.1% | 0.5% | 0/5/0/4/0 | 0/9 | 0.0064 |
| .nrlb | extreme | 3 | 27 | 55.6% | 0.0% | n/a | n/a | n/a | 0/0/0/0/3 | 0/0 | 0.0016 |
| .nrlb | low | 3 | 27 | 92.6% | 0.0% | n/a | n/a | n/a | 0/0/0/0/3 | 0/0 | 0.0015 |
| .nrlb | manual-005 | 3 | 27 | 96.3% | 0.0% | n/a | n/a | n/a | 0/0/0/0/3 | 0/0 | 0.0017 |
| .nrlb | manual-025 | 3 | 27 | 81.5% | 0.0% | n/a | n/a | n/a | 0/0/0/0/3 | 0/0 | 0.0016 |
| .nrlb | manual-090 | 3 | 27 | 44.4% | 0.0% | n/a | n/a | n/a | 0/0/0/0/3 | 0/0 | 0.0016 |
| .nrlb | manual-100 | 3 | 27 | 33.3% | 0.0% | n/a | n/a | n/a | 0/0/0/0/3 | 0/0 | 0.0017 |
| .pdf | extreme | 9 | 2197 | 53.2% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0045 |
| .pdf | low | 9 | 2197 | 90.5% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0043 |
| .pdf | manual-005 | 9 | 2197 | 95.2% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0031 |
| .pdf | manual-025 | 9 | 2197 | 77.9% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0047 |
| .pdf | manual-090 | 9 | 2197 | 40.9% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0070 |
| .pdf | manual-100 | 9 | 2197 | 37.2% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0099 |
| .png | extreme | 9 | 1047 | 51.5% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0037 |
| .png | low | 9 | 1047 | 90.6% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0030 |
| .png | manual-005 | 9 | 1047 | 95.2% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0026 |
| .png | manual-025 | 9 | 1047 | 78.0% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0037 |
| .png | manual-090 | 9 | 1047 | 40.7% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0043 |
| .png | manual-100 | 9 | 1047 | 37.4% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0051 |
| .txt | extreme | 9 | 1248 | 54.8% | 0.0% | 100.0% | 54.8% | 54.8% | 0/9/0/0/0 | 0/9 | 0.0068 |
| .txt | low | 9 | 1248 | 90.6% | 0.0% | 100.0% | 90.6% | 90.6% | 0/9/0/0/0 | 0/9 | 0.0063 |
| .txt | manual-005 | 9 | 1248 | 95.2% | 0.0% | 100.0% | 95.2% | 95.2% | 0/9/0/0/0 | 0/9 | 0.0037 |
| .txt | manual-025 | 9 | 1248 | 77.9% | 0.0% | 100.0% | 77.9% | 77.9% | 0/9/0/0/0 | 0/9 | 0.0047 |
| .txt | manual-090 | 9 | 1248 | 40.4% | 0.0% | 100.0% | 40.4% | 40.4% | 0/9/0/0/0 | 0/9 | 0.0056 |
| .txt | manual-100 | 9 | 1248 | 36.9% | 0.0% | 100.0% | 36.9% | 36.9% | 0/9/0/0/0 | 0/9 | 0.0059 |
| .zip | extreme | 9 | 3022 | 54.1% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0086 |
| .zip | low | 9 | 3022 | 90.5% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0054 |
| .zip | manual-005 | 9 | 3022 | 95.1% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0047 |
| .zip | manual-025 | 9 | 3022 | 78.1% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0057 |
| .zip | manual-090 | 9 | 3022 | 40.8% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0111 |
| .zip | manual-100 | 9 | 3022 | 37.0% | 0.0% | n/a | n/a | n/a | 0/0/0/0/9 | 0/0 | 0.0091 |

La tabla separa validez estructural de fidelidad semántica y de hash. Una salida válida puede haber perdido contenido; un hash distinto no impide que el documento abra.
