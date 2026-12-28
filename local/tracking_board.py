"""Seguimiento de Órdenes: una tarjeta por orden con su último movimiento, contadores reales y etapas con evidencia.

No crea ni modifica nada: lee las órdenes y su historial (inmutable). Las etapas solo se marcan como completadas cuando
el historial registra un estado de esa etapa; si falta la evidencia, la etapa queda «sin registro», no completada."""
import re
from datetime import date

import equipment
from reception import DEVICE_TYPES, reception_now

PAGE = 8
# Etapas del flujo real y estados configurados que pertenecen a cada una.
STAGES = (('Recibido', ('pendiente',)), ('En proceso', ('diagnostico', 'reparacion', 'esperando_cliente', 'presupuesto', 'esperando_repuesto', 'revision_recurrente', 'pruebas')), ('Listo', ('listo', 'espera_entrega')), ('Entregado', ('entregado',)))
# Contadores superiores, calculados con los estados configurados (1.5.257: diagnóstico, pruebas y espera de repuesto incluidos).
COUNTERS = (('pending', 'En espera', ('pendiente',)), ('process', 'En proceso', ('diagnostico', 'reparacion', 'revision_recurrente', 'pruebas')),
            ('waiting', 'En espera de cliente o repuesto', ('esperando_cliente', 'presupuesto', 'esperando_repuesto')),
            ('ready', 'Listas para entregar', ('listo', 'espera_entrega')), ('done', 'Entregadas', ('entregado',)))


# Fases del seguimiento: «Entregado» es el único estado final. Activas = todo lo demás (también lo reabierto por garantía o
# revisión). Es solo una vista: filtrar nunca cambia el estado de una orden. «Entregado» no es «pagado»: el saldo se sigue cobrando.
PHASES = {'activas': "o.status!='entregado'", 'entregadas': "o.status='entregado'", 'listas': "o.status IN ('listo','espera_entrega')", 'hoy': "o.status='entregado'", 'todas': '1=1'}
OWED = '(' + equipment.BUDGET + '-' + equipment.PAID + ')>0'
# Seguimiento 8.0: cinco etapas técnicas (sin datos financieros). El avance sale del estado real y del historial; nunca de un porcentaje.
STEPS = (('recepcion', 'Recepción', ('pendiente',)), ('diagnostico', 'Diagnóstico', ('diagnostico', 'presupuesto', 'esperando_cliente')),
         ('reparacion', 'Reparación', ('reparacion', 'esperando_repuesto', 'revision_recurrente')), ('pruebas', 'Pruebas y calidad', ('pruebas',)),
         ('listo', 'Listo para entregar', ('listo', 'espera_entrega')))
# Color de la etapa vigente: esperar un repuesto (naranja) y una falla recurrente (incidencia, rojo) se distinguen de la reparación.
TONES = {'esperando_repuesto': 'repuesto', 'revision_recurrente': 'incidencia', 'entregado': 'entregado'}


# Prioridad del seguimiento diario (solo ordena; no cambia nada): primero lo urgente y de prioridad alta; después, con el
# mismo criterio del Centro de Seguimiento Técnico, lo que espera aprobación o respuesta, lo que está en proceso y lo listo
# para entregar; luego lo recién recibido y, al final, lo entregado. Dentro de cada grupo, el movimiento más reciente primero.
PRIORITY_ORDER = (" ORDER BY CASE o.priority WHEN 'urgente' THEN 0 WHEN 'alta' THEN 1 ELSE 2 END,"
                  " CASE o.status WHEN 'presupuesto' THEN 0 WHEN 'esperando_cliente' THEN 0 WHEN 'esperando_repuesto' THEN 1 WHEN 'reparacion' THEN 1 WHEN 'revision_recurrente' THEN 1 WHEN 'diagnostico' THEN 1 WHEN 'pruebas' THEN 1"
                  " WHEN 'listo' THEN 2 WHEN 'espera_entrega' THEN 2 WHEN 'pendiente' THEN 3 ELSE 4 END, COALESCE(h.id,0) DESC, o.id DESC")


class TrackingError(ValueError):
    pass


def parse(query):
    arg = lambda name: (query.get(name, [''])[0] or '').strip()
    filters = {'q': arg('q')[:80], 'status': arg('status'), 'technician': arg('technician'), 'from': arg('from'), 'to': arg('to'), 'sort': arg('sort') or 'reciente',
               'phase': arg('phase') or 'todas', 'balance': arg('balance') == '1'}
    if filters['phase'] not in PHASES:
        raise TrackingError('Vista inválida.')
    if filters['sort'] not in ('reciente', 'antiguo', 'prioridad'):
        raise TrackingError('Orden inválido.')
    try:
        filters['page'] = max(1, min(500, int(arg('page') or '1')))
        # Tamaño de página: el carrusel del inicio pide bloques pequeños; nunca se entregan más de 50 filas por consulta.
        filters['size'] = int(arg('size') or PAGE)
        if not 3 <= filters['size'] <= 50:
            raise ValueError()
    except ValueError:
        raise TrackingError('Página inválida.')
    for key in ('from', 'to'):
        if filters[key]:
            try:
                date.fromisoformat(filters[key])
            except ValueError:
                raise TrackingError('Fecha inválida.')
    if filters['from'] and filters['to'] and filters['from'] > filters['to']:
        raise TrackingError('La fecha inicial no puede ser posterior a la final.')
    if filters['technician'] and filters['technician'] != 'none' and not filters['technician'].isdigit():
        raise TrackingError('Técnico inválido.')
    return filters


QUOTE_LABELS = {'borrador': 'Presupuesto en borrador', 'enviado': 'Presupuesto esperando aprobación', 'modificacion': 'Revisión del presupuesto solicitada',
                'aprobado': 'Presupuesto aprobado', 'parcial': 'Presupuesto aprobado parcialmente', 'rechazado': 'Presupuesto rechazado'}


def build(c, filters):
    statuses = {row['code']: row['label'] for row in c.execute('SELECT code,label FROM statuses')}
    if filters['status'] and filters['status'] not in statuses:
        raise TrackingError('Estado inválido.')
    totals = {row['status']: row['total'] for row in c.execute('SELECT status,COUNT(*) total FROM orders GROUP BY status')}
    counters = [{'key': key, 'label': label, 'total': sum(totals.get(code, 0) for code in codes), 'status': codes[0] if len(codes) == 1 else ''} for key, label, codes in COUNTERS]
    where, args = [PHASES[filters.get('phase', 'todas')]], []
    if filters.get('balance'):
        where.append(OWED)
    if filters.get('phase') == 'hoy':  # entregadas hoy (fecha del taller, Ecuador)
        where.append("substr(COALESCE(o.delivered_at,''),1,10)=?")
        args.append(reception_now().date().isoformat())
    if filters['q']:
        # Orden, cliente, teléfono (con o sin espacios ni guiones), marca, modelo, serie, estado y tipo de equipo.
        where.append("(instr(lower(COALESCE(o.code,'')||' '||cl.name||' '||COALESCE(cl.phone,'')||' '||COALESCE(d.brand,'')||' '||COALESCE(d.model,'')||' '||COALESCE(d.serial,'')||' '||COALESCE(d.code,'')||' '||s.label||' '||COALESCE(NULLIF(d.kind,''),d.category,'')),lower(?))>0"
                     " OR (length(?)>=6 AND instr(replace(replace(replace(COALESCE(cl.phone,''),' ',''),'-',''),'+',''),?)>0))")
        import phones  # 1.5.251: «099 123 4567» y «+593 99…» encuentran el mismo número (formato antiguo o E.164)
        digits = phones.as_query(filters['q']) or re.sub(r'\D', '', filters['q'])
        args.extend([filters['q'], digits, digits or '-'])
    if filters['status']:
        where.append('o.status=?')
        args.append(filters['status'])
    if filters['technician'] == 'none':
        where.append('o.assigned_to IS NULL')
    elif filters['technician']:
        where.append('o.assigned_to=?')
        args.append(int(filters['technician']))
    # El filtro de fecha se aplica al último movimiento registrado de cada orden.
    if filters['from']:
        where.append("substr(COALESCE(h.occurred_at,o.received_at,''),1,10)>=?")
        args.append(filters['from'])
    if filters['to']:
        where.append("substr(COALESCE(h.occurred_at,o.received_at,''),1,10)<=?")
        args.append(filters['to'])
    source = ("FROM orders o JOIN statuses s ON s.code=o.status JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id "
              "LEFT JOIN users u ON u.id=o.assigned_to LEFT JOIN order_history h ON h.id=(SELECT MAX(x.id) FROM order_history x WHERE x.order_id=o.id) "
              "LEFT JOIN users a ON a.id=h.actor_id WHERE " + ' AND '.join(where))
    total = c.execute('SELECT COUNT(*) ' + source, args).fetchone()[0]
    size = filters.get('size', PAGE)
    pages = max(1, (total + size - 1) // size)
    page = min(filters['page'], pages)
    rows = [dict(row) for row in c.execute(
        "SELECT o.id,o.group_id,o.unit_no,COALESCE(o.code,'OP-'||printf('%05d',o.id)) code,o.status status_code,s.label status,o.priority,o.received_at,o.created_at,COALESCE(o.estimated_delivery,'') estimated_delivery,COALESCE(o.delivered_at,'') delivered_at,cl.name client,COALESCE(cl.phone,'') phone,COALESCE(d.serial,'') serial,COALESCE(d.code,'') device_code,"
        "COALESCE(NULLIF(d.kind,''),d.category) type,d.brand,d.model,COALESCE(u.name,'') responsible,h.id event_id,h.event,h.comment,h.occurred_at,h.status_label,COALESCE(a.name,'') actor,"
        "(SELECT p.status_label FROM order_history p WHERE p.order_id=o.id AND p.id<h.id AND p.status_label!='' ORDER BY p.id DESC LIMIT 1) previous_label,"
        "(SELECT COUNT(*) FROM order_history x WHERE x.order_id=o.id) events,(SELECT COUNT(*) FROM order_recurrences r WHERE r.order_id=o.id) recurrences," + equipment.BUDGET + " budget_cents," + equipment.PAID + " paid_cents,"
        "(SELECT q.id||'|'||q.code||'|'||q.status FROM quotes q WHERE q.order_id=o.id AND q.deleted_at='' ORDER BY q.version DESC LIMIT 1) quote " + source +
        # Orden por fecha del último movimiento: lo más reciente primero (por omisión) o lo más antiguo primero.
        (' ORDER BY COALESCE(h.id,0) ASC,o.id ASC' if filters.get('sort') == 'antiguo' else PRIORITY_ORDER if filters.get('sort') == 'prioridad' else ' ORDER BY COALESCE(h.id,0) DESC,o.id DESC') + ' LIMIT ? OFFSET ?', (*args, size, (page - 1) * size))]
    seen = {}
    if rows:
        marks = ','.join('?' for _ in rows)
        for item in c.execute('SELECT DISTINCT order_id,status_label FROM order_history WHERE order_id IN (' + marks + ')', [row['id'] for row in rows]):
            seen.setdefault(item['order_id'], set()).add(item['status_label'])
    # Órdenes con varios equipos: cada fila es un equipo. Se añade el código de la orden, el número de equipo y el estado general,
    # calculado con el estado real de todos sus equipos (nunca «completada» mientras quede alguno sin entregar).
    groups = {}
    wanted = sorted({row['group_id'] for row in rows if row['group_id']})
    if wanted:
        marks = ','.join('?' for _ in wanted)
        for item in c.execute("SELECT id,group_id,unit_no,status status_code,COALESCE(code,'OP-'||printf('%05d',id)) code FROM orders WHERE group_id IN (" + marks + ') ORDER BY unit_no', wanted):
            groups.setdefault(item['group_id'], []).append(dict(item))
    for row in rows:
        units = groups.get(row.pop('group_id'), [])
        number = row.pop('unit_no')
        row['group'] = None
        if len(units) > 1:
            main = next((unit['code'] for unit in units if unit['id'] == units[0]['group_id']), units[0]['code'])
            state = equipment.overall(units)
            row['group'] = {'main_id': units[0]['group_id'], 'main_code': main, 'unit_no': number, 'units': len(units),
                            'overall': {'code': state['code'], 'label': state['label'], 'summary': state['summary']}}
        row['type_label'] = DEVICE_TYPES.get(row['type'], '')
        # Estado financiero del equipo: la misma fuente que la tarjeta del detalle de la orden.
        row['finance'] = equipment.summary(row.pop('budget_cents'), row.pop('paid_cents'))
        row['stages'] = stages(row['status_code'], seen.get(row['id'], set()), statuses, bool(row['received_at'] or row['created_at']))
        row['steps'] = steps(row['status_code'], seen.get(row['id'], set()), statuses, bool(row['received_at'] or row['created_at']))
        # Presupuesto vigente (solo lectura). Si ya está aprobado y la orden sigue esperando esa decisión, se señala: el estado de la orden
        # lo cambia el personal; la tabla nunca lo cambia por su cuenta.
        quote_id, _, rest = (row.pop('quote') or '').partition('|')
        code, _, state = rest.partition('|')
        row['quote'] = {'id': int(quote_id), 'code': code, 'status': state, 'label': QUOTE_LABELS.get(state, ''), 'stale': state in ('aprobado', 'parcial') and row['status_code'] in ('presupuesto', 'esperando_cliente')} if code and state != 'cancelado' else None
    # Contadores compactos con la fecha del taller (Ecuador). Las entregadas con saldo siguen visibles como cuentas por cobrar.
    today = reception_now().date().isoformat()
    owed = c.execute("SELECT COUNT(*),COALESCE(SUM(" + equipment.BUDGET + '-' + equipment.PAID + "),0) FROM orders o WHERE o.status='entregado' AND " + OWED).fetchone()
    phases = {'activas': sum(v for k, v in totals.items() if k != 'entregado'), 'entregadas': totals.get('entregado', 0), 'todas': sum(totals.values()),
              'listas': totals.get('listo', 0) + totals.get('espera_entrega', 0),
              'entregadas_hoy': c.execute("SELECT COUNT(*) FROM orders WHERE status='entregado' AND substr(COALESCE(delivered_at,''),1,10)=?", (today,)).fetchone()[0],
              'entregadas_saldo': owed[0], 'saldo_cents': owed[1]}
    people = [{'id': row['id'], 'name': row['name']} for row in c.execute("SELECT id,name FROM users WHERE approval='approved' AND active=1 ORDER BY name COLLATE NOCASE")]
    return {'counters': counters, 'phases': phases, 'status_totals': totals, 'total_orders': sum(totals.values()), 'rows': rows, 'total': total, 'page': page, 'pages': pages, 'page_size': size,
            'filters': {key: filters.get(key, '') for key in ('q', 'status', 'technician', 'from', 'to', 'sort', 'phase', 'balance')},
            'options': {'statuses': [{'code': code, 'label': label} for code, label in statuses.items()], 'technicians': people}}


def stages(current, labels, statuses, received):
    """Estado de cada etapa: «current» la vigente, «done» con evidencia en el historial, «unrecorded» si quedó atrás sin registro y «pending» las posteriores."""
    position = next((index for index, (_, codes) in enumerate(STAGES) if current in codes), 0)
    out = []
    for index, (label, codes) in enumerate(STAGES):
        evidence = any(statuses.get(code) in labels for code in codes) or (index == 0 and received)
        state = 'current' if index == position else ('done' if evidence else 'unrecorded') if index < position else 'pending'
        out.append({'label': label, 'state': state})
    return out


def steps(current, labels, statuses, received):
    """Cinco segmentos: «done» con evidencia en el historial, «unrecorded» si quedó atrás sin registro, «current» la vigente y «pending»
    las posteriores. Una orden entregada completa los cinco. `tone` es el color de la etapa vigente."""
    delivered = current == 'entregado'
    position = len(STEPS) if delivered else next((index for index, (_, _, codes) in enumerate(STEPS) if current in codes), 0)
    out = []
    for index, (key, label, codes) in enumerate(STEPS):
        evidence = delivered or any(statuses.get(code) in labels for code in codes) or (index == 0 and received)
        state = 'current' if index == position else ('done' if evidence else 'unrecorded') if index < position else 'pending'
        out.append({'key': key, 'label': label, 'state': state})
    tone = TONES.get(current) or (STEPS[position][0] if position < len(STEPS) else 'entregado')
    return {'segments': out, 'tone': tone, 'position': min(position + 1, len(STEPS)), 'total': len(STEPS), 'delivered': delivered}


def history(c, order_id):
    """Todos los movimientos de una orden, del más antiguo al más reciente. Nunca se resumen ni se descartan eventos."""
    import order_workspace
    return list(reversed(order_workspace.history(c, order_id)))
