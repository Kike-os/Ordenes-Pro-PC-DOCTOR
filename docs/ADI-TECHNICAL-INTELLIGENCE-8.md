# ADI Technical Intelligence 8.0 — registro de progreso

Evolución independiente de v1.8.x. Rama `adi-technical-intelligence-8`. Sin publicar: requiere autorización expresa.

## Motores existentes (no duplicar)

| Componente 8.0 | Base existente |
| --- | --- |
| Diagnostic Engine | `adi_lab.draft`, `CHECKS`, `submit_diagnosis` |
| Vision Intelligence | `adi_multimodal.analyze` |
| BIOS & UEFI Intelligence | `adi_lab.firmware_readiness` (nunca autoriza escritura) |
| Measurement Intelligence | `adi_lab.measure` (idempotente por `request_key`) |
| Deep Technical Search | `adi_lab_search.rank`, `adi_multimodal.semantic` |
| Knowledge Intelligence | `adi_lab.submit`, `adi_lab.review`, PDF originales |
| Diagnostic Guardian | `adi_lab.review_diagnosis` (revisa otro técnico) |
| Proveedores de IA | `adi_ai`: Anthropic y OpenAI, credenciales en servidor |

## Fase 1 — Interfaz: terminada en la rama

- Seis pestañas accesibles, encabezado con orden y equipo, cuatro indicadores calculados con datos registrados y una sola región desplazable.
- «Fuentes» indica «Sin consultar» hasta que se pide una consulta; «Validación» solo indica «Validado» si la última propuesta está aprobada.
- Sin cambios en API, permisos, base de datos ni motores.
- Prueba: `local/tests/test_adi_lab_ui.py` (1280, 768, 390 y 320 px).

## Siguiente tarea exacta

Fase 4 en servidor: ampliar la propuesta de diagnóstico con síntomas, hipótesis, pruebas recomendadas, fuentes, confianza justificada y limitaciones mediante una migración aditiva y tolerante a tablas ausentes.
