# ADI Privacy Guard 1.0 · Protección de datos y confidencialidad

Módulo de Órdenes Pro (PC-DOCTOR S.A.) para autorizaciones granulares por orden, auditoría de privacidad, bóveda de credenciales temporales, derechos ARCO+/portabilidad, incidentes y minimización hacia IA y documentos públicos.

**No declara certificaciones de cumplimiento emitidas por autoridad pública.** Describe controles internos versionados (PCD-POL-ST-001 v1.1).

## Alcance

- Política versionada e inmutable una vez publicada (`local/data/pcd-pol-st-001.json` → tabla `privacy_policy_versions`).
- Siete alcances independientes, **desactivados / pendientes por defecto**:
  - `os_access`, `backup`, `file_recovery`, `migration`, `clone`, `format_reinstall`, `authorized_deletion`
- Indicadores reales (verde / azul / amarillo / rojo / gris) calculados solo con estados registrados.
- Auditoría sin contraseñas ni contenido sensible.
- Bóveda AES-256-GCM de credenciales temporales (visualización auditada, caducidad, borrado con evidencia).
- Solicitudes de derechos e incidencias con códigos `ARCO-AAAA-####` e `INC-AAAA-####`.
- Minimización de textos y payloads para IA; exclusión de secretos en documentos públicos.

## Archivos

| Pieza | Ruta |
| --- | --- |
| Motor | `local/adi_privacy_guard.py` |
| Migración | `local/migrations/136_adi_privacy_guard.sql` |
| Política | `local/data/pcd-pol-st-001.json` |
| API | rutas `/api/privacy*` y `/api/orders/{id}/privacy*` en `local/app.py` |
| UI orden | panel Autorizaciones en `local/static/app.js` |
| Centro admin | Configuración → Privacidad y datos |
| Pruebas | `local/tests/test_adi_privacy_guard.py` |

## API (personal autenticado)

### Lectura

- `GET /api/privacy/policy` — política pública vigente (admin y técnico).
- `GET /api/privacy` o `/api/privacy/dashboard` — centro (solo administración).
- `GET /api/orders/{id}/privacy` — resumen + credenciales (meta, sin secretos).
- `GET /api/orders/{id}/privacy/audit|credentials|incidents|rights`

### Escritura

- `POST /api/orders/{id}/privacy/authorize` — `{scope_key, status, purpose, notes}`
- `POST /api/orders/{id}/privacy/credential` — `op=store|reveal|delete` (el valor temporal solo viaja en `temporary_code` / respuesta de reveal).
- `POST /api/orders/{id}/privacy/incident` y `POST /api/privacy/incident`
- `POST /api/privacy/right` y actualizaciones `POST /api/privacy/{incident|right}/{id}` (derechos: solo admin)

Roles: técnico y admin gestionan autorizaciones, bóveda e incidencias de su ámbito. Dashboard y derechos: solo administración.

## Integración con flujos existentes

- Al abrir el detalle de una orden se adjunta `privacy_guard` y `privacy_credentials` (meta).
- Al firmar la autorización digital del cliente, `sync_from_legacy` traduce decisiones históricas a alcances granulares **sin borrar** el historial ni las aceptaciones previas.
- Mapeo legacy: `operating_system` → `os_access`; `files` → `backup` + `file_recovery`; `data_operations` → `format_reinstall` + `authorized_deletion`.

## Indicadores

| Código | Significado |
| --- | --- |
| green | Autorizaciones registradas con evidencia y controles verificados |
| blue | Acceso técnico específicamente autorizado |
| yellow | Autorización pendiente |
| red | Acceso no autorizado o incidencia abierta |
| gray | Acceso a información personal no requerido para el equipo |

## Seguridad operativa

- Contraseñas del cliente **nunca** en tickets, PDF públicos, enlaces ni notificaciones.
- La bóveda cifra con AES-GCM; la clave se deriva de `PRIVACY_VAULT_KEY` o, en su defecto, de secretos de entorno del servidor (no se guarda el valor en claro).
- Al eliminar una credencial se sobrescribe el cifrado y se registra evidencia verificable.
- `minimize_text` / `minimize_payload` enmascaran patrones sensibles antes de logs o proveedores de IA.
- Las aceptaciones históricas de condiciones y autorizaciones **no se reescriben**.

## Pruebas

```bash
PYTHONPATH=local python -m unittest local.tests.test_adi_privacy_guard -v
node --check local/static/app.js
python -m py_compile local/adi_privacy_guard.py local/app.py
```

## Publicación

Requiere migración 136 aplicada, regresión de permisos y autorización administrativa expresa antes de producción. No saltar versiones pendientes del registro.
