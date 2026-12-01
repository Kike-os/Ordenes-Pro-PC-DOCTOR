"""Appointment Management Premium 2.0: WhatsApp directo de citas (Meta Cloud API) y ADI Smart Appointment Intelligence 2.0.

Reutiliza la cola `whatsapp_outbox`, el transporte, los webhooks y las autorizaciones de `whatsapp_business`. Cada envío lo pide y lo
confirma una persona de administración; ADI solo recomienda. Únicamente se usan plantillas que Meta informa APROBADAS y compatibles en
ese momento. El token del enlace de reagendamiento viaja solo en el botón: nunca queda en la cola, en la auditoría ni en la interfaz."""
import json
import re
from datetime import datetime, timedelta

import appointments
import no_show
import smart_links
import whatsapp_business as wa

SOURCE = 'cita_directa'
SERVICE = 'cita-tecnica'
# tipo → (etiqueta, estados de la cita en que corresponde, aviso automático equivalente, frase para la plantilla general)
KINDS = {
    'registrada': ('Solicitud de cita recibida', ('solicitada',), 'cita_registrada', 'registramos su solicitud de cita {ref} para el {cuando}'),
    'confirmacion': ('Confirmación de cita', ('confirmada', 'reprogramada'), 'cita_confirmada', 'su cita {ref} está confirmada para el {cuando}'),
    'recordatorio': ('Recordatorio de cita', ('confirmada', 'reprogramada'), '', 'le recordamos su cita {ref} del {cuando}'),
    'reprogramacion': ('Reprogramación de cita', ('reprogramada',), 'cita_reprogramada', 'su cita {ref} fue reprogramada para el {cuando}'),
    'enlace': ('Enlace de reagendamiento', ('no_asistio',), '', ''),
    'reactivada': ('Cita reactivada', ('solicitada', 'confirmada', 'reprogramada'), '', 'su cita {ref} volvió a la agenda para el {cuando}'),
    'inasistencia': ('Aviso de inasistencia', ('no_asistio',), '', 'no registramos su asistencia a la cita {ref} del {cuando}'),
    'cancelacion': ('Cancelación de cita', ('cancelada',), 'cita_cancelada', 'su cita {ref} del {cuando} fue cancelada'),
}
BODIES = {
    'registrada': 'Hola {{1}}, recibimos tu solicitud de cita {{2}} para el {{3}}. Te avisaremos cuando quede confirmada.',
    'confirmacion': 'Hola {{1}}, tu cita {{2}} está confirmada para el {{3}}. Te esperamos en PC-DOCTOR S.A.',
    'recordatorio': 'Hola {{1}}, te recordamos tu cita {{2}} del {{3}} en PC-DOCTOR S.A.',
    'reprogramacion': 'Hola {{1}}, tu cita {{2}} fue reprogramada para el {{3}}. Te esperamos en PC-DOCTOR S.A.',
    'enlace': 'Hola {{1}}, puedes elegir una nueva fecha para tu cita {{2}}, reservada para el {{3}}. Usa el botón para reagendarla.',
    'reactivada': 'Hola {{1}}, tu cita {{2}} está activa nuevamente para el {{3}} en PC-DOCTOR S.A.',
    'inasistencia': 'Hola {{1}}, no registramos tu asistencia a la cita {{2}} del {{3}}. Escríbenos si deseas una nueva fecha.',
    'cancelacion': 'Hola {{1}}, tu cita {{2}} del {{3}} fue cancelada. Escríbenos si deseas reservar otra fecha.',
}
BUTTON = 'Reagendar mi cita'
REPEAT_HOURS = 12
ALIVE = ('pendiente', 'enviando', 'enviado', 'entregado', 'leido')


class AppointmentWhatsAppError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def event_of(kind):
    return wa.APPOINTMENT_DIRECT + kind


def name_of(kind):
    return 'pcdoctor_cita_%s_v1' % kind


# ---- Plantillas --------------------------------------------------------------------------------------------------------------------

def link_base(base):
    return base.rstrip('/') + '/' + smart_links.slug_for(SERVICE) + '/'


def template_definition(kind, base):
    """Propuesta de plantilla para presentar a Meta. Este módulo no la presenta: es una decisión de administración."""
    parts = [{'type': 'BODY', 'text': BODIES[kind], 'example': {'body_text': [['Ana', 'CIT-20261201-ABC123', '05/12/2026 a las 10:00']]}}]
    if kind == 'enlace':
        parts.append({'type': 'BUTTONS', 'buttons': [{'type': 'URL', 'text': BUTTON, 'url': link_base(base) + '{{1}}', 'example': [link_base(base) + 'ejemplo_ficticio_de_token_privado_0001']}]})
    return {'name': name_of(kind), 'category': 'UTILITY', 'language': 'es', 'parameter_format': 'POSITIONAL', 'components': parts}


def compatible(template, kind, base):
    """Idioma español, categoría de utilidad, exactamente tres variables en orden y los botones que corresponden al tipo."""
    parts = template.get('components') or []
    kinds = [str(p.get('type', '')).upper() for p in parts]
    if (template.get('category') != 'UTILITY' or template.get('parameter_format', 'POSITIONAL') != 'POSITIONAL' or not re.fullmatch(r'es(?:_[A-Z]{2})?', template.get('language', ''))
            or kinds.count('BODY') != 1 or len(set(kinds)) != len(kinds) or set(kinds) - {'HEADER', 'BODY', 'FOOTER', 'BUTTONS'}):
        return False
    by = {str(p['type']).upper(): p for p in parts}
    header = by.get('HEADER')
    if header and (header.get('format') != 'TEXT' or '{{' in header.get('text', '')):
        return False
    if re.findall(r'{{(.*?)}}', by['BODY'].get('text', '')) != ['1', '2', '3']:
        return False
    buttons = (by.get('BUTTONS') or {}).get('buttons') or []
    dynamic = [b for b in buttons if '{{' in str(b.get('url', ''))]
    if kind == 'enlace':
        allowed = {link_base(base) + '{{1}}', base.rstrip('/') + '/reagendar/{{1}}'}
        return len(buttons) == 1 and buttons[0].get('type') == 'URL' and buttons[0].get('url') in allowed
    return not dynamic and not any(b.get('type') in ('OTP', 'COPY_CODE', 'FLOW') for b in buttons)


def catalog(env=None):
    """Plantillas que Meta tiene registradas ahora: (estado, lista, detalle). No guarda ni expone credenciales."""
    cfg = wa.config(env)
    if not (wa.ready(env) and cfg['waba']):
        return 'sin_configuracion', [], 'Falta configurar la cuenta de WhatsApp Business en el servidor.'
    query, out, cursors = {'fields': 'name,status,language,category,components,parameter_format', 'limit': 100}, [], set()
    while True:
        code, result = wa.call('GET', cfg['waba'] + '/message_templates', env, query=query)
        if code != 200 or not isinstance(result, dict) or not isinstance(result.get('data'), list):
            return 'sin_verificar', [], 'No se pudo consultar las plantillas en Meta. Inténtalo más tarde.'
        out += result['data']
        paging = result.get('paging') or {}
        cursor = (paging.get('cursors') or {}).get('after')
        if not paging.get('next'):
            return 'verificado', out, 'Plantillas consultadas en Meta.'
        if not cursor or cursor in cursors:
            return 'sin_verificar', [], 'Meta no devolvió el catálogo completo de plantillas.'
        cursors.add(cursor)
        query['after'] = cursor


def options(kind, templates, cfg, base):
    """Plantillas aprobadas que sirven para este tipo: la propia, la asignada al aviso equivalente y la general (en ese orden)."""
    auto = KINDS[kind][2]
    wanted = [name_of(kind)] + ([cfg['events'][auto]['template']] if auto and cfg['events'][auto]['template'] else [])
    general = '' if kind == 'enlace' else cfg['general_template']
    out = []
    for name in dict.fromkeys(wanted + ([general] if general else [])):
        found = [t for t in templates if t.get('name') == name and t.get('status') == 'APPROVED' and compatible(t, kind, base)]
        found.sort(key=lambda t: (t['language'] != 'es', t['language']))
        out += [dict(t, general=name == general and name not in wanted) for t in found]
    return out


def unavailable_reason(kind, templates, cfg):
    names = [name_of(kind)] + ([cfg['events'][KINDS[kind][2]]['template']] if KINDS[kind][2] else [])
    states = sorted({str(t.get('status') or 'SIN ESTADO') for t in templates if t.get('name') in names})
    return 'No hay una plantilla aprobada y compatible para «%s»%s. El envío queda bloqueado hasta que Meta la apruebe (propuesta: %s).' % (
        KINDS[kind][0], (' (estado en Meta: %s)' % ', '.join(states)) if states else '', name_of(kind))


# ---- Cita, destinatario y vista previa ---------------------------------------------------------------------------------------------

def get(c, aid):
    row = c.execute('SELECT * FROM appointments WHERE id=? AND deleted_at IS NULL', (aid,)).fetchone()
    if not row:
        raise AppointmentWhatsAppError('Cita no disponible.', 404)
    return dict(row)


def _last_event(c, aid, name):
    row = c.execute('SELECT id FROM appointment_events WHERE appointment_id=? AND event=? ORDER BY id DESC LIMIT 1', (aid, name)).fetchone()
    return row['id'] if row else 0


def applies(c, row, kind, now):
    """Motivo por el que este aviso no corresponde a la cita tal como está ('' si corresponde)."""
    label, states = KINDS[kind][:2]
    if row['status'] not in states:
        return 'No corresponde a una cita «%s».' % appointments.STATUSES.get(row['status'], row['status'])
    future = datetime.fromisoformat(row['starts_at']) > now
    if kind in ('confirmacion', 'recordatorio', 'reprogramacion', 'reactivada', 'registrada') and not future:
        return 'La fecha de la cita ya pasó.'
    if kind == 'reactivada' and not _last_event(c, row['id'], 'reactivated'):
        return 'La cita no fue reactivada.'
    if kind == 'enlace' and row['reschedules'] >= no_show.settings(c)['max_reschedules']:
        return 'La cita alcanzó el número máximo de reagendamientos.'
    return ''


def recipient(c, row):
    """(celular, motivo). Exige celular válido, autorización del cliente y que no haya pedido la baja."""
    phone = wa.number_for(row['phone'])
    if not phone:
        return '', 'La cita no tiene un celular válido para WhatsApp.'
    state = wa.consent_state(c, phone, client_id=row['client_id'], scoped=True)['state']
    if state == 'rechazado':
        return phone, 'El cliente pidió no recibir avisos por WhatsApp.'
    if state != 'aceptado' and not row['communications_consent']:
        return phone, 'El cliente no autorizó recibir comunicaciones de su cita.'
    return phone, ''


def params_for(row, kind, template):
    name = wa._first(row['customer_name'])
    when = wa._when(row['starts_at'])
    if template.get('general'):
        return [name, row['public_code'], KINDS[kind][3].format(ref=row['public_code'], cuando=when)]
    return [name, row['public_code'], when]


def preview(row, kind, template):
    values = params_for(row, kind, template)
    by = {str(p['type']).upper(): p for p in template['components']}
    body = re.sub(r'{{([123])}}', lambda m: values[int(m[1]) - 1], by['BODY']['text'])
    buttons = [b.get('text', '') for b in (by.get('BUTTONS') or {}).get('buttons') or []]
    return {'header': (by.get('HEADER') or {}).get('text', ''), 'body': body, 'footer': (by.get('FOOTER') or {}).get('text', ''), 'buttons': buttons}


def key_for(c, row, kind):
    extra = ':%d' % _last_event(c, row['id'], 'reactivated') if kind == 'reactivada' else ''
    return 'cita-directa:%d:%d:%s%s' % (row['id'], row['generation'], kind, extra)


def state_label(row):
    """Etiqueta honesta: aceptar no es entregar. «Entregado» y «Leído» solo llegan por el webhook de Meta."""
    if row['status'] == 'enviado' and not str(row['detail']).startswith('WhatsApp informó'):
        return 'Aceptado por Meta'
    return 'Error' if row['status'] == 'fallido' else wa.STATE_LABELS[row['status']]


def delivery(row):
    if not row:
        return None
    return {'id': row['id'], 'status': row['status'], 'label': state_label(row), 'detail': row['detail'],
            'retry': row['status'] == 'fallido' and not row['permanent'] and row['attempts'] < wa.MAX_TOTAL}


def duplicate(c, row, kind, now):
    """('' o motivo, envío previo reutilizable). Un aviso por versión de la cita; el automático equivalente también cuenta."""
    own = c.execute('SELECT * FROM whatsapp_outbox WHERE dedupe_key=?', (key_for(c, row, kind),)).fetchone() if kind != 'enlace' else None
    if own:
        info = delivery(own)
        return ('' if info['retry'] else ('Este aviso ya se envió para esta versión de la cita.' if own['status'] in ALIVE else own['detail'])), own
    if kind == 'enlace':
        since = wa.stamp(now - timedelta(hours=REPEAT_HOURS))
        last = c.execute("SELECT * FROM whatsapp_outbox WHERE appointment_id=? AND event=? ORDER BY id DESC LIMIT 1", (row['id'], event_of(kind))).fetchone()
        if last and (last['status'] in ALIVE or last['reason_kind'] == 'incierto') and last['created_at'] >= since:
            return 'Ya se envió un enlace de reagendamiento en las últimas %d horas.' % REPEAT_HOURS, None
    auto = KINDS[kind][2]
    if auto and c.execute("SELECT 1 FROM whatsapp_outbox WHERE dedupe_key=? AND status IN ('pendiente','enviando','enviado','entregado','leido')",
                          ('cita:%d:%d:%s' % (row['id'], row['generation'], auto),)).fetchone():
        return 'El aviso automático equivalente ya se envió o está en cola.', None
    return '', None


def recommended(c, row, now):
    """Plantilla que corresponde al estado actual; ADI la propone, la persona decide."""
    if row['status'] == 'no_asistio':
        return 'enlace'
    if row['status'] == 'cancelada':
        return 'cancelacion'
    if row['status'] == 'solicitada':
        return 'registrada'
    if row['status'] in ('confirmada', 'reprogramada'):
        if datetime.fromisoformat(row['starts_at']) - now <= timedelta(hours=24):
            return 'recordatorio'
        return 'reprogramacion' if row['status'] == 'reprogramada' else 'confirmacion'
    return ''


def prepare(c, aid, now, base, env=None):
    row = get(c, aid)
    state, templates, detail = catalog(env)
    cfg = wa.settings(c)
    phone, reason = recipient(c, row)
    kinds = []
    for kind, (label, *_) in KINDS.items():
        why = applies(c, row, kind, now)
        usable = options(kind, templates, cfg, base) if state == 'verificado' else []
        dup, own = duplicate(c, row, kind, now) if not why else ('', None)
        blocked = why or (detail if state != 'verificado' else '' if usable else unavailable_reason(kind, templates, cfg)) or dup
        kinds.append({'kind': kind, 'label': label, 'applies': not why, 'blocked': blocked, 'delivery': delivery(own), 'proposal': name_of(kind),
                      'templates': [{'name': t['name'], 'language': t['language'], 'general': t['general'], 'preview': preview(row, kind, t)} for t in usable]})
    consent = wa.consent_state(c, phone, client_id=row['client_id'], scoped=True)['state'] if phone else 'sin_registro'
    return {'recipient': '+' + phone if phone else '', 'reason': reason, 'consent': {'whatsapp': consent, 'appointment': bool(row['communications_consent'])},
            'template_state': state, 'template_detail': detail, 'recommended': recommended(c, row, now), 'kinds': kinds, 'history': communications(c, row, 'whatsapp')}


def send(c, aid, data, user, now, base, env=None):
    """Envío confirmado por administración. Revalida todo en el servidor y reclama el envío antes de llamar a Meta."""
    if user['role'] != 'administrador':
        raise AppointmentWhatsAppError('Solo administración envía mensajes de WhatsApp desde la cita.', 403)
    kind = str(data.get('kind', ''))
    if kind not in KINDS:
        raise AppointmentWhatsAppError('Tipo de mensaje no válido.')
    state, templates, detail = catalog(env)
    c.commit()
    c.execute('BEGIN IMMEDIATE')
    row = get(c, aid)
    why = applies(c, row, kind, now)
    if why:
        raise AppointmentWhatsAppError(why, 409)
    phone, reason = recipient(c, row)
    if reason:
        raise AppointmentWhatsAppError(reason, 409)
    if state != 'verificado':
        raise AppointmentWhatsAppError(detail, 409)
    cfg = wa.settings(c)
    usable = options(kind, templates, cfg, base)
    if not usable:
        raise AppointmentWhatsAppError(unavailable_reason(kind, templates, cfg), 409)
    template = next((t for t in usable if (t['name'], t['language']) == (data.get('template'), data.get('language'))), None)
    if data.get('recipient') != '+' + phone or not template:
        raise AppointmentWhatsAppError('El destinatario o la plantilla cambió. Actualiza la vista previa antes de enviar.', 409)
    dup, own = duplicate(c, row, kind, now)
    if dup:
        if own and own['status'] in ALIVE:
            return dict(delivery(own), duplicate=True)
        raise AppointmentWhatsAppError(dup, 409)
    if own and own['recipient'] != phone:
        raise AppointmentWhatsAppError('El número cambió desde el primer intento. Revisa la cita antes de reintentar.', 409)
    if c.execute("SELECT 1 FROM whatsapp_outbox WHERE appointment_id=? AND event=? AND (status='enviando' OR reason_kind='incierto') AND created_at>=?",
                 (row['id'], event_of(kind), wa.stamp(now - timedelta(hours=REPEAT_HOURS)))).fetchone():
        raise AppointmentWhatsAppError('Hay un envío anterior sin confirmación. Revisa el historial antes de enviar otro.', 409)
    if wa.monthly_outbound_count(c, now) >= wa.MAX_MONTHLY_WA_MESSAGES:
        raise AppointmentWhatsAppError('Se alcanzó el límite mensual de mensajes de WhatsApp.', 409)
    token, link = '', 0
    if kind == 'enlace':
        # Enlace nuevo y de un solo uso: los anteriores sin usar quedan anulados. El correo automático no lo vuelve a emitir.
        token, link = no_show.issue(c, row, now, no_show.settings(c), 'manual')
        c.execute("UPDATE appointment_reschedule_links SET mail_status='whatsapp',mail_detail='Enlace enviado por WhatsApp Business.',mail_attempts=? WHERE id=?", (no_show.MAIL_ATTEMPTS, link))
    key = 'cita-directa:%d:%d:enlace:%d' % (row['id'], row['generation'], link) if link else key_for(c, row, kind)
    shown = preview(row, kind, template)
    if not own:
        c.execute("INSERT INTO whatsapp_outbox(dedupe_key,event,source,client_id,appointment_id,recipient,status,created_by,created_at,updated_at) VALUES (?,?,?,?,?,?,'pendiente',?,?,?)",
                  (key, event_of(kind), SOURCE, row['client_id'], row['id'], phone, user['id'], wa.stamp(now), wa.stamp(now)))
    found = c.execute('SELECT id FROM whatsapp_outbox WHERE dedupe_key=?', (key,)).fetchone()
    if not wa._claim(c, found['id'], now):
        raise AppointmentWhatsAppError('Este mensaje ya se está enviando.', 409)
    c.execute("UPDATE whatsapp_outbox SET template=?,template_lang=?,params=?,preview=?,detail='',reason_kind='',error_code='',attempts=attempts+1,created_by=? WHERE id=?",
              (template['name'], template['language'], json.dumps(params_for(row, kind, template), ensure_ascii=False), '\n'.join(x for x in (shown['header'], shown['body'], shown['footer']) if x), user['id'], found['id']))
    outbox = dict(c.execute('SELECT * FROM whatsapp_outbox WHERE id=?', (found['id'],)).fetchone())
    c.commit()
    sent = wa._send_link_message(c, outbox, token, now, env)
    wa._attempt(c, sent['id'], 'envio', sent['status'], sent['detail'], '', sent['error_code'], now)
    if link and sent['status'] == 'fallido' and sent['reason_kind'] != 'incierto':
        # Meta no lo aceptó: un enlace que nadie recibió no debe quedar activo.
        c.execute("UPDATE appointment_reschedule_links SET revoked_at=?,mail_detail='WhatsApp no aceptó el mensaje: enlace anulado.' WHERE id=? AND used_at=''", (appointments.stamp(now), link))
    c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,created_at,detail) VALUES (?,?,'note',?,?)",
              (row['id'], user['id'], appointments.stamp(now), 'WhatsApp · %s: %s.' % (KINDS[kind][0], state_label(sent).lower())))
    c.commit()
    return delivery(sent)


# ---- Centro unificado de comunicaciones --------------------------------------------------------------------------------------------

MAIL_KINDS = {'request': 'Solicitud recibida', 'confirmation': 'Confirmación', 'rescheduled': 'Reprogramación', 'cancelled': 'Cancelación'}
MAIL_REASON = {'no_email': 'El cliente no dejó un correo válido.', 'no_consent': 'El cliente no autorizó avisos: no se envía nada sin su permiso.', 'not_configured': 'El correo del sistema no está configurado.'}
MAIL_ACTION = {'failed': 'Revisa la dirección del cliente y la cuenta de envío; luego usa «Reintentar correo».', 'no_email': 'Pide al cliente un correo y regístralo en la cita.',
               'no_consent': 'Registra la autorización solo si el cliente la da expresamente.', 'not_configured': 'Configura la cuenta en Configuración → Correo y servicios.'}


def communications(c, row, channel=''):
    """Correos y WhatsApp de la cita en una sola lista, con su estado real. Un enlace privado nunca se incluye."""
    out = []
    if channel != 'whatsapp':
        for m in c.execute('SELECT * FROM appointment_mail WHERE appointment_id=? ORDER BY id DESC', (row['id'],)):
            ok = m['result'] == 'sent'
            cause = m['detail'] if m['result'] == 'failed' else MAIL_REASON.get(m['result'], m['detail'])
            out.append({'id': m['id'], 'channel': 'correo', 'label': MAIL_KINDS.get(m['kind'], m['kind']), 'status': 'enviado' if ok else 'fallido' if m['result'] == 'failed' else 'omitido',
                        'status_label': 'Aceptado por el servidor' if ok else 'Fallido' if m['result'] == 'failed' else 'Omitido', 'created_at': m['created_at'], 'updated_at': m['created_at'],
                        'attempts': 0, 'recipient': m['recipient'], 'actor': 'Sistema', 'detail': '' if ok else cause,
                        'adi': None if ok else {'category': m['result'], 'title': 'Envío de correo' if m['result'] == 'failed' else 'Correo no enviado', 'cause': cause, 'action': MAIL_ACTION.get(m['result'], 'Revisa el detalle.')}})
        labels = {'enviado': ('enviado', 'Aceptado por el servidor'), 'error': ('fallido', 'Fallido'), 'pendiente': ('pendiente', 'Pendiente')}
        for link in c.execute("SELECT * FROM appointment_reschedule_links WHERE appointment_id=? AND mail_status!='whatsapp' ORDER BY id DESC", (row['id'],)):
            status, label = labels.get(link['mail_status'], ('omitido', 'Omitido'))
            out.append({'id': link['id'], 'channel': 'correo', 'label': 'Enlace de reagendamiento', 'status': status, 'status_label': label, 'created_at': link['created_at'], 'updated_at': link['created_at'],
                        'attempts': link['mail_attempts'], 'recipient': row['email'] if status == 'enviado' else '', 'actor': 'Sistema', 'detail': '' if status == 'enviado' else link['mail_detail'], 'adi': None})
    for r in c.execute("SELECT w.*,COALESCE(u.name,'') actor FROM whatsapp_outbox w LEFT JOIN users u ON u.id=w.created_by WHERE w.appointment_id=? ORDER BY w.id DESC", (row['id'],)):
        info = wa.item(c, r)
        direct = r['source'] == SOURCE
        info.update(actor=r['actor'] or 'Sistema', status_label=state_label(r) if r['status'] == 'enviado' else info['status_label'], direct=direct, can_retry=False if direct else info['can_retry'])
        out.append(info)
    out.sort(key=lambda item: item['created_at'], reverse=True)
    return out


# ---- ADI Smart Appointment Intelligence 2.0 -----------------------------------------------------------------------------------------

def insights(c, row, now, messages=None):
    """Recomendaciones a partir de hechos registrados. No cambia la cita ni envía nada."""
    out = []
    add = lambda key, level, title, text, kind='': out.append({'key': key, 'level': level, 'title': title, 'text': text, 'kind': kind})
    start = datetime.fromisoformat(row['starts_at'])
    active = row['status'] in ('confirmada', 'reprogramada', 'solicitada')
    if active and start + timedelta(minutes=row['duration_minutes']) < now:
        add('vencida', 'alta', 'Cita vencida', 'La hora ya pasó y sigue «%s». Registra la atención, la inasistencia o reprográmala.' % appointments.STATUSES[row['status']])
    if row['status'] == 'no_asistio':
        link = no_show.latest(c, row['id'])
        if link and link['revoked_at'] and not link['used_at']:
            add('enlace_revocado', 'media', 'Enlace anulado', 'El último enlace de reagendamiento está anulado. Envía uno nuevo si el cliente quiere otra fecha.', 'enlace')
        elif link and not link['used_at'] and datetime.fromisoformat(link['expires_at']) < now:
            add('enlace_vencido', 'media', 'Enlace vencido', 'El enlace de reagendamiento venció sin usarse. Envía uno nuevo.', 'enlace')
        elif link and not link['used_at']:
            add('enlace_vigente', 'baja', 'Enlace vigente', 'El cliente tiene un enlace de reagendamiento sin usar.')
        else:
            add('inasistencia', 'alta', 'El cliente no asistió', 'Puedes reprogramar, enviar el enlace de reagendamiento o reactivar la cita si se cerró por error.', 'enlace')
    failed = [m for m in (communications(c, row) if messages is None else messages) if m['status'] == 'fallido']
    if failed:
        add('comunicacion_fallida', 'alta', 'Comunicación fallida', '%s por %s: %s' % (failed[0]['label'], 'WhatsApp' if failed[0]['channel'] == 'whatsapp' else 'correo', failed[0]['detail'] or 'sin detalle'))
    missing = [label for label, bad in (('celular válido', not wa.number_for(row['phone'])), ('correo', not (row['email'] or '').strip())) if bad]
    if missing and (active or row['status'] == 'no_asistio'):
        add('contacto', 'media', 'Contacto incompleto', 'Falta %s del cliente.' % ' y '.join(missing))
    if not row['communications_consent'] and (active or row['status'] == 'no_asistio'):
        add('consentimiento', 'media', 'Sin autorización de avisos', 'El cliente no autorizó comunicaciones de la cita: no se le envía nada sin su permiso.')
    kind = recommended(c, row, now)
    if kind and not out and not applies(c, row, kind, now) and not duplicate(c, row, kind, now)[0]:
        add('recomendacion', 'baja', 'Mensaje sugerido', '%s es el aviso que corresponde al estado actual.' % KINDS[kind][0], kind)
    return out


def overview(c, now):
    """Para ADI Executive Intelligence: citas que necesitan atención, solo con su código. Una consulta: no recorre cita por cita."""
    out = {'vencidas': [], 'inasistencias': [], 'fallidas': [], 'contacto': []}
    current, floor = appointments.stamp(now), appointments.stamp(now - timedelta(days=30))
    rows = c.execute(
        "SELECT a.public_code,a.status,a.starts_at,a.duration_minutes,a.phone,a.email,"
        "EXISTS(SELECT 1 FROM appointment_reschedule_links l WHERE l.appointment_id=a.id AND l.used_at='' AND l.revoked_at='' AND l.expires_at>=?) live_link,"
        "(EXISTS(SELECT 1 FROM appointment_mail m WHERE m.appointment_id=a.id AND m.result='failed') OR EXISTS(SELECT 1 FROM whatsapp_outbox w WHERE w.appointment_id=a.id AND w.status='fallido')) failed "
        "FROM appointments a WHERE a.deleted_at IS NULL AND a.starts_at>=? AND a.status IN ('solicitada','confirmada','reprogramada','no_asistio') ORDER BY a.starts_at LIMIT 500", (current, floor)).fetchall()
    for r in rows:
        if r['status'] == 'no_asistio':
            if not r['live_link']:
                out['inasistencias'].append(r['public_code'])
        elif datetime.fromisoformat(r['starts_at']) + timedelta(minutes=r['duration_minutes']) < now:
            out['vencidas'].append(r['public_code'])
        if r['failed']:
            out['fallidas'].append(r['public_code'])
        if not (r['email'] or '').strip() or not wa.number_for(r['phone']):
            out['contacto'].append(r['public_code'])
    return out
