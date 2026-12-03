# ADI Database Guardian 5.0 · Enterprise Autonomous Migration & Recovery Engine

Versión de Órdenes Pro: **1.23.0**. Módulo principal: `local/migration_engine.py`. Análisis SQL: `local/db_migrations.py`.

## 1. Auditoría previa (lo que ya existía y se conserva)

| Área | Existente | Dónde |
|---|---|---|
| Aplicación desde Sistema | Solo administración, confirmación escrita `APLICAR`, respaldo verificado de menos de 24 h | `db_migrations.apply` |
| Atomicidad | Una transacción por migración (`BEGIN IMMEDIATE … COMMIT`) con su registro en `migrations` | `db_migrations.apply_names` |
| Bloqueo distribuido | Fila única en `system_state` con caducidad de 300 s, válida entre instancias de Vercel | `db_guardian.acquire/release` |
| Verificación posterior | Cada tabla, columna e índice declarado debe existir; libro `migration_ledger` | `db_guardian.migrations` |
| Pérdida de datos | Recuento de filas de todas las tablas antes y después | `db_migrations._counts` |
| Manifiesto | Checksums de las migraciones publicadas; las publicadas no pueden cambiar | `migrations/MANIFEST.json` |
| Integridad | `quick_check`, claves foráneas y tablas críticas (solo lectura) | `db_guardian.integrity` |
| Respaldos | Respaldo diario verificado en Google Drive (02:00) y reintentos (04:00, 07:00) | `gdrive_backup`, `backups` |

**Causa del incidente de la 142 (v1.22.0):** el analizador solo aceptaba triggers `BEFORE UPDATE/DELETE` sin subconsultas. La
protección `BEFORE INSERT` de la 142 la marcó como no aditiva: AutoCare quedó en «Error» y Sistema no la aplicaba. Se corrigió en
v1.22.1 y administración la aplicó desde Sistema el 02/12/2026 (AutoCare: 141 de 141 verificadas). **No se marcó como aplicada a mano.**
Con el analizador nuevo, la 142 original se clasifica como riesgo bajo con 3 protecciones.

## 2. Componentes (versionado centralizado en `migration_engine.COMPONENTS`)

| Componente | Versión | Función |
|---|---|---|
| ADI Auto Migration | 5.0 | Detección, cola y aplicación autónoma en las tareas programadas |
| ADI SQL Intelligence | 3.0 | Riesgo por sentencia: bajo, medio, alto o crítico |
| ADI Backup Guardian | 4.0 | Respaldo correcto y verificado de las últimas 24 h antes de aplicar |
| ADI Auto Recovery | 3.0 | Transacción por migración, cola detenida ante fallos, 3 reintentos como máximo, recuperación supervisada |
| ADI Schema Guardian | 3.0 | Estructura declarada frente a la real; duplicadas y modificadas |
| ADI Financial Guardian | 2.0 | Conteos y sumas de 16 tablas financieras idénticos antes y después |
| ADI Integrity Engine | 4.0 | `quick_check`, claves foráneas y tablas críticas tras aplicar |
| ADI Migration Sandbox | 3.0 | Simulación en una base aislada en memoria, solo con la estructura (sin datos de clientes) |
| ADI Release Sync | 3.0 | Solo migraciones del manifiesto publicado, con su checksum |
| ADI Audit Intelligence | 3.0 | Historial de ejecuciones, cambios de modo con motivo y auditoría |

## 3. Clasificación de riesgo (SQL Intelligence 3.0)

| Riesgo | Ejemplos | Qué hace el motor |
|---|---|---|
| **Bajo** | `CREATE TABLE/INDEX/VIEW IF NOT EXISTS`; datos iniciales en una tabla nueva; triggers que solo **rechazan** (`SELECT RAISE(ABORT|FAIL,'…')`) en una tabla creada por la misma migración, con condición de solo lectura | Se aplica sola en modo automático |
| **Medio** | `ALTER TABLE … ADD COLUMN`; triggers sobre tablas existentes; `UPDATE … WHERE` o `INSERT` en tablas no financieras; `CREATE` sin `IF NOT EXISTS` | Requiere aprobación escrita (`APLICAR <archivo>`) |
| **Alto** | Escrituras en tablas financieras; triggers que escriben datos; `DROP INDEX/VIEW/TRIGGER`; `INSERT OR REPLACE` | Requiere aprobación escrita |
| **Crítico** | `DROP TABLE`, `DELETE`, `UPDATE` sin `WHERE`, `RENAME`, `DROP COLUMN`, `PRAGMA`, `ATTACH`, `VACUUM`, sentencias no analizables | Nunca desde la aplicación: procedimiento manual con respaldo |

Un `CREATE TRIGGER` ya **no** es inseguro por sí mismo: se evalúa su acción, su momento, su tabla y su condición.

## 4. Flujo de una ejecución

1. Recuperación: una ejecución «en curso» de más de 10 minutos se marca interrumpida (ninguna migración queda a medias).
2. Cola en orden; se detiene en la primera que no pueda aplicarse (dependencias).
3. Release Sync y Schema Guardian: manifiesto y checksums; sin duplicadas, modificadas ni estructura incoherente.
4. Backup Guardian: respaldo correcto y verificado de menos de 24 h.
5. Migration Sandbox: simulación de todas las migraciones del lote sobre la estructura actual en memoria.
6. Aplicación con el núcleo único (bloqueo distribuido, transacción por migración, verificación y libro).
7. Integrity Engine y Financial Guardian; recuento de filas.
8. Resultado en el historial; incidencia `MIG-AUTO` o `MIG-FIN` y aviso al administrador si algo falla.

Ante un fallo: la transacción se revierte entera, la cola se detiene, el error queda registrado, el respaldo se conserva y se reintenta
como máximo 3 veces; después, administración revisa el error y habilita un nuevo intento. **Nunca se restaura una copia completa
automáticamente** (se perderían operaciones posteriores).

## 5. Cuándo se ejecuta sola

Vercel no ejecuta nada en la base al desplegar y el repositorio no tiene integración continua. El motor se integra en las tareas
programadas que ya existen (no se agregan tareas por hora para no arriesgar el despliegue según el plan de Vercel):

- **02:00** (hora de Ecuador): justo después del respaldo diario verificado. Reintentos del respaldo a las 04:00 y 07:00.
- **01:00 y 17:00**: verificaciones de estabilidad.

Si no hay pendientes, cuesta una consulta. Nunca se ejecuta desde solicitudes HTTP comunes ni en paralelo. Tras publicar una versión con
migraciones, administración puede pulsar «Ejecutar ahora» para no esperar la siguiente tarea programada.

## 6. Modos (solo administración, con motivo y auditoría)

- **Automático inteligente** (predeterminado): aplica las de riesgo bajo que superan todas las validaciones.
- **Supervisado**: las tareas programadas solo detectan y avisan; administración aplica con «Ejecutar ahora» o «Aprobar…».
- **Mantenimiento**: suspende nuevas ejecuciones (una transacción en curso termina normalmente).

## 7. Panel y rutas

Panel: **Sistema → Migraciones de la base de datos** (indicadores, barra de progreso, cola con riesgo, historial con pasos, centro de
recuperación, componentes, informe técnico descargable y configuración del modo).

| Ruta | Uso |
|---|---|
| `GET /api/system/migrations/engine` | Estado completo del motor |
| `GET /api/system/migrations/report.txt` | Informe técnico (sin datos de clientes, credenciales ni tokens) |
| `POST /api/system/migrations/run` | Ejecutar ahora (`confirm=APLICAR`) |
| `POST /api/system/migrations/approve` | Aprobar una migración de riesgo medio/alto (`confirm=APLICAR <archivo>`) |
| `POST /api/system/migrations/mode` | Cambiar el modo (con motivo) |
| `POST /api/system/migrations/retry` | Habilitar un nuevo intento tras revisar un fallo |

Se conserva `POST /api/system/migrations/apply` (compatibilidad con la versión anterior del panel).

## 8. Pruebas

`tests/test_migration_engine.py` (11): aplicación autónoma con respaldo, simulación y verificación; idempotencia y contador; sin
respaldo o respaldo antiguo; modos y auditoría; permisos; trigger de validación; checksum alterado y migración fuera del manifiesto;
riesgo medio con aprobación escrita y crítico bloqueado; fallo en simulación sin tocar la base y límite de reintentos; fallo al aplicar con
reversión y cola detenida; ejecuciones simultáneas e interrupción; Financial Guardian; informe sin secretos.
`tests/test_db_migrations.py` actualizado según la nueva regla de triggers (los casos inseguros siguen rechazados).

## 9. Riesgos pendientes

- La simulación usa solo la estructura (no copia datos por privacidad): un `UNIQUE` nuevo sobre datos duplicados se detecta al aplicar,
  donde la transacción se revierte entera.
- La aplicación automática ocurre en las tareas programadas (hasta 5 veces al día), no en el instante del despliegue.
- La plataforma de Turso no siempre permite `quick_check`/claves foráneas: se informa «No disponible», nunca «correcto» sin evidencia.
