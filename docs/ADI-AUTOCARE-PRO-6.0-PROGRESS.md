# ADI AutoCare Pro 6.0 — Enterprise Premium · Seguimiento

Rama `autocare-60`, creada desde `lic-50b` (contenido de la v1.20.0, en su suite final). **No se publica sin autorización administrativa.**
Prioridad indicada por administración: antes que ADI Financial Management 5.0 (pausado tras su Fase 1).

**Imagen de referencia:** el pedido menciona una imagen adjunta; **no llegó**. La Fase 2 la necesita; mientras tanto se trabaja en lo
funcional con la identidad visual vigente.

## Fase 1 — Auditoría (02/12/2026)

Versión publicada y verificada en producción: **1.19.0**. Preparada localmente: **1.20.0** (suite en curso, autorizada).

### Las 19 comprobaciones actuales

| Motor | Código | Servicio | Gravedad |
|---|---|---|---|
| `stability.py` | database | Conectividad con la base de datos | crítica |
| | auth | Autenticación y sesiones | crítica |
| | clients | Registro de clientes | alta |
| | orders | Órdenes de reparación | crítica |
| | quotes | Presupuestos | alta |
| | licenses | Licencias e inventario | alta |
| | sales | Ventas y pagos | alta |
| | agenda | Agenda y citas | crítica |
| | mail | Envío de correos | media |
| | notifications | Notificaciones | media |
| | integrations | Integraciones configuradas | baja |
| | ai | Inteligencia artificial de ADI | media |
| | internal | Servicios internos y tareas programadas | crítica |
| | backups | Copias de seguridad | alta |
| | errors | Registros de errores | media |
| `release_monitor.py` | migrations | Migraciones de la base de datos | alta |
| | frontend | Interfaz y archivos estáticos | alta |
| | invoicing | Facturación electrónica | media |
| | whatsapp | WhatsApp Business | media |

Todas son de solo lectura; las que usan la red (buzón de correo) solo corren en diagnósticos manuales o programados.

### Ya existe: se conserva y se amplía

| Área del pedido | Existente | Dónde |
|---|---|---|
| Estados de versión | No verificada, Verificando, En observación (24 h y mínimo de pasadas), Estable, con fallos; registro por versión | `stability.py` |
| Incidencias | Apertura, cierre, revisión y resolución con nota; código propio | `autocare.py` |
| Errores de ejecución | Registro sin datos personales (ruta con `:id`, tipo y punto del código), clasificación por gravedad | `autocare.py` |
| Recuperación | Acciones con vista previa y ejecución autorizada; recomprobación posterior | `autocare.py` `preview_action`/`run_action`/`after_recheck` |
| Historial técnico | Filtros por fecha, servicio, gravedad, versión y usuario; CSV | `autocare.py` `history_rows`/`history_csv` |
| Tiempos | Tiempo de cada comprobación e histórico por servicio | `autocare.py` `timing` |
| Migraciones | Estado con evidencia (registro, checksum SHA-256, esquema) | `db_guardian.py` |
| Respaldos | Copia consistente, cifrado AES-256-GCM, verificación (integrity_check, SHA-256), Google Drive, conservación 30/12/12, bloqueo de ejecuciones simultáneas | `backup_runner.py`, `backups.py`, `gdrive_backup.py` |
| Tareas programadas | Vercel: estabilidad 6:00 y 22:00 UTC, respaldo 7:00 con reintentos 9:00 y 12:00, recordatorios 14:00 | `vercel.json` |
| Avisos | Notificaciones de AutoCare con marca de revisado | `autocare.py` `notifications` |

### Falta (lo que agrega la 6.0)

| Fase | Falta | Condición |
|---|---|---|
| 2 | Rediseño 76/24 con panel ADI, tarjetas de 3/2/1 columnas, 12 pestañas | Imagen de referencia |
| 3 | Índice de salud ponderado (resultado, gravedad, antigüedad, relevancia) con umbrales configurables y prioridad de lo crítico; comprobaciones nuevas solo de módulos que existen: anticipos, notas de crédito, caja, DATAFAST, portal del cliente, Smart Link Center, batería, Privacy Guard, documentos y PDF, integridad de archivos. Google Calendar solo si está configurado | No marcar como operativo lo no configurado |
| 4 | Tipos de diagnóstico (rápido, completo, seguridad, financiero, base de datos, integraciones, rendimiento, personalizado) con progreso real, límite de tiempo y un solo diagnóstico a la vez; niveles de recuperación 1 a 4 con límite de intentos | Sin migraciones, restauraciones ni cambios de credenciales automáticos |
| 5 | Mantenimiento predictivo por tendencias (latencia, errores recurrentes, tareas fallidas, respaldos, certificados) | «Datos insuficientes para análisis predictivo» si falta historial |
| 6 | Release Monitor: versión publicada vs preparada, commit, despliegue, pruebas asociadas | GitHub/Vercel solo con credenciales autorizadas |
| 7 | Security Guardian (sesiones, permisos, accesos sospechosos, endpoints) y Backup Guardian (antigüedad, próxima copia, integridad, última prueba de restauración) | Sin «sin vulnerabilidades» si no hay escáner real |
| 8 | Línea de tiempo con PDF/Excel, agrupación de alertas, programación configurable | Zona America/Guayaquil; tareas en el servidor |

### Plan

Fases en commits separados con pruebas y su informe aquí. Orden: 3 → 4 → 5 → 6 → 7 → 8 (funcional), luego 2 (diseño, con la imagen) y 9–10.
