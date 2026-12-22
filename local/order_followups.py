"""Centro de seguimiento técnico y comunicación con el cliente de cada orden.

- Seguimientos con tipo, nota interna (solo el taller), mensaje para el cliente (visible solo si se marca), próxima acción, prioridad,
  presupuesto relacionado y evidencias. Son inmutables: una corrección es otro seguimiento que referencia al anterior. Cada uno deja su
  evento en el historial de la orden (order_history), así el seguimiento del inicio y las órdenes antiguas no cambian.
- Mensajes al cliente con plantillas y datos reales (sin la nota interna). «Preparado» no es un envío: solo el proveedor (WhatsApp Business)
  o el servidor de correo confirman «enviado»; «entregado» y «leído» llegan únicamente por el aviso del proveedor.
- WhatsApp Business (API de Meta) por variables de entorno: WHATSAPP_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_APP_SECRET y
  WHATSAPP_VERIFY_TOKEN; WHATSAPP_TEMPLATE_NAME (y WHATSAPP_TEMPLATE_LANG, «es» por defecto) para la plantilla aprobada de fuera de las 24 h.
  Sin configurar, solo hay opción manual (abrir WhatsApp), registrada como «preparado».
- La ventana «Comunicación con el cliente» recupera el último seguimiento comunicable (sources/compose); los registros técnicos anteriores
  del historial eran internos y solo se usan si el técnico los elige expresamente."""
import base64
import hashlib
import hmac
import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

import order_workspace

# Tipos de seguimiento: etiqueta, grupo del historial y estado de la orden con el que se relaciona (solo como referencia; no lo cambia).
KINDS = {
    'recepcion': ('Recepción y evaluación', 'tecnico', 'pendiente'), 'diagnostico': ('Diagnóstico técnico', 'tecnico', 'reparacion'),
    'novedad': ('Novedad de reparación', 'tecnico', 'reparacion'), 'repuesto': ('Esperando repuesto', 'tecnico', 'reparacion'),
    'presupuesto_enviado': ('Presupuesto enviado', 'autorizacion', 'presupuesto'), 'esperando_autorizacion': ('Esperando autorización', 'autorizacion', 'esperando_cliente'),
    'presupuesto_aprobado': ('Presupuesto aprobado', 'autorizacion', 'reparacion'), 'presupuesto_rechazado': ('Presupuesto rechazado', 'autorizacion', 'esperando_cliente'),
    'reparacion': ('Reparación en proceso', 'tecnico', 'reparacion'), 'pruebas': ('Pruebas de funcionamiento', 'tecnico', 'reparacion'),
    'finalizado': ('Servicio finalizado', 'tecnico', 'listo'), 'listo_entrega': ('Listo para entregar', 'tecnico', 'listo'),
    'comunicacion': ('Comunicación con cliente', 'comunicacion', ''), 'incidencia': ('Incidencia o garantía', 'incidencia', ''),
    'pago': ('Pago registrado', 'pago', ''), 'entrega': ('Entrega del equipo', 'tecnico', 'entregado'),
    # Seguimiento Técnico Premium 5.0 (v1.30.9): tipos especializados. Ninguno tiene regla de cambio de estado (repair_status): el estado
    # de la orden solo cambia con las reglas existentes; aquí solo se sugiere.
    'diagnostico_electronico': ('Diagnóstico electrónico', 'tecnico', ''), 'mant_preventivo': ('Mantenimiento preventivo', 'tecnico', ''),
    'mant_correctivo': ('Mantenimiento correctivo', 'tecnico', ''), 'placa_madre': ('Reparación de placa madre', 'tecnico', ''),
    'microelectronica': ('Microelectrónica', 'tecnico', ''), 'bios': ('Programación de BIOS', 'tecnico', ''),
    'software': ('Instalación de software', 'tecnico', ''), 'componentes': ('Reemplazo de componentes', 'tecnico', ''),
    'solicitud_autorizacion': ('Solicitud de autorización', 'autorizacion', ''), 'repuesto_recibido': ('Repuesto recibido', 'tecnico', ''),
    'control_calidad': ('Control de calidad', 'tecnico', ''), 'garantia': ('Seguimiento de garantía', 'incidencia', ''),
    'seguimiento_pago': ('Seguimiento de pago', 'pago', ''), 'notificacion_retiro': ('Notificación de retiro', 'comunicacion', ''),
}
# Campos técnicos internos complementarios (tabla order_followup_details, migración 152). Nunca se publican ni se envían al cliente.
DETAIL_FIELDS = {'procedures': ('Procedimientos realizados', 1500), 'components': ('Componentes afectados', 800), 'measurements': ('Mediciones electrónicas', 800),
                 'tests': ('Pruebas realizadas', 800), 'results': ('Resultados obtenidos', 800), 'parts_used': ('Repuestos utilizados', 800),
                 'tech_recommendations': ('Recomendaciones técnicas', 800), 'next_procedure': ('Próximo procedimiento', 500)}


CLIENT_SECRET = re.compile(r'(?i)\b(clave|contraseñ[ao]|password|pin|usuario y clave)\b[^\n:=]{0,25}[:=]\s*\S+')


def client_secret(text):
    """ADI Privacy Guard para lo que ve el cliente: contraseñas o claves con su valor y datos de tarjeta (mismos patrones que
    adi_privacy_guard). No bloquea correos, teléfonos, series ni IMEI, que son datos legítimos del servicio."""
    import adi_privacy_guard
    return bool(CLIENT_SECRET.search(text or '')) or any(p.search(text or '') for p in adi_privacy_guard.SENSITIVE_PATTERNS[:2])


def has_details(c):
    return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='order_followup_details'").fetchone())
PRIORITIES = {'baja': 'Baja', 'normal': 'Normal', 'alta': 'Alta', 'urgente': 'Urgente'}
TEMPLATES = {
    'diagnostico': 'Diagnóstico técnico', 'novedad': 'Novedad importante', 'reparacion': 'Reparación en proceso', 'repuesto': 'Repuesto necesario',
    'presupuesto': 'Presupuesto pendiente', 'autorizacion': 'Solicitud de autorización', 'completado': 'Reparación terminada', 'pruebas': 'Pruebas realizadas',
    'listo': 'Equipo listo para retirar', 'recordatorio': 'Recordatorio de retiro', 'recepcion': 'Recepción del equipo', 'estado': 'Estado de la orden',
    'pago': 'Recordatorio de pago',
}
META_TEMPLATE_BY_KEY = {
    'diagnostico': 'pcdoctor_resultado_tecnico_v1', 'novedad': 'pcdoctor_novedad_importante',
    'reparacion': 'pcdoctor_reparacion_en_proceso', 'repuesto': 'pcdoctor_repuesto_necesario',
    'presupuesto': 'pcdoctor_presupuesto_pendiente', 'autorizacion': 'pcdoctor_solicitud_autorizacion',
    'completado': 'pcdoctor_reparacion_terminada', 'pruebas': 'pcdoctor_pruebas_realizadas',
    'listo': 'pcdoctor_equipo_listo_retirar', 'recordatorio': 'pcdoctor_recordatorio_retiro',
    'recepcion': 'pcdoctor_recepcion_equipo', 'estado': 'pcdoctor_actualizacion_servicio',
    'pago': 'pcdoctor_recordatorio_pago',
}
# Nombres anteriores de plantillas que ya no se envían: un borrador guardado con ese nombre usa la plantilla vigente.
# 1.28.1: «pcdoctor_diagnostico_tecnico» fallaba con el error #131008 de Meta (faltaba un parámetro obligatorio).
LEGACY_META_TEMPLATES = {'pcdoctor_diagnostico_tecnico': 'diagnostico'}
# Plantilla sugerida según el tipo del seguimiento que se comunica.
TEMPLATE_FOR_KIND = {'recepcion': 'novedad', 'diagnostico': 'diagnostico', 'novedad': 'novedad', 'repuesto': 'repuesto', 'presupuesto_enviado': 'presupuesto',
                     'esperando_autorizacion': 'autorizacion', 'presupuesto_aprobado': 'reparacion', 'presupuesto_rechazado': 'novedad', 'reparacion': 'reparacion',
                     'pruebas': 'pruebas', 'finalizado': 'completado', 'listo_entrega': 'listo', 'comunicacion': 'novedad', 'incidencia': 'novedad', 'pago': 'novedad',
                     'entrega': 'novedad', 'diagnostico_electronico': 'diagnostico', 'mant_preventivo': 'reparacion', 'mant_correctivo': 'reparacion',
                     'placa_madre': 'reparacion', 'microelectronica': 'reparacion', 'bios': 'reparacion', 'software': 'reparacion', 'componentes': 'reparacion',
                     'solicitud_autorizacion': 'autorizacion', 'repuesto_recibido': 'reparacion', 'control_calidad': 'pruebas', 'garantia': 'novedad',
                     'seguimiento_pago': 'pago', 'notificacion_retiro': 'recordatorio'}
INTRO = {
    'diagnostico': 'Le informamos que realizamos el diagnóstico de su equipo {device}, orden de servicio {code}.',
    'novedad': 'Le escribimos para informarle una novedad sobre su equipo {device}, orden de servicio {code}.',
    'reparacion': 'Le informamos que la reparación de su equipo {device}, orden de servicio {code}, se encuentra en proceso.',
    'repuesto': 'Le informamos que la reparación de su equipo {device}, orden de servicio {code}, requiere un repuesto.',
    'presupuesto': 'El presupuesto de su equipo {device}, orden de servicio {code}, está listo para su revisión.',
    'autorizacion': 'Le escribimos respecto a su equipo {device}, orden de servicio {code}.',
    'completado': 'Le informamos que terminamos la reparación de su equipo {device}, orden de servicio {code}.',
    'pruebas': 'Le informamos que realizamos las pruebas de funcionamiento de su equipo {device}, orden de servicio {code}.',
    'listo': 'Su equipo {device}, orden de servicio {code}, está listo para retirar en nuestro local.',
    'recordatorio': 'Le recordamos que su equipo {device}, orden de servicio {code}, está listo y espera su retiro en nuestro local.',
    'recepcion': 'Le confirmamos que recibimos su equipo {device} con la orden de servicio {code}.',
    'estado': 'Le informamos que la orden de servicio {code} de su equipo {device} se encuentra en estado: {status}.',
    'pago': 'Le recordamos el valor pendiente de la orden de servicio {code} de su equipo {device}.',
}
CLOSING = {
    'diagnostico': ['Le mantendremos informado sobre el avance.'], 'novedad': ['Le mantendremos informado sobre el avance.'],
    'reparacion': ['Le mantendremos informado sobre el avance.'], 'repuesto': ['Le avisaremos en cuanto el repuesto esté disponible.'],
    'presupuesto': ['Quedamos atentos a su aprobación para continuar.'], 'autorizacion': ['Para continuar necesitamos su autorización.', 'Quedamos atentos a su respuesta.'],
    'completado': ['Le mantendremos informado sobre la entrega.'], 'pruebas': ['Le mantendremos informado sobre el avance.'],
    'listo': ['Al retirarlo, por favor presente su comprobante de recepción.'], 'recordatorio': ['Al retirarlo, por favor presente su comprobante de recepción.'],
    'recepcion': ['Le mantendremos informado sobre el avance.'], 'estado': ['Le mantendremos informado sobre el avance.'], 'pago': ['Gracias por su atención.'],
}
NEEDS_NEWS = ('diagnostico', 'novedad', 'autorizacion', 'pruebas', 'repuesto')  # sin novedad elegida, el borrador lleva un espacio a completar
PLACEHOLDER = '[Escriba aquí la novedad para el cliente]'
COST_BY_DEFAULT = ('autorizacion', 'presupuesto')
# Comentarios que el propio sistema deja en el historial (correos, enlaces, decisiones de presupuesto): no son novedades técnicas.
SYSTEM_NOTES = ('Comprobante de recepción enviado', 'Aviso de autorización enviado', 'Enlace de autorización enviado', 'Presupuesto ', 'Autorización electrónica del cliente')
MAX_FILES = 3
MAX_FILE_BYTES = 900_000
MIMES = {b'\xff\xd8\xff': 'image/jpeg', b'\x89PNG\r\n\x1a\n': 'image/png', b'%PDF-': 'application/pdf'}
TRANSPORT = None  # en pruebas: función (url, cabeceras, cuerpo) -> (estado HTTP, dict) que sustituye a la API de WhatsApp


class FollowupError(ValueError):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status, self.fields = status, fields or {}


def stamp(now):
    return now.isoformat(timespec='seconds')


def _text(value, limit):
    return re.sub(r'[ \t]+', ' ', str(value or '')).strip()[:limit]


def _mime(raw):
    for magic, mime in MIMES.items():
        if raw.startswith(magic):
            return mime
    if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP':
        return 'image/webp'
    return ''


def _order(c, oid):
    row = c.execute("SELECT o.id,o.code,o.status,s.label status_label,o.problem,o.findings,o.recommendations,c.name client,c.email,c.phone,d.brand,d.model,"
                    "COALESCE((SELECT name FROM users WHERE id=o.assigned_to),'') technician,"
                    "COALESCE(NULLIF(d.kind,''),d.category) kind FROM orders o JOIN statuses s ON s.code=o.status JOIN devices d ON d.id=o.device_id "
                    "JOIN clients c ON c.id=d.client_id WHERE o.id=?", (oid,)).fetchone()
    if not row:
        raise FollowupError('Orden no disponible.', 404)
    return row


# ---- Seguimientos --------------------------------------------------------------------------------------------------------------------

def create(c, oid, data, user, now):
    """Registra un seguimiento (y su evento en el historial). Idempotente con request_key: un doble clic no lo duplica."""
    if user['role'] not in ('administrador', 'tecnico'):
        raise FollowupError('Acceso no permitido.', 403)
    order = _order(c, oid)
    key = _text(data.get('request_key'), 64)
    if key:
        if not re.fullmatch(r'[A-Za-z0-9-]{16,64}', key):
            raise FollowupError('Solicitud no válida. Recarga la página.')
        same = c.execute('SELECT id FROM order_followups WHERE request_key=?', (key,)).fetchone()
        if same:
            return same['id']
    kind = str(data.get('kind', ''))
    if kind not in KINDS:
        raise FollowupError('Elige el tipo de seguimiento.', 400, {'kind': 'Tipo no válido.'})
    internal = str(data.get('internal_note', '') or '').strip()[:2000]
    observations = str(data.get('observations', '') or '').strip()[:1500]
    diagnosis = str(data.get('diagnosis', '') or '').strip()[:1500]
    message = str(data.get('client_message', '') or '').strip()[:1500]
    recommendation = str(data.get('recommendation', '') or '').strip()[:800]
    details = {k: str(data.get(k, '') or '').strip()[:size] for k, (_, size) in DETAIL_FIELDS.items()} if has_details(c) else {}
    details = {k: v for k, v in details.items() if v}
    if not internal and not message and not recommendation and not diagnosis and not observations and not details:
        raise FollowupError('Escribe la descripción técnica o el mensaje para el cliente.', 400, {'internal_note': 'Obligatorio.'})
    leaks = {name: 'Parece incluir una contraseña, clave o dato de tarjeta.' for name, text in (('client_message', message), ('recommendation', recommendation)) if client_secret(text)}
    if leaks:
        raise FollowupError('ADI Privacy Guard: lo que se comunica al cliente no puede incluir contraseñas, claves ni datos de tarjeta. Quítalos antes de guardar.', 400, leaks)
    owner = None
    if str(data.get('next_owner_id', '') or '').isdigit():
        owner = c.execute("SELECT id FROM users WHERE id=? AND active=1 AND role IN ('administrador','tecnico')", (int(data['next_owner_id']),)).fetchone()
        if not owner:
            raise FollowupError('Elige un responsable activo del taller.', 400, {'next_owner_id': 'Responsable no válido.'})
    reminder = 1 if str(data.get('next_reminder', '')) in ('1', 'true') and str(data.get('next_date', '') or '').strip() else 0
    part = None
    if str(data.get('part_request_id', '') or '').isdigit():
        part = c.execute('SELECT * FROM order_part_requests WHERE id=? AND order_id=?', (int(data['part_request_id']), oid)).fetchone()
        if not part:
            raise FollowupError('El repuesto no pertenece a esta orden.', 400, {'part_request_id': 'No válido.'})
    visible = 1 if str(data.get('client_visible', '')) in ('1', 'true') and (message or recommendation) else 0
    next_action = _text(data.get('next_action'), 200)
    next_date = str(data.get('next_date', '') or '').strip()
    if next_date:
        try:
            if date.fromisoformat(next_date) < now.date():
                raise FollowupError('La fecha de seguimiento no puede ser anterior a hoy.', 400, {'next_date': 'Fecha pasada.'})
        except ValueError:
            raise FollowupError('Fecha de seguimiento no válida.', 400, {'next_date': 'Fecha no válida.'})
    priority = str(data.get('priority', 'normal') or 'normal')
    if priority not in PRIORITIES:
        raise FollowupError('Prioridad no válida.', 400, {'priority': 'Prioridad no válida.'})
    quote = None
    if str(data.get('quote_id', '') or '').isdigit():
        quote = c.execute('SELECT id FROM quotes WHERE id=? AND order_id=?', (int(data['quote_id']), oid)).fetchone()
        if not quote:
            raise FollowupError('El presupuesto no pertenece a esta orden.', 400, {'quote_id': 'No válido.'})
    corrects = None
    if str(data.get('corrects_id', '') or '').isdigit():
        corrects = c.execute('SELECT id FROM order_followups WHERE id=? AND order_id=?', (int(data['corrects_id']), oid)).fetchone()
        if not corrects:
            raise FollowupError('El seguimiento a corregir no pertenece a esta orden.', 400)
    import order_evidence
    try:
        items = json.loads(data.get('files', '[]')) if isinstance(data.get('files', '[]'), str) else (data.get('files') or [])
    except ValueError:
        raise FollowupError('Adjuntos no válidos.', 400, {'files': 'No válidos.'})
    if not isinstance(items, list):
        raise FollowupError('Adjuntos no válidos.', 400, {'files': 'No válidos.'})
    uploads = order_evidence.uploads_in(items)
    if len(items) > order_evidence.max_files(c):
        raise FollowupError('Adjunta como máximo %d archivos por seguimiento.' % order_evidence.max_files(c), 400, {'files': 'Demasiados archivos.'})
    files = _files([i for i in items if not (isinstance(i, dict) and i.get('upload'))])
    label = KINDS[kind][0]
    summary = label + (': ' + (internal or diagnosis or observations) if (internal or diagnosis or observations) else (': ' + (message or recommendation)))
    if corrects:
        summary = 'Corrección del seguimiento #%d · %s' % (corrects['id'], summary)
    order_workspace.event(c, oid, user['id'], now, 'follow_up', summary[:2000])
    history_id = c.execute('SELECT MAX(id) FROM order_history WHERE order_id=?', (oid,)).fetchone()[0]
    fid = c.execute('INSERT INTO order_followups(order_id,history_id,kind,internal_note,client_message,recommendation,client_visible,status_code,next_action,next_date,'
                    'priority,quote_id,corrects_id,request_key,created_by,created_at,observations,diagnosis,next_owner_id,next_reminder,part_request_id'+(',part_step' if part else '')+') VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?'+(',?' if part else '')+')',
                    (oid, history_id, kind, internal, message, recommendation, visible, order['status'], next_action, next_date, priority, quote['id'] if quote else None,
                     corrects['id'] if corrects else None, key or None, user['id'], stamp(now), observations, diagnosis, owner['id'] if owner else None, reminder,
                     # La evidencia de un repuesto queda asociada a la etapa en la que se registró (el paso logístico detallado si hay tipo de envío).
                     *((part['id'], __import__('order_part_requests').fine(part)) if part else (None,)))).lastrowid
    if details:
        c.execute('INSERT INTO order_followup_details(followup_id,' + ','.join(details) + ',created_at) VALUES (?' + ',?' * len(details) + ',?)',
                  (fid, *details.values(), stamp(now)))
    try:
        order_evidence.attach(c, oid, fid, uploads, user, now)
    except order_evidence.EvidenceError as error:
        raise FollowupError(str(error), error.status, error.fields)
    order_evidence.draft_discard(c, oid, user)
    for f in files:
        try:
            name = order_evidence.evidence_name(c, oid, fid, f['mime'], f.get('custom', ''))
        except order_evidence.EvidenceError as error:
            raise FollowupError(str(error), error.status, error.fields)
        c.execute('INSERT INTO order_followup_files(followup_id,order_id,name,mime,size,sha256,visible_to_client,data,created_by,created_at,original_name) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                  (fid, oid, name, f['mime'], f['size'], f['sha256'], f['visible'], f['data'], user['id'], stamp(now), f['name']))
    c.execute('UPDATE orders SET updated_at=?,revision=revision+1 WHERE id=?', (now.isoformat(timespec='microseconds'), oid))
    # 1.5.257: un seguimiento técnico real (diagnóstico, reparación, repuesto, pruebas, finalizado) mueve el estado si corresponde. Una
    # corrección de un seguimiento anterior no mueve nada.
    if not corrects:
        import repair_status
        repair_status.auto(c, oid, 'followup:' + kind, now, user['id'])
    return fid


def _files(raw):
    try:
        items = json.loads(raw) if isinstance(raw, str) else (raw or [])
    except ValueError:
        raise FollowupError('Adjuntos no válidos.', 400, {'files': 'No válidos.'})
    if not isinstance(items, list) or len(items) > 10:
        raise FollowupError('Adjunta como máximo %d archivos por seguimiento.' % MAX_FILES, 400, {'files': 'Demasiados archivos.'})
    out = []
    for item in items:
        if not isinstance(item, dict):
            raise FollowupError('Adjuntos no válidos.', 400, {'files': 'No válidos.'})
        try:
            raw_bytes = base64.b64decode(str(item.get('data', '')).split(',')[-1], validate=True)
        except (ValueError, TypeError):
            raise FollowupError('Un adjunto está dañado.', 400, {'files': 'Archivo dañado.'})
        mime = _mime(raw_bytes)
        if not mime:
            raise FollowupError('Solo se admiten fotografías (JPG, PNG, WEBP) e informes PDF.', 400, {'files': 'Tipo no admitido.'})
        if len(raw_bytes) > MAX_FILE_BYTES:
            raise FollowupError('Cada archivo puede pesar como máximo 900 KB.', 400, {'files': 'Archivo demasiado grande.'})
        name = re.sub(r'[^\w .()-]', '', str(item.get('name', '') or 'evidencia'))[:80] or 'evidencia'
        out.append({'name': name, 'mime': mime, 'size': len(raw_bytes), 'sha256': hashlib.sha256(raw_bytes).hexdigest(),
                    'visible': 1 if str(item.get('visible', '')) in ('1', 'true') else 0, 'data': base64.b64encode(raw_bytes).decode(),
                    'custom': str(item.get('filename', '') or '')[:160]})
    return out


def listing(c, oid):
    """Seguimientos de la orden con sus evidencias (sin contenido) y sus mensajes."""
    rows = [dict(r) for r in c.execute("SELECT f.*,COALESCE(u.name,'') actor,q.code quote_code FROM order_followups f LEFT JOIN users u ON u.id=f.created_by "
                                       "LEFT JOIN quotes q ON q.id=f.quote_id WHERE f.order_id=? ORDER BY f.id DESC", (oid,))]
    import order_evidence
    files, state = {}, order_evidence.states(c, oid)
    meta = {r['file_id']: dict(r) for r in c.execute('SELECT m.file_id,m.category,m.description,m.position FROM order_followup_file_meta m JOIN order_followup_files f ON f.id=m.file_id WHERE f.order_id=?', (oid,))} if order_evidence.has_meta(c) else {}
    for r in c.execute("SELECT id,followup_id,name,original_name,mime,size,sha256,visible_to_client,created_at,storage,thumb!='' has_thumb FROM order_followup_files WHERE order_id=? ORDER BY id", (oid,)):
        st = state[r['id']]
        files.setdefault(r['followup_id'], []).append(dict(r, visible=bool(st['visible']), retired=bool(st['retired']), retired_reason=st['reason'], changed_at=st['changed_at'],
                                                           changed_by=st['changed_by'], has_thumb=bool(r['has_thumb']),
                                                           category=meta.get(r['id'], {}).get('category', ''), category_label=order_evidence.CATEGORIES.get(meta.get(r['id'], {}).get('category', ''), ''),
                                                           description=meta.get(r['id'], {}).get('description', ''), position=meta.get(r['id'], {}).get('position', 0)))
    for group in files.values():
        group.sort(key=lambda f: (f['position'], f['id']))
    messages = [dict(r, actor=r['actor'] or '', sources=_loads(r['sources']), status_label=message_label(r['channel'], r['status']))
                for r in c.execute("SELECT m.id,m.followup_id,m.channel,m.template,m.recipient,m.subject,m.body,m.status,m.provider_id,m.error,m.attempts,m.sources,"
                                   "m.created_at,m.updated_at,u.name actor FROM order_messages m LEFT JOIN users u ON u.id=m.created_by WHERE m.order_id=? ORDER BY m.id DESC", (oid,))]
    for r in rows:
        r.update(kind_label=KINDS.get(r['kind'], (r['kind'],))[0], group=KINDS.get(r['kind'], ('', 'tecnico'))[1], priority_label=PRIORITIES.get(r['priority'], r['priority']),
                 files=files.get(r['id'], []), messages=[m for m in messages if m['followup_id'] == r['id']])
    owners = {r[0]: r[1] for r in c.execute('SELECT id,name FROM users')}
    extra = {}
    if has_details(c):
        extra = {r['followup_id']: {k: r[k] for k in DETAIL_FIELDS if r[k]} for r in c.execute(
            'SELECT d.* FROM order_followup_details d JOIN order_followups f ON f.id=d.followup_id WHERE f.order_id=?', (oid,))}
    for r in rows:
        r['next_owner'] = owners.get(r.get('next_owner_id'), '')
        r['details'] = extra.get(r['id'], {})
    return {'followups': rows, 'messages': messages, 'limits': order_evidence.limits(c),
            'staff': [dict(r) for r in c.execute("SELECT id,name,role FROM users WHERE active=1 AND role IN ('administrador','tecnico') ORDER BY name")], 'kinds': {k: {'label': v[0], 'group': v[1], 'status': v[2]} for k, v in KINDS.items()}, 'priorities': PRIORITIES,
            'detail_fields': {k: v[0] for k, v in DETAIL_FIELDS.items()} if has_details(c) else {},
            'evidence_categories': order_evidence.CATEGORIES if order_evidence.has_meta(c) else {}, 'templates': TEMPLATES, 'template_for_kind': TEMPLATE_FOR_KIND, 'sources': sources(c, oid), 'whatsapp': dict(whatsapp_status(), **whatsapp_window(c, oid))}


def _loads(raw):
    try:
        value = json.loads(raw or '[]')
    except ValueError:
        return []
    return value if isinstance(value, list) else []


def message_label(channel, status):
    """Estado legible de una comunicación: una apertura manual de WhatsApp o un texto copiado nunca se presentan como enviados."""
    if status == 'preparado':
        return 'Abierto en WhatsApp (manual, sin confirmación)' if channel == 'whatsapp_manual' else 'Preparado (copiado, no enviado)'
    if status == 'enviado' and channel == 'correo':
        return 'Enviado (aceptado por el servidor de correo)'
    return {'enviado': 'Enviado', 'entregado': 'Entregado', 'leido': 'Leído', 'error': 'Fallido'}.get(status, status)


def _superseded(c, oid):
    """Seguimientos cuyo texto para el cliente fue corregido. Una corrección solo de la nota interna no invalida lo que se le comunicó."""
    return {r['corrects_id']: r['id'] for r in c.execute("SELECT id,corrects_id FROM order_followups WHERE order_id=? AND corrects_id IS NOT NULL "
                                                         "AND (client_message!='' OR recommendation!='') ORDER BY id", (oid,))}


def sources(c, oid):
    """Lo que puede usarse para redactar un mensaje, del más reciente al más antiguo. Un seguimiento es comunicable si tiene mensaje o
    recomendación para el cliente; su nota interna nunca se ofrece. Los comentarios técnicos anteriores al centro de seguimiento quedaron en el
    historial como registros internos: se listan para que el técnico decida, pero nunca se usan de forma automática."""
    out = []
    superseded = _superseded(c, oid)
    for r in c.execute("SELECT f.id,f.kind,f.client_message,f.recommendation,f.quote_id,f.created_at,COALESCE(u.name,'') actor FROM order_followups f "
                       "LEFT JOIN users u ON u.id=f.created_by WHERE f.order_id=? ORDER BY f.id DESC", (oid,)):
        label, group = KINDS.get(r['kind'], (r['kind'], 'tecnico'))[:2]
        text = ' '.join(x for x in (r['client_message'], r['recommendation']) if x)
        out.append({'type': 'followup', 'id': r['id'], 'at': r['created_at'], 'kind': r['kind'], 'label': label, 'group': group, 'actor': r['actor'],
                    'summary': text[:220] if text else 'Solo nota interna: no se comunica.', 'communicable': bool(text), 'quote_id': r['quote_id'],
                    'superseded_by': superseded.get(r['id']), 'auto': bool(text) and group != 'pago' and r['id'] not in superseded})
    linked = {r[0] for r in c.execute('SELECT history_id FROM order_followups WHERE order_id=? AND history_id IS NOT NULL', (oid,))}
    for r in c.execute("SELECT h.id,h.occurred_at,h.comment,COALESCE(u.name,'') actor FROM order_history h LEFT JOIN users u ON u.id=h.actor_id "
                       "WHERE h.order_id=? AND h.event='follow_up' AND h.actor_id IS NOT NULL AND TRIM(h.comment)!='' ORDER BY h.id DESC", (oid,)):
        if r['id'] in linked or r['comment'].startswith(SYSTEM_NOTES):
            continue
        out.append({'type': 'history', 'id': r['id'], 'at': r['occurred_at'], 'kind': 'historial', 'label': 'Registro técnico anterior (interno)', 'group': 'tecnico',
                    'actor': r['actor'], 'summary': r['comment'][:220], 'text': r['comment'], 'communicable': False, 'quote_id': None, 'superseded_by': None, 'auto': False})
    out.sort(key=_when, reverse=True)
    return out


def _when(s):
    """Orden cronológico real: el historial guarda microsegundos y los seguimientos, segundos (comparar los textos los desordena)."""
    try:
        at = datetime.fromisoformat(s['at']).replace(microsecond=0)
    except ValueError:
        at = datetime.min
    return (at.timestamp() if at.tzinfo else 0, s['type'] == 'followup', s['id'])


def file_for(c, oid, file_id):
    row = c.execute('SELECT name,mime,data FROM order_followup_files WHERE id=? AND order_id=?', (file_id, oid)).fetchone()
    if not row:
        raise FollowupError('Archivo no disponible.', 404)
    return row['name'], row['mime'], base64.b64decode(row['data'])


def public_updates(c, oid, limit=10, *, kinds=None):
    """Mensajes visibles y vigentes de la orden. El informe puede acotar los tipos técnicos."""
    corrected = _superseded(c, oid)
    sql = ("SELECT id,kind,client_message,recommendation,created_at FROM order_followups WHERE order_id=? AND client_visible=1 "
           "AND (client_message!='' OR recommendation!='')")
    args = (oid,)
    if kinds is not None:
        if not kinds:
            return []
        sql += ' AND kind IN (' + ','.join('?' for _ in kinds) + ')'
        args += tuple(kinds)
    rows = c.execute(sql + ' ORDER BY id DESC', args).fetchall()
    entries = [{'label': KINDS.get(r['kind'], (r['kind'],))[0], 'message': '\n'.join(
        x for x in (r['client_message'], r['recommendation']) if x), 'at': r['created_at'],
        **({'kind': r['kind'], 'client_message': r['client_message'], 'recommendation': r['recommendation']} if kinds is not None else {})}
        for r in rows if r['id'] not in corrected]
    return entries[:limit]


# ---- Mensajes al cliente ---------------------------------------------------------------------------------------------------------------

def _norm(text):
    return re.sub(r'[\W_]+', ' ', text.casefold()).strip()


GREETING = re.compile(r'^\s*(estimad[oa]s?|señor(a|es)?|sr\.|sra\.|hola|buen(os|as) (días|tardes|noches))\b.{0,80}$', re.I)
COURTESY = re.compile(r'^\s*(reciban? un cordial saludo|agradecemos su (confianza|preferencia)|quedamos atentos|saludos|atentamente|cordialmente|'
                      r'gracias por|pc-doctor( s\.a\.)?\.?\s*$|servicio t[ée]cnico especializado|departamento (de servicio )?t[ée]cnico)', re.I)


def _strip_letter(text):
    """Si la novedad se escribió como carta completa, quita su saludo, su despedida y su firma: el mensaje ya los lleva."""
    lines = (text or '').strip().splitlines()
    while lines and (not lines[0].strip() or GREETING.match(lines[0]) or COURTESY.match(lines[0])):
        lines.pop(0)
    while lines and (not lines[-1].strip() or COURTESY.match(lines[-1]) or GREETING.match(lines[-1])):
        lines.pop()
    return '\n'.join(lines)


def _paragraphs(texts, seen):
    """Une las novedades elegidas sin repetir frases: la misma frase en dos seguimientos aparece una sola vez."""
    out = []
    for text in texts:
        kept = []
        for line in re.split(r'\n+', _strip_letter(text)):
            fresh = [p for p in re.split(r'(?<=[.!?])\s+', line.strip()) if _norm(p) and _norm(p) not in seen]
            seen.update(_norm(p) for p in fresh)
            if fresh:
                kept.append(' '.join(fresh))
        if kept:
            paragraph = '\n'.join(kept)
            out.append(paragraph if paragraph[-1] in '.!?:' else paragraph + '.')
    return out


def _cost(c, oid, quote_id=None):
    """Valor del presupuesto que se podría comunicar. Por defecto solo el de un presupuesto enviado que espera respuesta (en las plantillas de
    autorización y presupuesto); en borrador aún puede cambiar y uno ya aprobado no se vuelve a pedir: se incluyen solo si se marca. Cancelado
    o rechazado, nunca."""
    try:
        import quotes
        versions = quotes.for_order(c, oid)['versions']
    except Exception:
        return None
    q = next((v for v in versions if v['id'] == quote_id), None) if quote_id else next((v for v in versions if v['status'] != 'cancelado'), None)
    if not q or q['status'] in ('cancelado', 'rechazado'):
        return None
    approved = q['status'] in ('aprobado', 'parcial')
    cents = q['approved_cents'] if approved else q['quoted_cents']
    if not cents:
        return None
    return {'quote_id': q['id'], 'code': q['code'], 'status': q['status'], 'status_label': q['status_label'], 'cents': cents, 'amount': quotes_usd(cents),
            'label': 'Valor autorizado' if approved else 'Costo propuesto', 'draft': q['status'] == 'borrador', 'approved': approved,
            'default': q['status'] in ('enviado', 'modificacion')}  # por defecto solo un presupuesto enviado y pendiente de respuesta


def _first_name(client):
    client = (client or '').strip()
    if not client:
        return 'cliente'
    if re.search(r'\b(S\.?A\.?S?|C[ÍI]A\.?|LTDA\.?|EP|CORP\.?)$', client, re.I):  # empresa: su razón social completa
        return client
    return client.split()[0].title()


def compose(c, oid, template, followup_ids=None, history_ids=(), cost=None, order_recommendations=False, tracking_url='', company=None):
    """Borrador con datos reales: cliente, orden, equipo, novedades para el cliente de los seguimientos elegidos (sin repetir frases), sus
    recomendaciones, el costo solo si corresponde y el enlace de seguimiento. Nunca incluye la nota interna de un seguimiento.

    followup_ids=None usa el último seguimiento comunicable; una lista vacía prepara un mensaje manual. history_ids son registros técnicos
    anteriores que el técnico eligió expresamente. cost: None aplica la regla de la plantilla; True o False lo deciden."""
    if template not in TEMPLATES:
        raise FollowupError('Plantilla no válida.', 400, {'template': 'No válida.'})
    o = _order(c, oid)
    available = {(s['type'], s['id']): s for s in sources(c, oid)}
    if followup_ids is None:
        auto = next((s for s in available.values() if s['type'] == 'followup' and s['auto']), None)
        followup_ids = [auto['id']] if auto else []
    chosen = []
    for kind, ids in (('followup', followup_ids), ('history', history_ids)):
        for i in ids:
            s = available.get((kind, int(i)))
            if not s:
                raise FollowupError('Seguimiento no disponible.', 404)
            if kind == 'followup' and not s['communicable']:
                raise FollowupError('Ese seguimiento solo tiene nota interna: no se comunica al cliente.', 400)
            chosen.append(s)
    chosen.sort(key=_when)  # el mensaje se lee en orden cronológico
    rows = {r['id']: r for r in c.execute('SELECT id,client_message,recommendation,quote_id FROM order_followups WHERE order_id=?', (oid,))}
    news, advice = [], []
    for s in chosen:
        if s['type'] == 'followup':
            news.append(rows[s['id']]['client_message'])
            advice.append(rows[s['id']]['recommendation'])
        else:
            news.append(s['text'])
    if order_recommendations and (o['recommendations'] or '').strip():
        advice.append(o['recommendations'])
    seen = set()
    news, advice = _paragraphs(news, seen), _paragraphs(advice, seen)
    quote_id = next((rows[s['id']]['quote_id'] for s in reversed(chosen) if s['type'] == 'followup' and rows[s['id']]['quote_id']), None)
    price = _cost(c, oid, quote_id)
    include = bool(price) and (price['default'] and template in COST_BY_DEFAULT if cost is None else bool(cost))
    company = company or __import__('corporate').settings()
    phone = company.get('whatsapp', '')
    device = ' '.join(x for x in (o['brand'], o['model']) if x)
    intro = (INTRO[template] if device else INTRO[template].replace(' {device}', '')).format(device=device, code=o['code'], status=o['status_label'])
    lines = ['Estimado/a %s:' % _first_name(o['client']), '', 'Reciba un cordial saludo de PC-DOCTOR.', '', intro]
    warnings = []
    for p in news + advice:
        lines += ['', p]
    if not news and template in NEEDS_NEWS:
        lines += ['', PLACEHOLDER]
        warnings.append('Completa la novedad para el cliente antes de enviar.')
    if include:
        lines += ['', '%s: %s.' % (price['label'], price['amount'])]
        if price['draft']:
            warnings.append('El presupuesto %s está en borrador: el valor aún puede cambiar.' % price['code'])
    if template == 'pago':
        # El saldo real de la orden (cobros y anticipos incluidos), no el total del presupuesto.
        import equipment
        account = equipment.finance(c, oid)
        balance = account['order']['balance_cents'] if account else 0
        if balance:
            lines += ['', 'Saldo pendiente: %s.' % quotes_usd(balance)]
        else:
            warnings.append('Esta orden no registra saldo pendiente: revisa si corresponde enviar este recordatorio.')
    closing = CLOSING[template]
    if include and template in ('diagnostico', 'novedad', 'repuesto', 'pruebas'):
        closing = ['Quedamos atentos a su respuesta.']
    for line in closing:
        lines += ['', line]
    if tracking_url:
        from smart_links import action_label
        lines += ['', action_label(tracking_url) or 'Puede revisar el estado de su orden aquí:', '', tracking_url]
    lines += ['', 'PC-DOCTOR', company.get('specialty', 'Servicio Técnico Especializado')] + (['Tel.: ' + phone] if phone else [])
    if any(s['type'] == 'history' for s in chosen):
        warnings.append('Incluye registros técnicos anteriores, que eran internos: revisa que todo se pueda comunicar.')
    return {'body': '\n'.join(lines), 'subject': 'PC-DOCTOR · Orden %s · %s' % (o['code'], TEMPLATES[template]),
            'sources': [{'type': s['type'], 'id': s['id']} for s in chosen], 'cost': price, 'cost_included': include, 'warnings': warnings}


AI_LEAD = re.compile(r'^\s*(orden de servicio:|puede revisar el estado|tel\.:|costo propuesto:|valor autorizado:|saldo pendiente:)', re.I)


def ai_previous(text, closings=()):
    """Solo el cuerpo del texto del editor: sin saludo, datos de la orden, valores, enlace, cierre ni firma, que agrega el sistema."""
    all_closings = {x for group in CLOSING.values() for x in group} | {AI_CLOSING, 'Quedamos atentos a su respuesta.'} | set(closings)
    lines = [x for x in _strip_letter(text).splitlines() if not AI_LEAD.match(x) and x.strip() not in all_closings]
    return _strip_letter('\n'.join(lines)).strip()


AI_CLOSING = 'Una vez confirmado el presupuesto, podremos continuar con el procedimiento correspondiente, previa autorización.'
AI_RECOMMENDS = re.compile(r'recomend|sustitu|reemplaz|cambiar', re.I)


def ai_request(c, oid, followup_ids=None, history_ids=(), order_recommendations=False, findings=False):
    """Datos técnicos que recibe la IA, depurados. Nunca viajan el nombre del cliente, su contacto, el número de orden, las notas internas ni los
    precios. El diagnóstico interno solo si el técnico lo marca, y los registros anteriores solo si los eligió."""
    import adi_ai
    o = _order(c, oid)
    available = {(s['type'], s['id']): s for s in sources(c, oid)}
    if followup_ids is None:
        auto = next((s for s in available.values() if s['type'] == 'followup' and s['auto']), None)
        followup_ids = [auto['id']] if auto else []
    chosen = []
    for kind, ids in (('followup', followup_ids), ('history', history_ids)):
        for i in ids:
            s = available.get((kind, int(i)))
            if not s:
                raise FollowupError('Seguimiento no disponible.', 404)
            if kind == 'followup' and not s['communicable']:
                raise FollowupError('Ese seguimiento solo tiene nota interna: no se comunica al cliente.', 400)
            chosen.append(s)
    chosen.sort(key=_when)
    rows = {r['id']: r for r in c.execute('SELECT id,client_message,recommendation FROM order_followups WHERE order_id=?', (oid,))}
    news, advice = [], []
    for s in chosen:
        if s['type'] == 'followup':
            news.append(rows[s['id']]['client_message'])
            advice.append(rows[s['id']]['recommendation'])
        else:
            news.append(s['text'])
    client = (o['client'] or '').strip()
    names = [client, client.split()[0] if client else '']
    clean = lambda text: adi_ai.redact(_strip_letter(text), names).strip()
    device = ' '.join(x for x in (o['kind'], o['brand'], o['model']) if x)
    seen = set()
    data = {'Equipo': device, 'Estado actual de la reparación': o['status_label'], 'Falla reportada por el cliente (no confirmada)': clean(o['problem'] or ''),
            'Novedades registradas': '\n'.join(_paragraphs([clean(x) for x in news], seen)), 'Recomendaciones registradas': '\n'.join(_paragraphs([clean(x) for x in advice], seen))}
    if order_recommendations and (o['recommendations'] or '').strip():
        data['Recomendaciones de la orden'] = clean(o['recommendations'])
    if findings and (o['findings'] or '').strip():
        data['Diagnóstico técnico'] = clean(o['findings'])
    return {'data': {k: v for k, v in data.items() if v}, 'names': names, 'sources': [{'type': s['type'], 'id': s['id']} for s in chosen], 'chosen_news': any(news) or any(advice)}


def ai_wrap(c, oid, template, body, cost=None, tracking_url='', company=None):
    """Mensaje completo con lo que no decide la IA: saludo con el nombre real, orden y equipo, valor según las reglas del presupuesto, cierre, enlace y
    firma. Sin orden (un campo fuera de una orden), el saludo es general y no hay valores ni enlace."""
    if template not in TEMPLATES:
        raise FollowupError('Plantilla no válida.', 400, {'template': 'No válida.'})
    company = company or __import__('corporate').settings()
    phone = company.get('whatsapp', '')
    o = _order(c, oid) if oid else None
    device = ' '.join(x for x in (o['brand'], o['model']) if x) if o else ''
    lines = ['Estimado/a %s:' % (_first_name(o['client']) if o else 'cliente'), '', 'Reciba un cordial saludo de PC-DOCTOR.', '']
    if o:
        lines += ['Orden de servicio: %s' % o['code'] + (' · %s' % device if device else ''), '']
    lines.append(body.strip())
    price = _cost(c, oid) if o else None
    include = bool(price) and (price['default'] and template in COST_BY_DEFAULT if cost is None else bool(cost))
    warnings = []
    if include:
        lines += ['', '%s: %s.' % (price['label'], price['amount'])]
        if price['draft']:
            warnings.append('El presupuesto %s está en borrador: el valor aún puede cambiar.' % price['code'])
    closing = CLOSING[template]
    if template not in ('autorizacion', 'presupuesto') and AI_RECOMMENDS.search(body):
        closing = [AI_CLOSING]  # una recomendación nunca se presenta como trabajo ya decidido
    for line in closing:
        lines += ['', line]
    if tracking_url:
        from smart_links import action_label
        lines += ['', action_label(tracking_url) or 'Puede revisar el estado de su orden aquí:', '', tracking_url]
    lines += ['', 'Atentamente,', 'Departamento Técnico – PC-DOCTOR'] + (['Tel.: ' + phone] if phone else [])
    return {'body': '\n'.join(lines), 'warnings': warnings}


def quotes_usd(cents):
    import quotes
    return quotes.usd(cents)


def record(c, oid, data, user, now, status='preparado', provider_id='', error='', recipient=''):
    """Registra un mensaje con su estado real. Idempotente con request_key (un reintento o un doble clic no lo duplica)."""
    key = _text(data.get('request_key'), 64)
    if key:
        same = c.execute('SELECT * FROM order_messages WHERE request_key=?', (key,)).fetchone()
        if same:
            return dict(same), True
    channel = str(data.get('channel', ''))
    if channel not in ('whatsapp', 'whatsapp_manual', 'correo', 'copia'):
        raise FollowupError('Canal no válido.', 400)
    body = message_body(data)
    used = message_sources(c, oid, data)
    fid = int(data['followup_id']) if str(data.get('followup_id', '') or '').isdigit() else next((s['id'] for s in reversed(used) if s['type'] == 'followup'), None)
    if fid and not c.execute('SELECT 1 FROM order_followups WHERE id=? AND order_id=?', (fid, oid)).fetchone():
        raise FollowupError('Seguimiento no disponible.', 404)
    subject = _text(data.get('subject'), 150) if channel == 'correo' else ''
    mid = c.execute('INSERT INTO order_messages(order_id,followup_id,channel,template,recipient,subject,body,status,provider_id,error,attempts,sources,request_key,created_by,'
                    'created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (oid, fid, channel, _text(data.get('template'), 40), recipient[:200], subject, body, status, provider_id, error[:400],
                     1 if status in ('enviado', 'error') else 0, json.dumps(used), key or None, user['id'] if user else None, stamp(now), stamp(now))).lastrowid
    return dict(c.execute('SELECT * FROM order_messages WHERE id=?', (mid,)).fetchone()), False


def draft_for(c, oid, user):
    row = c.execute('SELECT template,channel,recipient,subject,body,sources,updated_at FROM order_message_drafts WHERE order_id=? AND user_id=?', (oid, user['id'])).fetchone()
    return dict(row, sources=_loads(row['sources'])) if row else None


def draft_save(c, oid, data, user, now):
    """Guarda el borrador de este usuario en esta orden (reemplaza el anterior). No es una comunicación: no aparece como enviada ni preparada."""
    _order(c, oid)
    body = str(data.get('body', '') or '').strip()[:4000]
    if not body:
        raise FollowupError('Escribe el mensaje antes de guardar el borrador.', 400, {'body': 'Obligatorio.'})
    template = str(data.get('template', '') or '')
    channel = 'correo' if data.get('channel') == 'correo' else 'whatsapp'
    c.execute('INSERT INTO order_message_drafts(order_id,user_id,template,channel,recipient,subject,body,sources,updated_at) VALUES (?,?,?,?,?,?,?,?,?) '
              'ON CONFLICT(order_id,user_id) DO UPDATE SET template=excluded.template,channel=excluded.channel,recipient=excluded.recipient,subject=excluded.subject,'
              'body=excluded.body,sources=excluded.sources,updated_at=excluded.updated_at',
              (oid, user['id'], template if template in TEMPLATES else '', channel, _text(data.get('recipient'), 200), _text(data.get('subject'), 150), body,
               json.dumps(message_sources(c, oid, data)), stamp(now)))
    return draft_for(c, oid, user)


def draft_discard(c, oid, user):
    c.execute('DELETE FROM order_message_drafts WHERE order_id=? AND user_id=?', (oid, user['id']))


def retry(c, message_id, status, provider_id, error, now):
    """Reintento controlado de un envío fallido: el mismo registro (mismo texto), un intento más y el resultado real del nuevo intento."""
    c.execute('UPDATE order_messages SET status=?,provider_id=?,error=?,attempts=attempts+1,updated_at=? WHERE id=?', (status, provider_id, error[:400], stamp(now), message_id))
    return dict(c.execute('SELECT * FROM order_messages WHERE id=?', (message_id,)).fetchone())


def message_body(data):
    """Texto que se registra o se envía: obligatorio y sin espacios por completar del borrador."""
    body = str(data.get('body', '') or '').strip()[:4000]
    if len(body) < 10:
        raise FollowupError('Escribe el mensaje para el cliente.', 400, {'body': 'Obligatorio.'})
    if PLACEHOLDER in body or '[Escriba' in body:
        raise FollowupError('El mensaje tiene espacios por completar: reemplaza el texto entre corchetes.', 400, {'body': 'Por completar.'})
    return body


def message_sources(c, oid, data):
    """Seguimientos usados para redactar el mensaje (JSON [{type, id}]); cada uno debe pertenecer a la orden."""
    raw = data.get('sources', '')
    items = raw if isinstance(raw, list) else _loads(raw)
    out = []
    for item in items[:20]:
        kind, ident = (item.get('type'), item.get('id')) if isinstance(item, dict) else (None, None)
        if kind not in ('followup', 'history') or not str(ident).isdigit():
            raise FollowupError('Seguimientos no válidos.', 400)
        table = 'order_followups' if kind == 'followup' else 'order_history'
        if not c.execute('SELECT 1 FROM %s WHERE id=? AND order_id=?' % table, (int(ident), oid)).fetchone():
            raise FollowupError('Seguimiento no disponible.', 404)
        out.append({'type': kind, 'id': int(ident)})
    return out


def whatsapp_config(env=None):
    env = os.environ if env is None else env
    return {'token': env.get('WHATSAPP_TOKEN', '').strip(), 'phone_id': env.get('WHATSAPP_PHONE_NUMBER_ID', '').strip(),
            'secret': env.get('WHATSAPP_APP_SECRET', '').strip(), 'verify': env.get('WHATSAPP_VERIFY_TOKEN', '').strip(), 'version': env.get('WHATSAPP_API_VERSION', '').strip() or 'v26.0',
            'template': env.get('WHATSAPP_TEMPLATE_NAME', '').strip(), 'template_lang': env.get('WHATSAPP_TEMPLATE_LANG', 'es').strip() or 'es'}


def whatsapp_window(c, oid):
    """Ventana de 24 h de Meta para texto libre: desde el último mensaje que el cliente escribió por WhatsApp. Sin mensaje: cerrada."""
    try:
        row = c.execute('SELECT cl.phone FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.id=?', (oid,)).fetchone()
        number = ecuador_number(str(row['phone'] or '')) if row else ''
        last = last_client_message(c, number) if number else None
    except Exception:
        last = None
    if not last:
        return {'window_from': '', 'window_until': ''}
    return {'window_from': last.isoformat(timespec='seconds'), 'window_until': (last + timedelta(hours=24)).isoformat(timespec='seconds')}


def whatsapp_status(env=None):
    cfg = whatsapp_config(env)
    return {'configured': bool(cfg['token'] and cfg['phone_id']), 'webhook': bool(cfg['secret'] and cfg['verify']), 'template': cfg['template']}


def ecuador_number(phone):
    """Número para WhatsApp en formato internacional, solo cifras (1.5.251: cualquier país con phones.whatsapp; Ecuador por defecto). Los fijos
    no sirven. Si la biblioteca no lo reconoce, se aplican las reglas anteriores (números antiguos ya guardados)."""
    import phones
    found = phones.whatsapp(phone)
    if found:
        return found
    raw = str(phone or '').strip()
    digits = re.sub(r'\D', '', raw)
    if digits.startswith('00'):
        digits = digits[2:]
    if digits.startswith('5930'):
        digits = '593' + digits[4:]
    if len(digits) == 10 and digits.startswith('0'):
        digits = '593' + digits[1:]
    elif len(digits) == 9 and digits.startswith('9'):
        digits = '593' + digits
    if digits.startswith('593'):
        return digits if re.fullmatch(r'5939\d{8}', digits) else ''
    return digits if re.match(r'\s*(\+|00)', raw) and 8 <= len(digits) <= 15 else ''


def last_client_message(c, number):
    """Último mensaje que ESTE número escribió a la empresa por WhatsApp (o None). Abre la ventana de 24 h de Meta para texto libre."""
    found = []
    for sql in ("SELECT MAX(received_at) FROM whatsapp_adi_inbound WHERE sender=?", "SELECT MAX(last_client_at) FROM whatsapp_conversations WHERE wa_number=?"):
        try:
            value = c.execute(sql, (number,)).fetchone()[0]
        except Exception:
            value = None
        if value:
            found.append(value)
    if not found:
        return None
    try:
        return max(datetime.fromisoformat(v) for v in found)
    except ValueError:
        return None


def _template_detail(c, oid, data):
    """Dato comunicable para variables de detalle; nunca lee notas internas."""
    chosen = []
    for source in message_sources(c, oid, data):
        if source['type'] != 'followup':
            continue
        row = c.execute('SELECT client_message,recommendation FROM order_followups WHERE id=? AND order_id=?',
                        (source['id'], oid)).fetchone()
        if row:
            chosen.extend(x for x in (row['client_message'], row['recommendation']) if (x or '').strip())
    if chosen:
        return _text(' · '.join(chosen), 450)
    return _text(data.get('template_detail') or data.get('body'), 450)


def _param(value, limit=450):
    """Variable de plantilla válida para Meta: sin saltos de línea, tabulaciones ni espacios repetidos."""
    return re.sub(r'\s+', ' ', str(value or '')).strip()[:limit].strip()


def _diagnosis_fields(c, oid, data, o):
    """Trabajo realizado y recomendación para la plantilla de resultado técnico (solo textos para el cliente)."""
    work, advice = [], []
    for source in message_sources(c, oid, data):
        if source['type'] != 'followup':
            continue
        row = c.execute('SELECT client_message,recommendation FROM order_followups WHERE id=? AND order_id=?', (source['id'], oid)).fetchone()
        if row:
            if _param(row['client_message']):
                work.append(_param(row['client_message']))
            if _param(row['recommendation']):
                advice.append(_param(row['recommendation']))
    return (_param(' · '.join(work)) or _param(o['findings']), _param(' · '.join(advice)) or _param(o['recommendations']))


def _template_parameters(c, oid, data, key, o):
    """Variables numeradas de las plantillas aprobadas: nombre, orden y datos vigentes de la orden."""
    import equipment
    name, code = _first_name(o['client']), o['code']
    device = ' '.join(x for x in (o['brand'], o['model']) if x) or 'equipo'
    detail = _template_detail(c, oid, data)
    if key in ('recepcion', 'reparacion', 'completado', 'listo', 'recordatorio'):
        return [name, code, device]
    if key == 'estado':
        # Esta plantilla espera una novedad corta, no el mensaje completo ya redactado
        # (que repetiría el saludo, la orden y el cierre dentro del cuerpo de Meta).
        update = _template_detail(c, oid, dict(data, body='')) or o['status_label'] or o['status']
        return [name, code, _text(update, 450)]
    if key == 'diagnostico':
        # pcdoctor_resultado_tecnico_v1 (es_EC): {{1}} nombre, {{2}} número de orden, {{3}} trabajo realizado, {{4}} recomendación.
        # Solo datos comunicables: el mensaje y la recomendación para el cliente de los seguimientos elegidos o, si no hay, el diagnóstico y
        # las recomendaciones registrados en la orden. Nunca notas internas. Meta rechaza (#131008) una variable vacía: se valida antes.
        work, advice = _diagnosis_fields(c, oid, data, o)
        missing = [label for label, value in (('el nombre del cliente', name), ('el número de orden', code), ('el trabajo realizado', work), ('la recomendación', advice)) if not value]
        if missing:
            raise FollowupError('La plantilla de resultado técnico necesita ' + ' y '.join(missing) + '. Regístralo en el seguimiento o en el diagnóstico de la orden.', 409,
                                {'template': 'Faltan datos para la plantilla.'})
        return [name, code, work, advice]
    if key in ('novedad', 'autorizacion'):
        if not detail:
            raise FollowupError('Selecciona un seguimiento comunicable con el detalle que irá en la plantilla.', 409)
        return [name, code, device, detail]
    if key == 'presupuesto':
        import quotes
        quote = quotes.brief(c, oid)
        if not quote or quote['status'] != 'enviado' or quote['quoted_cents'] <= 0:
            raise FollowupError('El recordatorio de presupuesto requiere un presupuesto enviado y pendiente de aprobación.', 409)
        return [name, code, device, equipment.usd(quote['quoted_cents'])]
    if key == 'pruebas':
        result = _text(detail, 450)
        if not result:
            raise FollowupError('La plantilla de pruebas necesita el resultado registrado para el cliente.', 409)
        return [name, code, device, result]
    if key == 'repuesto':
        row = c.execute("SELECT * FROM order_part_requests WHERE order_id=? AND stage IN ('solicitado','confirmado','preparacion','transito') ORDER BY id DESC LIMIT 1",
                        (oid,)).fetchone()
        if not row:
            raise FollowupError('La plantilla de repuesto requiere un pedido activo vinculado a la orden.', 409)
        import order_part_requests as parts
        part = _text(parts._scrub(row['name'], parts.private_terms(c, row)) or 'un repuesto', 160)
        eta = _text(row['eta'] or 'fecha pendiente de confirmación', 80)
        return [name, code, device, part, eta]
    if key == 'pago':
        finance = equipment.finance(c, oid) or {}
        money = finance.get('unit') or equipment.money(c, oid) or {}
        balance = int(money.get('balance_cents') or 0)
        if balance <= 0:
            raise FollowupError('Esta orden no registra saldo pendiente; no corresponde enviar un recordatorio de pago.', 409)
        return [name, code, device, equipment.usd(balance)]
    raise FollowupError('Selecciona una plantilla aprobada compatible con Órdenes Pro.', 409)


def send_whatsapp(c, oid, data, user, now, env=None):
    """Envío por la API oficial de WhatsApp Business. Una plantilla seleccionada usa su nombre y variables aprobadas de Meta."""
    cfg = whatsapp_config(env)
    if not (cfg['token'] and cfg['phone_id']):
        raise FollowupError('WhatsApp Business no está configurado: usa la opción manual (no se registra como enviado).', 409)
    o = _order(c, oid)
    number = ecuador_number(str(data.get('recipient', '') or o['phone']))
    if not number:
        raise FollowupError('El cliente no tiene un número de celular válido.', 400, {'recipient': 'Número no válido.'})
    key = _text(data.get('request_key'), 64)
    existing = c.execute('SELECT * FROM order_messages WHERE request_key=?', (key,)).fetchone() if key else None
    if existing and existing['status'] != 'error':
        return dict(existing), True
    # La plantilla aprobada no necesita texto propio: el cuerpo solo es obligatorio para texto libre (un reintento usa el texto registrado).
    needs_text = data.get('mode') != 'template' or str(data.get('body') or '').strip()
    body = (existing['body'] if existing else message_body(data)) if needs_text else ''
    selected = str(data.get('template') or '').strip()
    reverse = {name: code for code, name in TEMPLATES.items()}
    reverse.update({name: code for code, name in META_TEMPLATE_BY_KEY.items()})
    reverse.update(LEGACY_META_TEMPLATES)
    key_name = selected if selected in TEMPLATES else reverse.get(selected)
    template_mode = data.get('mode') == 'template'
    if not template_mode:
        # Si Meta cerró la ventana de 24 h y el formulario ya tiene una plantilla elegida,
        # enviar esa plantilla aprobada en vez de rechazar el botón genérico de WhatsApp.
        last = last_client_message(c, number)
        if last is not None and last.tzinfo is None and now.tzinfo is not None:
            last = last.replace(tzinfo=now.tzinfo)
        if last is None or now - last > timedelta(hours=24):
            if key_name in META_TEMPLATE_BY_KEY:
                template_mode = True
            else:
                raise FollowupError(('Han pasado más de 24 horas desde el último mensaje del cliente por WhatsApp' if last else 'El cliente todavía no ha escrito a la empresa por WhatsApp')
                                    + ': Meta solo permite enviar una plantilla aprobada. Selecciona una plantilla aprobada o escríbele por correo.', 409, {'mode': 'template'})
    if template_mode:
        legacy = False
        if key_name not in META_TEMPLATE_BY_KEY:
            if cfg['template'] in META_TEMPLATE_BY_KEY.values():
                key_name = next(k for k, v in META_TEMPLATE_BY_KEY.items() if v == cfg['template'])
            elif cfg['template']:
                legacy = True   # plantilla general del servidor (WHATSAPP_TEMPLATE_NAME): {{1}} nombre del cliente y {{2}} número de orden
            else:
                raise FollowupError('Selecciona una de las plantillas aprobadas configuradas para Órdenes Pro.', 409, {'mode': 'template'})
        if legacy:
            template_name, language, params = cfg['template'], cfg['template_lang'] or 'es', [_first_name(o['client']), o['code']]
        else:
            template_name = META_TEMPLATE_BY_KEY[key_name]
            language = 'es_EC'
            params = _template_parameters(c, oid, data, key_name, o)
        params = [_param(p, 1024) for p in params]
        if not all(params):   # Meta responde #131008 si falta una variable: no se envía nada incompleto
            raise FollowupError('Faltan datos para la plantilla aprobada «%s». Completa la orden y vuelve a intentarlo.' % template_name, 409, {'template': 'Faltan datos.'})
        components = [{'type': 'body', 'parameters': [{'type': 'text', 'text': p} for p in params]}]
        if key_name == 'repuesto':
            # Esta plantilla de Meta tiene un botón URL dinámico además de sus cinco variables del cuerpo.
            # El valor del botón es el token del enlace público activo de seguimiento de esta orden.
            import order_tracking
            tracking = order_tracking.active(c, oid)
            tracking_token = str(tracking.get('url') or '').rstrip('/').rsplit('/', 1)[-1]
            if not tracking.get('active') or not order_tracking.TOKEN.fullmatch(tracking_token):
                raise FollowupError('La plantilla de repuesto requiere un enlace de seguimiento activo para la orden.', 409)
            components.append({'type': 'button', 'sub_type': 'url', 'index': '0',
                               'parameters': [{'type': 'text', 'text': tracking_token}]})
        payload = {'messaging_product': 'whatsapp', 'to': number, 'type': 'template',
                   'template': {'name': template_name, 'language': {'code': language}, 'components': components}}
        body = 'Plantilla aprobada de WhatsApp «%s» (%s) con los datos: %s.' % (template_name, language, ', '.join(str(p) for p in params))
    else:
        payload = {'messaging_product': 'whatsapp', 'to': number, 'type': 'text', 'text': {'preview_url': True, 'body': body}}
    message_sources(c, oid, data)
    url = 'https://graph.facebook.com/%s/%s/messages' % (cfg['version'], cfg['phone_id'])
    headers = {'Authorization': 'Bearer ' + cfg['token'], 'Content-Type': 'application/json'}
    try:
        if TRANSPORT is not None:
            code, answer = TRANSPORT(url, headers, payload)
        else:
            req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method='POST')
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    code, answer = resp.status, json.loads(resp.read() or b'{}')
            except urllib.error.HTTPError as err:
                code, answer = err.code, json.loads(err.read() or b'{}')
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as err:
        code, answer = 0, {'error': {'message': 'Sin conexión con WhatsApp (%s).' % type(err).__name__}}
    provider = ''
    if code == 200 and isinstance(answer, dict) and answer.get('messages'):
        provider = str(answer['messages'][0].get('id', ''))
    if provider:
        status, error = 'enviado', ''
    else:
        status, error = 'error', str((answer or {}).get('error', {}).get('message', 'WhatsApp no aceptó el mensaje.'))[:400]
    if existing:
        row = retry(c, existing['id'], status, provider, error, now)
    else:
        row, _ = record(c, oid, dict(data, channel='whatsapp', body=body), user, now, status, provider, error, number)
    return row, False


def webhook_verify(params, env=None):
    cfg = whatsapp_config(env)
    if cfg['verify'] and params.get('hub.mode') == 'subscribe' and hmac.compare_digest(params.get('hub.verify_token', ''), cfg['verify']):
        return params.get('hub.challenge', '')
    return None


def webhook_status(c, raw, signature, now, env=None):
    """Avisos de Meta: solo con firma válida (X-Hub-Signature-256) se actualiza el estado a entregado, leído o error. Nunca retrocede.
    1.5.275: la ruta pública usa whatsapp_business.webhook (misma firma), que además actualiza la cola de avisos y registra las bajas."""
    cfg = whatsapp_config(env)
    expected = 'sha256=' + hmac.new(cfg['secret'].encode(), raw, hashlib.sha256).hexdigest() if cfg['secret'] else ''
    if not expected or not hmac.compare_digest(expected, signature or ''):
        return 0
    try:
        payload = json.loads(raw.decode('utf-8'))
    except ValueError:
        return 0
    return apply_statuses(c, payload, now)


def apply_statuses(c, payload, now):
    """Estados de entrega y lectura de un aviso de Meta YA verificado, aplicados a la comunicación de la orden (order_messages)."""
    order = {'enviado': 1, 'entregado': 2, 'leido': 3}
    names = {'sent': 'enviado', 'delivered': 'entregado', 'read': 'leido', 'failed': 'error'}
    changed = 0
    for entry in payload.get('entry', []) or []:
        for change in entry.get('changes', []) or []:
            for st in (change.get('value', {}) or {}).get('statuses', []) or []:
                new = names.get(st.get('status', ''))
                row = c.execute('SELECT id,status FROM order_messages WHERE provider_id=?', (str(st.get('id', '')),)).fetchone() if new and st.get('id') else None
                if not row:
                    continue
                # Un fallo solo cuenta mientras el mensaje figura como enviado: nunca deshace un «entregado» o «leído» ya confirmado.
                if (new == 'error' and row['status'] == 'enviado') or order.get(new, 0) > order.get(row['status'], 0):
                    error = ''
                    if new == 'error':
                        err = (st.get('errors') or [{}])[0]
                        try:
                            import whatsapp_business
                            known = whatsapp_business.ERRORS.get(str(err.get('code', '')))
                        except Exception:
                            known = None
                        error = (known[2] if known else str(err.get('title', 'Error del proveedor')))[:400]   # en español cuando Meta envía un código conocido
                    c.execute('UPDATE order_messages SET status=?,error=?,updated_at=? WHERE id=?', (new, error, stamp(now), row['id']))
                    changed += 1
    return changed


def budget_card(c, oid, now):
    """Tarjeta de presupuesto del seguimiento (Premium 5.0): solo lectura de quotes.summary, que toma el saldo de equipment.money
    (única fuente). No calcula ni modifica importes. Si algo falta (migración sin aplicar), devuelve None y la tarjeta no se muestra."""
    try:
        import quotes
        data = quotes.summary(c, oid, now)
    except Exception:
        return None
    keep = ('kind', 'id', 'code', 'status', 'status_label', 'date', 'quoted_cents', 'authorized_cents', 'paid_cents', 'balance_cents', 'payment', 'payment_label', 'pdf', 'decided_at')
    return {'rows': [{k: r.get(k) for k in keep} for r in data['rows']], 'totals': data['totals']}


def company_card():
    """Datos de la empresa para el informe A4 (los mismos del seguimiento impreso)."""
    import corporate
    import tracking_print
    info = corporate.settings()
    return {'name': info.get('name', ''), 'whatsapp': info.get('whatsapp', ''), 'email': info.get('support_email', ''), 'website': tracking_print.SITE,
            'address': tracking_print.ADDRESS, 'city': tracking_print.CITY}


def battery_card(c, oid):
    """Salud de batería vigente (la misma lectura que la ficha y el componente compartido BatteryWidget). Solo lectura; None si el
    equipo no lleva batería, la migración falta o algo falla."""
    try:
        import order_battery
        return order_battery.current_assessment(c, oid)
    except Exception:
        return None
