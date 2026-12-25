"""ADI Assistant Premium 8.0 · tarjetas inteligentes de órdenes.

Convierte los resultados de ADI (avisos y listas de órdenes) en tarjetas individuales con datos reales de cada orden: número,
cliente, equipo, estado, ingreso, entrega prevista, días de atraso, responsable, saldo y prioridad, más acciones que usan rutas
existentes del sistema. Solo lectura: nada aquí modifica registros ni envía mensajes (el texto de WhatsApp solo se prepara)."""
import re
from datetime import date

import equipment
import quotes

MAX_ITEMS = 40
# Prioridad visual (color + texto + icono en la interfaz): rojo urgente, amarillo pendiente, azul en proceso, verde listo, gris cerrado.
PRIORITY_LABEL = {'red': 'Urgente', 'yellow': 'Pendiente', 'blue': 'En proceso', 'green': 'Listo', 'gray': 'Cerrado'}
WAITING = {'presupuesto', 'esperando_cliente', 'esperando_repuesto', 'pendiente'}
READY = {'listo', 'espera_entrega'}


def _dmy(value):
    value = str(value or '')
    return value[8:10] + '/' + value[5:7] + '/' + value[:4] if re.fullmatch(r'\d{4}-\d{2}-\d{2}.*', value) else ''


def _days(since, today):
    try:
        return (today - date.fromisoformat(str(since)[:10])).days
    except ValueError:
        return None


def order_id(href):
    found = re.fullmatch(r'#orders\?id=(\d+)', str(href or ''))
    return int(found[1]) if found else None


def priority(status, late, gravity=''):
    """Reglas de negocio existentes: entrega vencida o aviso de gravedad alta → rojo; esperas y avisos medios → amarillo;
    listo para entregar → verde; entregado → gris; el resto en curso → azul."""
    if status == 'entregado':
        return 'gray'
    if late > 0 or gravity == 'alta':
        return 'red'
    if status in READY:
        return 'green'
    if status in WAITING or gravity == 'media':
        return 'yellow'
    return 'blue'


def whatsapp_text(item):
    """Mensaje profesional para que el personal lo copie y lo envíe desde WhatsApp; ADI no lo envía. Solo datos registrados."""
    first = (item['client'] or '').split(' ')[0].title() or 'estimado cliente'
    parts = ['Hola %s, le saludamos de PC-DOCTOR S.A.' % first,
             'Le escribimos sobre su %s (orden %s).' % (item['device'], item['code'])]
    if item['status_code'] in READY:
        parts.append('Su equipo está listo para retirar.')
    else:
        parts.append('Estado actual: %s.' % item['status'])
        if item['due']:
            parts.append('Fecha prevista de entrega: %s.' % item['due'])
    if item.get('balance_cents'):
        parts.append('Saldo pendiente: %s.' % item['balance'])
    parts.append('Quedamos atentos a cualquier consulta.')
    return ' '.join(parts)


def orders(c, ids, today, notes=None):
    """Datos de cada orden (en el orden recibido). `notes` añade el motivo del aviso y su gravedad por id."""
    ids = [i for i in dict.fromkeys(ids) if i][:MAX_ITEMS]
    if not ids:
        return []
    marks = ','.join('?' * len(ids))
    rows = {r['id']: r for r in c.execute(
        "SELECT o.id,o.code,o.status,s.label status_label,o.received_at,o.estimated_delivery,cl.id client_id,cl.name client,"
        "COALESCE(cl.phone,'') phone,TRIM(COALESCE(d.brand,'')||' '||COALESCE(d.model,'')) device,"
        "COALESCE((SELECT name FROM users WHERE id=o.assigned_to),'') technician "
        "FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id JOIN statuses s ON s.code=o.status "
        "WHERE o.id IN (" + marks + ")", ids)}
    out = []
    for i in ids:
        r = rows.get(i)
        if not r:
            continue
        note = (notes or {}).get(i, {})
        late = _days(r['estimated_delivery'], today) if r['estimated_delivery'] and r['status'] != 'entregado' else None
        late = late if late and late > 0 else 0
        money = equipment.money(c, r['id'])
        item = {'id': r['id'], 'code': r['code'], 'client': r['client'], 'client_id': r['client_id'], 'device': r['device'] or 'equipo sin especificar',
                'status_code': r['status'], 'status': r['status_label'], 'received': _dmy(r['received_at']), 'due': _dmy(r['estimated_delivery']),
                'late': late, 'technician': r['technician'], 'balance_cents': money['balance_cents'],
                'balance': quotes.usd(money['balance_cents']) if money['balance_cents'] else '',
                'reason': note.get('reason', ''), 'priority': priority(r['status'], late, note.get('gravity', ''))}
        item['priority_label'] = PRIORITY_LABEL[item['priority']]
        actions = [{'label': 'Abrir orden', 'icon': 'open', 'href': '#orders?id=%d' % r['id']},
                   {'label': 'Seguimiento', 'icon': 'history', 'href': '#orders?id=%d&section=history' % r['id']},
                   {'label': 'Cliente', 'icon': 'user', 'href': '#clients?id=%d' % r['client_id']}]
        if money['balance_cents']:
            actions.append({'label': 'Cartera', 'icon': 'wallet', 'href': '#invoicing?tab=cartera'})
        if r['phone'].strip():
            actions.append({'label': 'WhatsApp', 'icon': 'chat', 'action': 'whatsapp', 'text': whatsapp_text(item)})
        actions.append({'label': 'Copiar enlace', 'icon': 'link', 'action': 'copy-link', 'href': '#orders?id=%d' % r['id']})
        item['actions'] = actions
        out.append(item)
    return out


RANK = {'red': 0, 'yellow': 1, 'blue': 2, 'green': 3, 'gray': 4}
# Motivo breve de cada aviso (el detalle de equipo, fecha y estado ya está en la tarjeta).
REASONS = {'entrega_vencida': 'Entrega vencida', 'sin_movimiento': 'Sin movimiento reciente', 'presupuesto_vencido': 'Presupuesto vencido sin respuesta',
           'presupuesto_desfasado': 'Presupuesto aprobado; la orden no avanzó de estado', 'aprobacion_sin_presupuesto': 'En aprobación sin presupuesto enviado',
           'presupuesto_sin_diagnostico': 'Presupuesto sin diagnóstico registrado', 'listo_sin_retiro': 'Listo y sin retirar',
           'repuesto_atrasado': 'Repuesto atrasado', 'falla_recurrente': 'Falla recurrente'}


def enrich(c, card, today):
    """Añade a una tarjeta de ADI (avisos u órdenes) los datos completos de cada orden y el resumen superior.
    Los elementos que no son órdenes (por ejemplo, un presupuesto vencido) conservan su forma simple."""
    if not card or card.get('kind') not in ('alerts', 'orders', 'selection'):
        return card
    gravity = {'danger': 'alta', 'warning': 'media'}
    notes, ids, kept = {}, [], []
    # Una sola tarjeta por orden: si una orden tiene varios avisos, se reúnen sus motivos y acciones recomendadas.
    for item in card.get('items', []):
        i = order_id(item.get('href'))
        if i is None:
            kept.append(item)
            continue
        reason = REASONS.get(item.get('type', ''), '') or (item.get('subtitle', '') if card['kind'] == 'alerts' else '')
        if item.get('action'):
            reason = (reason + ': ' if reason else '') + item['action'].rstrip('.')
        if i in notes:
            if reason and reason not in notes[i]['reason']:
                notes[i]['reason'] += ' · ' + reason
            if gravity.get(item.get('tone')) == 'alta':
                notes[i]['gravity'] = 'alta'
            continue
        ids.append(i)
        kept.append(item)
        notes[i] = {'reason': reason if card['kind'] == 'alerts' else '', 'gravity': gravity.get(item.get('tone'), '')}
    rich = {o['id']: o for o in orders(c, ids, today, notes)}
    for item in kept:
        i = order_id(item.get('href'))
        if i in rich:
            item['order'] = rich[i]
            item['tone'] = {'red': 'danger', 'yellow': 'warning', 'green': 'ok'}.get(rich[i]['priority'], item.get('tone', 'info'))
    card['items'] = kept
    card['orders'] = len(rich)
    return card


def alert_summary(found):
    """Resumen superior del aviso de atención: solo contadores reales distintos de cero."""
    chips = [('entregas_vencidas', 'atrasada', 'atrasadas', 'red'), ('sin_movimiento', 'sin movimiento', 'sin movimiento', 'yellow'),
             ('presupuestos_vencidos', 'presupuesto vencido', 'presupuestos vencidos', 'yellow'),
             ('citas_por_confirmar', 'cita por confirmar', 'citas por confirmar', 'blue'),
             ('ordenes_activas_sin_fecha_de_entrega', 'sin fecha', 'sin fecha', 'gray')]
    return [{'count': int(found.get(key) or 0), 'label': one if int(found.get(key) or 0) == 1 else many, 'tone': tone}
            for key, one, many, tone in chips if found.get(key)]


# ADI 8.0 · fase 3: memoria de la conversación. «Abre la segunda», «¿y la tercera?», «seguimiento de la primera», «la última»:
# se resuelve contra las órdenes que la persona tiene en pantalla (la última lista mostrada, en el orden visible). Solo lectura.
ORDINALS = {'primera': 1, 'primero': 1, 'segunda': 2, 'segundo': 2, 'tercera': 3, 'tercero': 3, 'cuarta': 4, 'cuarto': 4, 'quinta': 5, 'quinto': 5,
            'sexta': 6, 'sexto': 6, 'septima': 7, 'septimo': 7, 'octava': 8, 'octavo': 8, 'novena': 9, 'noveno': 9, 'decima': 10, 'decimo': 10,
            'ultima': -1, 'ultimo': -1, 'penultima': -2, 'penultimo': -2}
NAMES = {1: 'primera', 2: 'segunda', 3: 'tercera', 4: 'cuarta', 5: 'quinta', 6: 'sexta', 7: 'séptima', 8: 'octava', 9: 'novena', 10: 'décima'}
VERBS = {'abre': 'open', 'abrir': 'open', 'abreme': 'open', 've a': 'open', 'ir a': 'open', 'ver': 'detail', 'muestra': 'detail', 'muestrame': 'detail',
         'mostrar': 'detail', 'dame': 'detail', 'detalle de': 'detail', 'detalles de': 'detail', 'seguimiento de': 'history', 'historial de': 'history',
         'cliente de': 'client', 'abre el cliente de': 'client', 'whatsapp de': 'whatsapp', 'whatsapp para': 'whatsapp', 'mensaje para': 'whatsapp',
         'prepara el mensaje para': 'whatsapp', 'prepara un mensaje para': 'whatsapp', 'prepara whatsapp para': 'whatsapp'}
_REF = re.compile(r'^(?:y\s+)?(?:(?P<verb>' + '|'.join(sorted(map(re.escape, VERBS), key=len, reverse=True)) + r')\s+)?(?:(?:la|el|lo)\s+)?(?:orden\s+)?'
                  r'(?P<ord>' + '|'.join(ORDINALS) + r'|(?:numero|n|#)\s*\d{1,2}|(?<=orden )\d{1,2})(?:\s+orden)?(?:\s+de\s+(?:la|esa|esta)\s+lista)?$')


def _plain(text):
    import unicodedata
    text = ''.join(ch for ch in unicodedata.normalize('NFD', str(text or '').casefold()) if not unicodedata.combining(ch))
    return re.sub(r'\s+', ' ', re.sub(r'[¿?¡!.,;:]', ' ', text)).strip()


def reference(text):
    """(posición, acción) si el mensaje se refiere a una orden de la lista por su posición; si no, None."""
    m = _REF.match(_plain(text))
    if not m:
        return None
    word = m['ord']
    pos = ORDINALS.get(word) or int(re.sub(r'\D', '', word))
    return (pos, VERBS.get(m['verb'] or '', 'detail')) if pos else None


def context_orders(context):
    """Ids de la lista mostrada: texto «12,5,7» (como lo envía la interfaz; el servidor solo admite textos) o lista."""
    raw = context.get('orders') if isinstance(context, dict) else context.split(',')[:50] if isinstance(context, str) and len(context) <= 600 else None
    out = []
    for value in (raw if isinstance(raw, list) else [])[:50]:
        if isinstance(value, int) and not isinstance(value, bool) and value > 0 or isinstance(value, str) and value.isdigit():
            out.append(int(value))
    return out


def resolve(c, text, context):
    """Respuesta para una referencia a la lista mostrada, o None si el mensaje no es una referencia."""
    ref = reference(text)
    if not ref:
        return None
    pos, verb = ref
    ids = context_orders(context)
    base = {'links': [], 'source': 'contexto', 'cards': [], 'tools': []}
    if not ids:
        return {**base, 'answer': 'No tengo una lista de órdenes en pantalla en esta conversación. Pide primero, por ejemplo, «trabajos atrasados» u «órdenes en proceso», y después dime «abre la segunda».'}
    index = pos - 1 if pos > 0 else len(ids) + pos
    if not 0 <= index < len(ids):
        many = 'Solo hay 1 orden' if len(ids) == 1 else 'Solo hay %d órdenes' % len(ids)
        return {**base, 'answer': many + ' en la lista mostrada. Elige una posición entre la primera y la ' + ('última' if len(ids) > 10 else NAMES[len(ids)]) + '.'}
    row = c.execute('SELECT o.id,o.code,cl.id client_id,cl.name client,d.brand,d.model FROM orders o JOIN devices d ON d.id=o.device_id '
                    'JOIN clients cl ON cl.id=d.client_id WHERE o.id=?', (ids[index],)).fetchone()
    if not row:
        return {**base, 'answer': 'Esa orden ya no está disponible. Vuelve a pedir la lista para ver los datos actualizados.'}
    name = 'la última' if pos == -1 else 'la penúltima' if pos == -2 else 'la ' + NAMES.get(pos, 'número %d' % pos)
    device = ' '.join(x for x in (row['brand'], row['model']) if x)
    who = '%s · %s%s' % (row['code'], row['client'], ' · ' + device if device else '')
    href = {'open': '#orders?id=%d', 'history': '#orders?id=%d&section=history'}.get(verb, '#orders?id=%d') % row['id']
    if verb == 'client':
        href = '#clients?id=%d' % row['client_id']
    lead = {'open': 'Abriendo ', 'history': 'Abriendo el seguimiento de ', 'client': 'Abriendo el cliente de ',
            'whatsapp': 'Mensaje preparado para ', 'detail': 'Detalle de '}[verb]
    answer = lead + name + ' orden de la lista: ' + who + '.'
    if verb == 'whatsapp':
        answer += ' ADI no envía mensajes: revísalo, cópialo y envíalo desde WhatsApp.'
    card = {'kind': 'selection', 'title': 'Orden seleccionada', 'href': '', 'total': 1,
            'items': [{'title': row['code'], 'subtitle': row['client'], 'meta': '', 'detail': '', 'tone': 'info', 'href': '#orders?id=%d' % row['id'], 'copy': row['code']}]}
    out = {**base, 'answer': answer, 'cards': [card], 'reference': {'position': pos, 'action': verb, 'order_id': row['id']}}
    if verb in ('open', 'history', 'client'):
        out['navigate'] = href
    if verb == 'whatsapp':
        out['draft'] = True
    return out
