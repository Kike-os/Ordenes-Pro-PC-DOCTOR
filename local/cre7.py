"""Customer Repair Experience 7.0: piezas del portal de seguimiento (progreso por estados reales, línea de tiempo, avisos y ADI).

Solo transforma datos públicos ya autorizados por order_tracking y customer_device: no consulta notas internas, no escribe y no inventa
porcentajes, fechas, importes ni diagnósticos."""
import html
from datetime import datetime

import repair_stages

EDITION = 'CUSTOMER REPAIR EXPERIENCE 7.0'
ASSET_V = 'cre-7.0'
E = html.escape

# Etapas visibles: cada una agrupa estados reales de Órdenes Pro. «opcional»: solo ocurre en algunas órdenes.
RAIL = (('espera', 'En Espera', 'clock', ('pendiente',), False),
        ('procesando', 'Procesando', 'wrench', ('diagnostico', 'reparacion', 'esperando_repuesto', 'pruebas'), False),
        ('respuesta', 'Esperando Respuesta', 'message-square', ('esperando_cliente',), True),
        ('presupuesto', 'Aprobación de Presupuesto', 'clipboard-list', ('presupuesto',), True),
        ('entrega', 'En Espera de Entrega', 'package-check', ('espera_entrega',), True),
        ('listo', 'Listo para Entregar', 'badge-check', ('listo',), False),
        ('entregado', 'Entregado', 'handshake', ('entregado',), False),
        ('revision', 'Revisión por fallas nuevamente', 'rotate-ccw', ('revision_recurrente',), True))
WORD = {'done': 'Registrado', 'current': 'Estado actual', 'pending': 'Pendiente', 'none': 'Sin registro'}


# Iconos de Lucide (licencia ISC) que completan los de repair_stages.
EXTRA = {'badge-check': '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76Z"/><path d="m9 12 2 2 4-4"/>',
         'circle-check': '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>', 'info': '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
         'sparkles': '<path d="M9.94 15.5A2 2 0 0 0 8.5 14.06l-6.14-1.58a.5.5 0 0 1 0-.96L8.5 9.94A2 2 0 0 0 9.94 8.5l1.58-6.14a.5.5 0 0 1 .96 0l1.58 6.14a2 2 0 0 0 1.44 1.44l6.14 1.58a.5.5 0 0 1 0 .96l-6.14 1.58a2 2 0 0 0-1.44 1.44l-1.58 6.14a.5.5 0 0 1-.96 0z"/>',
         'wallet': '<path d="M19 7V5a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
         'file-text': '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
         'laptop': '<rect width="18" height="12" x="3" y="4" rx="2"/><line x1="2" x2="22" y1="20" y2="20"/>', 'battery': '<rect width="16" height="10" x="2" y="7" rx="2"/><line x1="22" x2="22" y1="11" y2="13"/>'}


def icon(name, cls='c7-ic'):
    path = EXTRA.get(name) or repair_stages.ICONS.get(name) or repair_stages.ICONS['clock']
    return ('<svg class="%s" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">%s</svg>' % (cls, path))


def moment(value):
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def rail(status, history):
    """Estados reales de la orden. «Registrado» exige un cambio guardado; lo que no ocurrió queda pendiente o sin registro."""
    seen = {}
    for item in history or []:
        seen[item.get('code', '')] = item.get('at', '')
    out = []
    for code, label, icon, codes, optional in RAIL:
        at = max((seen[c] for c in codes if c in seen), default='')
        state = 'current' if status in codes else 'done' if any(c in seen for c in codes) else 'none' if optional or status == 'entregado' else 'pending'
        out.append({'code': code, 'label': label, 'icon': icon, 'state': state, 'at': at if state in ('done', 'current') else ''})
    return out


def rail_html(status, status_label, history, when):
    steps = rail(status, history)
    items = ''
    for s in steps:
        if s['code'] == 'revision' and s['state'] == 'none':
            continue   # solo aparece si el equipo volvió a revisión
        detail = E(status_label) if s['state'] == 'current' and status_label.lower() != s['label'].lower() else E(WORD[s['state']])
        items += ('<li class="c7-step" data-state="%s" data-code="%s"%s><span class="c7-node" aria-hidden="true">%s</span><span class="c7-step-text"><b>%s</b><small>%s</small>%s</span></li>'
                  % (s['state'], s['code'], ' aria-current="step"' if s['state'] == 'current' else '', icon('check' if s['state'] == 'done' else s['icon'], 'c7-ic'),
                     E(s['label']), detail, '<time>%s</time>' % E(when(s['at'])) if s['at'] else ''))
    return '<ol class="c7-rail" aria-label="Estados del servicio">%s</ol>' % items


# ---- Línea de tiempo ------------------------------------------------------------------------------------------------------------------
UPDATE_ICON = {'Diagnóstico técnico': 'scan-search', 'Reparación en proceso': 'wrench', 'Pruebas de funcionamiento': 'shield-check', 'Esperando repuesto': 'package',
               'Listo para entregar': 'badge-check', 'Presupuesto enviado': 'clipboard-list', 'Presupuesto aprobado': 'clipboard-check', 'Servicio finalizado': 'badge-check',
               'Pago registrado': 'circle-check', 'Entrega del equipo': 'handshake', 'Comunicación con cliente': 'message-square'}


def timeline(state, updates):
    """Cambios de estado y mensajes autorizados, del más reciente al más antiguo. El estado vigente es el único «activo»."""
    entries = []
    history = (state or {}).get('history') or []
    for index, h in enumerate(history):
        entries.append({'at': h['at'], 'label': h['label'], 'text': '', 'icon': h['icon'], 'tone': h['tone'], 'kind': 'estado', 'active': index == len(history) - 1})
    for u in updates or []:
        entries.append({'at': u.get('raw') or '', 'shown': u.get('at', ''), 'label': u['label'], 'text': u['message'], 'icon': UPDATE_ICON.get(u['label'], 'message-square'), 'tone': 'azul', 'kind': 'novedad', 'active': False})

    def key(item):
        at = moment(item['at'])
        return at.timestamp() if at else 0
    return sorted(entries, key=key, reverse=True)


def timeline_html(entries, when, visible=5):
    if not entries:
        return ''
    def row(item):
        return ('<li class="c7-event" data-kind="%s" data-tone="%s"%s><span class="c7-event-ic" aria-hidden="true">%s</span><div><b>%s</b><time>%s</time>%s<em>%s</em></div></li>'
                % (item['kind'], E(item['tone']), ' data-active' if item['active'] else '', icon(item['icon']), E(item['label']),
                   E(when(item['at']) or item.get('shown', '')), '<p>%s</p>' % E(item['text']).replace('\n', '<br>') if item['text'] else '',
                   'Activo' if item['active'] else 'Completado' if item['kind'] == 'estado' else 'Informado'))
    rows = [row(item) for item in entries]
    more = ('<details class="c7-more"><summary>Ver historial completo <b>%d</b></summary><ol class="c7-timeline" start="%d">%s</ol></details>'
            % (len(rows), visible + 1, ''.join(rows[visible:]))) if len(rows) > visible else ''
    return ('<section class="tw-sec c7-card c7-history" id="tw-service-history" aria-label="Historial del servicio"><h2>Historial del servicio</h2>'
            '<p class="sr-only">Historial del estado y novedades, del más reciente al más antiguo.</p><ol class="c7-timeline">%s</ol>%s</section>') % (''.join(rows[:visible]), more)


# ---- ADI Smart Repair Intelligence ----------------------------------------------------------------------------------------------------

def advice(data, verified=None):
    """Hechos registrados: (tono, texto). `verified` es la ficha de una sesión con identidad comprobada (o None)."""
    state, status, out = data.get('state') or {}, data['status'], []
    if state.get('action'):
        out.append(('accion', state['action']))
    quote = (verified or {}).get('quote') or {}
    pending_quote = data.get('budget_code') == 'enviado' or quote.get('status') == 'enviado'
    if pending_quote and status != 'presupuesto':
        out.append(('accion', 'Hay un presupuesto enviado que espera su respuesta.'))
    finance = (verified or {}).get('finance') or {}
    if finance.get('required_missing_cents'):
        out.append(('accion', 'Falta confirmar el pago requerido para continuar con el servicio.'))
    elif finance.get('balance_cents') and status in ('listo', 'espera_entrega'):
        out.append(('accion', 'Queda un saldo pendiente antes de la entrega.'))
    waiting = [p for p in data.get('parts') or [] if p.get('waiting')]
    if waiting:
        names = ', '.join(p['name'] for p in waiting[:3])
        out.append(('info', ('En seguimiento: %s.' % names) if len(waiting) <= 3 else 'Hay %d repuestos en seguimiento.' % len(waiting)))
    if status in ('pendiente', 'diagnostico') and not any(u['label'] == 'Diagnóstico técnico' for u in data.get('updates') or []):
        out.append(('info', 'El diagnóstico técnico todavía no está completo.'))
    if verified and verified.get('battery_pending'):
        out.append(('info', 'La batería tiene el diagnóstico pendiente.'))
    recommendation = ((verified or {}).get('battery') or {}).get('recommendation', '')
    if recommendation:
        out.append(('info', 'Recomendación registrada para la batería: ' + recommendation))
    if status == 'listo':
        out.append(('ok', 'Su equipo está listo para retirar.'))
    elif status == 'entregado':
        out.append(('ok', 'El servicio está completado y el equipo fue entregado.'))
    return out


def adi_html(data, when, verified=None):
    state = data.get('state') or {}
    label = state.get('label') or data.get('status_label', '')
    updated = when(state.get('updated', '')) or data.get('updated', '')
    summary = 'Su servicio está en «%s».%s' % (label, (' Última actualización: %s.' % updated) if updated else '')
    items = ''.join('<li data-tone="%s">%s<span>%s</span></li>' % (tone, icon({'accion': 'bell', 'ok': 'circle-check'}.get(tone, 'info'), 'c7-ic'), E(text)) for tone, text in advice(data, verified))
    return ('<section class="c7-card c7-adi" aria-label="ADI Smart Repair Intelligence"><h2>%s<span>ADI Smart Repair Intelligence</span></h2><p>%s</p>%s</section>'
            % (icon('sparkles', 'c7-ic'), E(summary), '<ul>%s</ul>' % items if items else '<p class="c7-soft">No hay acciones pendientes de su parte.</p>'))


# ---- Avisos ---------------------------------------------------------------------------------------------------------------------------

def notices_panel(items):
    """Panel lateral en el flujo de la página (nunca se superpone). Clasificado por importancia; se abre y se cierra con el teclado."""
    if not items:
        return ''
    urgent = any(n['tone'] in ('rojo', 'naranja', 'ambar') for n in items)
    return ('<section class="c7-card c7-notify" aria-label="Centro de avisos"><details open><summary>%s<span>Avisos</span><b data-urgent="%d">%d</b>%s</summary>%s</details></section>'
            % (icon('bell', 'c7-ic'), int(urgent), len(items), icon('chevron-down', 'c7-ic c7-chev'), repair_stages.notices_html(items, levels=True)))
