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

## Fase 3 — Índice de salud y comprobaciones nuevas (02/12/2026)

**Índice de salud** (`autocare.health`): porcentaje ponderado por gravedad (crítica 4, alta 3, media 2, baja 1) y por antigüedad del
resultado (más de 24 h sin verificación completa: el resultado vale la mitad). Niveles con umbrales configurables en Avisos
(por defecto Óptimo ≥ 95, Estable ≥ 80, Requiere atención ≥ 60, Degradado ≥ 40, Crítico por debajo). Reglas que prevalecen:

- Incidencia crítica abierta o error en un servicio crítico → **Crítico**, sea cual sea el porcentaje.
- Incidencia alta abierta → como máximo «Requiere atención».
- Nunca 100 % ni Óptimo con una comprobación crítica con advertencia, sin comprobar o no disponible, ni con resultados antiguos.
- «No disponible» en servicios de gravedad media o baja significa **no configurado**: queda fuera del cálculo y se muestra aparte; no
  cuenta como operativo.
- Sin verificación completa de la versión: «Sin comprobar», sin porcentaje.

**Nueve comprobaciones nuevas** (`autocare_checks.py`, solo lectura; tabla ausente = advertencia «migración pendiente»). En total, 28.

| Código | Servicio | Gravedad | Qué comprueba |
|---|---|---|---|
| advances | Anticipos | alta | Vigentes y anulados; anticipos sin cliente existente |
| credit_notes | Notas de crédito | media | Total igual a sus partidas y no mayor que la factura. Indica que la emisión por AZUR no está habilitada |
| cash | Caja y sesiones | alta | Una sola sesión abierta por caja; sesiones abiertas más de 24 h; en revisión |
| datafast | Comprobantes DATAFAST | media | Lote y referencia repetidos; sin liquidar más de 7 días. Conciliación manual, sin conexión con DATAFAST |
| portal | Portal del cliente y seguimiento | alta | Enlaces vigentes con identificador válido; origen público HTTPS |
| smart_links | Smart Link Center | media | Cada ruta pública se genera y se resuelve a su servicio; los metadatos no incluyen identificadores |
| battery | Diagnóstico de batería | baja | Componente compartido presente; diagnósticos legibles |
| privacy | Privacy Guard | alta | Alertas abiertas (crítica = error); solicitudes de derechos vencidas |
| files | Integridad de archivos | media | Evidencias completas; en diagnósticos manuales o programados recalcula el SHA-256 de las 5 más recientes |

Google Calendar no se agrega: el sistema no tiene esa integración configurada.

## Fase 4 — Tipos de diagnóstico

Completo, Rápido (sin pruebas de red), Seguridad, Financiero, Base de datos, Integraciones, Rendimiento y Personalizado. Se reutiliza el
flujo existente: progreso real paso a paso, un solo diagnóstico a la vez, límite de 10 minutos y de 6 por hora. Solo el completo cuenta
como verificación de la versión; los parciales quedan como recomprobaciones de cada servicio (con quién y cuándo) y en su propio historial.
Ninguno emite comprobantes, cobra, envía mensajes ni modifica datos. **Pendiente:** niveles de recuperación 1 a 4 con límite de intentos
(se conservan las acciones seguras existentes, con vista previa, confirmación y recomprobación).

## Fase 5 — Mantenimiento predictivo

Con el historial guardado (hasta 60 verificaciones): tiempos de respuesta en aumento (mediana reciente > 1,5 × la anterior y ≥ 1 s),
fallos o advertencias en 3 o más de las últimas 10 verificaciones, y verificaciones programadas que faltan. Con menos de 6
verificaciones o menos de 3 días: **«Datos insuficientes para análisis predictivo»**. No se evalúan certificados ni dominios (el sistema no
guarda su vencimiento) y se dice así. Nunca afirma que no habrá fallos.

## Fases 6 y 7 — Guardianes (`autocare_guardians.py`)

- **Backup Guardian:** último respaldo correcto, antigüedad, verificación, tamaño, fallos en 7 días, próxima copia programada (de
  `vercel.json`, en hora de Guayaquil) y última restauración de prueba. Solo se declara **recuperable** con un respaldo verificado y una
  restauración de prueba correcta en los últimos 7 días.
- **Release Monitor:** versión instalada, autorización, cambios preparados sin publicar, compilación (commit, rama, entorno) y última
  comparación con la versión pública. No consulta GitHub ni Vercel (sin credenciales autorizadas); no publica ni retrocede.
- **Security Guardian:** sesiones vigentes, cuentas de administración activas, accesos fallidos, bloqueos y orígenes distintos en 24 h, y
  alertas de privacidad. Indica que no hay escáner de vulnerabilidades: no certifica su ausencia.

Panel: indicador «Índice de salud», pestañas «Predictivo» y «Guardianes», selector del tipo de diagnóstico y umbrales en «Avisos».
Solo administración (como el resto de AutoCare).

## Pendiente

- Fase 8: exportar la línea de tiempo a PDF y Excel, agrupar alertas y programación configurable (hoy existen CSV, avisos y las tareas
  de Vercel).
- Fase 4: niveles de recuperación 1 a 4 con límite de intentos.

## Fase 2 — Diseño según la imagen de referencia (recibida el 02/12/2026)

Columna principal (76 %) y panel lateral **ADI Update Intelligence** (24 %) desde 1280 px; por debajo, el panel pasa debajo.
Tarjeta principal con estado general, «Salud del sistema» con segmentos de 10 % y «Ejecutar diagnóstico»; seis indicadores (una fila
cuando el panel mide 1100 px o más, si no 3 o 2 columnas); cada servicio con su minigráfica de tiempos reales. Panel lateral: anillo de
salud con su nivel, filas de mantenimiento predictivo, seguridad y versiones (abren su pestaña), notas de la última versión y gráfico de
tiempo de respuesta de las últimas 24 h.

**Diferencias con la imagen, a propósito:** la imagen muestra «Sin riesgos en los próximos 7 días» y «Sin vulnerabilidades detectadas»;
el pedido prohíbe esas afirmaciones sin evidencia. Se muestran los datos reales («Datos insuficientes para análisis predictivo»,
«sin escáner de vulnerabilidades»). El porcentaje y los conteos son los reales de la base (en la imagen eran de ejemplo).

Verificado con Chromium en 1440, 1024, 820, 390 y 320 px: sin desbordamiento horizontal, Escape cierra el diálogo, sin errores de
JavaScript; respeta `prefers-reduced-motion`. **No verificado** en Firefox ni Edge.
