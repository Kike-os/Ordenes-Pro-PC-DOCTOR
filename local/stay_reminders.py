"""Avisos por correo al cliente sobre la permanencia de su equipo en el taller.

Apagados hasta que administración los activa. Se envía un aviso por orden y etapa (por defecto a los 60, 75, 85 y 90
días del ingreso), nunca repetido, y se suspenden en cuanto la orden queda entregada o mientras rige una prórroga. El texto es
informativo: invita a coordinar el retiro y no anuncia cargos, sanciones ni decisiones sobre el equipo. «sent» significa que el
servidor de correo aceptó el mensaje; la entrega o la apertura solo se muestran si el seguimiento de correo las verificó.

Permanencia 4.0: nombres de etapa, correo con datos organizados y botones, próxima notificación para el panel informativo,
reintento manual seguro de un aviso fallido y cierre de envíos interrumpidos (sin cambiar etapas, plazos ni canales)."""
import re
from datetime import datetime, timedelta

import stay
from reception import ECUADOR_TZ

BATCH = 3
MAIL = re.compile(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+')
STALE_MINUTES = 30
READY_STATUSES = ('listo', 'espera_entrega')
RESULT_LABELS = {'processing': 'En proceso', 'sent': 'Enviado', 'failed': 'Fallido'}
VERIFIED = {'entregado': 'Entregado', 'abierto': 'Leído', 'rebotado': 'Rebotado', 'fallido': 'Fallido', 'demorado': 'Demorado'}


def stage_name(stage, config):
    """Nombre de la etapa según la configuración vigente (los días no cambian)."""
    if stage >= config['limit']:
        return 'Plazo vencido'
    if stage > config['near']:
        return 'Último recordatorio'
    if stage == config['near']:
        return 'Alerta de proximidad al vencimiento'
    return 'Recordatorio preventivo'


def stage_for(days, config):
    """Etapa que corresponde hoy: la última ya alcanzada. Antes del primer aviso no hay etapa."""
    reached = [day for day in config['mail_days'] if days >= day]
    return max(reached) if reached else None


def pending(c, now, config):
    out = []
    rows = c.execute("SELECT o.id,COALESCE(o.code,'OP-'||printf('%05d',o.id)) code,o.status,o.created_at,o.received_at,o.delivered_at,d.brand,d.model,cl.name client,cl.email "
                     "FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.status!='entregado' ORDER BY o.id").fetchall()
    import order_extensions
    extended = order_extensions.live_map(c)
    for row in rows:
        item = dict(row)
        # 1.5.294 · Con una prórroga vigente no se envían los avisos de permanencia: rigen los recordatorios de la prórroga.
        if item['id'] in extended:
            continue
        info = stay.compute(item, now, config)
        stage = stage_for(info['days'], config) if info else None
        if stage is None or not MAIL.fullmatch((item['email'] or '').strip()):
            continue
        # Con un aviso de esta etapa o de una posterior ya registrado no se envía nada: nunca se repite ni se retrocede.
        if c.execute('SELECT 1 FROM stay_reminders WHERE order_id=? AND stage>=?', (item['id'], stage)).fetchone():
            continue
        out.append((item, info, stage))
    return out


def links(c, order_id):
    """Botones del correo: seguimiento público activo de la orden (si existe) y WhatsApp corporativo para coordinar el retiro."""
    out = {'tracking': '', 'whatsapp': ''}
    try:
        import order_tracking
        out['tracking'] = order_tracking.active(c, order_id).get('url') or ''
    except Exception:
        pass
    try:
        import corporate
        digits = re.sub(r'\D', '', corporate.settings().get('whatsapp') or '')
        out['whatsapp'] = 'https://wa.me/' + digits if len(digits) >= 9 else ''
    except Exception:
        pass
    return out


def balance(c, order_id):
    """Saldo pendiente real de la orden (centavos) con la fuente única del sistema; 0 si no se puede calcular."""
    try:
        import equipment
        return int(equipment.money(c, order_id)['balance_cents'] or 0)
    except Exception:
        return 0


def _usd(cents):
    return '$' + format(cents / 100, ',.2f')


def message_for(item, info, config, extras=None):
    """Asunto y cuerpo del aviso. El cuerpo usa las marcas de la plantilla institucional común: datos «Dato: valor» y botones
    «[Texto](https://…)». Informativo: no anuncia cargos, sanciones ni decisiones sobre el equipo."""
    extras = extras or {}
    device = ' '.join(part for part in (item.get('brand') or '', item.get('model') or '') if part) or 'su equipo'
    since = datetime.fromisoformat(info['started_at'])
    deadline = datetime.fromisoformat(info['deadline_at']) if info.get('deadline_at') else since + timedelta(days=config['limit'])
    stage = extras.get('stage') or stage_for(info['days'], config) or info['days']
    name = stage_name(stage, config)
    ready = item.get('status') in READY_STATUSES
    lines = ['Estimado/a ' + item['client'] + ':', '']
    if info['days'] >= config['limit']:
        lines.append('Su equipo ' + device + ', registrado con la orden ' + item['code'] + ', ha cumplido el plazo de permanencia de %d días. '
                     'Le pedimos comunicarse con nosotros para coordinar su retiro o conocer el estado del servicio.' % config['limit'])
    elif ready:
        lines.append('Su equipo ' + device + ', registrado con la orden ' + item['code'] + ', está listo y permanece en nuestro taller. '
                     'Le agradecemos coordinar su retiro antes de la fecha límite indicada.')
    else:
        lines.append('Le informamos que su equipo ' + device + ', registrado con la orden ' + item['code'] + ', permanece en nuestro taller. '
                     'Le agradecemos comunicarse con nosotros para conocer el estado del servicio y coordinar su retiro.')
    facts = ['Orden: ' + item['code'], 'Equipo: ' + device]
    if extras.get('status_label'):
        facts.append('Estado de la orden: ' + extras['status_label'])
    facts += ['Fecha de ingreso: ' + since.strftime('%d/%m/%Y'), 'Tiempo en taller: %d día%s' % (info['days'], '' if info['days'] == 1 else 's'),
              'Fecha límite de retiro: ' + deadline.strftime('%d/%m/%Y'), 'Aviso: ' + name]
    if extras.get('balance_cents'):
        facts.append('Saldo pendiente: ' + _usd(extras['balance_cents']))
    lines += ['', *facts]
    if extras.get('tracking'):
        lines += ['', '[Consultar mi orden](' + extras['tracking'] + ')']
    if extras.get('whatsapp'):
        lines += ['', '[Coordinar el retiro](' + extras['whatsapp'] + ')']
    lines += ['', 'Si ya coordinó el retiro o el equipo continúa en reparación por indicación del taller, puede ignorar este mensaje.', '', 'Atentamente,', '',
              'Departamento de Servicio Técnico', 'PC-DOCTOR S.A.']
    subject = 'PC-DOCTOR S.A. | Aviso de permanencia · ' + name + ' — Orden N.º ' + item['code']
    return subject, '\n'.join(lines)


def _extras(c, item, stage):
    data = links(c, item['id'])
    data['stage'] = stage
    data['balance_cents'] = balance(c, item['id'])
    row = c.execute('SELECT label FROM statuses WHERE code=?', (item.get('status'),)).fetchone()
    data['status_label'] = row['label'] if row else ''
    return data


def close_stale(c, now):
    """Un aviso «en proceso» por más de 30 minutos se interrumpió (sin respuesta del servidor): queda «fallido» con el motivo, sin reenviarse."""
    limit = (now - timedelta(minutes=STALE_MINUTES)).isoformat(timespec='seconds')
    cur = c.execute("UPDATE stay_reminders SET result='failed',detail=? WHERE result='processing' AND created_at<?",
                    ('Envío interrumpido sin confirmación del servidor de correo. Revisa el archivo de correos antes de reintentar.', limit))
    return cur.rowcount


def _send(c, item, info, stage, config, deliver, email):
    subject, body = message_for(item, info, config, _extras(c, item, stage))
    try:
        message_id = deliver(email, subject, body) or ''
        result, detail = 'sent', 'El servidor de correo aceptó el mensaje.'
    except Exception as error:
        message_id, result, detail = '', 'failed', str(error)[:200]
    c.execute('UPDATE stay_reminders SET result=?,detail=?,message_id=? WHERE order_id=? AND stage=?', (result, detail, str(message_id)[:300], item['id'], stage))
    return result


def run(c, now, deliver, limit=BATCH):
    """Envía hasta «limit» avisos pendientes. «deliver(destinatario, asunto, cuerpo)» devuelve el identificador del mensaje o lanza una excepción."""
    config = stay.settings(c)
    summary = {'sent': 0, 'failed': 0, 'left': 0}
    if close_stale(c, now):
        c.commit()
    todo = pending(c, now, config)
    summary['left'] = max(0, len(todo) - limit)
    for item, info, stage in todo[:limit]:
        email = item['email'].strip()
        reserved = c.execute("INSERT OR IGNORE INTO stay_reminders(order_id,stage,recipient,result,created_at) VALUES (?,?,?,'processing',?)", (item['id'], stage, email, now.isoformat(timespec='seconds')))
        if reserved.rowcount != 1:
            continue
        # El envío espera al servidor de correo: la reserva se confirma antes para no retener la base.
        c.commit()
        result = _send(c, item, info, stage, config, deliver, email)
        summary['sent' if result == 'sent' else 'failed'] += 1
        if result == 'sent':
            from order_workspace import event
            event(c, item['id'], None, now, 'follow_up', 'Aviso de permanencia enviado al cliente por correo (día %d del plazo de %d · %s).' % (stage, config['limit'], stage_name(stage, config)))
        c.commit()
    return summary


def retry(c, order_id, stage, now, deliver):
    """Reintento manual de un aviso fallido (administración). Lo «toma» antes de enviarlo: dos clics no envían dos correos y nunca se
    repite un aviso enviado. No se reintenta si la orden ya se entregó, si rige una prórroga o si el cliente ya no tiene correo válido."""
    config = stay.settings(c)
    row = c.execute('SELECT * FROM stay_reminders WHERE order_id=? AND stage=?', (order_id, stage)).fetchone()
    if not row:
        return {'ok': False, 'status': 404, 'error': 'Aviso no encontrado.'}
    if row['result'] != 'failed':
        return {'ok': False, 'status': 409, 'error': 'Este aviso no está fallido (ya se envió o está en curso): no se repite.'}
    item = c.execute("SELECT o.id,COALESCE(o.code,'OP-'||printf('%05d',o.id)) code,o.status,o.created_at,o.received_at,o.delivered_at,d.brand,d.model,cl.name client,cl.email "
                     "FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.id=?", (order_id,)).fetchone()
    item = dict(item) if item else None
    import order_extensions
    if not item or item['status'] == 'entregado':
        return {'ok': False, 'status': 409, 'error': 'La orden ya se entregó: los avisos de permanencia están suspendidos.'}
    if order_id in order_extensions.live_map(c):
        return {'ok': False, 'status': 409, 'error': 'La orden tiene una prórroga vigente: rigen los recordatorios de la prórroga.'}
    email = (item['email'] or '').strip()
    if not MAIL.fullmatch(email):
        return {'ok': False, 'status': 409, 'error': 'El cliente no tiene un correo válido. Corrígelo en la ficha antes de reintentar.'}
    if c.execute("UPDATE stay_reminders SET result='processing',recipient=?,detail='Reintento manual en curso.' WHERE id=? AND result='failed'", (email, row['id'])).rowcount != 1:
        return {'ok': False, 'status': 409, 'error': 'Otro usuario ya está reintentando este aviso.'}
    c.commit()
    info = stay.compute(item, now, config)
    result = _send(c, item, info, stage, config, deliver, email)
    if result == 'sent':
        from order_workspace import event
        event(c, order_id, None, now, 'follow_up', 'Aviso de permanencia reenviado al cliente por correo tras un fallo (día %d · %s).' % (stage, stage_name(stage, config)))
    c.commit()
    return {'ok': True, 'result': result}


def for_order(c, order_id):
    """Historial de avisos de la orden con el estado verificado por el seguimiento de correo (si existe); nunca se presume la entrega."""
    config = stay.settings(c)
    try:
        rows = c.execute("SELECT r.stage,r.recipient,r.result,r.message_id,r.detail,r.created_at,"
                         "(SELECT d.status FROM mail_deliveries d WHERE r.message_id!='' AND d.message_id=r.message_id ORDER BY d.id DESC LIMIT 1) verified "
                         "FROM stay_reminders r WHERE r.order_id=? ORDER BY r.stage", (order_id,)).fetchall()
    except Exception:
        rows = c.execute("SELECT stage,recipient,result,message_id,detail,created_at,NULL verified FROM stay_reminders WHERE order_id=? ORDER BY stage", (order_id,)).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        item['stage_name'] = stage_name(item['stage'], config)
        item['result_label'] = RESULT_LABELS.get(item['result'], item['result'])
        item['verified_label'] = VERIFIED.get(item.pop('verified') or '', '')
        item['channel'] = 'correo'
        out.append(item)
    return out


def schedule(info, email, config, extended=False, last_stage=None):
    """Próxima notificación (solo lectura): etapa, fecha y motivo si no habrá envío. No decide ni envía nada."""
    if not info or info.get('closed'):
        return {'state': 'cancelado', 'label': 'Sin avisos: la orden se entregó.'}
    if extended:
        return {'state': 'suspendido', 'label': 'Suspendidos por prórroga: rigen los recordatorios de la prórroga.'}
    if not config['mail']:
        return {'state': 'desactivado', 'label': 'Avisos por correo desactivados por administración.'}
    if not MAIL.fullmatch((email or '').strip()):
        return {'state': 'sin_canal', 'label': 'El cliente no tiene un correo válido.'}
    due_now = stage_for(info['days'], config)
    if due_now is not None and (last_stage is None or due_now > last_stage):
        return {'state': 'pendiente', 'label': 'Pendiente de envío: %s (día %d).' % (stage_name(due_now, config), due_now), 'day': due_now}
    later = [day for day in config['mail_days'] if day > info['days'] and (last_stage is None or day > last_stage)]
    if not later:
        return {'state': 'completo', 'label': 'Todas las etapas de aviso ya se registraron.'}
    day = min(later)
    when = datetime.fromisoformat(info['started_at']) + timedelta(days=day)
    return {'state': 'programado', 'label': '%s el %s (día %d).' % (stage_name(day, config), when.strftime('%d/%m/%Y'), day), 'day': day,
            'at': when.isoformat(timespec='seconds')}


def annotate(c, rows, config, extended):
    """Panel informativo del listado: último aviso y próximo programado de cada fila, con dos consultas para toda la página."""
    ids = [row['id'] for row in rows if row.get('stay')]
    if not ids:
        return
    marks = ','.join('?' for _ in ids)
    last = {}
    for row in c.execute('SELECT order_id,stage,result,created_at FROM stay_reminders WHERE order_id IN (' + marks + ') ORDER BY order_id,stage', ids):
        last[row['order_id']] = dict(row)
    emails = {row['id']: row['email'] for row in c.execute("SELECT o.id,COALESCE(cl.email,'') email FROM orders o JOIN devices d ON d.id=o.device_id "
                                                             'JOIN clients cl ON cl.id=d.client_id WHERE o.id IN (' + marks + ')', ids)}
    for row in rows:
        info = row.get('stay')
        if not info:
            continue
        previous = last.get(row['id'])
        if previous:
            info['last_notice'] = {'stage': previous['stage'], 'name': stage_name(previous['stage'], config), 'result': previous['result'],
                                   'result_label': RESULT_LABELS.get(previous['result'], previous['result']), 'at': previous['created_at']}
        info['next_notice'] = schedule(info, emails.get(row['id'], ''), config, row['id'] in extended, previous['stage'] if previous else None)


def status(c, now):
    config = stay.settings(c)
    todo = pending(c, now, config)
    recent = c.execute("SELECT r.stage,r.recipient,r.result,r.created_at,COALESCE(o.code,'OP-'||printf('%05d',o.id)) code FROM stay_reminders r JOIN orders o ON o.id=r.order_id ORDER BY r.id DESC LIMIT 6").fetchall()
    failed = c.execute("SELECT COUNT(*) FROM stay_reminders r JOIN orders o ON o.id=r.order_id WHERE r.result='failed' AND o.status!='entregado'").fetchone()[0]
    return {'enabled': bool(config['mail']), 'days': config['mail_days'], 'pending_total': len(todo), 'failed_total': failed,
            'stages': {str(day): stage_name(day, config) for day in config['mail_days']},
            'pending': [{'code': item['code'], 'client': item['client'], 'stage': stage, 'days': info['days']} for item, info, stage in todo[:20]], 'recent': [dict(row) for row in recent]}
