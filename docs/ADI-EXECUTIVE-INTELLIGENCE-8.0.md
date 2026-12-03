# ADI Executive Intelligence 8.0 · Enterprise Autonomous Assistant & Smart Customer Care

Pedido del 03/12/2026. Rama `adi-80` desde **v1.24.0** (ba8850a, publicada y verificada).

## Fase 1 — Auditoría integral (03/12/2026)

### Lo que ya existe (se conserva y se amplía; no se duplica)

| Área del pedido | Existente | Dónde | Falta |
|---|---|---|---|
| §2 Ventana de ADI | Esfera WebGL original (pausa fuera de pantalla, `prefers-reduced-motion`, pérdida de contexto), chat, historial, voz (dictado, lectura, conversación), atajos, modo administrativo, consulta de orden | `static/adi-orb.js`, `static/adi-widget.js` | Tamaño compacto/expandido/minimizado, pestañas Conversación · Novedades · Diagnóstico · Configuración, tarjetas de información, volumen/silencio |
| §3 Estados | 7 estados reales: disponible, escuchando, preparando, hablando, esperando asesor, asesor conectado, sin conexión (sin temporizadores que simulen estados) | `adi-widget.js` `presenceOf` | Inactividad (descanso 5 min, dormir 15 min), supervisión, novedad, crítico, sincronización; despertar ante novedades; resumen al volver |
| §4 Sentinel | Verificación de estabilidad programada (01:00 y 17:00 Ecuador) con 28 comprobaciones, latido de tareas, ejecución única, incidencias y recuperación; Database Guardian con reintentos y backoff; AutoCare | `stability.py`, `autocare*.py`, `db_guardian.py`, `vercel.json` | Intervalos por integración (hoy dependen de las 2 tareas diarias y de la actividad del personal); estados por integración (operativo, degradado, desconectado, desconocido, mantenimiento) en un solo tablero |
| §5 WhatsApp | Cloud API oficial; firma `X-Hub-Signature-256` obligatoria; estados enviado/entregado/leído/fallido que nunca retroceden; un aviso por evento (sin duplicados); «envío incierto» sin reenvío automático; diagnóstico y verificación de configuración; consentimientos; plantillas | `whatsapp_business.py`, `whatsapp_center.py`, `whatsapp_identity.py`, `whatsapp_handoff.py`, `whatsapp_adi.py` | Revisión de la ventana de 24 h de Meta en cada envío libre (auditar), cola de pendientes visible para ADI |
| §6 Customer Care | ADI en WhatsApp con identidad verificada, transferencia a asesor, horario, baja/consentimiento | `whatsapp_adi.py`, `whatsapp_identity.py`, `whatsapp_handoff.py`, `live_support.py` | Auditar respuestas fuera de horario, urgencias y deduplicación de respuestas |
| §7 AZUR | Smart Fiscal Status: comprobación con intervalo configurable, clasificación de errores, ambiente, SRI; idempotencia en emisión, anulación y reproceso; defensa contra ambiente distinto | `fiscal_status.py`, `azur_client.py`, `azur_invoicing.py` | Alertas al centro de novedades con historial de desconexión y recuperación |
| §8 Auditoría administrativa | ADI Executive: recomendaciones verificables con prioridad, departamento, registros y acción (órdenes, cartera, repuestos, citas, infraestructura, correo, fiscal, financiero) | `adi_exec.py` | Reglas de licencias, portal, Smart Link Center, Privacy Guard y seguridad |
| §9 Alert Center | Centro de notificaciones con categorías, prioridad, sincronización, resueltas, preferencias, silencio de pendientes por horas | `notification_engine.py`, `notifications.py`, `pending_actions.py` | Horario de silencio con excepción para críticas, escalamiento, sonido configurable |
| §10 Informes | Panel e inteligencia financiera, AutoCare, Release Monitor | varios | **Resumen al iniciar sesión** y **informe diario** con datos reales |
| §11 Database Guardian | Motor autónomo 5.0 con historial e incidencias `MIG-AUTO`/`MIG-FIN` | `migration_engine.py` | Que ADI informe migraciones, respaldos e integridad en sus novedades |
| §12 Seguridad | Privacy Guard, roles, redacción de secretos en ADI Executive, auditoría, límites de IA | `adi_privacy_guard.py`, `adi_exec.redact`, `adi_ai.py` | Sin cambios de arquitectura: se aplica a lo nuevo |

### Restricciones respetadas

Sin procesos infinitos en Vercel (solo tareas programadas existentes y actividad real); sin envíos reales en pruebas (transportes
simulados); sin emitir comprobantes para probar AZUR; sin SQL arbitrario desde el asistente; reglas deterministas para lo técnico,
financiero y de seguridad; el modelo de IA solo para resumen, clasificación y redacción.

### Orden de trabajo

2. Estados inteligentes y ventana Premium (descanso, dormir, novedades, tamaños, pestañas). 3. Novedades de ADI + resumen al volver e
informe diario (reutilizando ADI Executive, Fiscal Status, WhatsApp, Database Guardian y estabilidad). 4–6. Auditorías y reglas de
WhatsApp, AZUR, seguridad y módulos restantes. 7–8. Pruebas integrales y publicación.
