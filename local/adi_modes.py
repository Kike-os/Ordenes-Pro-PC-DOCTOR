"""ADI Assistant Premium 6.0 · fase 3: modos especializados y tarjetas inteligentes del Conversation Center.

Los modos solo ajustan las instrucciones que recibe el proveedor de IA (enfoque y tono). No dan permisos nuevos, no cambian las
herramientas de solo lectura ni permiten modificar registros. Sin proveedor de IA configurado, ADI responde por datos y el modo
no altera la respuesta (la interfaz lo indica).

Las tarjetas se construyen únicamente con filas reales ya consultadas por la respuesta por datos; nunca con valores inventados.
"""

MODES = {
    'personal': {
        'label': 'ADI Personal',
        'instruction': 'Modo ADI Personal: actúa como asistente general del gerente; conversación natural, organización del día, '
                       'novedades y consultas generales del taller.',
    },
    'management': {
        'label': 'ADI Gerencia',
        'instruction': 'Modo ADI Gerencia: enfoque ejecutivo para el gerente; prioriza lo que requiere decisión hoy (atrasos, entregas, '
                       'presupuestos sin respuesta, carga del taller), con cifras de las herramientas y recomendaciones breves.',
    },
    'technical': {
        'label': 'ADI Technical Expert',
        'instruction': 'Modo ADI Technical Expert: enfoque de informática, reparación y microelectrónica. Sigue la metodología: '
                       'identificación del equipo y la placa, síntomas, mediciones, hipótesis, pruebas recomendadas, confirmación, '
                       'reparación y control de calidad. Nunca inventes voltajes, pinouts, referencias de componentes ni mediciones. '
                       'Distingue hipótesis, evidencias y diagnósticos confirmados, y advierte riesgos eléctricos y térmicos.',
    },
    'customer': {
        'label': 'ADI Customer Care',
        'instruction': 'Modo ADI Customer Care: enfoque de atención al cliente, ventas, garantías y comunicación empresarial. '
                       'Propón textos cordiales y claros, pero no envíes mensajes: el envío siempre lo hace una persona desde su módulo.',
    },
    'finance': {
        'label': 'ADI Finanzas',
        'instruction': 'Modo ADI Finanzas: enfoque de ventas, ingresos, facturación, caja y cartera. Usa solo cifras de las herramientas, '
                       'distingue facturado, cobrado y por cobrar, y no modifiques pagos, facturas ni caja (solo lectura).',
    },
    'education': {
        'label': 'ADI Education',
        'instruction': 'Modo ADI Education: actúa como profesora técnica; explica paso a paso, con ejemplos breves, ajustando el nivel '
                       '(principiante a especialista) a la pregunta, y separa teoría de procedimiento práctico.',
    },
    'business': {
        'label': 'ADI Business Intelligence',
        'instruction': 'Modo ADI Business Intelligence: enfoque de administración, estadísticas, órdenes, inventario y finanzas '
                       'operativas. Prioriza cifras de las herramientas, comparaciones breves y recomendaciones accionables; '
                       'distingue lo facturado de lo cobrado.',
    },
}

DEFAULT = 'personal'
ORDER = ('personal', 'management', 'technical', 'customer', 'finance', 'education', 'business')
MAX_CARD_ITEMS = 40


def normalize(mode):
    mode = str(mode or '').strip().lower()
    return mode if mode in MODES else DEFAULT


def instruction(mode):
    return ' ' + MODES[normalize(mode)]['instruction'] + ' Mantén siempre la misma identidad de ADI.'


def _device(row):
    return ' '.join(x for x in (row['brand'], row['model']) if x) or 'Equipo sin especificar'


def order_card(title, rows, total=None, href='', lead=''):
    """Tarjeta de órdenes a partir de filas de adi.order_rows (id, code, name, brand, model, status, estimated_delivery)."""
    items = []
    for r in rows[:MAX_CARD_ITEMS]:
        items.append({'title': r['code'], 'subtitle': r['name'], 'meta': _device(r) + ' · ' + r['status'],
                      'detail': ('Entrega estimada: ' + r['estimated_delivery']) if r['estimated_delivery'] else '',
                      'href': '#orders?id=%d' % r['id'], 'copy': r['code']})
    return {'kind': 'orders', 'title': title, 'total': total if total is not None else len(items), 'href': href, 'items': items, 'lead': lead}


def alert_card(found, lead=''):
    tone = {'alta': 'danger', 'media': 'warning'}
    items = []
    for a in found.get('avisos', [])[:MAX_CARD_ITEMS]:
        head, _, rest = a['texto'].partition(' · ')
        items.append({'title': head, 'subtitle': rest, 'meta': '', 'detail': '', 'tone': tone.get(a.get('gravedad'), 'info'),
                      'href': a.get('enlace', ''), 'copy': head.split(' ')[0], 'type': a.get('tipo', ''), 'action': a.get('accion', '')})
    import adi_cards
    return {'kind': 'alerts', 'title': 'Órdenes que requieren atención', 'total': found.get('total', len(items)),
            'href': '#orders?active=1', 'items': items, 'lead': lead, 'summary': adi_cards.alert_summary(found)}


def client_card(term, rows):
    items = [{'title': r['name'], 'subtitle': '%d orden%s' % (r['orders'], '' if r['orders'] == 1 else 'es'), 'meta': '', 'detail': '',
              'href': '#clients?id=%d' % r['id'], 'copy': ''} for r in rows[:MAX_CARD_ITEMS]]
    return {'kind': 'clients', 'title': 'Clientes para «%s»' % term, 'total': len(items), 'href': '#clients', 'items': items,
            'lead': 'Encontré %d cliente%s para «%s».' % (len(items), '' if len(items) == 1 else 's', term)}
