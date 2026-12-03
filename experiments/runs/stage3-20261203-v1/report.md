# Matriz experimental Etapa 3 — `stage3-20261203-v1`

- Referencias sintéticas: 18; ensayos: 324 (3 por referencia y perfil).
- El daño es una simulación controlada en Python de sorteos uniformes; el corruptor C++ upstream no se ejecutó ni compiló en este entorno.
- Las métricas se mantienen separadas: apertura/validación, legibilidad, fidelidad de contenido y estructura. La fidelidad depende del formato (TXT/PDF: similitud de secuencia; CSV: celdas exactas; JSON: valores hoja; PNG: píxeles exactos; ZIP: contenido de entradas exacto). No son directamente intercambiables entre formatos.
- El pico de memoria es `tracemalloc` de Python, no RSS. La similitud TXT/PDF es una medida aproximada y no demuestra bytes originales exactos.
- Las referencias y pruebas anteriores no se modificaron. Cada muestra dañada y cada candidato se guardaron en subdirectorios independientes.

| Referencia | Formato | Bytes | Perfil | Abrir % | Legible % | Fidelidad mediana % | Estructura % | Intactos mediana % | Modificados | Tiempo mediano s | Pico Python bytes | SHA iguales |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| derived-csv-large.csv | .csv | 4574 | low | 100.0% | 100.0% | 43.24% | 100.0% | 90.49% | 435 | 0.01672 | 396913 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | extreme | 100.0% | 100.0% | 0.42% | 100.0% | 54.22% | 2094 | 0.00640 | 243769 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-005 | 100.0% | 100.0% | 65.84% | 100.0% | 95.15% | 222 | 0.02066 | 474478 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-025 | 100.0% | 100.0% | 15.11% | 100.0% | 78.05% | 1004 | 0.01117 | 339114 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-090 | 100.0% | 100.0% | 0.14% | 100.0% | 40.58% | 2718 | 0.00636 | 255749 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-100 | 100.0% | 100.0% | 0.07% | 100.0% | 36.95% | 2884 | 0.00703 | 257073 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | low | 100.0% | 100.0% | 36.73% | 100.0% | 90.21% | 46 | 0.00603 | 266979 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | extreme | 100.0% | 100.0% | 1.36% | 100.0% | 46.81% | 250 | 0.00515 | 250581 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-005 | 100.0% | 100.0% | 64.63% | 100.0% | 95.32% | 22 | 0.00617 | 284945 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-025 | 100.0% | 100.0% | 18.37% | 100.0% | 78.94% | 99 | 0.00523 | 267941 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-090 | 100.0% | 100.0% | 0.68% | 100.0% | 41.28% | 276 | 0.00483 | 259688 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-100 | 100.0% | 100.0% | 0.00% | 100.0% | 37.02% | 296 | 0.00492 | 261881 | 0/3 |
| derived-json-large.json | .json | 11554 | low | 100.0% | 100.0% | 1.67% | 100.0% | 90.56% | 1091 | 0.07377 | 1042313 | 0/3 |
| derived-json-large.json | .json | 11554 | extreme | 100.0% | 100.0% | 0.07% | 100.0% | 54.77% | 5226 | 0.05223 | 698757 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-005 | 100.0% | 100.0% | 2.01% | 100.0% | 95.19% | 556 | 0.07527 | 1145199 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-025 | 100.0% | 100.0% | 0.90% | 100.0% | 78.01% | 2541 | 0.06313 | 859311 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-090 | 100.0% | 100.0% | 0.83% | 100.0% | 40.97% | 6820 | 0.05451 | 720650 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-100 | 100.0% | 100.0% | 0.69% | 100.0% | 37.23% | 7252 | 0.06299 | 724355 | 0/3 |
| derived-json-medium.json | .json | 1122 | low | 100.0% | 100.0% | 5.52% | 100.0% | 90.37% | 108 | 0.01474 | 421744 | 0/3 |
| derived-json-medium.json | .json | 1122 | extreme | 100.0% | 100.0% | 2.76% | 100.0% | 51.96% | 539 | 0.00850 | 362999 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-005 | 100.0% | 100.0% | 6.90% | 100.0% | 95.19% | 54 | 0.01569 | 439005 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-025 | 100.0% | 100.0% | 3.45% | 100.0% | 78.16% | 245 | 0.01071 | 409400 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-090 | 66.7% | 66.7% | 2.07% | 66.7% | 39.75% | 676 | 0.00755 | 372902 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-100 | 66.7% | 66.7% | 1.38% | 66.7% | 37.25% | 704 | 0.00750 | 370307 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | low | 0.0% | 0.0% | n/a | 0.0% | 90.47% | 1608 | 0.00443 | 413409 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | extreme | 0.0% | 0.0% | n/a | 0.0% | 54.71% | 7643 | 0.00411 | 415894 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-005 | 0.0% | 33.3% | 78.52% | 33.3% | 95.11% | 826 | 0.00547 | 429421 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.91% | 3728 | 0.00533 | 424449 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.66% | 10013 | 0.00502 | 428074 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.92% | 10645 | 0.00477 | 431746 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | low | 66.7% | 33.3% | 29.04% | 66.7% | 90.40% | 211 | 0.00682 | 405078 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | extreme | 0.0% | 0.0% | n/a | 0.0% | 53.07% | 1031 | 0.00328 | 399239 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-005 | 33.3% | 66.7% | 78.69% | 66.7% | 95.18% | 106 | 0.00831 | 418031 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.24% | 478 | 0.00577 | 405662 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 41.37% | 1288 | 0.00511 | 409120 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.60% | 1393 | 0.00530 | 412745 | 0/3 |
| derived-png-large.png | .png | 1662 | low | 0.0% | 0.0% | n/a | 0.0% | 90.43% | 159 | 0.00440 | 415681 | 0/3 |
| derived-png-large.png | .png | 1662 | extreme | 0.0% | 0.0% | n/a | 0.0% | 52.95% | 782 | 0.00499 | 418134 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.19% | 80 | 0.00479 | 421267 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.16% | 363 | 0.00366 | 424593 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 41.03% | 980 | 0.00418 | 427791 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.12% | 1045 | 0.00507 | 431117 | 0/3 |
| derived-png-medium.png | .png | 1047 | low | 0.0% | 0.0% | n/a | 0.0% | 90.54% | 99 | 0.00449 | 433235 | 0/3 |
| derived-png-medium.png | .png | 1047 | extreme | 0.0% | 0.0% | n/a | 0.0% | 51.19% | 511 | 0.00469 | 435483 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.13% | 51 | 0.00488 | 439701 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.84% | 232 | 0.00508 | 441878 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 39.83% | 630 | 0.00436 | 445076 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.29% | 667 | 0.00535 | 448274 | 0/3 |
| derived-text-large.txt | .txt | 12480 | low | 100.0% | 100.0% | 3.63% | 100.0% | 90.45% | 1192 | 0.04805 | 896783 | 0/3 |
| derived-text-large.txt | .txt | 12480 | extreme | 100.0% | 100.0% | 1.05% | 100.0% | 54.82% | 5638 | 0.10969 | 1866923 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-005 | 100.0% | 100.0% | 7.02% | 100.0% | 95.12% | 609 | 0.03051 | 931968 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-025 | 100.0% | 100.0% | 2.00% | 100.0% | 77.95% | 2752 | 0.06891 | 1441369 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-090 | 100.0% | 100.0% | 0.97% | 100.0% | 41.11% | 7350 | 0.12725 | 2124153 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-100 | 100.0% | 100.0% | 1.07% | 100.0% | 37.18% | 7840 | 0.12582 | 2143768 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | low | 100.0% | 100.0% | 24.34% | 100.0% | 90.54% | 118 | 0.00956 | 741458 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | extreme | 100.0% | 100.0% | 9.78% | 100.0% | 52.08% | 598 | 0.01561 | 813160 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-005 | 100.0% | 100.0% | 20.75% | 100.0% | 95.19% | 60 | 0.00709 | 725012 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-025 | 100.0% | 100.0% | 18.40% | 100.0% | 77.40% | 282 | 0.01400 | 782204 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-090 | 100.0% | 100.0% | 5.72% | 100.0% | 40.54% | 742 | 0.01579 | 829170 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-100 | 100.0% | 100.0% | 6.48% | 100.0% | 37.50% | 780 | 0.01610 | 838434 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | low | 33.3% | 33.3% | 0.00% | 33.3% | 90.53% | 2842 | 0.00388 | 923793 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | extreme | 0.0% | 0.0% | n/a | 0.0% | 55.03% | 13502 | 0.00378 | 926138 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-005 | 33.3% | 33.3% | 0.42% | 33.3% | 95.14% | 1460 | 0.00546 | 889190 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.00% | 6604 | 0.00547 | 883539 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.91% | 17739 | 0.00391 | 938061 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.29% | 18826 | 0.00456 | 941451 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | low | 0.0% | 0.0% | n/a | 0.0% | 90.60% | 284 | 0.00453 | 835456 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | extreme | 0.0% | 0.0% | n/a | 0.0% | 54.14% | 1386 | 0.00463 | 840255 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-005 | 66.7% | 66.7% | 2.08% | 66.7% | 95.20% | 145 | 0.00860 | 803801 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.99% | 665 | 0.00479 | 847412 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.97% | 1784 | 0.00438 | 850815 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.70% | 1913 | 0.00430 | 854205 | 0/3 |
| sample.csv | .csv | 33 | low | 66.7% | 66.7% | 22.22% | 66.7% | 90.91% | 3 | 0.00599 | 794437 | 0/3 |
| sample.csv | .csv | 33 | extreme | 0.0% | 0.0% | n/a | 0.0% | 54.55% | 15 | 0.00331 | 789752 | 0/3 |
| sample.csv | .csv | 33 | manual-005 | 100.0% | 100.0% | 88.89% | 100.0% | 96.97% | 1 | 0.00572 | 805579 | 0/3 |
| sample.csv | .csv | 33 | manual-025 | 66.7% | 66.7% | 0.00% | 66.7% | 78.79% | 7 | 0.00536 | 807054 | 0/3 |
| sample.csv | .csv | 33 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 45.45% | 18 | 0.00392 | 798527 | 0/3 |
| sample.csv | .csv | 33 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 30.30% | 23 | 0.00398 | 801661 | 0/3 |
| sample.json | .json | 51 | low | 0.0% | 0.0% | n/a | 0.0% | 90.20% | 5 | 0.00209 | 667664 | 0/3 |
| sample.json | .json | 51 | extreme | 0.0% | 0.0% | n/a | 0.0% | 52.94% | 24 | 0.00189 | 670965 | 0/3 |
| sample.json | .json | 51 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 96.08% | 2 | 0.00204 | 674380 | 0/3 |
| sample.json | .json | 51 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 80.39% | 10 | 0.00255 | 677749 | 0/3 |
| sample.json | .json | 51 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 45.10% | 28 | 0.00250 | 681118 | 0/3 |
| sample.json | .json | 51 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 39.22% | 31 | 0.00266 | 684483 | 0/3 |
| sample.pdf | .pdf | 116 | low | 0.0% | 0.0% | n/a | 0.0% | 91.38% | 10 | 0.00272 | 687866 | 0/3 |
| sample.pdf | .pdf | 116 | extreme | 0.0% | 0.0% | n/a | 0.0% | 24.14% | 88 | 0.00269 | 691288 | 0/3 |
| sample.pdf | .pdf | 116 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 96.55% | 4 | 0.00277 | 694700 | 0/3 |
| sample.pdf | .pdf | 116 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.45% | 25 | 0.00255 | 698066 | 0/3 |
| sample.pdf | .pdf | 116 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 42.24% | 67 | 0.00197 | 701432 | 0/3 |
| sample.pdf | .pdf | 116 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 38.79% | 71 | 0.00186 | 704798 | 0/3 |
| sample.png | .png | 69 | low | 0.0% | 0.0% | n/a | 0.0% | 91.30% | 6 | 0.00279 | 708284 | 0/3 |
| sample.png | .png | 69 | extreme | 0.0% | 0.0% | n/a | 0.0% | 4.35% | 66 | 0.00274 | 711710 | 0/3 |
| sample.png | .png | 69 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 97.10% | 2 | 0.00224 | 715122 | 0/3 |
| sample.png | .png | 69 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 76.81% | 16 | 0.00302 | 718488 | 0/3 |
| sample.png | .png | 69 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 43.48% | 39 | 0.00259 | 721854 | 0/3 |
| sample.png | .png | 69 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.68% | 43 | 0.00183 | 725220 | 0/3 |
| sample.txt | .txt | 52 | low | 0.0% | 0.0% | n/a | 0.0% | 92.31% | 4 | 0.00181 | 728446 | 0/3 |
| sample.txt | .txt | 52 | extreme | 0.0% | 0.0% | n/a | 0.0% | 57.69% | 22 | 0.00215 | 731872 | 0/3 |
| sample.txt | .txt | 52 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 96.15% | 2 | 0.00207 | 735284 | 0/3 |
| sample.txt | .txt | 52 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 76.92% | 12 | 0.00284 | 738650 | 0/3 |
| sample.txt | .txt | 52 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 36.54% | 33 | 0.00278 | 742016 | 0/3 |
| sample.txt | .txt | 52 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 34.62% | 34 | 0.00207 | 745382 | 0/3 |
| sample.zip | .zip | 243 | low | 0.0% | 0.0% | n/a | 0.0% | 90.53% | 23 | 0.00220 | 749024 | 0/3 |
| sample.zip | .zip | 243 | extreme | 0.0% | 0.0% | n/a | 0.0% | 41.56% | 142 | 0.00278 | 752802 | 0/3 |
| sample.zip | .zip | 243 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.47% | 11 | 0.00215 | 756214 | 0/3 |
| sample.zip | .zip | 243 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.78% | 54 | 0.00213 | 759612 | 0/3 |
| sample.zip | .zip | 243 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.74% | 144 | 0.00291 | 763074 | 0/3 |
| sample.zip | .zip | 243 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.04% | 153 | 0.00290 | 766536 | 0/3 |

Las reconstrucciones con contenido reordenado/reformateado pueden ser legibles con hash distinto. El contenido inferido no se produce como sustituto de fragmentos desconocidos. ZIP puede recuperar entradas aunque el archivo contenedor no sobreviva.
