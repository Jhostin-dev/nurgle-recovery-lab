# Matriz experimental Etapa 3 — `stage3-20261203-v3`

- Referencias sintéticas: 18; ensayos: 324 (3 por referencia y perfil).
- El daño es una simulación controlada en Python de sorteos uniformes; el corruptor C++ upstream no se ejecutó ni compiló en este entorno.
- Las métricas se mantienen separadas: apertura/validación, legibilidad, fidelidad de contenido y estructura. La fidelidad depende del formato (TXT/PDF: similitud de secuencia; CSV: celdas exactas; JSON: valores hoja; PNG: píxeles exactos; ZIP: contenido de entradas exacto). No son directamente intercambiables entre formatos.
- El pico de memoria es `tracemalloc` de Python, no RSS. La similitud TXT/PDF es una medida aproximada y no demuestra bytes originales exactos.
- Las referencias y pruebas anteriores no se modificaron. Cada muestra dañada y cada candidato se guardaron en subdirectorios independientes.

| Referencia | Formato | Bytes | Perfil | Abrir % | Legible % | Fidelidad mediana % | Estructura % | Intactos mediana % | Modificados | Tiempo mediano s | Pico Python bytes | SHA iguales |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| derived-csv-large.csv | .csv | 4574 | low | 100.0% | 100.0% | 43.80% | 100.0% | 90.56% | 432 | 0.01692 | 397461 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | extreme | 100.0% | 100.0% | 0.55% | 100.0% | 54.42% | 2085 | 0.00634 | 242774 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-005 | 100.0% | 100.0% | 65.49% | 100.0% | 95.10% | 224 | 0.02079 | 469224 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-025 | 100.0% | 100.0% | 13.79% | 100.0% | 78.18% | 998 | 0.01002 | 338910 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-090 | 100.0% | 100.0% | 0.21% | 100.0% | 41.17% | 2691 | 0.00595 | 260388 | 0/3 |
| derived-csv-large.csv | .csv | 4574 | manual-100 | 100.0% | 100.0% | 0.14% | 100.0% | 36.88% | 2887 | 0.00576 | 261167 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | low | 100.0% | 100.0% | 48.98% | 100.0% | 90.64% | 44 | 0.00579 | 269993 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | extreme | 66.7% | 66.7% | 1.36% | 66.7% | 45.96% | 254 | 0.00458 | 250682 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-005 | 100.0% | 100.0% | 68.03% | 100.0% | 95.11% | 23 | 0.00591 | 283657 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-025 | 100.0% | 100.0% | 13.61% | 100.0% | 77.87% | 104 | 0.00505 | 265843 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-090 | 100.0% | 100.0% | 1.36% | 100.0% | 40.85% | 278 | 0.00463 | 260728 | 0/3 |
| derived-csv-medium.csv | .csv | 470 | manual-100 | 33.3% | 33.3% | 0.00% | 33.3% | 37.45% | 294 | 0.00351 | 254654 | 0/3 |
| derived-json-large.json | .json | 11554 | low | 100.0% | 100.0% | 1.53% | 100.0% | 90.49% | 1099 | 0.07147 | 1056973 | 0/3 |
| derived-json-large.json | .json | 11554 | extreme | 100.0% | 100.0% | 0.21% | 100.0% | 54.92% | 5208 | 0.05178 | 704589 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-005 | 100.0% | 100.0% | 1.80% | 100.0% | 95.13% | 563 | 0.07245 | 1152344 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-025 | 100.0% | 100.0% | 0.83% | 100.0% | 77.92% | 2551 | 0.06030 | 853754 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-090 | 100.0% | 100.0% | 0.07% | 100.0% | 40.81% | 6839 | 0.04944 | 705065 | 0/3 |
| derived-json-large.json | .json | 11554 | manual-100 | 100.0% | 100.0% | 0.56% | 100.0% | 37.08% | 7270 | 0.04869 | 706693 | 0/3 |
| derived-json-medium.json | .json | 1122 | low | 100.0% | 100.0% | 5.52% | 100.0% | 90.46% | 107 | 0.01174 | 424171 | 0/3 |
| derived-json-medium.json | .json | 1122 | extreme | 100.0% | 100.0% | 2.76% | 100.0% | 51.07% | 549 | 0.00721 | 366313 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-005 | 100.0% | 100.0% | 5.52% | 100.0% | 95.10% | 55 | 0.01180 | 437001 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-025 | 100.0% | 100.0% | 2.76% | 100.0% | 77.99% | 247 | 0.01016 | 419289 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-090 | 100.0% | 100.0% | 1.38% | 100.0% | 41.27% | 659 | 0.00800 | 379232 | 0/3 |
| derived-json-medium.json | .json | 1122 | manual-100 | 66.7% | 66.7% | 1.03% | 66.7% | 36.27% | 715 | 0.00712 | 381088 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | low | 66.7% | 0.0% | 0.00% | 66.7% | 90.51% | 1602 | 0.00552 | 448386 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | extreme | 0.0% | 0.0% | n/a | 0.0% | 54.84% | 7621 | 0.00377 | 426464 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-005 | 33.3% | 0.0% | 0.00% | 33.3% | 95.12% | 823 | 0.00378 | 449044 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.00% | 3712 | 0.00360 | 432917 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.78% | 9993 | 0.00351 | 436711 | 0/3 |
| derived-pdf-large.pdf | .pdf | 16875 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.03% | 10627 | 0.00375 | 440466 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | low | 0.0% | 0.0% | n/a | 0.0% | 90.40% | 211 | 0.00345 | 399947 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | extreme | 0.0% | 0.0% | n/a | 0.0% | 53.30% | 1026 | 0.00333 | 403826 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-005 | 66.7% | 33.3% | 42.07% | 66.7% | 95.13% | 107 | 0.00502 | 423160 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.97% | 484 | 0.00306 | 414323 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.37% | 1310 | 0.00317 | 418153 | 0/3 |
| derived-pdf-medium.pdf | .pdf | 2197 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.28% | 1378 | 0.00338 | 421896 | 0/3 |
| derived-png-large.png | .png | 1662 | low | 0.0% | 0.0% | n/a | 0.0% | 90.43% | 159 | 0.00307 | 424003 | 0/3 |
| derived-png-large.png | .png | 1662 | extreme | 0.0% | 0.0% | n/a | 0.0% | 53.85% | 767 | 0.00292 | 427576 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.13% | 81 | 0.00306 | 431888 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.98% | 366 | 0.00330 | 434226 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 41.40% | 974 | 0.00333 | 437528 | 0/3 |
| derived-png-large.png | .png | 1662 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.36% | 1041 | 0.00312 | 440972 | 0/3 |
| derived-png-medium.png | .png | 1047 | low | 0.0% | 0.0% | n/a | 0.0% | 90.54% | 99 | 0.00306 | 442267 | 0/3 |
| derived-png-medium.png | .png | 1047 | extreme | 0.0% | 0.0% | n/a | 0.0% | 51.38% | 509 | 0.00304 | 445621 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.22% | 50 | 0.00305 | 448950 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.70% | 223 | 0.00299 | 452311 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.31% | 625 | 0.00300 | 455568 | 0/3 |
| derived-png-medium.png | .png | 1047 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.68% | 663 | 0.00338 | 458943 | 0/3 |
| derived-text-large.txt | .txt | 12480 | low | 100.0% | 100.0% | 3.26% | 100.0% | 90.56% | 1178 | 0.04970 | 906401 | 0/3 |
| derived-text-large.txt | .txt | 12480 | extreme | 100.0% | 100.0% | 1.23% | 100.0% | 54.80% | 5641 | 0.10820 | 1906627 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-005 | 100.0% | 100.0% | 5.81% | 100.0% | 95.14% | 606 | 0.02626 | 953609 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-025 | 100.0% | 100.0% | 2.32% | 100.0% | 77.98% | 2748 | 0.06768 | 1448489 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-090 | 100.0% | 100.0% | 0.56% | 100.0% | 40.90% | 7376 | 0.11901 | 2119237 | 0/3 |
| derived-text-large.txt | .txt | 12480 | manual-100 | 100.0% | 100.0% | 0.84% | 100.0% | 36.73% | 7896 | 0.12476 | 2178754 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | low | 100.0% | 100.0% | 20.06% | 100.0% | 90.46% | 119 | 0.00856 | 753109 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | extreme | 100.0% | 100.0% | 9.84% | 100.0% | 53.53% | 580 | 0.01524 | 822007 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-005 | 100.0% | 100.0% | 28.71% | 100.0% | 95.11% | 61 | 0.00675 | 732239 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-025 | 100.0% | 100.0% | 13.82% | 100.0% | 78.53% | 268 | 0.01098 | 789219 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-090 | 100.0% | 100.0% | 8.54% | 100.0% | 40.71% | 740 | 0.01674 | 845586 | 0/3 |
| derived-text-medium.txt | .txt | 1248 | manual-100 | 100.0% | 100.0% | 6.57% | 100.0% | 35.82% | 801 | 0.01647 | 852227 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | low | 0.0% | 33.3% | 0.00% | 0.0% | 90.56% | 2835 | 0.00485 | 910060 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | extreme | 0.0% | 0.0% | n/a | 0.0% | 55.09% | 13484 | 0.00386 | 937065 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.14% | 1458 | 0.00424 | 902315 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.95% | 6621 | 0.00471 | 941921 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.96% | 17726 | 0.00512 | 945680 | 0/3 |
| derived-zip-large.zip | .zip | 30022 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.09% | 18886 | 0.00455 | 950574 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | low | 0.0% | 0.0% | n/a | 0.0% | 90.60% | 284 | 0.00358 | 844752 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | extreme | 0.0% | 0.0% | n/a | 0.0% | 54.40% | 1378 | 0.00374 | 849880 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.07% | 149 | 0.00473 | 792087 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.83% | 670 | 0.00434 | 857061 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 41.26% | 1775 | 0.00531 | 860774 | 0/3 |
| derived-zip-medium.zip | .zip | 3022 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.43% | 1921 | 0.00428 | 864533 | 0/3 |
| sample.csv | .csv | 33 | low | 66.7% | 66.7% | 27.78% | 66.7% | 90.91% | 3 | 0.00607 | 806212 | 0/3 |
| sample.csv | .csv | 33 | extreme | 0.0% | 0.0% | n/a | 0.0% | 51.52% | 16 | 0.00369 | 800681 | 0/3 |
| sample.csv | .csv | 33 | manual-005 | 100.0% | 100.0% | 66.67% | 100.0% | 96.97% | 1 | 0.00632 | 816484 | 0/3 |
| sample.csv | .csv | 33 | manual-025 | 33.3% | 33.3% | 22.22% | 33.3% | 78.79% | 7 | 0.00520 | 809227 | 0/3 |
| sample.csv | .csv | 33 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 39.39% | 20 | 0.00305 | 809658 | 0/3 |
| sample.csv | .csv | 33 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.36% | 21 | 0.00414 | 813033 | 0/3 |
| sample.json | .json | 51 | low | 100.0% | 100.0% | 37.50% | 100.0% | 90.20% | 5 | 0.00727 | 835052 | 0/3 |
| sample.json | .json | 51 | extreme | 66.7% | 66.7% | 12.50% | 66.7% | 54.90% | 23 | 0.00629 | 831851 | 0/3 |
| sample.json | .json | 51 | manual-005 | 100.0% | 100.0% | 25.00% | 100.0% | 96.08% | 2 | 0.00963 | 852148 | 0/3 |
| sample.json | .json | 51 | manual-025 | 100.0% | 100.0% | 37.50% | 100.0% | 80.39% | 10 | 0.00688 | 844406 | 0/3 |
| sample.json | .json | 51 | manual-090 | 33.3% | 33.3% | 12.50% | 33.3% | 45.10% | 28 | 0.00513 | 835826 | 0/3 |
| sample.json | .json | 51 | manual-100 | 33.3% | 33.3% | 12.50% | 33.3% | 37.25% | 32 | 0.00417 | 839625 | 0/3 |
| sample.pdf | .pdf | 116 | low | 0.0% | 0.0% | n/a | 0.0% | 91.38% | 10 | 0.00425 | 843285 | 0/3 |
| sample.pdf | .pdf | 116 | extreme | 0.0% | 0.0% | n/a | 0.0% | 25.86% | 86 | 0.00448 | 845807 | 0/3 |
| sample.pdf | .pdf | 116 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.69% | 5 | 0.00446 | 849491 | 0/3 |
| sample.pdf | .pdf | 116 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 77.59% | 26 | 0.00449 | 853020 | 0/3 |
| sample.pdf | .pdf | 116 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 43.10% | 66 | 0.00398 | 856453 | 0/3 |
| sample.pdf | .pdf | 116 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 35.34% | 75 | 0.00375 | 859929 | 0/3 |
| sample.png | .png | 69 | low | 0.0% | 0.0% | n/a | 0.0% | 92.75% | 5 | 0.00403 | 864286 | 0/3 |
| sample.png | .png | 69 | extreme | 0.0% | 0.0% | n/a | 0.0% | 4.35% | 66 | 0.00428 | 866606 | 0/3 |
| sample.png | .png | 69 | manual-005 | 0.0% | 0.0% | n/a | 0.0% | 95.65% | 3 | 0.00439 | 871006 | 0/3 |
| sample.png | .png | 69 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.26% | 15 | 0.00434 | 873301 | 0/3 |
| sample.png | .png | 69 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.58% | 41 | 0.00464 | 876676 | 0/3 |
| sample.png | .png | 69 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 36.23% | 44 | 0.00449 | 880051 | 0/3 |
| sample.txt | .txt | 52 | low | 100.0% | 100.0% | 90.38% | 100.0% | 90.38% | 5 | 0.00689 | 897820 | 0/3 |
| sample.txt | .txt | 52 | extreme | 100.0% | 100.0% | 58.59% | 100.0% | 55.77% | 23 | 0.00776 | 909211 | 0/3 |
| sample.txt | .txt | 52 | manual-005 | 100.0% | 100.0% | 96.15% | 100.0% | 96.15% | 2 | 0.00684 | 904316 | 0/3 |
| sample.txt | .txt | 52 | manual-025 | 100.0% | 100.0% | 80.77% | 100.0% | 80.77% | 10 | 0.00673 | 909932 | 0/3 |
| sample.txt | .txt | 52 | manual-090 | 100.0% | 100.0% | 43.30% | 100.0% | 40.38% | 31 | 0.00643 | 917203 | 0/3 |
| sample.txt | .txt | 52 | manual-100 | 100.0% | 100.0% | 32.99% | 100.0% | 30.77% | 36 | 0.00705 | 923435 | 0/3 |
| sample.zip | .zip | 243 | low | 0.0% | 0.0% | n/a | 0.0% | 90.53% | 23 | 0.00450 | 905440 | 0/3 |
| sample.zip | .zip | 243 | extreme | 0.0% | 0.0% | n/a | 0.0% | 39.51% | 147 | 0.00489 | 967717 | 0/3 |
| sample.zip | .zip | 243 | manual-005 | 33.3% | 33.3% | 51.43% | 33.3% | 95.06% | 12 | 0.00467 | 919904 | 0/3 |
| sample.zip | .zip | 243 | manual-025 | 0.0% | 0.0% | n/a | 0.0% | 78.60% | 52 | 0.00453 | 974042 | 0/3 |
| sample.zip | .zip | 243 | manual-090 | 0.0% | 0.0% | n/a | 0.0% | 40.74% | 144 | 0.00458 | 977327 | 0/3 |
| sample.zip | .zip | 243 | manual-100 | 0.0% | 0.0% | n/a | 0.0% | 37.86% | 151 | 0.00403 | 980616 | 0/3 |

Las reconstrucciones con contenido reordenado/reformateado pueden ser legibles con hash distinto. El contenido inferido no se produce como sustituto de fragmentos desconocidos. ZIP puede recuperar entradas aunque el archivo contenedor no sobreviva.
