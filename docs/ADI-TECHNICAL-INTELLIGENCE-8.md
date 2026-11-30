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

## Fase 4 — Diagnóstico profesional: terminada en la rama

- Migración 138 aditiva (`adi_lab_diagnosis_details`). Sin ella, la propuesta clásica sigue funcionando.
- La ficha exige síntomas, hipótesis, pruebas recomendadas, justificación de la confianza y limitaciones. Guarda una copia de las mediciones reales y de las fuentes citadas.
- Confianza media: medición o fuente aprobada. Alta: ambas. Las mediciones esperadas exigen una fuente aprobada.
- El texto de las mediciones esperadas lo escribe el técnico; el sistema comprueba que exista una fuente, no que el valor coincida con ella.
- Otro técnico revisa siempre. No se aprueba si una fuente citada dejó de estar aprobada.
- Pruebas: `test_adi_diagnosis_professional.py` y `test_adi_lab_ui.py`.

## Siguiente tarea exacta

Fase 3: centro de proveedores en servidor (modelos autorizados, presupuesto, prevención de cobros duplicados y alternativa autorizada), sin llamadas reales en pruebas.
