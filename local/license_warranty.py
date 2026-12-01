"""License Recovery Center 2.0: política de garantía, garantía por licencia y casos.

La garantía dura lo mismo que la licencia, hasta los meses de la política: cuenta desde la activación (o desde la entrega mientras no se active) y
termina, a más tardar, con el vencimiento. Un caso aprobado reemplaza la licencia con el flujo atómico existente: no crea ventas, pagos ni cobros. La
licencia de reemplazo hereda la garantía de la original (no se reinicia). Sin política publicada o sin la migración 139 nada cambia."""
import re
from datetime import date

import licenses
from licenses import LicenseError, stamp

MONTHS = 12
KINDS = {'clave_invalida': 'Clave inválida o rechazada', 'activacion': 'No se puede activar', 'revocada': 'Revocada por el fabricante',
         'producto_equivocado': 'Producto o edición distinta a la entregada', 'otro': 'Otro'}
STATUS = {'abierto': 'Abierto', 'aprobado': 'Aprobado', 'rechazado': 'Rechazado'}
# Propuesta: solo rige cuando administración la publica.
DRAFT = {
    'months': MONTHS,
    'coverage': ('Garantía de 1 año, igual a la duración de la licencia: desde su activación y hasta su vencimiento. Cubre la sustitución de la licencia por otra del mismo producto cuando: la clave es inválida o fue rechazada por el '
                 'fabricante; no puede activarse por una causa ajena al cliente; el fabricante la revoca sin responsabilidad del cliente; o se entregó un producto o '
                 'edición distinta. La licencia de reemplazo conserva la garantía de la original.'),
    'exclusions': ('No cubre: exceder los dispositivos autorizados; compartir, revender o publicar la clave; uso contrario a las condiciones del fabricante; cambios o '
                   'fallas del equipo, virus o reinstalaciones que no invaliden la licencia; ni el vencimiento normal de una suscripción. La garantía no extiende la '
                   'vigencia de la licencia.'),
}


def ready(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='license_warranty_cases'").fetchone())


def _need(c):
    if not ready(c):
        raise LicenseError('Aplica la migración 139 en Sistema para usar las garantías.', 503)


def policy(c):
    row = c.execute('SELECT p.*,u.name published_name FROM license_warranty_policies p JOIN users u ON u.id=p.published_by ORDER BY p.id DESC LIMIT 1').fetchone() if ready(c) else None
    return dict(row) if row else None


def _text(data, key, low, high, label):
    value = re.sub(r'[ \t]+', ' ', str(data.get(key, '') or '')).strip()
    if not low <= len(value) <= high or '\x00' in value:
        raise LicenseError('Indica %s (%d a %d caracteres).' % (label, low, high), fields={key: 'Obligatorio.'})
    return value


def publish(c, data, user, now):
    """Publica la política (decisión administrativa expresa). Rige para las entregas posteriores."""
    _need(c)
    if user['role'] != 'administrador':
        raise LicenseError('Solo administración publica la política de garantía.', 403)
    if data.get('confirm') is not True:
        raise LicenseError('Confirma expresamente la publicación de la garantía.', fields={'confirm': 'Obligatorio.'})
    raw = str(data.get('months', ''))
    if not re.fullmatch(r'[0-9]{1,2}', raw) or not 1 <= int(raw) <= 60:
        raise LicenseError('La garantía admite de 1 a 60 meses.', fields={'months': 'No válido.'})
    values = (int(raw), _text(data, 'coverage', 30, 2000, 'qué cubre'), _text(data, 'exclusions', 30, 2000, 'qué no cubre'))
    covers = 1 if data.get('covers_delivered') is True else 0
    current = policy(c)
    if current and (current['months'], current['coverage'], current['exclusions'], current['covers_delivered']) == (*values, covers):
        return dict(current, duplicate=True, covered=0)
    c.execute('INSERT INTO license_warranty_policies(months,coverage,exclusions,covers_delivered,published_by,published_at) VALUES (?,?,?,?,?,?)', (*values, covers, user['id'], stamp(now)))
    active, covered = policy(c), 0
    if covers:
        # Decisión expresa de administración: las ya entregadas quedan cubiertas desde su fecha real de entrega (sin fecha registrada, no).
        rows = c.execute("SELECT id,product_id,delivered_at FROM license_units u WHERE status='entregada' AND delivered_at!='' "
                         'AND NOT EXISTS (SELECT 1 FROM license_warranties w WHERE w.unit_id=u.id) ORDER BY id').fetchall()
        for row in rows:
            start = date.fromisoformat(row['delivered_at'][:10])
            c.execute('INSERT INTO license_warranties(unit_id,policy_id,origin_unit_id,starts_on,ends_on,created_at) VALUES (?,?,?,?,?,?)',
                      (row['id'], active['id'], row['id'], start.isoformat(), licenses.add_months(start, active['months']).isoformat(), stamp(now)))
            licenses.event(c, 'garantia_registrada', now, 'Garantía registrada por decisión de administración, desde su entrega del %s.' % start.strftime('%d/%m/%Y'), row['id'], row['product_id'], user=user)
            covered += 1
    return dict(active, covered=covered)


def grant(c, unit_id, now):
    """Registra la garantía al entregar, si hay una política publicada. Nunca se crea hacia atrás."""
    active = policy(c)
    if not active or c.execute('SELECT 1 FROM license_warranties WHERE unit_id=?', (unit_id,)).fetchone():
        return
    start = now.date()
    c.execute('INSERT INTO license_warranties(unit_id,policy_id,origin_unit_id,starts_on,ends_on,created_at) VALUES (?,?,?,?,?,?)',
              (unit_id, active['id'], unit_id, start.isoformat(), licenses.add_months(start, active['months']).isoformat(), stamp(now)))


def inherit(c, old_id, new_id, now):
    if not ready(c):
        return
    old = c.execute('SELECT * FROM license_warranties WHERE unit_id=?', (old_id,)).fetchone()
    if old:
        c.execute('INSERT INTO license_warranties(unit_id,policy_id,origin_unit_id,starts_on,ends_on,created_at) VALUES (?,?,?,?,?,?)',
                  (new_id, old['policy_id'], old['origin_unit_id'], old['starts_on'], old['ends_on'], stamp(now)))


def of_unit(c, unit, now):
    """Garantía con su fin efectivo: igual a la duración de la licencia, hasta los meses de la política. Cuenta desde la primera activación
    (de la original o de sus reemplazos); sin activar, desde la entrega. Nunca supera el vencimiento de la propia licencia."""
    if not ready(c):
        return None
    row = c.execute('SELECT w.*,p.coverage,p.exclusions,p.months,u.code origin_code FROM license_warranties w JOIN license_warranty_policies p ON p.id=w.policy_id '
                    'JOIN license_units u ON u.id=w.origin_unit_id WHERE w.unit_id=?', (unit['id'],)).fetchone()
    if not row:
        return None
    data = dict(row)
    expires = (unit['expires_at'] or '')[:10]
    first = c.execute("SELECT MIN(u.activated_at) FROM license_warranties w JOIN license_units u ON u.id=w.unit_id WHERE w.origin_unit_id=? AND u.activated_at!=''", (data['origin_unit_id'],)).fetchone()[0]
    data['basis'] = 'activacion' if first else 'entrega'
    if first:
        data['ends_on'] = licenses.add_months(date.fromisoformat(first[:10]), data['months']).isoformat()
    data['effective_end'] = min(data['ends_on'], expires) if expires else data['ends_on']
    today = now.date().isoformat()
    data['active'] = unit['status'] == 'entregada' and data['starts_on'] <= today <= data['effective_end']
    data['days_left'] = max(0, (date.fromisoformat(data['effective_end']) - now.date()).days) if data['active'] else 0
    return data


def cases(c, unit_id=None, status=''):
    if not ready(c):
        return []
    where, args = ['1=1'], []
    if unit_id is not None:
        where.append('x.unit_id=?')
        args.append(unit_id)
    if status:
        where.append('x.status=?')
        args.append(status)
    rows = c.execute("SELECT x.*,u.code unit_code,COALESCE(r.code,'') replacement_code,a.name opened_name,COALESCE(d.name,'') decided_name,i.name product,COALESCE(cl.name,'') client "
                     'FROM license_warranty_cases x JOIN license_units u ON u.id=x.unit_id JOIN catalog_items i ON i.id=u.product_id LEFT JOIN clients cl ON cl.id=u.client_id '
                     'LEFT JOIN license_units r ON r.id=x.replacement_unit_id JOIN users a ON a.id=x.opened_by LEFT JOIN users d ON d.id=x.decided_by '
                     'WHERE ' + ' AND '.join(where) + ' ORDER BY x.id DESC LIMIT 200', args)
    return [dict(row, kind_label=KINDS[row['kind']], status_label=STATUS[row['status']]) for row in rows]


def open_case(c, unit_id, data, user, now):
    _need(c)
    unit = licenses.unit_row(c, unit_id)
    warranty = of_unit(c, unit, now)
    if not warranty:
        raise LicenseError('Esta licencia no tiene garantía registrada.', 409)
    if not warranty['active']:
        raise LicenseError('La garantía de esta licencia no está vigente.', 409)
    kind = str(data.get('kind', ''))
    if kind not in KINDS:
        raise LicenseError('Elige el motivo del caso.', fields={'kind': 'No válido.'})
    detail = _text(data, 'detail', 10, 1000, 'qué ocurrió')
    import adi_privacy_guard
    detail = adi_privacy_guard.minimize_text(detail)
    opened = c.execute("SELECT * FROM license_warranty_cases WHERE unit_id=? AND status='abierto'", (unit_id,)).fetchone()
    if opened:
        if (opened['kind'], opened['detail']) == (kind, detail):
            return {'ok': True, 'duplicate': True, 'code': opened['code']}
        raise LicenseError('Esta licencia ya tiene un caso de garantía abierto (%s).' % opened['code'], 409)
    prefix = 'GAR-%s-' % now.strftime('%Y')
    last = c.execute('SELECT MAX(CAST(substr(code,?) AS INTEGER)) FROM license_warranty_cases WHERE code LIKE ?', (len(prefix) + 1, prefix + '%')).fetchone()[0] or 0
    code = prefix + '%04d' % (last + 1)
    c.execute('INSERT INTO license_warranty_cases(code,unit_id,kind,detail,opened_by,opened_at) VALUES (?,?,?,?,?,?)', (code, unit_id, kind, detail, user['id'], stamp(now)))
    licenses.event(c, 'garantia_abierta', now, 'Caso de garantía %s (%s): %s' % (code, KINDS[kind], detail[:300]), unit_id, unit['product_id'], order=unit['order_id'], client=unit['client_id'], user=user)
    return {'ok': True, 'code': code}


def decide(c, unit_id, data, user, now):
    """Aprueba (con reemplazo en la misma operación) o rechaza. Sin ventas, pagos ni cobros."""
    _need(c)
    raw, decision = str(data.get('case', '') or ''), str(data.get('decision', ''))
    row = c.execute('SELECT * FROM license_warranty_cases WHERE id=? AND unit_id=?', (int(raw), unit_id)).fetchone() if re.fullmatch(r'[0-9]{1,9}', raw) else None
    if not row:
        raise LicenseError('Caso de garantía no disponible.', 404)
    if decision not in ('aprobado', 'rechazado'):
        raise LicenseError('Selecciona aprobar o rechazar.')
    if row['status'] != 'abierto':
        if row['status'] == decision:
            return {'ok': True, 'duplicate': True, 'code': row['code']}
        raise LicenseError('El caso ya fue decidido.', 409)
    note = _text(data, 'note', 10, 500, 'el motivo de la decisión')
    unit = licenses.unit_row(c, unit_id)
    new_code, replacement = '', None
    if decision == 'aprobado':
        import license_control
        result = license_control.replace_unit(c, unit_id, {'reason': 'Garantía %s: %s' % (row['code'], note[:400])}, user, now)
        replacement, new_code = result['new_unit_id'], result['new_code']
    c.execute("UPDATE license_warranty_cases SET status=?,decision_note=?,replacement_unit_id=?,decided_by=?,decided_at=? WHERE id=? AND status='abierto'",
              (decision, note, replacement, user['id'], stamp(now), row['id']))
    licenses.event(c, 'garantia_' + decision, now, 'Caso %s %s. %s%s' % (row['code'], decision, note[:300], ' Reemplazo: ' + new_code + ', sin costo.' if new_code else ''),
                   unit_id, unit['product_id'], order=unit['order_id'], client=unit['client_id'], user=user)
    return {'ok': True, 'code': row['code'], 'new_unit_id': replacement, 'new_code': new_code}


def dossier(c, unit, now):
    return {'ready': ready(c), 'policy': policy(c), 'draft': DRAFT, 'kinds': KINDS, 'warranty': of_unit(c, unit, now), 'cases': cases(c, unit['id'])}
