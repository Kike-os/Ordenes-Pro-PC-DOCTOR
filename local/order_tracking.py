"""Seguimiento público de una orden mediante un enlace aleatorio y revocable.

El enlace no contiene datos de la orden ni del cliente. La página pública muestra solo número de orden, estado,
equipo (tipo, marca y modelo), fechas y estado del presupuesto (sin importes); nunca nombre, identificación, teléfono, serie, falla,
notas ni importes. Desde 1.5.248 incluye, oculto en pantalla, el mismo contenido en hoja A4 para imprimir (tracking_print, versión pública).
El `qr_url` histórico de cada orden no se modifica.
"""
from datetime import datetime
import html
import re
import secrets
import public_identity
import smart_links

from corporate import settings
from reception import DEVICE_TYPES,ECUADOR_TZ,public_base_url

TOKEN=re.compile(r'[A-Za-z0-9_-]{22}')
PHASES=(('Recibido',('pendiente',)),('En proceso',('diagnostico','reparacion','esperando_cliente','presupuesto','esperando_repuesto','revision_recurrente','pruebas')),('Listo',('listo','espera_entrega')),('Entregado',('entregado',)))


def legacy_url(token):
    return public_base_url() + '/s/' + token


def url(token):
    return smart_links.url('seguimiento-reparacion', token)


def active(c,oid):
    """Enlace activo con metadatos de presentación profesional (sin secretos extra)."""
    row=c.execute("SELECT token,created_at FROM order_tracking_links WHERE order_id=? AND revoked_at='' ORDER BY id DESC LIMIT 1",(oid,)).fetchone()
    if not row:
        return {'active':False,'url':'','created_at':'','label':'','slug':'','action':'',
                'masked':'','description':'','share_text':'','account_url':'','account_label':'',
                'account_masked':'','account_action':''}
    token = row['token']
    link = url(token)
    info = smart_links.present(link) or {}
    account = smart_links.url('estado-de-cuenta', token)
    account_info = smart_links.present(account) or {}
    return {
        'active': True,
        'url': link,
        'qr_url': legacy_url(token),
        'created_at': row['created_at'],
        'account_url': account,
        'label': info.get('label') or 'Seguimiento de Reparación',
        'slug': info.get('slug') or 'seguimiento',
        'action': info.get('action') or 'Ver seguimiento',
        'masked': info.get('masked') or smart_links.mask_path(smart_links.path_for('seguimiento-reparacion', token)),
        'description': info.get('description') or 'Consulta el avance de tu servicio técnico.',
        'share_text': smart_links.share_text(link),
        'account_label': account_info.get('label') or 'Estado de Cuenta',
        'account_masked': account_info.get('masked') or smart_links.mask_path(smart_links.path_for('estado-de-cuenta', token)),
        'account_action': account_info.get('action') or 'Ver estado de cuenta',
    }


def create(c,oid,actor,now):
    """Genera un enlace nuevo; el anterior, si existía, queda revocado."""
    revoke(c,oid,actor,now)
    token=secrets.token_urlsafe(16)  # 128 bits aleatorios
    c.execute('INSERT INTO order_tracking_links(order_id,token,created_at,created_by) VALUES (?,?,?,?)',(oid,token,now.isoformat(timespec='seconds'),actor))
    return url(token)


def revoke(c,oid,actor,now):
    return c.execute("UPDATE order_tracking_links SET revoked_at=?,revoked_by=? WHERE order_id=? AND revoked_at=''",(now.isoformat(timespec='seconds'),actor,oid)).rowcount


def lookup_id(c,token):
    """Id de la orden de un enlace activo (o None). Solo para la huella de sincronización: no devuelve datos."""
    if not TOKEN.fullmatch(token or ''):return None
    row=c.execute("SELECT order_id FROM order_tracking_links WHERE token=? AND revoked_at=''",(token,)).fetchone()
    return row[0] if row else None


def lookup(c,token):
    if not TOKEN.fullmatch(token or ''):return None
    row=c.execute("""SELECT o.code,o.id,o.status,s.label status_label,o.received_at,o.created_at,o.updated_at,COALESCE(NULLIF(d.kind,''),d.category) category,d.type,d.brand,d.model,cl.identification,cl.document_type
        FROM order_tracking_links t JOIN orders o ON o.id=t.order_id JOIN devices d ON d.id=o.device_id JOIN statuses s ON s.code=o.status JOIN clients cl ON cl.id=d.client_id
        WHERE t.token=? AND t.revoked_at=''""",(token,)).fetchone()
    if not row:return None
    def stamp(value):
        try:return datetime.fromisoformat(value).astimezone(ECUADOR_TZ).strftime('%d/%m/%Y %H:%M')
        except (TypeError,ValueError):return ''
    received=stamp(row['received_at']) or datetime.fromtimestamp(row['created_at'],ECUADOR_TZ).strftime('%d/%m/%Y %H:%M')
    kind=row['category'] or row['type']
    try:
        import order_followups
        updates=[dict(u,at=stamp(u['at'])) for u in order_followups.public_updates(c,row['id'])]
    except Exception:
        updates=[]  # base anterior al centro de seguimiento
    try:
        import order_evidence
        files=order_evidence.public_files(c,row['id'])
    except Exception:
        files=[]  # base anterior a las evidencias por partes
    try:
        import order_part_requests
        parts=order_part_requests.public(c,row['id'])
    except Exception:
        parts=[]  # base anterior al seguimiento de repuestos
    return {'id':row['id'],'code':row['code'] or 'OP-%05d'%row['id'],'status':row['status'],'status_label':row['status_label'],'received':received,'updated':stamp(row['updated_at']),
            'device':' · '.join(filter(None,[DEVICE_TYPES.get(kind,''),' '.join(filter(None,[row['brand'],row['model']]))])),'updates':updates,'files':files,'parts':parts,'document_kind':public_identity.kind(row['identification'], row['document_type']),
            'state':__import__('repair_status').public(c,row['id']),            'repair':__import__('repair_stages').compute(c,row['id'],public=True),'signature':__import__('repair_stages').signature(c,row['id']),
            'kind':DEVICE_TYPES.get(kind,''),'brand':row['brand'] or '','model':row['model'] or '',**dict(zip(('budget_code','budget'),__import__('tracking_print').budget(c,row['id'])))}


HEAD='<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta name="robots" content="noindex,nofollow"><title>%s | PC-DOCTOR S.A.</title><link rel="icon" href="/favicon.ico?v=2" sizes="48x48"><link rel="stylesheet" href="/static/tracking.css">' + public_identity.ASSETS + '</head><body><main class="tracking-page"><header><img src="/static/logo-original.png" alt="PC-DOCTOR S.A." width="150"><p>%s</p></header>'


def public_page(data,token='',notice='',tone='ok',portal=False):
    # Con un aviso (resultado de una solicitud del cliente) no se recarga sola: así se puede leer con calma.
    import customer_device
    verified='customer_device' in data
    page=CARD_HEAD%('' if notice or verified else '<noscript><meta http-equiv="refresh" content="180"></noscript>',html.escape(data['code']),A4_CSS + (customer_device.ASSETS if verified else customer_device.STYLE))
    banner='<p class="tw-notice" data-tone="%s" role="%s">%s</p>'%(tone,'status' if tone=='ok' else 'alert',html.escape(notice)) if notice else ''
    cancel=data.get('cancellation')
    if cancel:banner+='<p class="tw-notice" data-tone="error" role="status">Reparación cancelada a solicitud del cliente · %s. %s</p>'%(html.escape(cancel['label']),'Su equipo está disponible para retiro en nuestro local.' if cancel['state'] in ('pendiente_retiro','pendiente_liquidacion','cancelada') else '')
    return page.replace('<body class="ticket-page">','<body class="ticket-page ticket-public">',1)+banner+public_card(dict(data,token=token,portal=portal),'/s/'+token+'/qr.svg' if token else '')+__import__('tracking_print').document(data,'public','/s/'+token+'/qr.svg' if token else '')+'</main></body></html>'


# Tarjeta Digital de Seguimiento Técnico: ticket de dos secciones (datos de la orden arriba; QR y código de barras abajo).
# Las etapas salen del estado real de la orden; una etapa futura nunca se marca como completada.
STAGES=(('Recepción',('pendiente',)),('Diagnóstico y reparación',('diagnostico','reparacion','esperando_cliente','presupuesto','esperando_repuesto','revision_recurrente','pruebas')),('Listo para retiro',('listo','espera_entrega')),('Entrega',('entregado',)))
A4_CSS='<link rel="stylesheet" href="/static/seguimiento-a4.css">'
# Cache bust compartido con la ficha verificada (Customer Repair Experience 6.0).
ASSET_V = 'cre-6.0'
CARD_HEAD = (
    '<!doctype html><html lang="es"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width,initial-scale=1">'
    '<meta name="referrer" content="no-referrer"><meta name="robots" content="noindex,nofollow">'
    '%s<title>Seguimiento de Reparación %s | PC-DOCTOR S.A.</title>'
    '<link rel="icon" href="/favicon.ico?v=2" sizes="48x48">'
    f'<link rel="stylesheet" href="/static/ticket.css?v={ASSET_V}">%s'
    f'<script defer src="/static/ticket.js?v={ASSET_V}"></script>'
    + public_identity.ASSETS + '</head><body class="ticket-page"><main>'
)


def card(data,qr_src,public):
    """Fragmento HTML de la tarjeta. `data` trae solo datos reales; lo que falta se muestra como pendiente, nunca inventado."""
    import barcode128
    company=settings();e=html.escape
    current=max(0,next((i for i,stage in enumerate(STAGES) if data['status'] in stage[1]),0));done=data['status']=='entregado'
    steps=''.join('<li data-state="%s"%s><i aria-hidden="true"></i><span>%s</span></li>'%('done' if i<current or done else 'current' if i==current else 'pending',' aria-current="step"' if i==current and not done else '',e(label)) for i,(label,_) in enumerate(STAGES))
    progress=100 if done else round(current/(len(STAGES)-1)*100)
    facts=[] if public else [('Cliente',data.get('client') or 'No registrado')]
    facts+=[('Equipo',data.get('device') or 'No registrado'),('Fecha de ingreso',data.get('received') or 'No registrada'),('Última actualización',data.get('updated') or 'Sin movimientos')]
    if not public:facts.append(('Técnico responsable',data.get('responsible') or 'Sin asignar'))
    # Iconos de trazo fino por dato (dibujados en línea: no dependen de fuentes ni de archivos externos).
    icons={'Cliente':'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z','Equipo':'M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9H4zM2 19h20','Fecha de ingreso':'M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z','Última actualización':'M12 6v6l4 2M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z','Técnico responsable':'M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z'}
    icon=lambda label:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="%s"/></svg>'%icons[label] if label in icons else ''
    rows=''.join('<div>%s<span><dt>%s</dt><dd>%s</dd></span></div>'%(icon(label),e(label),e(value)) for label,value in facts)
    # Novedades: solo los mensajes que el técnico marcó como visibles para el cliente (la nota interna del taller nunca se publica).
    if data.get('updates'):
        rows+='</dl><section class="ticket-updates" aria-label="Novedades del servicio"><h2>Novedades del servicio</h2><ol>'+''.join(
            '<li><time>%s</time><strong>%s</strong><p>%s</p></li>'%(e(u['at']),e(u['label']),e(u['message']).replace('\n','<br>')) for u in data['updates'])+'</ol></section><dl class="ticket-facts" hidden>'
        main=_evidence_section(data)+history_html
    code=data['code']
    try:bars=barcode128.svg(code,color='#0b1526',background='#ffffff')
    except barcode128.BarcodeError:bars=''
    qr='<img class="ticket-qr" src="%s" width="140" height="140" alt="Código QR del seguimiento de la orden %s">'%(e(qr_src),e(code)) if qr_src else '<p class="ticket-noqr">Sin enlace público activo. Genéralo desde la orden para obtener el código QR.</p>'
    return ('<article class="ticket" data-status="%s"><section class="ticket-top" aria-label="Datos de la orden">'
            '<header class="ticket-head"><img class="ticket-logo" src="/static/logo-original.png" alt="PC-DOCTOR S.A." width="150"><div><small>%s</small><h1>Seguimiento de Reparación</h1></div></header>'
            '<div class="ticket-order"><div><small>Orden de servicio</small><strong>%s</strong></div><span class="ticket-state" data-status="%s">%s</span></div>'
            '<div class="ticket-progress" role="img" aria-label="Avance: %s"><span data-progress="%d"></span></div><ol class="ticket-steps">%s</ol><dl class="ticket-facts">%s</dl></section>'
            '<div class="ticket-cut" aria-hidden="true"></div>'
            '<section class="ticket-bottom" aria-label="Código de seguimiento"><div class="ticket-verify"><h2>Código de seguimiento</h2><p>%s</p></div>%s'
            '<div class="ticket-barcode">%s<span>%s</span></div><footer><strong>%s</strong><span>%s</span><span>WhatsApp %s</span></footer></section></article>'
            )%(e(data['status']),e(company['name']),e(code),e(data['status']),e(data['status_label']),e(STAGES[current][0]),progress,steps,rows,
               'Escanea el código QR para consultar el estado actualizado de la reparación. El código de barras identifica esta orden en el taller.',qr,bars,e(code),e(company['name']),e(company['specialty']),e(company['whatsapp']))


# ---- Página pública ampliada (1.5.240) ----------------------------------------------------------------------------------------------
# Misma identidad de la tarjeta (degradado azul, logo original, corte de ticket), más ancha en escritorio y en una columna en el teléfono.
# La barra de avance tiene un segmento por etapa: solo las completadas llevan su color (azul → turquesa → verde claro → verde intenso); las
# pendientes quedan neutras. Los estados de espera se muestran como aviso, sin adelantar el avance. Todo sale de datos reales registrados.
FLAGS={'esperando_cliente':'Esperando su respuesta para continuar','presupuesto':'Presupuesto pendiente de su aprobación','revision_recurrente':'Revisión por falla recurrente','esperando_repuesto':'Esperando repuesto'}
ICONS={'Estado actual':'M22 12h-4l-3 9L9 3l-3 9H2','Equipo':'M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9H4zM2 19h20','Fecha de ingreso':'M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z',
       'Última actualización':'M12 6v6l4 2M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z'}


def _when(value,with_time=True):
    try:
        moment=datetime.fromisoformat(value)
        return (moment.astimezone(ECUADOR_TZ) if 'T' in value else moment).strftime('%d/%m/%Y %H:%M' if with_time and 'T' in value else '%d/%m/%Y')
    except (TypeError,ValueError):
        return ''


def _icon(path):
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="%s"/></svg>'%path


def _van():
    """Furgoneta 3D de PC-DOCTOR (1.5.250), la misma del mapa de ruta, con el logo original; id únicos por dibujo."""
    import itertools,part_route
    global _VAN_N
    _VAN_N=globals().get('_VAN_N',itertools.count(1))
    u='tv%d'%next(_VAN_N)
    return '<svg viewBox="-36 -22 72 38" aria-hidden="true" focusable="false"><defs>%s</defs>%s</svg>'%(part_route.vehicle_defs(u),part_route.van(u))


CHECK='<svg class="v-ok" viewBox="0 0 20 20" aria-hidden="true" focusable="false"><circle cx="10" cy="10" r="9"/><path d="m6 10.2 2.6 2.6L14.2 7"/></svg>'


CIRCLE_X='<svg class="tp-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="m15 9-6 6M9 9l6 6"/></svg>'
CLOCK='<svg class="tp-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>'
LOCK='<svg class="tp-ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>'


def remaining_text(seconds):
    hours,minutes=divmod(max(0,int(seconds))//60,60)
    return ('%d h %02d min'%(hours,minutes)) if hours else ('%d min'%minutes if minutes else 'menos de 1 min')


def _cancel_block(p,token,document_kind):
    """Estado de una cancelación (sin importes ni motivos internos) y, dentro de las 24 h siguientes al registro del repuesto, el botón
    «Solicitar cancelación» con el tiempo restante. Al vencer el plazo (también sin recargar la página: ticket.js) queda bloqueado con candado.
    La solicitud comprueba los últimos cuatro dígitos de la identificación y queda pendiente de revisión: nunca anula el pedido por sí sola."""
    import secrets
    e=html.escape;out=''
    x=p.get('cancellation')
    if x:
        out+='<p class="tp-cancel-state" data-status="%s" role="status"><b>%s</b> %s</p>'%(e(x['status']),e(x['label']),e(x['text']))
    w=p.get('cancel_window') or {}
    lock=('<p class="tp-cancel-locked" title="%s">%s<span><b>Plazo de cancelación vencido</b><small>Las solicitudes se aceptan durante las 24 horas siguientes al registro '
          'del repuesto (venció el %s). Si necesita ayuda, comuníquese con el taller.</small></span></p>')
    if p.get('cancel_expired'):
        out+=lock%(e('Venció el %s (hora de Ecuador)'%w.get('deadline_text','')),LOCK,e(w.get('deadline_text','')))
    elif p.get('can_cancel') and token:
        out+=('<details class="tp-cancel" data-deadline="%d" data-now="%d"><summary>%s<span>Solicitar cancelación</span><em class="tp-left" title="Disponible hasta el %s (hora de Ecuador)">%s'
              '<span data-left>Quedan %s</span></em></summary><form method="post" action="/s/%s/repuestos/%d/cancelar" class="tp-cancel-form">'
              '<p class="tp-cancel-phase">'+e(p.get('cancel_note') or '')+'</p>'
              '<p>Solicitar la cancelación <b>no significa que ya esté aprobada</b>: nuestro departamento administrativo la revisará y le informaremos el resultado. '
              'El pedido no cambia hasta esa revisión. Si existen pagos anticipados, administración le indicará el procedimiento que corresponda.</p>'
              '%s'
              '<label><span>Motivo de la cancelación</span><textarea name="reason" minlength="10" maxlength="500" rows="3" required></textarea></label>'
              '<input type="hidden" name="request_key" value="%s"><label class="tp-check"><input type="checkbox" name="confirm" value="1" required>'
              '<span>Confirmo que deseo solicitar la cancelación de este repuesto.</span></label><div class="tp-cancel-acts"><button type="submit">Enviar solicitud de cancelación</button></div></form>'
              '<template data-locked>%s</template></details>'
              )%(w.get('deadline_ms',0),w.get('now_ms',0),CIRCLE_X,e(w.get('deadline_text','')),CLOCK,e(remaining_text(w.get('remaining',0))),e(token),p['id'],public_identity.fields(document_kind,total=1),'cancel-'+secrets.token_hex(10),
                 lock%(e('Venció el %s (hora de Ecuador)'%w.get('deadline_text','')),LOCK,e(w.get('deadline_text',''))))
    return out


def _parts_section(data):
    """Seguimiento de repuestos «PC-DOCTOR Pro»: bloque de estado actual, línea de 6 etapas (de azul a verde solo en lo completado), vehículo
    SVG que solo se mueve con un traslado real registrado y se detiene al llegar, y cronología. Se construye solo con order_part_requests.public."""
    e=html.escape;out=[]
    for p in data.get('parts') or []:
        tone=p['tone'] if p['situation']!='normal' else ('verde' if p['steps'][-1]['state']=='done' else 'azul')
        steps=''
        for s in p['steps']:
            word={'done':'completada','current':'etapa actual','pending':'pendiente','skipped':'no registrada'}[s['state']]
            inline=_van() if s['code']=='traslado' and p['vehicle'] in ('transit','stopped') else ''
            steps+='<li data-state="%s" data-c="%d" data-code="%s"%s><i aria-hidden="true"></i><span>%s</span><small class="sr-only">%s</small>%s%s</li>'%(
                s['state'],s['color'],e(s['code']),(' aria-current="step"'+(' data-tone="%s"'%e(p['tone']) if p['situation']!='normal' else '')) if s['state']=='current' else '',
                e(s['label']),e(word),'<time>%s</time>'%e(_when(s['at'],False)) if s['at'] else ('<em>No registrada</em>' if s['state']=='skipped' else ''),
                '<span class="tp-van-inline" data-vehicle="%s" aria-hidden="true">%s</span>'%(e(p['vehicle']),inline) if inline else '')
        vehicle=('<span class="tp-vehicle" data-vehicle="%s" aria-hidden="true">%s%s</span>'%(e(p['vehicle']),_van(),CHECK if p['vehicle']=='arrived' else '')) if p['vehicle'] else ''
        moving={'transit':'El repuesto está en camino hacia nuestro taller.','stopped':'El traslado está detenido por una novedad.','arrived':'El repuesto llegó a nuestro taller.'}.get(p['vehicle'],'')
        meter=''.join('<span data-state="%s" data-c="%d"></span>'%(s['state'],s['color']) for s in p['steps'])
        # Fechas diferenciadas (1.5.249): «Real» = registrada con su evento; «Confirmada» = confirmación del pedido; «Estimada» = previsión del taller.
        confirmed=next((s['at'] for s in p['steps'] if s['code']=='confirmado' and s['state'] in ('done','current') and s['at']),'')
        facts=[('Solicitado',_when(p['requested'],False),'real'),('Pedido confirmado',_when(confirmed,False) if confirmed else '','confirmada'),
               ('Disponibilidad estimada',_when(p['eta'],False) if p['eta'] else '','estimada'),('Recibido en el taller',_when(p['received'],False) if p['received'] else '','real')]
        nxt=(p.get('progress') or {}).get('next_label','')
        hist=''.join('<li data-c="%d" data-kind="%s"%s><time>%s</time><strong>%s</strong>%s%s</li>'%(
            h['color'],e(h['kind']),' data-tone="%s"'%e(h['situation']) if h['kind']=='situacion' else '',e(_when(h['at'])),e(h['label']),
            '<span>%s</span>'%e(h['detail']) if h.get('detail') else '','<p>%s</p>'%e(h['text']) if h['text'] else '') for h in p['history'])
        history_label = 'Ver historial completo' if len(p['history']) > 5 else 'Historial del repuesto'
        out.append(
            '<article class="tp" id="tp-%d" data-situation="%s" data-vehicle="%s"><header class="tp-head"><div class="tp-id"><strong>%s</strong>%s</div><span class="tp-state" data-tone="%s">%s</span></header>'
            '<div class="tp-now" data-tone="%s"><div><small>Estado actual</small><strong>%s</strong><p>%s</p>%s</div><div class="tp-meta"><div class="tp-meter" role="img" aria-label="%d de %d etapas completadas">%s</div>'
            '<small><b>%d de %d</b> etapas completadas · avance %d %%</small><small>Última actualización: %s</small></div></div>'
            '%s<div class="tp-track"%s>%s<ol class="tp-steps" aria-label="Etapas del repuesto">%s</ol></div>%s<dl class="tp-facts">%s</dl>%s%s</article>'%(
            p['id'],e(p['situation']),e(p['vehicle']),e(p['name']),'<small>%s</small>'%e(p['brand']) if p['brand'] else '',e(tone),e(p['status_label']),
            e(tone),e(p['status_label']+(' · '+p['step_label'] if p.get('step_label') else '')),e(p['description']),
            '<p class="tp-next"><span>Próxima etapa:</span> <b>%s</b></p>'%e(nxt) if nxt and p['situation']!='cancelado' else '',p['done_count'],p['total'],meter,p['done_count'],p['total'],
            p['progress']['percent'] if p.get('progress') else round(100*p['done_count']/max(1,p['total'])),e(_when(p['updated'])),
            p.get('map_html') or '',' data-n="%d"'%len(p['steps']),vehicle,steps,'<p class="sr-only">%s</p>'%e(moving) if moving else '',''.join('<div><dt>%s <em class="tp-kind" data-kind="%s">%s</em></dt><dd>%s</dd></div>'%(e(k),kind,{'real':'Real','confirmada':'Confirmada','estimada':'Estimada'}[kind],e(v)) for k,v,kind in facts if v),
            _cancel_block(p,data.get('token',''),data.get('document_kind','')),
            '<details class="tp-hist"><summary>%s <b>%d</b></summary><ol>%s</ol></details>'%(history_label,len(p['history']),hist) if hist else ''))
    if not out:return ''
    return '<section class="tw-sec ticket-parts" aria-label="Seguimiento de repuestos"><h2>Seguimiento de repuestos</h2>'+''.join(out)+'</section>'


def _evidence_section(data):
    files=data.get('files') or []
    if not files or not data.get('token'):return ''
    e=html.escape;base='/s/'+data['token']+'/files/';photos=docs=0;items=''
    for f in files:
        pdf=f['mime']=='application/pdf'
        if pdf:docs+=1
        else:photos+=1
        label='Documento %d'%docs if pdf else 'Fotografía %d'%photos
        src=(base+'%d/thumb'%f['id']) if f.get('preview')=='thumb' else (base+'%d?part=0'%f['id']) if f.get('preview')=='original' else ''
        inner='<img src="%s" alt="" loading="lazy" decoding="async" width="160" height="160">'%e(src) if src else '<b aria-hidden="true">%s</b>'%('PDF' if pdf else 'Foto')
        items+='<li><button type="button" class="ticket-ev" data-file="%s%d" data-mime="%s" data-name="%s" aria-label="Ver %s"><span class="tw-thumb"%s>%s</span><span>%s</span></button></li>'%(
            base,f['id'],e(f['mime']),e(label),e(label.lower()),'' if src else ' data-ready',inner,e(label))
    return '<section class="tw-sec ticket-evidence" aria-label="Evidencias del servicio"><h2>Evidencias del servicio</h2><ul class="tw-gallery">'+items+'</ul></section>'


from tracking_print import PRINTER


def public_card(data,qr_src):
    import barcode128
    company=settings();e=html.escape
    current=max(0,next((i for i,stage in enumerate(STAGES) if data['status'] in stage[1]),0));done=data['status']=='entregado'
    steps=''.join('<li data-state="%s" data-stage="%d"%s><span class="tw-bar" aria-hidden="true"></span><i aria-hidden="true"></i><b>%s</b><small>%s</small></li>'%(
        'done' if i<current or done else 'current' if i==current else 'pending',i+1,' aria-current="step"' if i==current and not done else '',e(label),
        'Completado' if i<current or done else 'Etapa actual' if i==current else 'Pendiente') for i,(label,_) in enumerate(STAGES))
    flags=[FLAGS[data['status']]] if data['status'] in FLAGS else []
    waiting=[p for p in data.get('parts') or [] if p['waiting']]
    if waiting and not done:flags.append('Esperando repuesto' if len(waiting)==1 else 'Esperando %d repuestos'%len(waiting))
    visible_device=dict((data.get('customer_device') or {}).get('device',[]))
    facts=[('Equipo',data.get('device',''),'equipment',any(visible_device.get(k) for k in ('Tipo','Marca','Modelo'))),
           ('Fecha de ingreso',data.get('received',''),'reception',bool(visible_device.get('Recepción')))]
    # 1.5.252: barra de 6 etapas con iconos (repair_stages, la misma fuente del panel y de la hoja A4); sin ella, la de 4 etapas anterior.
    import repair_stages
    if data.get('repair'):
        progress_html=repair_stages.html(data['repair'],when=lambda v:_when(v))
    else:
        progress_html='<h2 class="sr-only">Avance de la reparación</h2><ol class="ticket-steps tw-steps">%s</ol>%s'%(steps,''.join('<p class="tw-flag" role="status">%s</p>'%e(f) for f in flags))
    state_html,history_html=state_section(data.get('state'))
    rows=''.join('<div data-cdi-public-fact="%s"%s>%s<span><dt>%s</dt><dd>%s</dd></span></div>'%
                 (key,' hidden' if redundant else '',_icon(ICONS[k]),e(k),e(v)) for k,v,key,redundant in facts if v)
    updates=''
    if data.get('updates'):
        items=''.join(
            '<li class="cre-timeline-item" data-index="%d">'
            '<span class="cre-timeline-mark" aria-hidden="true"></span>'
            '<div class="cre-timeline-body"><time>%s</time><strong>%s</strong><p>%s</p></div></li>'%(
                index,e(u['at']),e(u['label']),e(u['message']).replace('\n','<br>'))
            for index,u in enumerate(data['updates']))
        updates=('<section class="tw-sec ticket-updates cre-updates" aria-label="Novedades del servicio">'
                 '<h2>Novedades del servicio</h2>'
                 '<ol class="cre-timeline cre-updates-list">%s</ol></section>'%items)
    main=updates+_evidence_section(data)+history_html;side=_parts_section(data)
    if not main and not side:main='<section class="tw-sec"><h2>Novedades del servicio</h2><p class="tw-empty">Aún no hay novedades publicadas. Le informaremos cada avance.</p></section>'
    detail=''
    if 'customer_device' in data:
        from customer_device import render
        main=_evidence_section(data)+history_html
        detail=('<div class="tw-device-intelligence cre-portal" data-cre="6.0">'+updates+
                '<div data-cdi-refresh="/s/%s/cuenta/ficha" data-cdi-expiry="%s" data-cdi-server="%s">%s</div>'
                '<p class="cdi-checked">Información consultada el <time data-cdi-checked datetime="%s">%s</time></p>'
                '<p class="cdi-sync" data-cdi-sync role="status" hidden></p></div>') % (
                e(data['token']), e(data['customer_device_expiry']), e(data['customer_device_checked']),
                render(data['customer_device']), e(data['customer_device_checked']),
                e(_when(data['customer_device_checked'])))
    code=data['code']
    try:bars=barcode128.svg(code,color='#0b1526',background='#ffffff')
    except barcode128.BarcodeError:bars=''
    qr='<img class="ticket-qr" src="%s" width="132" height="132" alt="Código QR del seguimiento de la orden %s">'%(e(qr_src),e(code)) if qr_src else ''
    now=datetime.now(ECUADOR_TZ).strftime('%d/%m/%Y %H:%M')
    account=__import__('client_portal').tracking_callout(data['token']) if data.get('portal') and data.get('token') else ''
    history_action='<a class="cdi-history-action" href="#tw-service-history">Ver historial</a>' if history_html else ''
    state=data.get('state') or {}
    eta=_when(state.get('estimated'),False)
    updated=_when(state.get('updated')) or data.get('updated','')
    metadata=[('Orden de servicio',code,'order')]
    if updated:metadata.append(('Última actualización',updated,'update'))
    if eta:metadata.append(('Fecha estimada de entrega',eta,'eta'))
    metadata.append(('Estado de la orden',data['status_label'],'status'))
    band=''.join('<div data-kind="%s"><dt>%s</dt><dd>%s</dd></div>'%(kind,e(label),
                 '<span class="ticket-state" data-status="%s">%s</span>'%(e(data['status']),e(value)) if kind=='status' else e(value))
                 for label,value,kind in metadata)
    budget=('<span class="tw-budget" data-budget="%s"><small>Presupuesto:</small> %s</span>' %
            (e(data.get('budget_code','')),e(data['budget']))) if data.get('budget') else ''
    approved_view=data.get('customer_device') or {}
    pending=''
    if data.get('budget_code')=='enviado' or (approved_view.get('quote') or {}).get('status')=='enviado':
        see=''
        if approved_view.get('base'):
            visible=(approved_view.get('quote') or {}).get('status')=='enviado'
            see='<a data-cdi-quote-pending href="%s/presupuesto.pdf"%s>Ver presupuesto</a>'%(
                e(approved_view['base']),'' if visible else ' hidden')
        pending=('<section class="cdi-budget-alert" aria-label="Presupuesto pendiente"><div>'
                 '<strong>Pendiente de aprobación de presupuesto</strong><p>El presupuesto enviado espera tu respuesta.</p>'
                 '</div>%s</section>'%see)
        budget=''
    columns=('<div class="tw-col">%s</div>'%main if main else '')+('<div class="tw-col">%s</div>'%side if side else '')
    return ('<article class="ticket tw" data-status="%s"><section class="ticket-top tw-top" aria-label="Datos de la orden">'
            '<header class="tw-head"><span class="tw-logo"><img class="ticket-logo" src="/static/logo-original.png" alt="PC-DOCTOR S.A." width="2826" height="2049"></span>'
            '<div class="tw-title"><small>Órdenes Pro</small><h1>Seguimiento de Reparación</h1></div>'
            '<span class="cdi-tag">Customer Repair Experience 6.0</span></header><dl class="cdi-order-band">%s</dl>%s'
            '%s<div class="tw-progress" data-sig="%s">%s</div><div class="cdi-context-line"><dl class="ticket-facts tw-facts">%s</dl>'
            '<div class="cdi-top-actions">%s%s<button type="button" class="tw-print" data-print>%sImprimir seguimiento A4</button></div></div></section>'
            '%s<div class="tw-body%s">%s</div><div class="ticket-cut" aria-hidden="true"></div>'
            '<section class="ticket-bottom tw-codes" aria-label="Código de seguimiento">%s<div class="ticket-barcode">%s<span>%s</span></div>'
            '<div class="tw-verify"><h2>Código de seguimiento</h2><p>Escanea el QR para consultar este seguimiento. El código de barras identifica la orden en el taller.</p></div>%s'
            '<footer><strong>%s</strong><span>%s</span><span>WhatsApp %s</span></footer></section></article>'
            '<div class="tw-actions"><button type="button" data-refresh>Actualizar seguimiento</button><button type="button" data-print>%sImprimir seguimiento A4</button><small>Consultado el %s</small><small class="cdi-sync" data-tracking-sync role="status" hidden></small></div>'
            '<p class="ticket-note">Esta página muestra solo el estado de la reparación. No contiene datos personales.</p>'
            )%(e(data['status']),band,pending,state_html,e(data.get('signature','')),progress_html,rows,budget,history_action,PRINTER,detail,
               ' tw-two' if main and side else '',columns,qr,bars,e(code),account,e(company['name']),e(company['specialty']),e(company['whatsapp']),PRINTER,now)


def state_section(state):
    """1.5.257: «Estado actual» para el cliente (explicación clara, acción pendiente, última actualización y fecha estimada solo si está
    confirmada) e historial de los cambios de estado. Sin notas, motivos, proveedores ni costos: solo etiquetas y fechas."""
    if not state:return '',''
    import repair_stages
    e=html.escape
    meta=['<div><dt>Última actualización</dt><dd>%s</dd></div>'%e(_when(state['updated']) or 'Sin movimientos')]
    if state['estimated']:
        meta.append('<div><dt>Fecha estimada de entrega</dt><dd>%s</dd></div>'%e(datetime.fromisoformat(state['estimated']).strftime('%d/%m/%Y')))
    action='<p class="tw-state-action" role="note">%s<span>%s</span></p>'%(repair_stages.icon('bell','tw-state-aic'),e(state['action'])) if state['action'] else ''
    card=('<section class="tw-state" data-tone="%s" data-kind="%s" aria-labelledby="tw-state-title"><span class="tw-state-ic">%s</span><div class="tw-state-txt">'
          '<p class="tw-state-kicker">%s</p><h2 id="tw-state-title">Estado actual: <b>%s</b></h2><p>%s</p>%s<dl class="tw-state-meta">%s</dl></div></section>')%(
          e(state['tone']),e(state['kind']),repair_stages.icon(state['icon']),e(state['kind_label']),e(state['label']),e(state['text']),action,''.join(meta))
    entries=['<li class="cre-timeline-item tw-hist-item" data-index="%d" data-tone="%s">'
             '<span class="cre-timeline-mark tw-hist-ic" aria-hidden="true">%s</span>'
             '<div class="cre-timeline-body"><b>%s</b><time>%s</time></div></li>'%(
        index,e(h['tone']),repair_stages.icon(h['icon']),e(h['label']),e(_when(h['at'])))
        for index,h in enumerate(reversed(state['history']))]
    history=''
    if entries:
        older=('<details class="cre-details"><summary>Ver historial completo</summary>'
               '<ol class="cre-timeline tw-hist-more" start="6">'+''.join(entries[5:])+
               '</ol></details>') if len(entries)>5 else ''
        history=('<section class="tw-sec tw-hist cre-history-sec" id="tw-service-history" '
                 'aria-label="Historial del estado"><h2>Historial del estado</h2>'
                 '<ol class="cre-timeline tw-hist-list">%s</ol>%s</section>'%
                 (''.join(entries[:5]),older))
    return card,history


def card_page(data,qr_src,public):
    e=html.escape
    actions='<div class="ticket-actions"><button type="button" data-print>Imprimir o guardar como PDF</button>'+('' if public else '<a href="/#orders?id=%d">Volver a la orden</a>'%data['id'])+'</div>'
    note='<p class="ticket-note">Esta página muestra solo el estado de la reparación. No contiene datos personales.</p>' if public else '<p class="ticket-note">Vista interna con datos del cliente: no la compartas. Para el cliente usa el enlace público de seguimiento.</p>'
    return CARD_HEAD%('<meta http-equiv="refresh" content="180">' if public else '',e(data['code']),'')+card(data,qr_src,public)+actions+note+'</main></body></html>'


def staff_data(c,oid):
    """Datos de la tarjeta para el personal (incluye cliente y técnico). Solo con sesión."""
    row=c.execute("""SELECT o.id,o.code,o.status,s.label status_label,o.received_at,o.created_at,o.updated_at,COALESCE(NULLIF(d.kind,''),d.category) category,d.type,d.brand,d.model,cl.name client,
        COALESCE((SELECT name FROM users WHERE id=o.assigned_to),'') responsible FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id JOIN statuses s ON s.code=o.status WHERE o.id=?""",(oid,)).fetchone()
    if not row:return None
    def stamp(value):
        try:return datetime.fromisoformat(value).astimezone(ECUADOR_TZ).strftime('%d/%m/%Y %H:%M')
        except (TypeError,ValueError):return ''
    kind=row['category'] or row['type']
    return {'id':row['id'],'code':row['code'] or 'OP-%05d'%row['id'],'status':row['status'],'status_label':row['status_label'],'received':stamp(row['received_at']) or datetime.fromtimestamp(row['created_at'],ECUADOR_TZ).strftime('%d/%m/%Y %H:%M'),
            'updated':stamp(row['updated_at']),'device':' · '.join(filter(None,[DEVICE_TYPES.get(kind,''),' '.join(filter(None,[row['brand'],row['model']]))])),'client':row['client'],'responsible':row['responsible']}


def missing_page():
    company=settings();e=html.escape
    return HEAD%('Enlace no disponible',e(company['specialty']))+'<section class="tracking-card"><h1>Enlace no disponible</h1><p>Este enlace de seguimiento no existe o fue desactivado. Comunícate con el taller para consultar tu reparación.</p></section><footer><p>WhatsApp: %s</p></footer></main></body></html>'%e(company['whatsapp'])
