# Matriz experimental Etapa 3 — `stage3-20261203-v2`

- Referencias sintéticas: 18; ensayos: 324 (3 por referencia y perfil).
- El daño es una simulación controlada en Python de sorteos uniformes; el corruptor C++ upstream no se ejecutó ni compiló en este entorno.
- Las métricas se mantienen separadas: apertura/validación, legibilidad, fidelidad de contenido y estructura. La fidelidad depende del formato (TXT/PDF: similitud de secuencia; CSV: celdas exactas; JSON: valores hoja; PNG: píxeles exactos; ZIP: contenido de entradas exacto). No son directamente intercambiables entre formatos.
- El pico de memoria es `tracemalloc` de Python, no RSS. La similitud TXT/PDF es una medida aproximada y no demuestra bytes originales exactos.
- Las referencias y pruebas anteriores no se modificaron. Cada muestra dañada y cada candidato se guardaron en subdirectorios independientes.

| Referencia | Formato | Bytes | Perfil | Abrir % | Legible % | Fidelidad mediana % | Estructura % | Intactos mediana % | Modificados | Tiempo mediano s | Pico Python bytes | SHA iguales |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| derived-csv-large.csv | .csv | 4574 | low | 100.0% | 100.0% | 43.73% | 100.0% | 90.51% | 434 | 0.01691 | 397160 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | extreme | 100.0% | 100.0% | 0.55% | 100.0% | 54.07% | 2101 | 0.00621 | 239822 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-005 | 100.0% | 100.0% | 65.49% | 100.0% | 95.17% | 221 | 0.02120 | 476341 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-025 | 100.0% | 100.0% | 12.06% | 100.0% | 78.16% | 999 | 0.00969 | 337293 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-090 | 100.0% | 100.0% | 0.07% | 100.0% | 40.62% | 2716 | 0.00579 | 258070 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-100 | 100.0% | 100.0% | 0.07% | 100.0% | 36.88% | 2887 | 0.00561 | 258802 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | low | 100.0% | 100.0% | 48.30% | 100.0% | 90.85% | 43 | 0.00578 | 274290 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | extreme | 100.0% | 100.0% | 0.68% | 100.0% | 45.96% | 254 | 0.00464 | 251154 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-005 | 100.0% | 100.0% | 61.90% | 100.0% | 95.32% | 22 | 0.00596 | 284650 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-025 | 100.0% | 100.0% | 12.93% | 100.0% | 77.45% | 106 | 0.00491 | 264820 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-090 | 100.0% | 100.0% | 0.68% | 100.0% | 39.79% | 283 | 0.00457 | 259775 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.38% | 299 | 0.00314 | 250926 | 0/3 |
| derived-json-large.json | .json | 11554 | low | 100.0% | 100.0% | 1.60% | 100.0% | 90.50% | 1098 | 0.07194 | 1053465 | 0/3 |
| derived-json-large.json | .json | 11554 | extreme | 100.0% | 100.0% | 0.14% | 100.0% | 54.79% | 5223 | 0.05085 | 697349 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-005 | 100.0% | 100.0% | 1.67% | 100.0% | 95.10% | 566 | 0.07208 | 1135683 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-025 | 100.0% | 100.0% | 0.83% | 100.0% | 77.99% | 2543 | 0.06055 | 862112 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-090 | 100.0% | 100.0% | 0.56% | 100.0% | 40.99% | 6818 | 0.04945 | 720344 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-100 | 100.0% | 100.0% | 0.49% | 100.0% | 37.33% | 7241 | 0.04971 | 699135 | 0/3 |
| derived-json-medium.json | .json | 1122 | low | 100.0% | 100.0% | 5.52% | 100.0% | 90.82% | 103 | 0.01239 | 417949 | 0/3 |
| derived-json-medium.json | .json | 1122 | extreme | 100.0% | 100.0% | 0.69% | 100.0% | 52.76% | 530 | 0.00920 | 370630 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-005 | 100.0% | 100.0% | 4.83% | 100.0% | 95.01% | 56 | 0.01176 | 434623 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-025 | 100.0% | 100.0% | 3.45% | 100.0% | 78.07% | 246 | 0.01019 | 414105 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-090 | 100.0% | 100.0% | 0.69% | 100.0% | 41.27% | 659 | 0.00727 | 372146 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-100 | 66.7% | 66.7% | 0.69% | 66.7% | 36.81% | 709 | 0.00718 | 373191 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | low | 0.0% | 0.0% | n/a | 0.0% | 90.51% | 1601 | 0.00370 | 413682 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | extreme | 0.0% | 0.0% | n/a | 0.0% | 54.94% | 7604 | 0.00424 | 417483 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-005 | 33.3% | 66.7% | 60.11% | 66.7% | 95.12% | 824 | 0.02031 | 506434 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.00% | 3712 | 0.00491 | 474934 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.87% | 9979 | 0.00422 | 477280 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.69% | 10684 | 0.00489 | 480902 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | low | 33.3% | 33.3% | 25.28% | 66.7% | 90.40% | 211 | 0.00838 | 454250 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | extreme | 0.0% | 0.0% | n/a | 0.0% | 53.76% | 1016 | 0.00455 | 444488 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-005 | 100.0% | 33.3% | 0.00% | 100.0% | 95.18% | 106 | 0.00644 | 470985 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.74% | 489 | 0.00430 | 455926 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.56% | 1306 | 0.00433 | 458329 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.23% | 1379 | 0.00481 | 461940 | 0/3 |
| derived-png-large.png | .png | 1662 | low | 0.0% | 0.0% | n/a | 0.0% | 90.43% | 159 | 0.00429 | 463918 | 0/3 |
| derived-png-large.png | .png | 1662 | extreme | 0.0% | 0.0% | n/a | 0.0% | 53.01% | 781 | 0.00416 | 467373 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.25% | 79 | 0.00432 | 470461 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.80% | 369 | 0.00415 | 473832 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.25% | 993 | 0.00343 | 477030 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.58% | 1054 | 0.00360 | 480356 | 0/3 |
| derived-png-medium.png | .png | 1047 | low | 0.0% | 0.0% | n/a | 0.0% | 90.26% | 102 | 0.00395 | 481519 | 0/3 |
| derived-png-medium.png | .png | 1047 | extreme | 0.0% | 0.0% | n/a | 0.0% | 51.77% | 505 | 0.00481 | 484769 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.22% | 50 | 0.00483 | 487921 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.22% | 228 | 0.00492 | 491164 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 41.55% | 612 | 0.00496 | 494362 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.54% | 654 | 0.00482 | 497560 | 0/3 |
| derived-text-large.txt | .txt | 12480 | low | 100.0% | 100.0% | 2.87% | 100.0% | 90.52% | 1183 | 0.04356 | 948429 | 0/3 |
| derived-text-large.txt | .txt | 12480 | extreme | 100.0% | 100.0% | 1.08% | 100.0% | 54.44% | 5686 | 0.10886 | 1906462 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-005 | 100.0% | 100.0% | 6.19% | 100.0% | 95.17% | 603 | 0.02642 | 938400 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-025 | 100.0% | 100.0% | 2.42% | 100.0% | 77.98% | 2748 | 0.06725 | 1439024 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-090 | 100.0% | 100.0% | 1.13% | 100.0% | 41.07% | 7354 | 0.12392 | 2106832 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-100 | 100.0% | 100.0% | 1.45% | 100.0% | 36.79% | 7888 | 0.12739 | 2163827 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | low | 100.0% | 100.0% | 16.17% | 100.0% | 90.54% | 118 | 0.00842 | 744072 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | extreme | 100.0% | 100.0% | 9.74% | 100.0% | 52.40% | 594 | 0.01571 | 811409 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-005 | 100.0% | 100.0% | 24.73% | 100.0% | 95.19% | 60 | 0.00681 | 725937 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-025 | 100.0% | 100.0% | 17.38% | 100.0% | 77.48% | 281 | 0.01161 | 783906 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-090 | 100.0% | 100.0% | 5.38% | 100.0% | 40.87% | 738 | 0.01605 | 834701 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-100 | 100.0% | 100.0% | 5.93% | 100.0% | 37.02% | 786 | 0.02433 | 839944 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | low | 0.0% | 0.0% | n/a | 0.0% | 90.50% | 2852 | 0.00427 | 812723 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | extreme | 0.0% | 0.0% | n/a | 0.0% | 54.94% | 13527 | 0.00551 | 904962 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-005 | 33.3% | 33.3% | 0.42% | 33.3% | 95.13% | 1461 | 0.00508 | 857059 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.99% | 6609 | 0.00543 | 937588 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.91% | 17739 | 0.00448 | 940863 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.80% | 18973 | 0.00486 | 944205 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | low | 33.3% | 33.3% | 0.00% | 33.3% | 90.57% | 285 | 0.00472 | 839270 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | extreme | 0.0% | 0.0% | n/a | 0.0% | 53.44% | 1407 | 0.00411 | 843078 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-005 | 66.7% | 66.7% | 2.08% | 66.7% | 95.17% | 146 | 0.00706 | 791260 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.16% | 660 | 0.00500 | 850725 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.80% | 1789 | 0.00530 | 853062 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.90% | 1907 | 0.00514 | 856644 | 0/3 |
| sample.csv | .csv | 33 | low | 100.0% | 100.0% | 55.56% | 100.0% | 90.91% | 3 | 0.00648 | 801694 | 0/3 |
| sample.csv | .csv | 33 | extreme | 0.0% | 0.0% | n/a | 0.0% | 57.58% | 14 | 0.00392 | 792283 | 0/3 |
| sample.csv | .csv | 33 | manual-005 | 100.0% | 100.0% | 66.67% | 100.0% | 96.97% | 1 | 0.00709 | 808398 | 0/3 |
| sample.csv | .csv | 33 | manual-025 | 66.7% | 66.7% | 16.67% | 66.7% | 78.79% | 7 | 0.00739 | 808988 | 0/3 |
| sample.csv | .csv | 33 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 39.39% | 20 | 0.00482 | 801944 | 0/3 |
| sample.csv | .csv | 33 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 30.30% | 23 | 0.00366 | 804076 | 0/3 |
| sample.json | .json | 51 | low | 100.0% | 100.0% | 37.50% | 100.0% | 90.20% | 5 | 0.00748 | 825251 | 0/3 |
| sample.json | .json | 51 | extreme | 0.0% | 0.0% | n/a | 0.0% | 56.86% | 22 | 0.00522 | 813637 | 0/3 |
| sample.json | .json | 51 | manual-005 | 100.0% | 100.0% | 75.00% | 100.0% | 96.08% | 2 | 0.00871 | 837701 | 0/3 |
| sample.json | .json | 51 | manual-025 | 100.0% | 100.0% | 25.00% | 100.0% | 78.43% | 11 | 0.00555 | 833908 | 0/3 |
| sample.json | .json | 51 | manual-090 | 33.3% | 33.3% | 12.50% | 33.3% | 43.14% | 29 | 0.00568 | 826373 | 0/3 |
| sample.json | .json | 51 | manual-100 | 33.3% | 33.3% | 12.50% | 33.3% | 37.25% | 32 | 0.00498 | 829834 | 0/3 |
| sample.pdf | .pdf | 116 | low | 0.0% | 0.0% | n/a | 0.0% | 90.52% | 11 | 0.00456 | 830715 | 0/3 |
| sample.pdf | .pdf | 116 | extreme | 0.0% | 0.0% | n/a | 0.0% | 24.14% | 88 | 0.00381 | 834214 | 0/3 |
| sample.pdf | .pdf | 116 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.69% | 5 | 0.00327 | 837710 | 0/3 |
| sample.pdf | .pdf | 116 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 76.72% | 27 | 0.00334 | 841190 | 0/3 |
| sample.pdf | .pdf | 116 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 39.66% | 70 | 0.00423 | 844670 | 0/3 |
| sample.pdf | .pdf | 116 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 33.62% | 77 | 0.00455 | 848095 | 0/3 |
| sample.png | .png | 69 | low | 0.0% | 0.0% | n/a | 0.0% | 91.30% | 6 | 0.00458 | 851209 | 0/3 |
| sample.png | .png | 69 | extreme | 0.0% | 0.0% | n/a | 0.0% | 1.45% | 68 | 0.00352 | 854536 | 0/3 |
| sample.png | .png | 69 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.65% | 3 | 0.01059 | 858818 | 0/3 |
| sample.png | .png | 69 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.26% | 15 | 0.00496 | 860995 | 0/3 |
| sample.png | .png | 69 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.58% | 41 | 0.00488 | 864193 | 0/3 |
| sample.png | .png | 69 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 34.78% | 45 | 0.00418 | 867391 | 0/3 |
| sample.txt | .txt | 52 | low | 100.0% | 100.0% | 90.38% | 100.0% | 90.38% | 5 | 0.00573 | 884679 | 0/3 |
| sample.txt | .txt | 52 | extreme | 100.0% | 100.0% | 54.37% | 100.0% | 51.92% | 25 | 0.00873 | 896715 | 0/3 |
| sample.txt | .txt | 52 | manual-005 | 100.0% | 100.0% | 96.15% | 100.0% | 96.15% | 2 | 0.00700 | 892068 | 0/3 |
| sample.txt | .txt | 52 | manual-025 | 100.0% | 100.0% | 78.85% | 100.0% | 76.92% | 12 | 0.00681 | 900241 | 0/3 |
| sample.txt | .txt | 52 | manual-090 | 100.0% | 100.0% | 43.48% | 100.0% | 42.31% | 30 | 0.00679 | 905352 | 0/3 |
| sample.txt | .txt | 52 | manual-100 | 100.0% | 100.0% | 35.05% | 100.0% | 38.46% | 32 | 0.00731 | 909349 | 0/3 |
| sample.zip | .zip | 243 | low | 0.0% | 0.0% | n/a | 0.0% | 90.53% | 23 | 0.00388 | 891839 | 0/3 |
| sample.zip | .zip | 243 | extreme | 0.0% | 0.0% | n/a | 0.0% | 39.92% | 146 | 0.00486 | 954280 | 0/3 |
| sample.zip | .zip | 243 | manual-005 | 33.3% | 33.3% | 48.57% | 33.3% | 95.06% | 12 | 0.00475 | 907551 | 0/3 |
| sample.zip | .zip | 243 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.37% | 55 | 0.00432 | 961094 | 0/3 |
| sample.zip | .zip | 243 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 39.09% | 148 | 0.00493 | 964164 | 0/3 |
| sample.zip | .zip | 243 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 38.27% | 150 | 0.00454 | 967458 | 0/3 |

Las reconstrucciones con contenido reordenado/reformateado pueden ser legibles con hash distinto. El contenido inferido no se produce como sustituto de fragmentos desconocidos. ZIP puede recuperar entradas aunque el archivo contenedor no sobreviva.
