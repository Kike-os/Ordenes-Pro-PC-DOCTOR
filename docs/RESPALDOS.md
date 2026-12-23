# Base de datos central y respaldos

## Dónde están los datos

- **Producción** (`ordenes-pro.ecuadorpcdoctor.com`, Vercel): base **libSQL/Turso** en la nube (`TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN` como variables de Vercel, fuera de Git). Es persistente e independiente del código: los despliegues no la tocan. Todas las computadoras que entran a producción leen y escriben la misma base.
- **Servicio local** (`127.0.0.1:8010`): archivo SQLite `local/var/ordenes.sqlite3` de ese equipo. **No es la base central**: lo que se registre ahí no llega a la nube. La aplicación lo avisa a administración y el formulario de clientes indica «Guardado en la base local de este equipo» en lugar de «Guardado en la nube».

Las migraciones solo añaden estructura (`local/migrations/`), se aplican con respaldo previo y nunca recrean tablas con datos.

## Respaldo diario de la base central

`maintenance/backup-cloud.py` copia esquema y datos a un archivo SQLite nuevo en `~/Respaldos-OrdenesPro/` (fuera del proyecto, permisos 600), comprueba integridad, compara el número de filas de cada tabla con el origen, calcula el SHA-256, conserva las últimas 30 copias y anota el resultado en `respaldos.log` y en la propia base (`system_state.cloud_backup`). Si pasan más de 48 horas sin un respaldo correcto, la aplicación muestra un aviso a administración.

```bash
vercel env run -e production -- python maintenance/backup-cloud.py        # respaldo manual
python maintenance/backup-cloud.py --verify ~/Respaldos-OrdenesPro/<archivo>   # restauración de prueba aislada
systemctl --user list-timers ordenes-pro-respaldo.timer                   # programación diaria (03:00, hora de Ecuador)
```

La programación usa `maintenance/ordenes-pro-respaldo.service` y `.timer` (systemd de usuario).

## Restauración

1. Verificar la copia con `--verify` (integridad, claves foráneas y recuentos).
2. Para consultarla sin tocar producción: copiarla a `local/var/ordenes.sqlite3` en un equipo de pruebas y arrancar el servicio local sin variables `TURSO_*`.
3. Restaurar sobre la base central es una operación manual y excepcional: debe decidirla administración y hacerse con un respaldo nuevo previo.

## Pendiente

- Las copias quedan en este equipo: falta una segunda ubicación externa (otro disco o almacenamiento en la nube) y cifrado con una clave que administre PC-DOCTOR.
- El servicio local sigue usando su propia base. Para trabajar siempre sobre la central hay que usar producción o configurar `TURSO_*` en el servicio local (decisión administrativa).

## Backup Center Premium 5.0

### Estado de protección (calculado en el servidor)

`local/backup_health.py` evalúa cada destino por separado con los datos reales de las ejecuciones. Nunca muestra porcentajes inventados.

| Estado | Cuándo |
|---|---|
| Protegido (verde) | Google Drive y la copia local están vigentes y verificados, y hay una restauración de prueba correcta en los últimos 8 días |
| Atención requerida (amarillo) | Un respaldo atrasado (Drive más de 30 h, o copia local más de 30 h), un intento fallido o incompleto, o una restauración de prueba vencida |
| Protección parcial (naranja) | Un destino requerido falla: la copia local tiene más de 3 días o no existe, Drive tiene más de 72 h, o la conexión venció |
| Crítico (rojo) | Ningún destino tiene un respaldo de las últimas 72 h |
| Sin verificar (gris) | No hay datos ni conexión |

Antes, el estado «Protegido» se calculaba solo con Google Drive y `alerts()` no vigilaba la copia local. Por eso el panel seguía en verde con la copia local del 21/11 (32 días sin actualizarse). Ahora:

- esa situación se muestra como **Protección parcial**;
- se genera la alerta «Copia local de la oficina desactualizada».

### Copia local de la oficina: diagnóstico

La copia local la hace el equipo de la oficina a las 03:00 (`ordenes-pro-respaldo.timer`). El servidor no puede entrar a ese equipo.

**Causa probable del atraso:** la unidad anterior ejecutaba una ruta fija `…/mise/installs/node/26.10.0/bin/vercel`. Si Node se actualiza, esa ruta deja de existir y la copia falla sin avisar al panel. Otras causas posibles:

- la sesión de Vercel venció;
- el equipo estuvo apagado o sin sesión iniciada (sin *linger*).

**Cambios:**
- `maintenance/respaldo-oficina.sh` busca la CLI de Vercel disponible y anota cada fallo en `respaldos.log`.
- `backup-cloud.py` informa el error a la base central (`office_backup_error`), y el panel lo muestra.

Comandos en el equipo de la oficina:

```bash
systemctl --user status ordenes-pro-respaldo.timer
journalctl --user -u ordenes-pro-respaldo.service -n 50 --no-pager
tail -n 20 ~/Respaldos-OrdenesPro/respaldos.log
loginctl show-user "$USER" -p Linger
# instalar la unidad nueva tras actualizar el proyecto:
cp maintenance/ordenes-pro-respaldo.* ~/.config/systemd/user/ && systemctl --user daemon-reload
systemctl --user enable --now ordenes-pro-respaldo.timer
systemctl --user start ordenes-pro-respaldo.service   # prueba inmediata
```

No se borró, sobrescribió ni movió ningún respaldo. La política de conservación (30/12/12) y las tareas programadas no cambian.

### Interfaz

Cambios en la pantalla:
- **Encabezado compacto:** Actualizar, Respaldar ahora, Historial, Configuración y Más opciones. Más opciones contiene Verificar conexión, Crear carpeta, Verificar integridad, Restauración de prueba y el CSV.
- **Panel inteligente:** estado, incidencias y 5 etapas (Generado, Cifrado, Transferido, Integridad verificada y Restauración comprobada). Cada etapa se marca solo con un dato real.
- **Tarjetas:** cinco tarjetas uniformes con «Ver detalles».
- **Supervisión:** cuenta regresiva hasta el próximo respaldo.
- **Historial:** filtros, búsqueda y páginas de 10.

Corrección visual: el icono de «Actualizar» medía 70 px porque usaba un tamaño no admitido (15), sin `data-size`. Ahora los iconos del módulo miden 16–20 px. Los estilos están acotados a `.bk`.

**Reversión:** volver a la versión anterior restaura la pantalla y la evaluación previas. No hay migraciones.
