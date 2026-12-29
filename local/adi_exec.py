"""ADI Executive Intelligence 5.0 · herramientas ejecutivas de SOLO LECTURA, recomendaciones (Insights) y metadatos de respuesta
(docs/ADI-EXECUTIVE.md).

Seguridad (validada aquí, no en el prompt):
- Cada herramienta declara el rol que la puede usar; el servidor la ejecuta solo si el usuario lo tiene.
- Reutiliza los módulos existentes (Mission Control, Smart Collections, reportes de facturación, Database Guardian, Smart Fiscal
  Status, AZUR, Live Support, inventario): no duplica cálculos ni consulta la base sin control.
- Nunca devuelve teléfonos, correos, credenciales, tokens ni textos de mensajes de clientes. Nada escribe en la base.
- Si un dato no está disponible se dice así («no_disponible»); nunca se rellena."""
import json
import re
from datetime import datetime, timedelta

ADMIN = 'administrador'

# Etiqueta del paso REAL ejecutado (se muestra al usuario como «Consultando …») y fuente interna citada en la respuesta.
STEPS = {
    'resumen_taller': ('Consultando órdenes', 'Órdenes y agenda'), 'trabajos_atrasados': ('Revisando trabajos atrasados', 'Órdenes, presupuestos y agenda'),
    'buscar_ordenes': ('Consultando órdenes', 'Órdenes'), 'detalle_orden': ('Revisando registros de la orden', 'Órdenes'),
    'presupuestos': ('Consultando presupuestos', 'Presupuestos'), 'citas': ('Consultando la agenda', 'Agenda de citas'), 'licencias': ('Consultando licencias', 'Licencias digitales'),
    'finanzas': ('Consultando información financiera', 'Technical Mission Control (ventas, ingresos, gastos)'),
    'facturacion': ('Consultando facturación', 'Premium Billing Center (reporte de facturación)'),
    'cartera': ('Consultando cartera', 'ADI Smart Collections'), 'atencion_clientes': ('Revisando la atención a clientes', 'ADI Live Support'),
    'repuestos': ('Consultando repuestos pendientes', 'Órdenes en espera de repuesto'), 'inventario_bajo': ('Revisando el inventario', 'Centro de Inventario'),
    'infraestructura': ('Revisando la infraestructura', 'Database Guardian, Smart Fiscal Status, AZUR, respaldos, Mail Pro y WhatsApp'),
    'recomendaciones': ('Revisando alertas verificables', 'ADI Intelligence Insights'),
    'plazos': ('Revisando plazos y vencimientos', 'Órdenes, presupuestos, retiros y compromisos'),
    'cancelaciones': ('Revisando cancelaciones', 'Smart Cancellation & Closure Management'),
    'resumen_coordinado': ('Coordinando consultas operativas', 'Plazos, previsión de órdenes y laboratorio ADI'),
    'pronostico_ordenes': ('Calculando la previsión de órdenes nuevas', 'Historial de órdenes de reparación'),
}

_obj = lambda props=None, required=None: {'type': 'object', 'additionalProperties': False, 'required': required or [], 'properties': props or {}}
TOOLS = [
    {'type': 'function', 'name': 'finanzas', 'strict': True, 'description': 'Ventas, ingresos confirmados, facturación autorizada y gastos: hoy, ayer, mes, mes anterior al mismo día, año y año anterior; capital pendiente de cartera. La rentabilidad no se calcula.', 'parameters': _obj()},
    {'type': 'function', 'name': 'facturacion', 'strict': True, 'description': 'Reporte de facturación del ambiente vigente entre dos fechas (AAAA-MM-DD; null = mes en curso): facturado, cobrado, por cobrar, formas de pago, notas de crédito y año.',
     'parameters': _obj({'desde': {'type': ['string', 'null']}, 'hasta': {'type': ['string', 'null']}}, ['desde', 'hasta'])},
    {'type': 'function', 'name': 'cartera', 'strict': True, 'description': 'Cartera (ADI Smart Collections): capital pendiente, vencido, pago al retirar, conciliación y las cuentas con pago vencido o compromiso incumplido.', 'parameters': _obj()},
    {'type': 'function', 'name': 'atencion_clientes', 'strict': True, 'description': 'Atención a clientes: conversaciones que esperan a un asesor, solicitudes de atención humana abiertas, métricas del centro de atención y estado de WhatsApp.', 'parameters': _obj()},
    {'type': 'function', 'name': 'repuestos', 'strict': True, 'description': 'Órdenes en espera de repuesto, con días de espera.', 'parameters': _obj()},
    {'type': 'function', 'name': 'inventario_bajo', 'strict': True, 'description': 'Inventario (solo lectura): productos agotados o bajo el mínimo, resumen del inventario, series repetidas, existencias inconsistentes, movimientos posiblemente duplicados, baja rotación, variaciones de costo, garantías por vencer y sugerencias de reposición con su base de cálculo. ADI no puede mover existencias, cambiar costos ni aprobar ajustes.', 'parameters': _obj()},
    {'type': 'function', 'name': 'infraestructura', 'strict': True, 'description': 'Estado verificado de la base de datos (Database Guardian, migraciones pendientes), Smart Fiscal Status, AZUR (sin secretos), respaldos, Mail Pro y WhatsApp.', 'parameters': _obj()},
    {'type': 'function', 'name': 'plazos', 'strict': True, 'description': 'Plazos reales próximos y vencidos: entregas estimadas (vencidas y en 24 h), presupuestos por vencer, equipos que superaron el plazo de retiro y compromisos de pago próximos.', 'parameters': _obj()},
    {'type': 'function', 'name': 'cancelaciones', 'strict': True, 'description': 'Cancelaciones de reparaciones: por estado (solicitada, pendiente de liquidación, pendiente de retiro, cerrada), motivos frecuentes, valores recuperados y devoluciones.', 'parameters': _obj()},
    {'type': 'function', 'name': 'resumen_coordinado', 'strict': True, 'description': 'Consulta coordinada de plazos, previsión de órdenes y disponibilidad de las funciones del laboratorio. Indica consultas parciales.', 'parameters': _obj()},
    {'type': 'function', 'name': 'pronostico_ordenes', 'strict': True, 'description': 'Previsión de nuevas órdenes de reparación para siete días, con error de validación y aviso cuando el historial es insuficiente. No es un pronóstico de dinero ni de entregas.', 'parameters': _obj()},
    {'type': 'function', 'name': 'recomendaciones', 'strict': True, 'description': 'Alertas verificables con prioridad y acción sugerida (ADI Intelligence Insights).', 'parameters': _obj()},
]
ROLES = {t['name']: (ADMIN,) for t in TOOLS}


def allowed(user, name):
    roles = ROLES.get(name)
    return roles is None or (user is not None and user['role'] in roles)


def _cents(v):
    return None if v is None else round(int(v) / 100, 2)


def _usd(cents):
    import banking
    return banking.money(cents)


def _safe(fn):
    def wrapper(c, now, *args):
        try:
            return fn(c, now, *args)
        except Exception as error:
            print('adi-exec', fn.__name__, type(error).__name__, flush=True)
            return {'error': 'no_disponible', 'mensaje': 'No se pudo consultar en este momento. Dilo así; no inventes datos.'}
    wrapper.__name__ = fn.__name__
    return wrapper


@_safe
def finanzas(c, now):
    import mission_control
    s = mission_control.summary(c, now)
    block = lambda b: None if not b else {k: _cents(b[k]) for k in ('today', 'yesterday', 'month', 'prev_month', 'year', 'prev_year')}
    return {'moneda': 'USD', 'hoy': s['today'], 'ventas': block(s.get('sales')), 'ingresos_confirmados': block(s.get('income')), 'facturacion_autorizada': block(s.get('invoiced')),
            'gastos': block(s.get('expenses')), 'cartera': {k: _cents(v) for k, v in (s.get('portfolio') or {}).items()} or None,
            'rentabilidad': 'no_disponible: ' + s['profitability']['reason'], 'fuentes': s['sources'],
            'nota': 'prev_month = mes anterior hasta el mismo día; prev_year = mismo tramo del año anterior. Facturación autorizada no implica cobrada.'}


@_safe
def facturacion(c, now, args):
    import invoice_reports
    import invoicing
    first = now.date().replace(day=1).isoformat()
    raw = {'desde': args.get('desde') or first, 'hasta': args.get('hasta') or now.date().isoformat()}
    arg = lambda k: {'from': raw['desde'], 'to': raw['hasta']}.get(k, '') or ''
    f = invoice_reports.parse(arg, now)
    r = invoice_reports.report(c, f, now)
    return {'ambiente': r['environment_label'], 'desde': f['from'], 'hasta': f['to'], 'comprobantes': r['documents'], 'emitidos_sin_rechazo': r['billed_documents'],
            'facturado': _cents(r['billed_cents']), 'cobrado': _cents(r['collected_cents']), 'por_cobrar': _cents(r['outstanding_cents']), 'iva': _cents(r['tax_cents']),
            'por_estado': {invoicing.STATUS.get(k, k): v for k, v in r['by_status'].items()}, 'por_forma_de_pago': [{m['label']: _cents(m['amount_cents'])} for m in r['by_method']],
            'notas_de_credito': r['credit_notes'], 'anio': {'anio': r['annual']['year'], 'facturado': _cents(r['annual']['year_cents']), 'anio_anterior_mismo_dia': _cents(r['annual']['prev_year_cents'])},
            'metodo': r['method_note']}


@_safe
def cartera(c, now):
    import collections_center
    p = collections_center.portfolio(c, now)
    k = p['kpis']
    flagged = [it for it in p['items'] if it['state'] in ('pago_vencido', 'mora_90', 'compromiso_incumplido', 'pendiente_conciliacion', 'vence_hoy')]
    flagged.sort(key=lambda it: -(it.get('days_overdue') or 0))
    return {'kpis': {key: (_cents(v) if key.endswith('_cents') else v) for key, v in k.items()},
            'cuentas_con_atencion': [{'orden': it['code'], 'cliente': it['client'], 'estado': it['state_label'], 'saldo': _cents(it['balance_cents']),
                                      'dias_vencido': it.get('days_overdue'), 'vence': it.get('due_date') or ''} for it in flagged[:15]],
            'total_cuentas_con_atencion': len(flagged),
            'nota': 'La exigibilidad corre desde la entrega o el compromiso, nunca desde la recepción. Pago al retirar no es cartera vencida.'}


@_safe
def atencion_clientes(c, now):
    import live_support
    import whatsapp_handoff as handoff
    s = live_support.summary(c)
    cases = []
    if handoff.installed(c):
        cases = [{'codigo': r['code'], 'canal': r['channel'], 'prioridad': r['priority'], 'motivo': r['reason'], 'desde': r['created_at']}
                 for r in c.execute("SELECT code,channel,priority,reason,created_at FROM adi_handoffs WHERE status IN ('pendiente','asignada') ORDER BY created_at LIMIT 20")]
    wa = {}
    try:
        import whatsapp_business
        o = whatsapp_business.overview(c)
        wa = {'estado': o['state'], 'respuestas_automaticas': o['adi']['auto_reply'], 'ultimo_mensaje_entrante': o['adi']['last_inbound'],
              'limite_mensual_respuestas_adi': whatsapp_business.MAX_MONTHLY_ADI_REPLIES, 'respuestas_adi_este_mes': whatsapp_business.monthly_adi_reply_count(c, now)}
    except Exception:
        wa = {'estado': 'no_disponible'}
    return {'contadores': s.get('counts', {}), 'solicitudes_abiertas': cases, 'metricas_7_dias': live_support.metrics(c), 'whatsapp': wa}


@_safe
def repuestos(c, now):
    import adi_admin
    rows = adi_admin._orders(c, "o.status='esperando_repuesto'", (), 30, now.date())
    return {'total': len(rows), 'ordenes': rows}


@_safe
def inventario_bajo(c, now):
    import inventory
    alerts = inventory.overview(c, now)['alerts']
    out = {'total': len(alerts), 'productos': [{k: r.get(k) for k in ('code', 'name', 'stock', 'min_stock') if k in r} for r in alerts[:30]]}
    try:   # ADI Inventory Intelligence 5.0: hallazgos verificables, sin claves ni datos de clientes
        import inventory_intelligence
        a = inventory_intelligence.analyze(c, now)
        short = lambda rows, keys: [{k: r.get(k) for k in keys} for r in rows[:10]]
        out['inteligencia'] = {'resumen': a['resumen'], 'reposicion': short(a['reposicion'], ('name', 'stock', 'min_stock', 'suggested', 'basis')),
                               'series_repetidas': a['series_repetidas'][:10], 'inconsistencias': short(a['inconsistencias'], ('name', 'detail')),
                               'movimientos_duplicados': short(a['movimientos_duplicados'], ('name', 'detail', 'movements')),
                               'baja_rotacion': short(a['baja_rotacion'], ('name', 'stock', 'last_exit')),
                               'variaciones_costo': short(a['variaciones_costo'], ('name', 'previous_cents', 'last_cents', 'change_bp', 'at')),
                               'garantias_por_vencer': a['garantias_por_vencer'],
                               'nota': 'Sugerencias informativas. Solo una persona autorizada registra compras, ajustes o cambios de costo.'}
    except Exception as error:
        print('adi-exec inventario inteligencia', type(error).__name__, flush=True)
    return out


@_safe
def infraestructura(c, now):
    out = {}
    try:
        import db_guardian
        g = db_guardian.status(c, now)
        out['base_de_datos'] = {'nivel': g['label'], 'motivo': g['reason'], 'comprobado': g['checked_at'], 'latencia_ms': g['latency_ms'],
                                'migraciones': g['migrations'], 'migraciones_pendientes': g['pending'], 'esquema_correcto': g['schema_ok'], 'incidencias_activas': g['incidents_active']}
    except Exception as error:
        out['base_de_datos'] = 'no_disponible (%s)' % type(error).__name__
    try:
        import fiscal_status
        f = fiscal_status.status(c, now)
        out['estado_fiscal'] = {k: f.get(k) for k in ('level', 'label', 'reason', 'checked_at', 'environment') if k in f}
    except Exception as error:
        out['estado_fiscal'] = 'no_disponible (%s)' % type(error).__name__
    try:
        import azur_invoicing
        a = azur_invoicing.readiness(c)
        out['azur'] = {'listo': a.get('ready'), 'problemas': a.get('problems', [])[:5]}
    except Exception as error:
        out['azur'] = 'no_disponible (%s)' % type(error).__name__
    try:
        import backups
        ok = [r for r in backups.runs(c) if r.get('status') == 'correcto']
        out['respaldos'] = {'ultimo_correcto': (ok[0].get('finished_at') or ok[0].get('started_at') or '') if ok else 'sin registro', 'destino': ok[0].get('destination', '') if ok else ''}
    except Exception as error:
        out['respaldos'] = 'no_disponible (%s)' % type(error).__name__
    try:
        import stability
        st = stability.status(c, now)
        out['estabilidad'] = {'estado': st.get('label'), 'version': st.get('version'), 'pruebas_con_aviso': [t['name'] for t in st.get('tests', []) if t.get('status') != 'ok']}
    except Exception as error:
        out['estabilidad'] = 'no_disponible (%s)' % type(error).__name__
    try:
        out['correo'] = mail_delivery_health(c, now)
    except Exception as error:
        out['correo'] = 'no_disponible (%s)' % type(error).__name__
    return out


def mail_delivery_health(c, now):
    import mail_pro
    import mail_tracking
    since = mail_tracking.stamp(now - timedelta(hours=24))
    recent = c.execute("SELECT status,COUNT(*) total FROM mail_deliveries WHERE updated_at>=? AND resolved_at='' "
                       "AND status IN ('fallido','rebotado','demorado','desconocido') GROUP BY status", (since,))
    return {'configurado': bool(mail_pro.status().get('configured')),
            'incidencias_24h': {row['status']: row['total'] for row in recent}}


@_safe
def plazos(c, now):
    """Plazos REALES (con fecha registrada): nada se estima. Entregas estimadas (fin del día de Ecuador), validez de presupuestos enviados,
    plazo de retiro superado (permanencia) y compromisos de pago de los próximos 3 días."""
    today = now.date()
    active = "o.status NOT IN ('entregado','listo','espera_entrega') AND o.estimated_delivery!=''"
    rows = c.execute("SELECT o.code,o.estimated_delivery,cl.name FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE " + active + ' ORDER BY o.estimated_delivery').fetchall()
    overdue = [{'orden': r['code'], 'cliente': r['name'], 'entrega_estimada': r['estimated_delivery']} for r in rows if r['estimated_delivery'] < today.isoformat()]
    soon = [{'orden': r['code'], 'cliente': r['name'], 'entrega_estimada': r['estimated_delivery']} for r in rows if r['estimated_delivery'] in (today.isoformat(), (today + timedelta(days=1)).isoformat())]
    quotes = [{'presupuesto': r['code'], 'orden': r['orden'], 'vence': r['valid_until']} for r in c.execute(
        "SELECT q.code,q.valid_until,o.code orden FROM quotes q JOIN orders o ON o.id=q.order_id WHERE q.deleted_at='' AND q.status='enviado' AND q.valid_until!='' "
        'AND q.valid_until>=? AND q.valid_until<=? ORDER BY q.valid_until', (today.isoformat(), (today + timedelta(days=2)).isoformat()))]
    commitments = []
    try:
        commitments = [{'orden': r['code'], 'vence': r['due_date']} for r in c.execute(
            "SELECT o.code,p.due_date FROM payment_commitments p JOIN orders o ON o.id=p.order_id WHERE p.status NOT IN ('reprogramado','cancelado','cumplido') "
            'AND p.due_date>=? AND p.due_date<=? ORDER BY p.due_date', (today.isoformat(), (today + timedelta(days=3)).isoformat()))]
    except Exception:
        commitments = []
    return {'hoy': today.isoformat(), 'entregas_vencidas': overdue[:20], 'entregas_proximas_24h': soon[:20], 'presupuestos_por_vencer': quotes[:20],
            'compromisos_proximos_3_dias': commitments[:20], 'nota': 'Solo plazos con fecha registrada; nada se estima ni se reinicia.'}

@_safe
def pronostico_ordenes(c, now):
    import adi_forecast
    return adi_forecast.intake(c, now)


@_safe
def _laboratorio(c, now):
    import adi_lab
    return {'instalado': adi_lab.installed(c), 'pdf_originales': adi_lab.originals_installed(c)}


def coordinated(c, now):
    deadline = plazos(c, now)
    forecast = pronostico_ordenes(c, now)
    lab = _laboratorio(c, now)
    if 'error' not in deadline:
        deadline = {key: len(value) for key, value in deadline.items() if isinstance(value, list)}
        deadline['limite_por_categoria'] = 20
    return {'status': 'partial' if any('error' in result for result in (deadline, forecast, lab)) else 'ready',
            'consulted_at': now.isoformat(timespec='seconds'),
            'plazos': deadline, 'pronostico': forecast, 'laboratorio': lab}


def run(c, now, name, args, user):
    """Ejecuta una herramienta ejecutiva si el usuario tiene permiso. None si no es de este módulo."""
    if name not in ROLES:
        return None
    if not allowed(user, name):
        return {'error': 'sin_permiso', 'mensaje': 'El usuario no tiene permiso para esta información. Dilo así, sin dar datos.'}
    if name == 'facturacion':
        return facturacion(c, now, args)
    if name == 'recomendaciones':
        return {'recomendaciones': insights(c, now)['items']}
    if name == 'resumen_coordinado':
        return coordinated(c, now)
    if name == 'plazos':
        return plazos(c, now)
    if name == 'cancelaciones':
        import order_cancellations
        return order_cancellations.stats(c)
    return {'finanzas': finanzas, 'cartera': cartera, 'atencion_clientes': atencion_clientes, 'repuestos': repuestos, 'inventario_bajo': inventario_bajo,
            'infraestructura': infraestructura, 'pronostico_ordenes': pronostico_ordenes}[name](c, now)


def meta(tools, now):
    """Pasos realmente ejecutados (en orden, sin repetir) y fuentes internas para mostrar con la respuesta."""
    names = list(dict.fromkeys(t for t in tools or [] if t))
    return {'steps': [STEPS[n][0] for n in names if n in STEPS], 'sources': list(dict.fromkeys(STEPS[n][1] for n in names if n in STEPS)),
            'consulted_at': now.isoformat(timespec='seconds')}


# ------------------------------------------------------------------------------------------------------------------ Insights
PRIORITY = {'critica': 0, 'alta': 1, 'media': 2, 'informativa': 3}
LEVEL_LABELS = {'critica': 'Crítica', 'alta': 'Alta', 'media': 'Media', 'informativa': 'Informativa'}
# ADI 6.0: nivel y departamento de cada alerta (el nivel de «atención humana» depende de la prioridad real de las solicitudes).
RULES = {'ordenes_vencidas': ('alta', 'Operaciones técnicas'), 'ordenes_sin_movimiento': ('media', 'Operaciones técnicas'),
         'presupuestos_sin_respuesta': ('media', 'Presupuestos y ventas'), 'repuestos_pendientes': ('media', 'Inventario y logística'),
         'equipos_sin_retirar': ('media', 'Operaciones técnicas'), 'compromisos_incumplidos': ('alta', 'Cartera y cobranzas'),
         'pagos_por_conciliar': ('media', 'Finanzas y contabilidad'), 'atencion_humana': (None, 'Atención al cliente'),
         'inventario_bajo': ('informativa', 'Inventario y logística'), 'infra_base': ('critica', 'Seguridad e infraestructura'),
         'migraciones_pendientes': ('media', 'Seguridad e infraestructura'), 'infra_fiscal': ('critica', 'Facturación electrónica'),
         'entregas_por_vencer': ('media', 'Operaciones técnicas'), 'presupuestos_por_vencer': ('informativa', 'Presupuestos y ventas'),
         'cancelaciones_por_confirmar': ('alta', 'Operaciones técnicas'), 'cancelaciones_pendientes': ('media', 'Cartera y cobranzas'),
         # ADI Financial Intelligence (Financial Management 5.0 · Fase 7): reglas de solo lectura sobre datos financieros reales.
         'facturas_rechazadas': ('alta', 'Facturación electrónica'), 'facturas_sin_autorizar': ('media', 'Facturación electrónica'),
         'cobros_con_factura_en_borrador': ('media', 'Facturación electrónica'),
         'caja_abierta_prolongada': ('alta', 'Caja'), 'caja_en_revision': ('media', 'Caja'), 'caja_faltantes_recurrentes': ('media', 'Auditoría financiera'),
         'caja_diferencias_registradas': ('media', 'Caja'), 'caja_reserva_inconsistente': ('alta', 'Caja'),
         'caja_egreso_sin_concepto': ('media', 'Auditoría financiera'),
         'anticipos_sin_aplicar': ('media', 'Finanzas y contabilidad'), 'datafast_sin_liquidar': ('media', 'Finanzas y contabilidad'),
         'extracto_sin_conciliar': ('media', 'Finanzas y contabilidad'), 'auditoria_financiera': ('informativa', 'Auditoría financiera'),
         'transferencias_duplicadas': ('alta', 'Auditoría financiera'), 'anticipos_posible_duplicado': ('media', 'Auditoría financiera'),
         'transferencias_por_conciliar': ('media', 'Finanzas y contabilidad'), 'azur_conectividad': ('alta', 'Facturación electrónica'),
         'notas_credito_pendientes': ('informativa', 'Facturación electrónica'),
         'notas_credito_inconsistentes': ('alta', 'Facturación electrónica'),
         'anticipos_superan_factura': ('alta', 'Auditoría financiera'),
         'caja_referencias_repetidas': ('media', 'Auditoría financiera'),
         # Payment & Balance Premium 4.0: pagos de órdenes y devoluciones con aprobación.
         'pagos_orden_posible_duplicado': ('alta', 'Auditoría financiera'), 'devoluciones_por_decidir': ('media', 'Finanzas y contabilidad'),
         'devolucion_sin_nota_credito': ('media', 'Facturación electrónica'),
         # ADI Inventory Intelligence 5.0 (Inventory Control Premium 5.0 · Fase 7): solo lectura sobre el inventario real.
         'inventario_agotado': ('media', 'Inventario y logística'), 'inventario_series_repetidas': ('alta', 'Inventario y logística'),
         'inventario_inconsistente': ('alta', 'Inventario y logística'), 'inventario_movimiento_duplicado': ('media', 'Inventario y logística'),
         'inventario_variacion_costo': ('media', 'Inventario y logística'), 'inventario_baja_rotacion': ('informativa', 'Inventario y logística'),
         'inventario_garantias_por_vencer': ('informativa', 'Inventario y logística'), 'inventario_reposicion': ('informativa', 'Inventario y logística'),
         'inventario_por_agotarse': ('media', 'Inventario y logística'), 'inventario_bajo_costo': ('alta', 'Inventario y logística')}


def insights(c, now):
    """Recomendaciones verificables. Cada una: clave única (sin duplicados), motivo, prioridad, fecha de detección (ahora: se calcula en
    vivo), registros relacionados, datos usados, acción sugerida y enlace al módulo. Un fallo en una fuente no inventa nada: se omite."""
    items = []
    stamp = now.isoformat(timespec='seconds')

    def add(key, title, priority, reason, records, data, action, href, targets=()):
        level, department = RULES.get(key, (None, 'Administración ejecutiva'))
        priority = level or {'baja': 'informativa'}.get(priority, priority)
        items.append({'key': key, 'title': title, 'priority': priority, 'level_label': LEVEL_LABELS[priority], 'department': department, 'reason': reason, 'detected_at': stamp, 'records': records[:8], 'data': data,
                      'action': action, 'href': href, 'targets': list(targets)[:8]})

    def guard(fn):
        try:
            fn()
        except Exception as error:
            print('adi-insight', fn.__name__, type(error).__name__, flush=True)

    def record_targets(table, field, codes, href):
        codes = list(dict.fromkeys(codes))[:8]
        if not codes:
            return []
        marks = ','.join('?' for _ in codes)
        rows = c.execute(f'SELECT id,{field} FROM {table} WHERE {field} IN ({marks})', codes).fetchall()
        ids = {r[field]: r['id'] for r in rows}
        return [{'label': code, 'href': href + str(ids[code])} for code in codes if code in ids]

    def invoice_targets(rows, number):
        return [{'label': number(r), 'href': '#invoicing?invoice=' + str(r['id'])} for r in rows[:8]]

    def orders():
        import adi_admin
        a = adi_admin.alerts(c, now)
        by = {}
        for item in a.get('avisos', []):
            by.setdefault(item['tipo'], []).append(item['texto'].split(' (')[0].split(' · ')[0])
        rules = (('entrega_vencida', 'ordenes_vencidas', 'Reparaciones con entrega vencida', 'alta', '%d órdenes superaron su fecha estimada de entrega.',
                  'Fecha estimada de entrega anterior a hoy y orden sin entregar.', 'Revisa cada orden y actualiza la fecha o informa al cliente.', '#orders?active=1'),
                 ('sin_movimiento', 'ordenes_sin_movimiento', 'Órdenes activas sin movimiento', 'media', '%d órdenes activas no tienen movimientos recientes.',
                  a.get('criterio_sin_movimiento', 'Sin eventos recientes en el historial.'), 'Revisa su estado con el técnico asignado.', '#orders?active=1'),
                 ('presupuesto_vencido', 'presupuestos_sin_respuesta', 'Presupuestos sin respuesta', 'media', '%d presupuestos enviados vencieron sin respuesta del cliente.',
                  'Presupuestos enviados con validez vencida y sin decisión.', 'Haz seguimiento con el cliente.', '#orders?active=1'))
        for tipo, key, title, prio, reason, data, action, href in rules:
            codes = by.get(tipo) or []
            if codes:
                add(key, title, prio, reason % len(codes), codes, data, action, href,
                    record_targets('orders', 'code', codes, '#orders?id='))

    def parts():
        n = c.execute("SELECT COUNT(*) FROM orders WHERE status='esperando_repuesto'").fetchone()[0]
        if n:
            codes = [r[0] for r in c.execute("SELECT code FROM orders WHERE status='esperando_repuesto' ORDER BY received_at LIMIT 8")]
            add('repuestos_pendientes', 'Repuestos pendientes', 'media', '%d órdenes esperan un repuesto.' % n, codes, 'Órdenes en estado «Esperando repuesto».',
                'Confirma con el proveedor la fecha de llegada.', '#orders?status=esperando_repuesto')

    def pickups():
        rows = c.execute("SELECT code,COALESCE((SELECT MAX(created_at) FROM order_status_log l WHERE l.order_id=o.id AND l.to_status IN ('listo','espera_entrega')),'') at "
                         "FROM orders o WHERE status IN ('listo','espera_entrega')").fetchall()
        old = [r['code'] for r in rows if r['at'] and r['at'][:10] <= (now.date() - timedelta(days=30)).isoformat()]
        if old:
            add('equipos_sin_retirar', 'Equipos pendientes de retiro (30 días o más)', 'media', '%d equipos listos llevan 30 días o más sin retirarse.' % len(old), old,
                'Fecha en que la orden pasó a «Listo» o «Espera de entrega».', 'Contacta al cliente para coordinar el retiro.', '#invoicing?tab=retiros')

    def collections():
        import collections_center
        p = collections_center.portfolio(c, now)
        broken = [it['code'] for it in p['items'] if it['state'] == 'compromiso_incumplido']
        if broken:
            add('compromisos_incumplidos', 'Compromisos de pago incumplidos', 'alta', '%d compromisos de pago no se cumplieron.' % len(broken), broken,
                'Estado financiero de ADI Smart Collections.', 'Revisa el expediente del cliente antes de contactarlo.', '#invoicing?tab=cartera')
        recon = [it['code'] for it in p['items'] if it['state'] == 'pendiente_conciliacion']
        if recon:
            add('pagos_por_conciliar', 'Pagos pendientes de conciliación', 'media', '%d cuentas tienen transferencias por validar.' % len(recon), recon,
                'Transferencias registradas y aún no validadas.', 'Valida las transferencias en Pagos.', '#invoicing?tab=pagos')

    def support():
        import whatsapp_handoff as handoff
        if not handoff.installed(c):
            return
        rows = c.execute("SELECT code,priority FROM adi_handoffs WHERE status='pendiente' ORDER BY created_at").fetchall()
        if rows:
            high = any(r['priority'] in ('alta', 'urgente') for r in rows)
            urgent = any(r['priority'] == 'urgente' for r in rows)
            add('atencion_humana', 'Solicitudes de atención humana', 'critica' if urgent else 'alta' if high else 'media', '%d clientes esperan a un asesor.' % len(rows), [r['code'] for r in rows],
                'Solicitudes de atención abiertas y sin aceptar.', 'Atiende primero la que más espera.', '#live')

    def stock():
        import inventory
        n = inventory.alert_count(c)
        if n:
            add('inventario_bajo', 'Productos con inventario bajo', 'baja', '%d productos están agotados o bajo el mínimo.' % n, [], 'Existencias frente al mínimo de cada ficha.',
                'Revisa las compras pendientes.', '#inventory')
        import inventory_intelligence
        a = inventory_intelligence.analyze(c, now)
        names = lambda rows: [r['name'] for r in rows]
        if a['agotados']:
            add('inventario_agotado', 'Productos agotados', 'media', '%d productos sin existencias.' % len(a['agotados']), names(a['agotados']),
                'Existencias en 0 o menos con mínimo definido o con ventas recientes.', 'Revisa la reposición sugerida en el Centro de Inventario.', '#inventory')
        if a.get('por_agotarse'):
            add('inventario_por_agotarse', 'Productos próximos a agotarse', 'media', '%d productos en su mínimo o por debajo, aún con existencias.' % len(a['por_agotarse']),
                names(a['por_agotarse']), 'Existencias frente al mínimo de cada ficha.', 'Planifica la compra antes de que se agoten.', '#inventory')
        if a.get('bajo_costo'):
            add('inventario_bajo_costo', 'Precios inferiores al costo', 'alta', '%d productos con precio de venta (sin IVA) menor que su costo promedio.' % len(a['bajo_costo']),
                names(a['bajo_costo']), 'Precio sin IVA frente al costo promedio vigente.', 'Revisa el precio en la ficha; ADI no cambia precios.', '#inventory')
        if a['series_repetidas']:
            add('inventario_series_repetidas', 'Series repetidas en el inventario', 'alta', '%d números de serie aparecen en más de una unidad.' % len(a['series_repetidas']),
                [r['serial'] for r in a['series_repetidas']], 'Series normalizadas (mayúsculas y sin espacios).', 'Revisa el control de series; ADI no corrige unidades.', '#inventory')
        if a['inconsistencias']:
            add('inventario_inconsistente', 'Existencias inconsistentes', 'alta', '%d productos con existencias negativas o distintas de sus unidades con serie.' % len(a['inconsistencias']),
                names(a['inconsistencias']), 'Kardex frente a unidades disponibles y reservadas.', 'Haz un conteo físico; los ajustes solo se aplican al aprobarlo.', '#inventory')
        if a['movimientos_duplicados']:
            add('inventario_movimiento_duplicado', 'Movimientos posiblemente duplicados', 'media', '%d pares de movimientos iguales en menos de 2 minutos.' % len(a['movimientos_duplicados']),
                names(a['movimientos_duplicados']), 'Mismo producto, motivo, cantidad y usuario.', 'Revisa el Kardex; una corrección es un movimiento compensatorio.', '#inventory')
        if a['variaciones_costo']:
            add('inventario_variacion_costo', 'Variaciones de costo relevantes', 'media', '%d productos con un costo de compra que difiere 20 %% o más del promedio.' % len(a['variaciones_costo']),
                names(a['variaciones_costo']), 'Último costo de compra (30 días) frente al costo promedio anterior.', 'Confirma el documento; ADI no cambia costos ni precios.', '#inventory')
        if a['baja_rotacion']:
            add('inventario_baja_rotacion', 'Productos con baja rotación', 'informativa', '%d productos con existencias y sin ventas ni uso en 90 días.' % len(a['baja_rotacion']),
                names(a['baja_rotacion']), 'Última salida por venta o uso en orden.', 'Considera promociones o revisar el mínimo.', '#inventory')
        due = a['garantias_por_vencer']
        if due['cliente'] or due['proveedor']:
            add('inventario_garantias_por_vencer', 'Garantías próximas a vencer', 'informativa', '%d al cliente y %d de compra vencen en 30 días.' % (due['cliente'], due['proveedor']), [],
                'Fechas de garantía registradas (no estimadas).', 'Revisa la vista de garantías.', '#inventory')
        if a['reposicion']:
            add('inventario_reposicion', 'Reposición sugerida', 'informativa', '%d productos bajo el mínimo con cantidad sugerida.' % len(a['reposicion']),
                ['%s: %d' % (r['name'], r['suggested']) for r in a['reposicion']], 'Mínimo − existencias + consumo de 30 días.', 'Registra la compra si la apruebas.', '#inventory')

    def infra():
        import db_guardian
        g = db_guardian.status(c, now)
        if g['level'] in ('rojo', 'naranja') or g['incidents_active']:
            add('infra_base', 'Incidencia de base de datos', 'alta', g['reason'] or 'Database Guardian informa una incidencia.', [], 'Database Guardian Pro.',
                'Revisa Sistema → Database Guardian.', '#system')
        if g['pending']:
            add('migraciones_pendientes', 'Migraciones pendientes', 'media', '%d migraciones están pendientes de aplicar.' % len(g['pending']), g['pending'],
                'Migraciones verificadas frente al manifiesto.', 'Aplícalas desde Sistema con un respaldo reciente.', '#system')
        import fiscal_status
        f = fiscal_status.status(c, now)
        if f.get('level') == 'rojo':
            add('infra_fiscal', 'Facturación electrónica con problemas', 'alta', f.get('reason') or 'Smart Fiscal Status en rojo.', [], 'Smart Fiscal Status.',
                'Revisa Facturación → Estado fiscal antes de emitir.', '#invoicing')

    def recurrent_equipment():
        since = (now-timedelta(days=90)).isoformat(timespec='seconds')
        rows = c.execute("SELECT o.device_id,COUNT(*) n FROM order_recurrences r JOIN orders o ON o.id=r.order_id "
                         "WHERE r.created_at>=? AND r.created_at<=? GROUP BY o.device_id HAVING COUNT(*)>=2",
                         (since,now.isoformat(timespec='seconds'))).fetchall()
        if rows:
            add('tecnico_reincidencias','Equipos con revisiones técnicas recurrentes','media',
                ('Un equipo registró dos o más revisiones en 90 días.' if len(rows) == 1 else
                 '%d equipos registraron dos o más revisiones en 90 días.' % len(rows)), [],
                'Revisiones recurrentes registradas en las órdenes.',
                'Compara en el laboratorio las mediciones y las reparaciones de cada equipo.', '#orders')

    def mail_health():
        incidents = mail_delivery_health(c, now)['incidencias_24h']
        if incidents:
            add('infra_correo', 'Incidencias de Mail Pro', 'media',
                '%d incidencias de correo registradas en las últimas 24 horas.' % sum(incidents.values()), [],
                'Eventos de Mail Pro y respuestas SMTP o DSN.', 'Revisa las causas e intentos en Mail Pro.',
                '#mail?view=entregas&filtro=incidencias')

    def deadlines():
        p = plazos(c, now)
        soon = [o['orden'] for o in p['entregas_proximas_24h']]
        if soon:
            add('entregas_por_vencer', 'Entregas estimadas en las próximas 24 horas', 'media', '%d órdenes tienen su entrega estimada dentro de las próximas 24 horas.' % len(soon), soon,
                'Fecha estimada de entrega de órdenes activas sin entregar.', 'Confirma con el técnico que estarán listas o informa al cliente.', '#orders?active=1')
        quotes = [q['presupuesto'] for q in p['presupuestos_por_vencer']]
        if quotes:
            add('presupuestos_por_vencer', 'Presupuestos que vencen pronto', 'informativa', '%d presupuestos enviados vencen en los próximos 2 días.' % len(quotes), quotes,
                'Validez de presupuestos enviados sin decisión.', 'Recuerda al cliente que lo revise antes del vencimiento.', '#orders?active=1')

    def cancellations():
        import order_cancellations as oc
        if not oc.installed(c):
            return
        rows = c.execute("SELECT x.*,o.code FROM order_cancellations x JOIN orders o ON o.id=x.order_id WHERE x.state IN ('solicitada','cancelada')").fetchall()
        asked = [r['code'] for r in rows if r['state'] == 'solicitada']
        if asked:
            add('cancelaciones_por_confirmar', 'Cancelaciones por confirmar', 'alta', '%d clientes pidieron cancelar su reparación y esperan confirmación.' % len(asked), asked,
                'Solicitudes de cancelación registradas (personal o portal).', 'Revisa cada solicitud y confírmala o reabre la orden.', '#orders?active=1')
        pending = [r['code'] for r in rows if r['state'] == 'cancelada']
        if pending:
            add('cancelaciones_pendientes', 'Cancelaciones sin cerrar', 'media', '%d órdenes canceladas esperan liquidación o la devolución del equipo.' % len(pending), pending,
                'Cancelaciones confirmadas sin cierre.', 'Liquida lo autorizado o el saldo a favor y registra la devolución del equipo.', '#orders?active=1')

    def agenda():
        import appointment_whatsapp
        found = appointment_whatsapp.overview(c, now)
        if found['vencidas']:
            add('citas_vencidas', 'Citas vencidas sin cierre', 'media', '%d citas pasaron su hora y siguen abiertas.' % len(found['vencidas']), found['vencidas'],
                'Estado registrado de la cita.', 'Registra la atención o la inasistencia, o reprograma.', '#appointments',
                record_targets('appointments', 'public_code', found['vencidas'], '#appointments?appointment='))
        if found['inasistencias']:
            add('citas_inasistencia', 'Clientes que no asistieron', 'media', '%d inasistencias sin un enlace de reagendamiento vigente.' % len(found['inasistencias']), found['inasistencias'],
                'Inasistencias y enlaces registrados.', 'Reprograma, reactiva o envía el enlace de reagendamiento.', '#appointments',
                record_targets('appointments', 'public_code', found['inasistencias'], '#appointments?appointment='))
        if found['fallidas']:
            add('citas_comunicacion', 'Comunicaciones de citas fallidas', 'media', '%d citas tienen un aviso fallido.' % len(found['fallidas']), found['fallidas'],
                'Resultado real del correo o de Meta.', 'Abre la cita y reintenta el canal que falló.', '#appointments',
                record_targets('appointments', 'public_code', found['fallidas'], '#appointments?appointment='))
        if found['contacto']:
            add('citas_contacto', 'Citas con contacto incompleto', 'baja', '%d citas sin celular válido o sin correo.' % len(found['contacto']), found['contacto'],
                'Datos de la cita.', 'Completa el contacto con «Editar cita».', '#appointments',
                record_targets('appointments', 'public_code', found['contacto'], '#appointments?appointment='))

    def licenses():
        if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='license_units'").fetchone():
            return
        today = now.date().isoformat()
        upper = (now + timedelta(days=7)).date().isoformat()
        rows = c.execute(
            "SELECT code,client_id,expires_at FROM license_units WHERE status IN ('entregada','vencida') "
            "AND renewed_to IS NULL AND expires_at<>'' AND expires_at>=? AND expires_at<? ORDER BY expires_at,id",
            ((now - timedelta(days=30)).date().isoformat(), upper + 'T23:59:59'),
        ).fetchall()
        for key, title, priority, matches in (
            ('licencias_vencidas', 'Licencias vencidas recientemente', 'alta', [r for r in rows if r['expires_at'][:10] < today]),
            ('licencias_por_vencer', 'Licencias por vencer en 7 días', 'media', [r for r in rows if r['expires_at'][:10] >= today]),
        ):
            if not matches:
                continue
            codes = [r['code'] for r in matches if r['code']]
            targets = [{'label': 'Cliente de ' + r['code'], 'href': '#clients?id=' + str(r['client_id'])}
                       for r in matches[:8] if r['client_id'] and r['code']]
            add(key, title, priority, '%d licencias sin renovación registrada.' % len(matches), codes,
                'Vigencia registrada de la licencia entregada.', 'Confirma la vigencia en Licencias Pro.', '#licenses', targets)

    def finance():
        """ADI Financial Intelligence: fiscal, caja, anticipos, DATAFAST, extractos y auditoría. Solo cuenta lo registrado; una tabla
        ausente (migración sin aplicar) se omite sin inventar."""
        tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        ago = lambda **kw: (now - timedelta(**kw)).isoformat(timespec='seconds')
        number = lambda r: '%s-%s-%s' % (r['establishment'] or '000', r['emission_point'] or '000', str(r['sequential'] or '').zfill(9)) if r['sequential'] else 'borrador %d' % r['id']
        if 'invoices' in tables:
            rows = c.execute("SELECT id,establishment,emission_point,sequential FROM invoices WHERE status='rechazado' AND updated_at>=? ORDER BY id DESC", (ago(days=30),)).fetchall()
            if rows:
                add('facturas_rechazadas', 'Facturas rechazadas por el SRI', 'alta', 'Facturas rechazadas en los últimos 30 días: %d.' % len(rows), [number(r) for r in rows],
                    'Estado real de cada factura (respuesta del SRI a través de AZUR).', 'Revisa el motivo del rechazo, corrige los datos y vuelve a emitir.', '#invoicing', invoice_targets(rows, number))
            rows = c.execute("SELECT id,establishment,emission_point,sequential FROM invoices WHERE status IN ('pendiente','enviado') AND emitted_at<>'' AND emitted_at<=? ORDER BY id", (ago(hours=24),)).fetchall()
            if rows:
                add('facturas_sin_autorizar', 'Facturas sin autorización (más de 24 horas)', 'media', 'Facturas emitidas que siguen sin autorización: %d.' % len(rows), [number(r) for r in rows],
                    'Estado de autorización registrado.', 'Consulta su estado en AZUR desde Facturación.', '#invoicing', invoice_targets(rows, number))
        if {'invoices', 'order_payments'} <= tables:
            rows = c.execute(
                "SELECT i.id FROM invoices i WHERE i.status='borrador' AND i.updated_at<=? "
                'AND EXISTS (SELECT 1 FROM order_payments p WHERE p.order_id=i.order_id '
                "AND p.kind='pago' AND p.method='efectivo' AND COALESCE(p.voided_at,'')='') ORDER BY i.id",
                (ago(hours=24),),
            ).fetchall()
            if rows:
                add('cobros_con_factura_en_borrador', 'Cobros con factura en borrador', 'media',
                    'Borradores sin actualizar en 24 horas con cobros vigentes en efectivo: %d.' % len(rows),
                    ['Borrador #%d' % r['id'] for r in rows], 'Borrador asociado a la orden y cobro en efectivo registrado.',
                    'Revisa el borrador antes de continuar el trámite fiscal.', '#invoicing',
                    invoice_targets(rows, lambda r: 'Borrador #%d' % r['id']))
        if 'cash_sessions' in tables:
            rows = c.execute("SELECT code FROM cash_sessions WHERE status IN ('abierta','arqueo') AND opened_at<=? ORDER BY id", (ago(hours=16),)).fetchall()
            if rows:
                add('caja_abierta_prolongada', 'Caja abierta por más de 16 horas', 'alta', 'Cajas abiertas desde un turno anterior: %d.' % len(rows), [r['code'] for r in rows],
                    'Fecha de apertura de cada sesión de caja.', 'Haz el arqueo y cierra la caja del turno anterior antes de seguir cobrando.', '#invoicing')
            rows = c.execute("SELECT code FROM cash_sessions WHERE status='revision' ORDER BY id").fetchall()
            if rows:
                add('caja_en_revision', 'Cierres de caja con diferencia por revisar', 'media', 'Cierres que superan la diferencia aceptada: %d.' % len(rows), [r['code'] for r in rows],
                    'Diferencia entre lo esperado y lo contado en cada cierre.', 'Revisa la explicación y aprueba o registra un ajuste posterior.', '#invoicing')
            rows = c.execute("SELECT u.name,COUNT(*) n,SUM(k.difference_cents) cents FROM cash_session_closings k JOIN cash_sessions s ON s.id=k.session_id JOIN users u ON u.id=s.cashier_id "
                             "WHERE k.difference_cents<0 AND k.closed_at>=? GROUP BY s.cashier_id HAVING COUNT(*)>=3", (ago(days=30),)).fetchall()
            if rows:
                add('caja_faltantes_recurrentes', 'Faltantes de caja recurrentes', 'media', ('1 cajero con 3 o más cierres con faltante en 30 días.' if len(rows) == 1 else '%d cajeros con 3 o más cierres con faltante en 30 días.' % len(rows)),
                    ['%s: %d cierres, %s' % (r['name'], r['n'], _usd(-r['cents'])) for r in rows], 'Diferencias registradas en los cierres de caja.',
                    'Revisa el procedimiento de arqueo con cada cajero; no implica responsabilidad sin revisión.', '#invoicing')
        if {'cash_sessions', 'cash_session_closings'} <= tables:
            rows = c.execute("SELECT s.code, k.difference_cents FROM cash_session_closings k JOIN cash_sessions s ON s.id=k.session_id "
                             "WHERE s.status='cerrada_diferencia' AND k.closed_at>=? AND k.difference_cents<>0 ORDER BY k.closed_at DESC", (ago(days=30),)).fetchall()
            if rows:
                add('caja_diferencias_registradas', 'Cierres con faltante o sobrante', 'media', 'Cierres con diferencia registrados en 30 días: %d.' % len(rows),
                    ['%s: %s %s' % (r['code'], 'faltante' if r['difference_cents'] < 0 else 'sobrante', _usd(abs(r['difference_cents']))) for r in rows],
                    'Diferencia guardada en el cierre.', 'Contrasta el arqueo y la explicación con los movimientos del turno.', '#invoicing')
            rows = c.execute("SELECT s.code FROM cash_session_closings k JOIN cash_sessions s ON s.id=k.session_id "
                             "WHERE s.status<>'anulada' AND k.reserved_cents>0 AND (k.reserved_cents>k.counted_cash_cents "
                             "OR k.reserved_cents+k.withdrawn_cents<>k.counted_cash_cents) ORDER BY k.closed_at DESC").fetchall()
            if rows:
                add('caja_reserva_inconsistente', 'Reservas de caja inconsistentes', 'alta', 'Cierres con una reserva incompatible con el efectivo contado: %d.' % len(rows),
                    [r['code'] for r in rows], 'Efectivo contado, reservado y entregado del cierre original.',
                    'Revisa los comprobantes y documenta la corrección mediante un ajuste autorizado.', '#invoicing')
        if 'cash_movements' in tables:
            rows = c.execute("SELECT id FROM cash_movements WHERE direction='egreso' AND voided_at='' "
                             "AND length(trim(concept))<3 ORDER BY id DESC").fetchall()
            if rows:
                add('caja_egreso_sin_concepto', 'Egresos sin concepto registrado', 'media', 'Egresos vigentes sin un concepto válido: %d.' % len(rows),
                    ['CJM-%d' % r['id'] for r in rows], 'Concepto registrado en el egreso.',
                    'Verifica el comprobante y documenta el motivo por el conducto autorizado.', '#invoicing')
        if 'advances' in tables:
            try:
                import advance_center
                old = [i for i in advance_center.listing(c, {'state': 'disponible'})['items'] if str(i.get('paid_at') or '') <= ago(days=30)]
            except Exception:
                old = []
            if old:
                add('anticipos_sin_aplicar', 'Anticipos sin aplicar (más de 30 días)', 'media', 'Anticipos con saldo disponible desde hace más de 30 días: %d.' % len(old),
                    ['%s · %s' % (i['code'], _usd(i['balance_cents'])) for i in old], 'Saldo de cada anticipo (recibido − devuelto, sin factura).',
                    'Contacta al cliente para completar la venta o registra la devolución autorizada.', '#invoicing')
        if 'card_vouchers' in tables:
            rows = c.execute("SELECT code FROM card_vouchers WHERE status IN ('registrada','autorizada','pendiente_liquidacion') AND paid_at<=? ORDER BY id", (ago(days=7),)).fetchall()
            if rows:
                add('datafast_sin_liquidar', 'Vouchers DATAFAST sin liquidar (más de 7 días)', 'media', 'Vouchers sin liquidación registrada: %d.' % len(rows), [r['code'] for r in rows],
                    'Estado de cada voucher.', 'Registra la liquidación con la comisión real o revisa el lote con DATAFAST.', '#invoicing')
        if 'bank_statement_lines' in tables:
            rows = c.execute("SELECT s.code,COUNT(*) n FROM bank_statement_lines l JOIN bank_statements s ON s.id=l.statement_id WHERE l.status IN ('pendiente','no_identificada') "
                             "AND l.amount_cents>0 AND l.posted_on<=? GROUP BY s.id", (ago(days=7)[:10],)).fetchall()
            if rows:
                add('extracto_sin_conciliar', 'Abonos del banco sin conciliar', 'media', 'Abonos importados sin conciliar desde hace más de 7 días: %d.' % sum(r['n'] for r in rows),
                    ['%s: %d' % (r['code'], r['n']) for r in rows], 'Líneas de los extractos importados.', 'Abre Conciliación bancaria y concilia o identifica cada abono.', '#invoicing')
        if 'bank_transfers' in tables:
            rows = c.execute("SELECT code FROM bank_transfers WHERE status='confirmado' ORDER BY paid_at,id").fetchall()
            if rows:
                add('transferencias_por_conciliar', 'Abonos bancarios confirmados por conciliar', 'media',
                    'Abonos confirmados que aún requieren conciliación: %d.' % len(rows), [r['code'] for r in rows],
                    'Estado bancario guardado en cada abono.', 'Contrasta los abonos con el extracto en Conciliación y DATAFAST.', '#invoicing')
            rows = c.execute("SELECT reference,COUNT(*) n,GROUP_CONCAT(code,', ') codes FROM bank_transfers WHERE status<>'rechazado' GROUP BY bank_account_id,reference HAVING COUNT(*)>1").fetchall()
            if rows:
                add('transferencias_duplicadas', 'Posibles transferencias duplicadas', 'alta', 'Referencias bancarias repetidas en la misma cuenta: %d.' % len(rows),
                    ['ref. %s: %s' % (r['reference'], r['codes']) for r in rows], 'Referencia y cuenta de cada transferencia registrada.',
                    'Verifica con el extracto si es el mismo pago y rechaza el duplicado con su motivo.', '#invoicing')
        if 'advances' in tables:
            rows = c.execute("SELECT GROUP_CONCAT(code,', ') codes FROM advances WHERE voided_at='' AND client_id IS NOT NULL GROUP BY client_id,amount_cents,substr(paid_at,1,10) HAVING COUNT(*)>1").fetchall()
            if rows:
                add('anticipos_posible_duplicado', 'Posibles anticipos duplicados', 'media', 'Grupos de anticipos con el mismo cliente, importe y día: %d.' % len(rows), [r['codes'] for r in rows],
                    'Cliente, importe y fecha de cada anticipo.', 'Confirma si son pagos distintos; si no, anula el duplicado con su motivo.', '#invoicing')
        if 'credit_notes' in tables:
            n = c.execute("SELECT COUNT(*) FROM credit_notes WHERE status='pendiente'").fetchone()[0]
            if n:
                add('notas_credito_pendientes', 'Notas de crédito sin enviar al SRI', 'informativa', 'Notas de crédito registradas solo en el sistema: %d.' % n, [],
                    'Estado de cada nota de crédito.', 'La emisión por AZUR se habilita cuando se confirme su documentación; no se envían automáticamente.', '#invoicing')
        if {'credit_notes', 'credit_note_items'} <= tables:
            rows = c.execute("SELECT n.id FROM credit_notes n LEFT JOIN credit_note_items i ON i.credit_note_id=n.id "
                             "WHERE n.status='pendiente' GROUP BY n.id,n.total_cents HAVING COUNT(i.id)=0 "
                             "OR n.total_cents<>COALESCE(SUM(i.total_cents),0) ORDER BY n.id DESC").fetchall()
            if rows:
                add('notas_credito_inconsistentes', 'Notas de crédito con desglose inconsistente', 'alta',
                    'Notas registradas con un total distinto del detalle o sin partidas: %d.' % len(rows),
                    ['Nota de crédito #%d' % r['id'] for r in rows], 'Importe registrado y suma de las partidas.',
                    'Revisa cada nota con contabilidad antes de continuar su trámite.', '#invoicing')
        if {'advances', 'invoices'} <= tables:
            from advance_center import refunded_sql
            rows = c.execute("SELECT i.id,i.establishment,i.emission_point,i.sequential FROM invoices i "
                             "JOIN advances a ON a.proforma_id=i.source_id AND a.voided_at='' "
                             "WHERE i.source_kind='proforma' AND i.status IN ('pendiente','enviado','autorizado') "
                             "GROUP BY i.id,i.establishment,i.emission_point,i.sequential,i.total_cents "
                             "HAVING SUM(a.amount_cents-" + refunded_sql(c) + ")>i.total_cents").fetchall()
            if rows:
                add('anticipos_superan_factura', 'Anticipos netos superiores a la factura', 'alta',
                    'Facturas vinculadas a anticipos netos superiores a su total: %d.' % len(rows), [number(r) for r in rows],
                    'Total de la factura y anticipos vigentes de su proforma, descontadas las devoluciones.',
                    'Verifica la aplicación de los anticipos y documenta cualquier saldo a favor.', '#invoicing')
        if 'cash_movements' in tables:
            rows = c.execute("SELECT GROUP_CONCAT(id,', CJM-') AS codes FROM cash_movements "
                             "WHERE voided_at='' AND trim(reference)<>'' AND created_at>=? "
                             "GROUP BY session_id,direction,method,bank_account_id,trim(reference),amount_cents HAVING COUNT(*)>1", (ago(days=30),)).fetchall()
            if rows:
                add('caja_referencias_repetidas', 'Posibles movimientos de caja duplicados', 'media',
                    'Grupos con misma referencia e importe en una caja: %d.' % len(rows), ['CJM-' + r['codes'] for r in rows],
                    'Caja, dirección, método, cuenta, referencia e importe de movimientos vigentes.',
                    'Contrasta los comprobantes antes de registrar cualquier corrección.', '#invoicing')
        if {'order_payments', 'orders'} <= tables:
            # Mismo equipo, ámbito, forma de pago e importe, registrados con menos de 10 minutos de diferencia y en operaciones distintas
            # (un pago mixto comparte operación y no cuenta). Puede ser legítimo: ADI solo pide revisarlo.
            rows = c.execute(
                "SELECT DISTINCT o.id,o.code FROM order_payments a JOIN order_payments b ON b.order_id=a.order_id AND b.id>a.id AND b.scope=a.scope "
                "AND b.method=a.method AND b.amount_cents=a.amount_cents AND b.kind='pago' AND COALESCE(b.voided_at,'')='' "
                "AND (COALESCE(a.operation_id,'')='' OR COALESCE(b.operation_id,'')<>a.operation_id) AND abs(julianday(b.created_at)-julianday(a.created_at))<=10.0/1440 "
                "JOIN orders o ON o.id=a.order_id WHERE a.kind='pago' AND COALESCE(a.voided_at,'')='' AND a.created_at>=? ORDER BY o.id DESC",
                (ago(days=30),)).fetchall()
            if rows:
                add('pagos_orden_posible_duplicado', 'Posibles pagos duplicados en órdenes', 'alta',
                    'Órdenes con dos pagos iguales (importe y forma de pago) registrados con menos de 10 minutos de diferencia: %d.' % len(rows),
                    [r['code'] for r in rows], 'Importe, forma de pago, ámbito y hora de cada pago vigente (30 días).',
                    'Confirma con el comprobante si son pagos distintos; si no, anula el duplicado con su motivo.', '#orders',
                    [{'label': r['code'], 'href': '#orders?id=%d' % r['id']} for r in rows[:8]])
        if {'payment_refund_requests', 'orders'} <= tables:
            rows = c.execute("SELECT r.id,o.id oid,o.code FROM payment_refund_requests r JOIN orders o ON o.id=r.order_id WHERE r.status='pendiente' AND r.requested_at<=? ORDER BY r.id",
                             (ago(hours=24),)).fetchall()
            if rows:
                add('devoluciones_por_decidir', 'Devoluciones solicitadas sin decisión (más de 24 horas)', 'media',
                    'Solicitudes de devolución pendientes de aprobación: %d.' % len(rows), ['DV-%06d · %s' % (r['id'], r['code']) for r in rows],
                    'Estado de cada solicitud de devolución.', 'Apruébala o recházala con su motivo desde la orden.', '#orders',
                    [{'label': 'DV-%06d' % r['id'], 'href': '#orders?id=%d' % r['oid']} for r in rows[:8]])
            if {'invoices', 'credit_notes'} <= tables:
                rows = c.execute("SELECT DISTINCT o.id,o.code FROM payment_refund_requests r JOIN orders o ON o.id=r.order_id "
                                 "JOIN invoices i ON i.source_kind='orden' AND i.source_id=r.order_id AND i.status='autorizado' "
                                 "WHERE r.status='aprobada' AND NOT EXISTS (SELECT 1 FROM credit_notes n WHERE n.invoice_id=i.id AND n.status<>'descartado') ORDER BY o.id").fetchall()
                if rows:
                    add('devolucion_sin_nota_credito', 'Devoluciones aprobadas en órdenes facturadas sin nota de crédito', 'media',
                        'Órdenes con factura autorizada y devolución aprobada, sin nota de crédito registrada: %d.' % len(rows), [r['code'] for r in rows],
                        'Factura autorizada de la orden, devoluciones aprobadas y notas de crédito registradas.',
                        'Evalúa con contabilidad si corresponde una nota de crédito (no siempre es obligatoria).', '#orders',
                        [{'label': r['code'], 'href': '#orders?id=%d' % r['id']} for r in rows[:8]])
        audit_items = []
        if 'cash_movements' in tables:
            n = c.execute("SELECT COUNT(*) FROM cash_movements WHERE voided_at<>'' AND voided_at>=?", (ago(days=7),)).fetchone()[0]
            if n:
                audit_items.append(('1 movimiento de caja anulado' if n == 1 else '%d movimientos de caja anulados' % n))
        if 'cash_session_reopenings' in tables:
            n = c.execute('SELECT COUNT(*) FROM cash_session_reopenings WHERE created_at>=?', (ago(days=7),)).fetchone()[0]
            if n:
                audit_items.append(('1 reapertura de caja' if n == 1 else '%d reaperturas de caja' % n))
        if 'advance_refunds' in tables:
            n = c.execute('SELECT COUNT(*) FROM advance_refunds WHERE created_at>=?', (ago(days=7),)).fetchone()[0]
            if n:
                audit_items.append(('1 devolución de anticipo' if n == 1 else '%d devoluciones de anticipo' % n))
        if audit_items:
            add('auditoria_financiera', 'Operaciones financieras sensibles (7 días)', 'informativa', 'En los últimos 7 días: ' + ', '.join(audit_items) + '.', audit_items,
                'Registros de anulaciones, reaperturas y devoluciones (cada una con motivo y autorización).', 'Revísalas en Caja y en Pagos y anticipos; todas quedan en la auditoría.', '#invoicing')
        if 'system_state' in tables:
            import fiscal_status
            fiscal = fiscal_status.status(c, now)
            if fiscal.get('configured') and fiscal.get('checked_at') and fiscal.get('level') == 'rojo':
                add('azur_conectividad', 'Falló la última comprobación de AZUR', 'alta',
                    'El último resultado registrado requiere revisión.', [fiscal['checked_at']],
                    'Resultado guardado por el monitor fiscal.', 'Revisa la integración y actualiza el estado fiscal antes de reenviar trámites.', '#invoicing')

    for fn in (orders, parts, pickups, collections, support, stock, infra, mail_health, recurrent_equipment, deadlines, cancellations, agenda, finance, licenses):
        guard(fn)
    seen, unique = set(), []
    for it in items:
        if it['key'] not in seen:
            seen.add(it['key'])
            unique.append(it)
    unique.sort(key=lambda it: PRIORITY[it['priority']])
    return {'items': unique, 'generated_at': stamp, 'total': len(unique)}


# ------------------------------------------------------------------------------------------------------------------ Estado

MONITOR_KEY = 'adi_exec_scheduled_insights'


def refresh_scheduled_insights(c, now):
    """Write a shared snapshot from the authenticated scheduler."""
    snapshot = insights(c, now)
    c.execute(
        'INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
        (MONITOR_KEY, json.dumps(snapshot, ensure_ascii=False)),
    )


def monitor_insights(c, now):
    row = c.execute('SELECT value FROM system_state WHERE key=?', (MONITOR_KEY,)).fetchone()
    try:
        snapshot = json.loads(row['value']) if row else None
        scheduled_at = snapshot['generated_at'] if snapshot else None
        if scheduled_at and 0 <= (now - datetime.fromisoformat(scheduled_at)).total_seconds() < 60:
            return dict(snapshot, scheduled_at=scheduled_at)
    except (ValueError, TypeError, KeyError):
        scheduled_at = None
    return dict(insights(c, now), scheduled_at=scheduled_at)

STATE_KEY = 'adi_exec_service'


def record_service(c, ok, now, detail=''):
    """Guarda el resultado REAL de la última llamada al modelo (para no indicar «en línea» si no responde)."""
    try:
        row = c.execute('SELECT value FROM system_state WHERE key=?', (STATE_KEY,)).fetchone()
        state = json.loads(row['value']) if row else {}
        state['last_ok' if ok else 'last_error'] = now.isoformat(timespec='seconds')
        if not ok:
            state['error'] = detail[:120]
        c.execute('INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (STATE_KEY, json.dumps(state)))
    except Exception as error:
        print('adi-exec-state', type(error).__name__, flush=True)


def service(c, now):
    """Estado verificable de ADI: configurada, última respuesta correcta y último error. «en_linea» solo con una respuesta reciente
    correcta y sin un error posterior."""
    import adi_ai
    configured = bool(adi_ai.openai_key())
    row = c.execute('SELECT value FROM system_state WHERE key=?', (STATE_KEY,)).fetchone()
    try:
        state = json.loads(row['value']) if row else {}
    except ValueError:
        state = {}
    ok, err = state.get('last_ok', ''), state.get('last_error', '')
    if not configured:
        level, label = 'gris', 'Sin IA configurada: respuestas solo con datos'
    elif err and err > ok:
        level, label = 'rojo', 'La última consulta a la IA falló'
    elif ok:
        level, label = 'verde', 'En línea'
    else:
        level, label = 'gris', 'Sin consultas recientes para verificar'
    return {'configured': configured, 'level': level, 'label': label, 'last_ok': ok, 'last_error': err, 'read_only': True, 'checked_at': now.isoformat(timespec='seconds')}


# ------------------------------------------------------------------------------------------------------------------ Historial seguro
SECRET_PATTERNS = (
    re.compile(r'(?i)\b(contrase[nñ]a|password|clave|pin|token|secret[oa]?|api[_ -]?key)\b(\s*(?:de\s+\w+\s*)?[:=]\s*|\s+(?:es|era)\s+)(\S+)'),
    re.compile(r'\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}\b'),
    re.compile(r'\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{6,}\b'),   # JWT
    re.compile(r'\b[A-Fa-f0-9]{40,}\b'),                                                  # claves hexadecimales largas
)


def redact(text):
    """Quita credenciales, contraseñas y tokens ANTES de guardar el historial o enviarlo a la IA."""
    out = str(text or '')
    out = SECRET_PATTERNS[0].sub(lambda m: m.group(1) + m.group(2) + '[dato sensible omitido]', out)
    for pattern in SECRET_PATTERNS[1:]:
        out = pattern.sub('[dato sensible omitido]', out)
    return out


def installed(c):
    return c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name IN ('adi_admin_flags','adi_admin_meta','adi_admin_feedback')").fetchone()[0] == 3


def integrations_status(c, now):
    """Estado operativo para ADI (v1.25.9): SOLO lo último comprobado y guardado por cada módulo, sin llamadas de red. Nunca muestra
    «Operativo» sin una comprobación real y reciente: sin comprobación, desactualizada o ilegible = «Por verificar»."""
    from datetime import datetime
    def age_hours(stamp):
        try:
            then = datetime.fromisoformat(str(stamp))
            return (now.replace(tzinfo=None) - then.replace(tzinfo=None)).total_seconds() / 3600
        except (TypeError, ValueError):
            return None
    levels = {'verde': ('ok', 'Operativo'), 'amarillo': ('warn', 'Advertencia'), 'rojo': ('error', 'Con fallas'), 'gris': ('unknown', 'Por verificar'), 'azul': ('warn', 'Aplicando migraciones')}
    out = []

    def add(key, name, state, label, checked, href):
        out.append({'key': key, 'name': name, 'state': state, 'label': label, 'checked_at': checked or '', 'href': href})
    try:
        import whatsapp_business
        last = whatsapp_business.last_check(c)
        hours = age_hours(last.get('checked_at')) if last else None
        if not last or hours is None or hours > 48:
            add('whatsapp', 'WhatsApp Business', 'unknown', 'Por verificar', last.get('checked_at') if last else '', '#settings')
        else:
            add('whatsapp', 'WhatsApp Business', 'ok' if last.get('ok') else 'error', 'Operativo' if last.get('ok') else 'Con fallas', last['checked_at'], '#settings')
    except Exception:
        add('whatsapp', 'WhatsApp Business', 'unknown', 'Por verificar', '', '#settings')
    try:
        import fiscal_status
        st = fiscal_status.status(c, now)
        if not st.get('configured'):
            add('azur', 'AZUR', 'unknown', 'Sin configurar', '', '#invoicing')
        else:
            state, label = levels.get(st.get('level'), levels['gris'])
            add('azur', 'AZUR', state, label, st.get('checked_at'), '#invoicing')
    except Exception:
        add('azur', 'AZUR', 'unknown', 'Por verificar', '', '#invoicing')
    try:
        import db_guardian
        st = db_guardian.status(c, now)
        hours = age_hours(st.get('checked_at'))
        state, label = levels.get(st.get('level'), levels['gris']) if hours is not None and hours <= 48 else levels['gris']
        add('database', 'Base de datos', state, label, st.get('checked_at'), '#system')
    except Exception:
        add('database', 'Base de datos', 'unknown', 'Por verificar', '', '#system')
    return out
