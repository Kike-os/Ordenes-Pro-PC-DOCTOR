"""Consulta del cliente sobre el pago de un presupuesto (1.24.1).

El botón «Consultar sobre mi transferencia» de la página de pago ya no depende de que el cliente pulse «Enviar» en su WhatsApp:
- Registra la consulta en el Centro de Atenciones (conversación de WhatsApp del cliente + solicitud ATN-… en «Esperan asesor»).
- Envía al cliente por WhatsApp Business (API de Meta) el acuse con la plantilla aprobada del aviso «consulta_pago»; cuando el cliente
  responde, se abre la ventana de 24 h y el asesor contesta desde el Centro de Atenciones.
- Si WhatsApp no está configurado, el cliente no tiene celular válido o pidió la baja, no se promete nada: la página ofrece el enlace
  directo de WhatsApp como antes.
No marca la ventana de 24 h como abierta (el cliente no ha escrito por WhatsApp) ni cambia pagos, comprobantes ni estados."""
from datetime import timedelta

import whatsapp_business as wa

EVENT = 'consulta_pago'
COOLDOWN_MINUTES = 30   # una misma consulta repetida no genera más acuses ni más solicitudes


def text(quote, order_code):
    return 'Consulta desde la página de pago: tengo una consulta sobre el pago del presupuesto %s (orden %s).' % (quote['code'], order_code)


def register(c, quote, now, env=None):
    """Registra la consulta y encola/envía el acuse. Devuelve dict(code, recorded, notified, repeated, detail)."""
    import whatsapp_adi
    import whatsapp_handoff as handoff
    out = {'code': '', 'recorded': False, 'notified': False, 'repeated': False, 'detail': ''}
    info = wa.subject(c, EVENT, order_id=quote['order_id'], extra={'presupuesto': quote['code']})
    number = wa.number_for(info['phone']) if info else ''
    if not info or not number:
        out['detail'] = 'El cliente no tiene un celular válido para WhatsApp.'
        return out
    if not wa.ready(env) or not handoff.installed(c):
        out['detail'] = 'WhatsApp Business no está disponible.'
        return out
    stamp = wa.stamp(now)
    c.execute('SAVEPOINT payment_inquiry')
    try:
        conv = whatsapp_adi._conversation(c, number, wa.config(env)['secret'], now)
        body = text(quote, info['ref'])
        since = wa.stamp(now - timedelta(minutes=COOLDOWN_MINUTES))
        repeated = c.execute("SELECT 1 FROM adi_messages WHERE conversation_id=? AND author='client' AND content=? AND created_at>=? LIMIT 1",
                             (conv['id'], body, since)).fetchone()
        if not repeated:
            c.execute("INSERT INTO adi_messages(conversation_id,author,content,created_at) VALUES (?,'client',?,?)", (conv['id'], body, stamp))
        c.execute('UPDATE adi_conversations SET last_seen_client=?,updated_at=?,client_id=COALESCE(client_id,?),order_id=COALESCE(order_id,?) WHERE id=?',
                  (stamp, stamp, info.get('client_id'), quote['order_id'], conv['id']))
        # Asocia el número a la conversación para que la respuesta del asesor salga por WhatsApp, sin abrir la ventana de 24 h.
        c.execute("INSERT INTO whatsapp_conversations(conversation_id,wa_number,created_at,last_client_at) VALUES (?,?,?,'') "
                  'ON CONFLICT(conversation_id) DO UPDATE SET wa_number=excluded.wa_number', (conv['id'], number, stamp))
        case, _ = handoff.request(c, conv['id'], now, 'Consulta sobre el pago del presupuesto %s' % quote['code'], 'normal', ['Pago'], order_id=quote['order_id'])
        c.execute('RELEASE SAVEPOINT payment_inquiry')
    except Exception as error:
        c.execute('ROLLBACK TO SAVEPOINT payment_inquiry')
        c.execute('RELEASE SAVEPOINT payment_inquiry')
        print('payment-inquiry', type(error).__name__, flush=True)
        out['detail'] = 'No se pudo registrar la consulta.'
        return out
    out.update(code=case['code'], recorded=True, repeated=bool(repeated))
    if repeated:
        return out
    try:
        nid = wa.enqueue(c, EVENT, 'consulta_pago:%d:%s' % (quote['id'], now.strftime('%Y%m%d%H%M')), now, order_id=quote['order_id'],
                         source='portal', manual=True, env=env, extra={'presupuesto': quote['code']})
    except wa.WhatsAppError as error:   # ya se acusó otra consulta de esta orden en las últimas 72 h
        out['detail'] = str(error)
        return out
    if not nid:
        row = c.execute("SELECT detail FROM whatsapp_outbox WHERE event=? AND order_id=? ORDER BY id DESC LIMIT 1", (EVENT, quote['order_id'])).fetchone()
        out['detail'] = row['detail'] if row else ''
        return out
    c.commit()   # la consulta queda guardada aunque Meta tarde o falle
    rows = wa.process(c, now, [nid], env=env)
    row = rows[0] if rows else dict(c.execute('SELECT * FROM whatsapp_outbox WHERE id=?', (nid,)).fetchone())
    out['notified'] = row.get('status') in wa.DONE
    out['detail'] = row.get('detail') or ''
    return out


def notice(result):
    """Texto para el cliente según lo que realmente ocurrió."""
    if result['notified']:
        return 'Registramos su consulta (%s) y le enviamos un mensaje por WhatsApp. Un asesor le responderá por ese chat.' % result['code']
    if result['recorded']:
        return 'Registramos su consulta (%s). Un asesor de PC-DOCTOR S.A. se comunicará con usted por WhatsApp.' % result['code']
    return ''
