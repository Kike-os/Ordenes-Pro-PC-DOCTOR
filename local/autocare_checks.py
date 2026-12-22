"""ADI AutoCare Pro 6.0 · Fase 3: comprobaciones de los módulos que ya existen en Órdenes Pro.

Todas son de solo lectura: consultan y comparan, nunca crean, modifican ni borran datos, no emiten comprobantes, no cobran y no envían
mensajes. Si la tabla de un módulo todavía no existe (migración sin aplicar en producción), el resultado es «Advertencia» con esa causa;
nada que no esté configurado se informa como operativo. No se muestran datos personales, claves ni tokens: solo cantidades y códigos internos.
"""
import base64
import hashlib
import json
import re
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OPEN_HOURS = 24          # una sesión de caja abierta más tiempo requiere revisión
SETTLE_DAYS = 7          # un voucher sin liquidar más días requiere revisión
FILE_SAMPLE = 5          # evidencias cuya huella SHA-256 se recalcula en los diagnósticos profundos


class Missing(Exception):
    pass


def _tables(c, *names):
    found = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN (%s)" % ','.join('?' * len(names)), names)}
    absent = [n for n in names if n not in found]
    if absent:
        raise Missing('Tabla sin aplicar: ' + ', '.join(absent) + ' (migración pendiente; el código la tolera).')


def _plural(n, one, many):
    return '%d %s' % (n, one if n == 1 else many)


def advances(c, now, deep):
    _tables(c, 'advances', 'clients')
    active = c.execute("SELECT COUNT(*),COALESCE(SUM(amount_cents),0) FROM advances WHERE voided_at=''").fetchone()
    voided = c.execute("SELECT COUNT(*) FROM advances WHERE voided_at!=''").fetchone()[0]
    orphans = c.execute("SELECT COUNT(*) FROM advances a WHERE a.client_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM clients cl WHERE cl.id=a.client_id)").fetchone()[0]
    detail = _plural(active[0], 'anticipo vigente', 'anticipos vigentes') + ' · ' + _plural(voided, 'anulado', 'anulados') + ' · importes en centavos exactos'
    if orphans:
        return ('warning', _plural(orphans, 'anticipo sin cliente existente', 'anticipos sin cliente existente') + ' · ' + detail)
    return detail


def credit_notes(c, now, deep):
    _tables(c, 'credit_notes', 'credit_note_items', 'invoices')
    rows = c.execute("SELECT n.id,n.total_cents,i.total_cents invoice_total,(SELECT COALESCE(SUM(t.total_cents),0) FROM credit_note_items t WHERE t.credit_note_id=n.id) items "
                     "FROM credit_notes n JOIN invoices i ON i.id=n.invoice_id WHERE n.status!='descartado'").fetchall()
    mismatched = sum(1 for r in rows if r['items'] != r['total_cents'])
    over = sum(1 for r in rows if r['total_cents'] > r['invoice_total'])
    detail = _plural(len(rows), 'nota vigente', 'notas vigentes') + ' · solo ambiente de pruebas: la emisión por AZUR no está habilitada'
    if over:
        raise RuntimeError(_plural(over, 'nota de crédito supera', 'notas de crédito superan') + ' el total de su factura.')
    if mismatched:
        return ('warning', _plural(mismatched, 'nota cuyo total no coincide', 'notas cuyo total no coincide') + ' con sus partidas · ' + detail)
    return detail


def cash(c, now, deep):
    _tables(c, 'cash_sessions', 'cash_registers')
    open_rows = c.execute("SELECT register_id,opened_at FROM cash_sessions WHERE status IN ('abierta','arqueo')").fetchall()
    per_register = {}
    for r in open_rows:
        per_register[r['register_id']] = per_register.get(r['register_id'], 0) + 1
    if any(n > 1 for n in per_register.values()):
        raise RuntimeError('Hay una caja con más de una sesión abierta a la vez.')
    limit = (now - timedelta(hours=OPEN_HOURS)).isoformat(timespec='seconds')
    long_open = sum(1 for r in open_rows if str(r['opened_at'])[:19] < limit[:19])
    review = c.execute("SELECT COUNT(*) FROM cash_sessions WHERE status='revision'").fetchone()[0]
    detail = _plural(len(open_rows), 'sesión abierta', 'sesiones abiertas') + ' · ' + _plural(review, 'en revisión', 'en revisión')
    if long_open:
        return ('warning', _plural(long_open, 'sesión abierta', 'sesiones abiertas') + ' hace más de %d h · ' % OPEN_HOURS + detail)
    return detail


def datafast(c, now, deep):
    _tables(c, 'card_vouchers')
    live = "status NOT IN ('reversada','rechazada')"
    total = c.execute('SELECT COUNT(*) FROM card_vouchers WHERE ' + live).fetchone()[0]
    if not total:
        return 'Sin comprobantes de tarjeta registrados · conciliación manual (sin conexión con DATAFAST)'
    groups = c.execute('SELECT group_concat(code, \', \') AS codes FROM (SELECT code,acquirer,lot,reference FROM card_vouchers WHERE ' + live
                       + ' ORDER BY id) GROUP BY acquirer,lot,reference HAVING COUNT(*)>1').fetchall()
    dup = len(groups)
    limit = (now - timedelta(days=SETTLE_DAYS)).isoformat(timespec='seconds')
    late = c.execute("SELECT COUNT(*) FROM card_vouchers WHERE status IN ('registrada','autorizada','pendiente_liquidacion') AND paid_at<?", (limit,)).fetchone()[0]
    detail = _plural(total, 'comprobante', 'comprobantes') + ' · conciliación manual (sin conexión con DATAFAST)'
    notes = []
    if dup:
        shown = '; '.join(str(g['codes']) for g in groups[:3]) + ('…' if dup > 3 else '')
        notes.append(_plural(dup, 'lote y referencia repetidos', 'lotes y referencias repetidos') + ' (' + shown + ')')
    if late:
        notes.append(_plural(late, 'sin liquidar', 'sin liquidar') + ' hace más de %d días' % SETTLE_DAYS)
    return ('warning', ' · '.join(notes) + ' · ' + detail) if notes else detail


def portal(c, now, deep):
    _tables(c, 'order_tracking_links')
    import smart_links
    rows = c.execute("SELECT token FROM order_tracking_links WHERE COALESCE(revoked_at,'')=''").fetchall()
    bad = sum(1 for r in rows if not re.fullmatch(smart_links.TRACKING, str(r['token'] or '')))
    clean = smart_links.clean_url()
    detail = _plural(len(rows), 'enlace de seguimiento vigente', 'enlaces de seguimiento vigentes') + ' · dirección pública ' + smart_links.CLEAN_PATH
    if bad:
        raise RuntimeError(_plural(bad, 'enlace vigente con identificador no válido', 'enlaces vigentes con identificador no válido') + '.')
    host = clean.split('//', 1)[-1].split('/', 1)[0].split(':')[0]
    if not clean.startswith('https://') and host not in ('localhost', '127.0.0.1'):
        return ('warning', 'El origen público no usa HTTPS · ' + detail)
    return detail


def smart_link_center(c, now, deep):
    import smart_links
    probe = 'A' * 22
    checked = 0
    for service in smart_links.SERVICES:
        try:
            path = smart_links.path_for(service, probe)
        except ValueError:
            continue  # el servicio usa otro formato de identificador
        if smart_links.resolve(path)[0] != service:
            raise RuntimeError('La ruta pública de «' + service + '» no se resuelve a su servicio.')
        meta = json.dumps(smart_links.metadata(service), ensure_ascii=False)
        if probe in meta:
            raise RuntimeError('Los metadatos públicos de «' + service + '» incluyen el identificador del enlace.')
        checked += 1
    if not checked:
        raise RuntimeError('No se pudo generar ninguna ruta pública.')
    return _plural(checked, 'servicio con ruta pública verificada', 'servicios con ruta pública verificada') + ' · metadatos sin identificadores'


def battery(c, now, deep):
    missing = [name for name in ('battery-widget.js', 'battery-widget.css') if not (ROOT / 'static' / name).is_file()]
    if missing:
        raise RuntimeError('Falta el componente compartido: ' + ', '.join(missing))
    _tables(c, 'order_battery_diagnostics')
    rows = c.execute('SELECT payload FROM order_battery_diagnostics ORDER BY rowid DESC LIMIT 50').fetchall()
    broken = 0
    for r in rows:
        try:
            json.loads(r['payload'] or '{}')
        except ValueError:
            broken += 1
    detail = 'Componente compartido presente · ' + _plural(len(rows), 'diagnóstico reciente revisado', 'diagnósticos recientes revisados')
    return ('warning', _plural(broken, 'diagnóstico ilegible', 'diagnósticos ilegibles') + ' · ' + detail) if broken else detail


def privacy(c, now, deep):
    _tables(c, 'privacy_security_alerts', 'privacy_rights_requests')
    import adi_privacy_guard as pg
    rows = c.execute("SELECT severity,alert_type,status,COUNT(*) n FROM privacy_security_alerts WHERE status IN ('open','acknowledged') GROUP BY severity,alert_type,status").fetchall()
    alerts = {}
    for r in rows:
        alerts[r['severity']] = alerts.get(r['severity'], 0) + r['n']
    overdue = c.execute("SELECT COUNT(*) FROM privacy_rights_requests WHERE status NOT IN ('answered','closed','rejected') AND due_at!='' AND due_at<?",
                        (now.isoformat(timespec='seconds'),)).fetchone()[0]
    # Qué alerta es (tipo, gravedad y estado), sin datos personales: así se sabe qué atender en Privacy Guard → Alertas.
    order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3, 'info': 4}
    kinds = ['%d %s: %s%s' % (r['n'], pg.ALERT_SEVERITY.get(r['severity'], r['severity']).lower(), pg.ALERT_TYPES.get(r['alert_type'], r['alert_type']),
                              ' (en revisión)' if r['status'] == 'acknowledged' else '') for r in sorted(rows, key=lambda r: order.get(r['severity'], 9))]
    detail = (_plural(sum(alerts.values()), 'alerta abierta', 'alertas abiertas') + (' — ' + '; '.join(kinds[:3]) if kinds else '') + ' · '
              + _plural(overdue, 'solicitud de derechos vencida', 'solicitudes de derechos vencidas'))
    if alerts.get('critical'):
        raise RuntimeError(_plural(alerts['critical'], 'alerta crítica de privacidad abierta', 'alertas críticas de privacidad abiertas') + '.')
    if alerts.get('high') or overdue:
        return ('warning', detail)
    return detail


def files(c, now, deep):
    _tables(c, 'order_uploads', 'order_upload_parts')
    rows = c.execute("SELECT u.id,u.parts,u.sha256,(SELECT COUNT(*) FROM order_upload_parts p WHERE p.upload_id=u.id) have FROM order_uploads u "
                     "WHERE u.id IN (SELECT id FROM order_uploads INDEXED BY order_uploads_order WHERE status='usada')").fetchall()  # sin leer miniaturas
    incomplete = sum(1 for r in rows if r['have'] != r['parts'])
    if incomplete:
        raise RuntimeError(_plural(incomplete, 'evidencia con partes faltantes', 'evidencias con partes faltantes') + '.')
    detail = _plural(len(rows), 'evidencia completa', 'evidencias completas')
    if not deep:
        return detail + ' · huella SHA-256 solo en diagnósticos manuales o programados'
    sample = sorted(rows, key=lambda r: r['id'], reverse=True)[:FILE_SAMPLE]
    for r in sample:
        digest = hashlib.sha256()
        for (idx,) in c.execute('SELECT idx FROM order_upload_parts WHERE upload_id=? ORDER BY idx', (r['id'],)).fetchall():
            digest.update(base64.b64decode(c.execute('SELECT data FROM order_upload_parts WHERE upload_id=? AND idx=?', (r['id'], idx)).fetchone()[0]))
        if r['sha256'] and digest.hexdigest() != r['sha256']:
            raise RuntimeError('La huella SHA-256 de una evidencia no coincide con la registrada.')
    return detail + ' · ' + _plural(len(sample), 'huella SHA-256 comprobada', 'huellas SHA-256 comprobadas')


CHECKS = (
    ('advances', 'Anticipos', 'alta', advances),
    ('credit_notes', 'Notas de crédito', 'media', credit_notes),
    ('cash', 'Caja y sesiones', 'alta', cash),
    ('datafast', 'Comprobantes DATAFAST', 'media', datafast),
    ('portal', 'Portal del cliente y seguimiento', 'alta', portal),
    ('smart_links', 'Smart Link Center', 'media', smart_link_center),
    ('battery', 'Diagnóstico de batería', 'baja', battery),
    ('privacy', 'Privacy Guard', 'alta', privacy),
    ('files', 'Integridad de archivos', 'media', files),
)
GUIDE = {
    'advances': ('Hay anticipos con datos inconsistentes o la tabla no está aplicada.', 'Revisar los anticipos indicados en Facturación; no anular ni modificar sin autorización.'),
    'credit_notes': ('Una nota de crédito no cuadra con sus partidas o con su factura.', 'Revisar la nota en Facturación → Notas de crédito; no se emite nada desde el diagnóstico.'),
    'cash': ('Una caja quedó abierta demasiado tiempo o tiene sesiones simultáneas.', 'Revisar Caja y cerrar o revisar la sesión con la persona responsable.'),
    'datafast': ('Hay comprobantes repetidos o sin liquidar.', 'Conciliar los comprobantes en Caja → Tarjetas con el reporte de DATAFAST.'),
    'portal': ('Los enlaces de seguimiento o el origen público no son válidos.', 'Revisar la configuración del dominio público y los enlaces de la orden.'),
    'smart_links': ('Una ruta pública no se genera o sus metadatos incluyen identificadores.', 'Revisar local/smart_links.py en una rama de pruebas.'),
    'battery': ('Falta el componente de batería o hay diagnósticos ilegibles.', 'Revisar el último despliegue y los diagnósticos de batería indicados.'),
    'privacy': ('Hay alertas de privacidad abiertas o solicitudes de derechos vencidas.', 'Abrir Privacy Guard → Alertas, revisar la indicada y marcarla Resuelta o Descartada con una nota; después, Reintentar aquí.'),
    'files': ('Una evidencia está incompleta o su huella no coincide.', 'No borrar nada; revisar la evidencia indicada y conservar un respaldo.'),
}


def bind(c, now, deep=False):
    def wrap(fn):
        def run():
            try:
                return fn(c, now, deep)
            except Missing as missing:
                return ('warning', str(missing))
        return run
    return [(code, name, severity, wrap(fn)) for code, name, severity, fn in CHECKS]
