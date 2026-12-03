# Estrategias: hipótesis y límites

| Estrategia | Uso razonable | Límite / verificación |
|---|---|---|
| Redundancia del formato | Checksums, paridad, copias embebidas, estructura duplicada | Solo recupera lo que el formato conserva; validar con checksum y referencia |
| Encabezados conocidos | Identificar tipo; restaurar magic bytes cuando el formato y el contexto lo justifican | Arreglar una firma no reconstruye contenido sobrescrito |
| Validación estructural | Encontrar errores de longitud, truncamiento, tablas rotas, CRC | “Abre” o “parsea” no implica igualdad al original |
| Contenido parcial | Extraer regiones/members intactos de un contenedor | Registrar offsets, errores y hashes de cada fragmento |
| Referencia externa | Comparar con copia conocida o versión equivalente | Alineación semántica no es prueba exacta; hash exacto sí lo es |
| Checksums | Verificar coincidencia de bloque/miembro/documento | Un hash no permite invertir bytes faltantes sin otra fuente |
| Fragmentos no dañados | Conservar rangos que se demuestren intactos frente a referencia | Sin referencia, offsets “limpios” no se pueden afirmar solo por estadística |
| Estadística | Estimar densidad, entropía o dispersión sobre corpus controlado | Describe población; no predice el byte anterior particular |
| Modelo de lenguaje | Ayuda a proponer reconstrucción textual aproximada, con etiqueta explícita | No es fuente de bytes originales; jamás usar para certificar recuperación exacta |

Etiquetas para resultados: **exacto** (igualdad de bytes/hash contra referencia), **parcial exacto** (rangos identificados iguales), **aproximado** (contenido reconstruido pero no idéntico demostrado), **irrecuperable** (no hay información suficiente para esos bytes).
