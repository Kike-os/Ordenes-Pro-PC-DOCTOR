# Traspaso · ADI Executive Intelligence 8.0

Para: el asistente que continúa este trabajo (ChatGPT u otro). Fecha: 03/12/2026, 22:45 (hora de Ecuador).
Rama: **`adi-80`**, basada en **v1.24.2** (`26faf85`, publicada y verificada en producción).

## 1. Lee primero

- `CLAUDE.md` y `AGENTS.md` en la raíz: reglas obligatorias del proyecto (identidad visual, seguridad, datos de prueba, verificación).
- `docs/ADI-EXECUTIVE-INTELLIGENCE-8.0.md`: pedido completo resumido y **auditoría de la Fase 1** (qué existe y qué falta, con archivos).
- Comunicación con el usuario: en español, breve y sencilla. El usuario no es programador.

## 2. Estado

| Fase | Estado |
|---|---|
| 1 · Auditoría | **Hecha** (`docs/ADI-EXECUTIVE-INTELLIGENCE-8.0.md`) |
| 2 · Ventana Premium y estados | **En progreso, SIN PROBAR** (último commit de la rama) |
| 3–8 | Pendientes |

### Lo que contiene el commit «Fase 2 (EN PROGRESO, sin probar)»

- `local/static/app.js`: tras cargar `/api/notifications`, emite el evento `adi:notifications` con `{unread, critical, high, fresh, titles}`
  (ADI no hace consultas propias).
- `local/static/adi-widget.js`:
  - Estados nuevos en `presenceText`: `resting`, `sleeping`, `alert`, `critical`.
  - Inactividad real (teclado, puntero, toque, rueda): descanso a los `prefs.restMin` (5) min y dormir a los `prefs.sleepMin` (15) min;
    `root.dataset.idle`. Una novedad crítica o nueva despierta a ADI. Al dormir, la esfera se atenúa y queda quieta (`orbState.still`).
  - `awaySummary()`: al abrir la ventana (modo administración) tras dormir, resume las novedades sin leer.
- `local/static/app.css` (bloque «ADI Sleep Intelligence 2.0»): colores del punto y símbolos ☕ / ☾ z / !, con `prefers-reduced-motion`.

**Falta verificar antes de seguir:** captura en Chromium y Firefox (1440, 1024, 820, 390, 320 px), que el estado vuelva a «disponible» al
interactuar, que no haya errores de consola, que la esfera no consuma CPU dormida y que el resumen no se repita. Script de referencia
(acorta los tiempos con `localStorage['ordenes-pro:adi-chat']={restMin:0.05,sleepMin:0.12}`): `/workspaces/respaldos-ordenes-pro/lic50/shots_adi_states.py`.

## 3. Lo que ya existe (no duplicar)

ADI Executive (`adi_exec.py`, reglas verificables), WhatsApp Business (`whatsapp_business.py`: firma de webhooks, estados, sin duplicados),
Smart Fiscal Status de AZUR (`fiscal_status.py`), centro de notificaciones (`notification_engine.py`), estabilidad programada
(`stability.py`, 01:00 y 17:00), AutoCare, Database Guardian 5.0 (`migration_engine.py`), Privacy Guard. Detalle en la auditoría.

## 4. Reglas que no se negocian

- **Nunca publicar directo a `main`.** Trabaja en `adi-80` y entrega para revisión. El 03/12 un cambio subido directo a `main` llegó a
  producción sin pruebas; no debe repetirse.
- Sin envíos reales de WhatsApp ni correos en pruebas; sin emitir comprobantes para probar AZUR; sin tocar secuenciales, ambientes ni
  credenciales; ADI no ejecuta SQL ni operaciones financieras; no leer ni mostrar secretos de `.env`.
- Sin procesos infinitos en Vercel: solo tareas programadas existentes (`vercel.json`) y actividad real del usuario.
- Datos ficticios y base temporal en pruebas. Conservar colores, logo y esfera original de ADI.

## 5. Probar

```bash
PYTHONPATH=local:local/tests python -m unittest discover -s local/tests     # o por módulos
node --check local/static/app.js && node --check local/static/adi-widget.js
python -m py_compile local/app.py
```

La batería completa (231 grupos, ~1 500 pruebas, 60–90 min) se corre con `local/tools/release_continuity.py run --label vX.Y.Z`
y continúa tras reinicios del contenedor (`summary --label vX.Y.Z`). No ejecutar otras pruebas en paralelo a la batería.

## 6. Publicar (solo con autorización expresa del usuario)

1. `python local/versioning.py add <features|improvements|fixes|security> "texto"` y `publish minor|patch --resumen … --autorizado-por "Kike-os" --confirmar`.
2. Subir `?v=` de `app.css`/`app.js` en `local/templates/dashboard.html`.
3. Batería completa sin fallos.
4. `git fetch` y comprobar que `origin/main` no cambió; integrar sin forzar.
5. Verificar `https://ordenes-pro.ecuadorpcdoctor.com/api/public/version` y que los estáticos coincidan.

## 7. Pendientes del usuario relacionados

Plantillas de WhatsApp aprobadas por Meta (necesarias para alertas administrativas por WhatsApp), documentación de AZUR para notas de
crédito/débito.
