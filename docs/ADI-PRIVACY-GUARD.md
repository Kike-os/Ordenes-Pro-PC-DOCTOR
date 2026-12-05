# ADI Privacy Guard 2.0 · Protección de datos y confidencialidad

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

## Versión 2.0 (migración 137)

Tablas aditivas. Si la migración no está aplicada, la versión 1.0 sigue funcionando y las funciones 2.0 se muestran como no disponibles.

- **Historial:** cada cambio de alcance y el ciclo de vida del enlace (alcance `*`). `GET /api/orders/{id}/privacy/history`.
- **Enlace de consentimiento:** `/consentimiento/{token}`, de un solo uso, 72 h, solo se guarda la huella del token. Cinco fallos de identidad lo bloquean. `GET .../privacy/links`, `POST .../privacy/link` con `op=create|revoke`.
- El enlace comprueba solo los últimos cuatro dígitos. Por eso no permite autorizar formateo ni eliminación; sí rechazarlos o revocarlos. Autorizarlos exige `/autorizar` (con código) o registro del personal.
- **Alertas:** enlace bloqueado, retiro de una autorización, credencial consultada repetidamente o caducada sin eliminar, incidencias altas o críticas y alertas manuales. `GET /api/privacy/alerts`, `POST /api/privacy/alert[/{id}]` (solo administración).
- El sistema no envía el enlace: el personal lo copia.

Pruebas: `local/tests/test_adi_privacy_guard_2.py`.

## Publicación

Requiere migración 136 aplicada, regresión de permisos y autorización administrativa expresa antes de producción. No saltar versiones pendientes del registro.

## ADI Authorization Center 3.0 — Enterprise Premium

La auditoría de v1.25.0 identificó tres fuentes de decisiones. Recepción guarda `order_access_consents`, la firma con código guarda `client_authorizations` y Privacy Guard mantiene los estados por alcance, enlaces e historial de las migraciones 136 y 137. El resumen de órdenes mostraba el estado de recepción y el de Privacy Guard sin reconciliarlos.

El resumen y la comprobación de permisos de Privacy Guard proyectan el acceso al sistema operativo y el respaldo cuando constan explícitamente en recepción y el alcance aún carece de decisión propia. La autorización conserva su referencia a recepción y se muestra como una decisión documentada por el personal. Una decisión registrada en Privacy Guard tiene prioridad. La revocación desde el enlace conserva el estado efectivo anterior en el historial. Este ajuste utiliza las tablas existentes y preserva los registros de recepción como evidencia histórica.

| Entrega | Estado |
| --- | --- |
| Réplica del permiso explícito de recepción | Implementada para acceso al sistema operativo y respaldo |
| Registro administrativo granular y evidencia por decisión | Pendiente. El registro actual admite un alcance por acción y no tiene campos independientes para el medio ni para un documento adjunto |
| Rediseño compacto y portal | El panel de orden muestra totales y un historial desplegable. Falta completar el rediseño público. El enlace `/autorizar` usa código temporal y comprobante, mientras `/consentimiento` admite decisiones individuales con verificación de los últimos cuatro dígitos. La convergencia debe conservar la verificación reforzada para operaciones irreversibles |
| WhatsApp Business, correo y comprobantes | Pendiente la orquestación de eventos con plantillas aprobadas, seguimiento de entrega y deduplicación. El envío automático por correo pertenece al flujo actual |
| ADI, migraciones y regresión integral | Pendientes para el conjunto de funcionalidades de 3.0 |

El formulario histórico `/autorizar` presenta decisiones agrupadas. Queda pendiente reemplazar esas agrupaciones para que las nuevas decisiones no infieran permisos distintos a partir de un solo enunciado. Los enlaces ya enviados y las decisiones guardadas requieren compatibilidad durante la transición.

Pruebas de esta etapa con datos ficticios. Pasaron 33 pruebas funcionales de Privacy Guard, autorización digital y perfiles por dispositivo, además de las cinco pruebas de regresión visual del verificador público. Las capturas de avance del panel interno quedan en `output/adi-authorization-center-3/`.

La revisión normativa toma como referencia el consentimiento específico, informado y demostrable, su revocación y la protección de la evidencia. Antes de aprobar 3.0, corresponde revisar el texto vigente de PCD-POL-ST-001 v1.1, las finalidades por alcance y la retención de evidencia. [Consentimiento, SPDP](https://www.spdp.gob.ec/docs/proteccion-de-datos-personales/general/consentimiento/) · [Reglamento General de la LOPDP](https://spdp.gob.ec/wp-content/uploads/2024/12/04.pdf.pdf#page=3)
