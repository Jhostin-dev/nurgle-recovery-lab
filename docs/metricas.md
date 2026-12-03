# Métricas para el corpus de laboratorio

Cada ensayo debe guardar hashes del original, input dañado y salida, parámetros, versión del código y herramienta de validación. Para archivos de igual tamaño `N`:

- **Bytes conservados en la muestra dañada:** `100 × count(damaged[i] == original[i]) / N`.
- **Bytes exactos en la salida recuperada:** `100 × count(recovered[i] == original[i]) / N`. Si hay bytes insertados/eliminados, reportar tamaños y definir alineación antes de computar; no desplazar silenciosamente los offsets.
- **SHA-256 exacto:** coincidencia completa contra el original. Solo este o comparación byte a byte certifica el archivo completo bajo la referencia usada.
- **Integridad estructural:** reportar resultados por validador/formato (p.ej., parseo completo, CRC de cada miembro, chunks y checksums), además del número de estructuras verificadas y fallidas. No condensarlo a una única afirmación de recuperación.
- **Apertura en aplicación:** éxito/fallo por software y versión, sin sustituir la comparación byte a byte.
- **Tiempo:** tiempo monotónico desde lectura hasta salida e informe, mediana y rango sobre repeticiones.
- **Memoria:** máximo RSS del proceso cuando la herramienta lo permita; anotar sistema operativo y unidad.

Guardar también un mapa de igualdad por offset y los segmentos contiguos iguales/diferentes contra la referencia. Reportar precisión/recobrado de cualquier detector de regiones frente al mapa real. El analizador de etapa 1 no detecta aún offsets corruptos y no reporta porcentajes de recuperación.
