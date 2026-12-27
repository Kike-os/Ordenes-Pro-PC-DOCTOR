"""Corporate Footer Premium 4.0 · documentos que abre el pie de página (docs/PIE-DE-PAGINA-4.0.md).

Solo lectura y solo documentos que ya existen en Órdenes Pro; no se redacta ningún texto legal nuevo:
- privacy:  Centro de Privacidad (versión publicada o borrador base marcado como tal), igual que /privacidad.
- terms:    condiciones del servicio vigentes publicadas por administración (sin publicar: se indica, no se inventan).
- warranty: «Políticas de Reparaciones», texto oficial entregado por PC-DOCTOR S.A. (incluye la garantía de servicio).
- data:     política PCD-POL-ST-001 de ADI Privacy Guard (protección de datos personales y confidencialidad).
- legal:    identificación de la empresa (data/corporate.json) y versiones vigentes de los documentos anteriores.
- contact:  canales de atención configurados (WhatsApp, correo, sitio web) y accesos públicos existentes.
No incluye datos de clientes, tokens ni credenciales."""
import json
import re
import sqlite3

import corporate

DOCS = ('privacy', 'terms', 'warranty', 'data', 'legal', 'contact')


class FooterError(ValueError):
    pass


def _fill(text, company):
    return str(text or '').replace('{{support_email}}', company.get('support_email', '')).replace('{{whatsapp}}', company.get('whatsapp', '')).replace('{{company}}', company.get('name', ''))


def _privacy(c, company):
    import privacy_center
    view = privacy_center.public_view(c)
    content = view['content'] or {}
    sections = []
    if content.get('lead'):
        sections.append({'title': '', 'paragraphs': [_fill(content['lead'], company)]})
    for s in content.get('sections') or []:
        sections.append({'title': s.get('title', ''), 'paragraphs': [_fill(p, company) for p in s.get('paragraphs') or []]})
    return {'title': view['title'], 'version': view['version'], 'date': view['published_at'], 'draft': view['draft'],
            'notice': view.get('draft_notice', '') if view['draft'] else '', 'sections': sections, 'link': '/privacidad', 'link_label': 'Abrir la política completa'}


def _terms(c, now):
    import service_terms
    try:
        row = service_terms.current(c, now)
    except sqlite3.Error:
        row = None
    if not row:
        return {'title': 'Términos y condiciones del servicio', 'available': False, 'sections': [],
                'notice': 'Las condiciones del servicio vigentes aún no han sido publicadas por la administración de PC-DOCTOR S.A.'}
    sections = [{'title': k['title'] or 'Cláusula %s' % k['number'], 'paragraphs': k['paragraphs']} for k in service_terms.clauses(row['full_text'])]
    return {'title': row['title'], 'version': row['version'], 'date': row['effective_date'], 'sections': sections,
            'link': '/conditions', 'link_label': 'Abrir el documento publicado'}


def _warranty():
    import repair_policies
    data = repair_policies.load()
    sections, current = [], None
    for block in data['paragraphs']:
        if re.match(r'^\d+\.\s', block) and len(block) < 90:
            current = {'title': block, 'paragraphs': []}
            sections.append(current)
        else:
            if current is None:
                current = {'title': '', 'paragraphs': []}
                sections.append(current)
            current['paragraphs'].append(block)
    return {'title': 'Garantías y políticas de reparaciones', 'version': data['version'], 'date': data['version'], 'sections': sections,
            'notice': 'Texto oficial de PC-DOCTOR S.A. («%s»). La garantía de servicio se detalla en el punto 1.' % data['title'].capitalize()}


def _data_policy(c):
    import adi_privacy_guard
    doc = None
    try:
        row = c.execute('SELECT content_json FROM privacy_policy_versions WHERE code=? ORDER BY effective_date DESC,published_at DESC LIMIT 1',
                        (adi_privacy_guard.POLICY_CODE,)).fetchone()
        doc = json.loads(row[0]) if row else None
    except sqlite3.Error:
        doc = None
    if not doc:
        doc = json.loads(adi_privacy_guard.POLICY_PATH.read_text(encoding='utf-8'))
    sections = [{'title': s.get('title', ''), 'paragraphs': s.get('paragraphs') or []} for s in doc.get('sections') or []]
    return {'title': doc.get('title', 'Protección de datos personales'), 'version': doc.get('version', ''), 'date': doc.get('effective_date', ''),
            'code': doc.get('code', adi_privacy_guard.POLICY_CODE), 'notice': doc.get('disclaimer', ''), 'sections': sections}


def _contact(company):
    channels = []
    if company.get('whatsapp'):
        digits = re.sub(r'\D', '', company['whatsapp'])
        channels.append({'kind': 'whatsapp', 'label': 'WhatsApp', 'value': company['whatsapp'], 'href': 'https://wa.me/' + digits})
    if company.get('support_email'):
        channels.append({'kind': 'mail', 'label': 'Correo de soporte', 'value': company['support_email'], 'href': 'mailto:' + company['support_email']})
    if company.get('website'):
        site = company['website'] if company['website'].startswith('http') else 'https://' + company['website']
        channels.append({'kind': 'web', 'label': 'Sitio web', 'value': company['website'], 'href': site})
    links = [{'label': 'Agendar una cita', 'href': '/citas'}, {'label': 'Peticiones, quejas, reclamos y sugerencias (PQRS)', 'href': '/pqrs'}]
    return {'title': 'Contáctanos', 'company': company.get('name', ''), 'specialty': company.get('specialty', ''), 'channels': channels, 'links': links, 'sections': []}


def _legal(c, now, company):
    docs = []
    p = _privacy(c, company)
    docs.append({'label': 'Política de privacidad', 'version': p['version'] + (' (borrador base)' if p['draft'] else ''), 'doc': 'privacy'})
    t = _terms(c, now)
    docs.append({'label': 'Términos y condiciones del servicio', 'version': t.get('version') or 'Sin publicar', 'doc': 'terms'})
    w = _warranty()
    docs.append({'label': 'Garantías y políticas de reparaciones', 'version': w['version'], 'doc': 'warranty'})
    d = _data_policy(c)
    docs.append({'label': 'Protección de datos personales (%s)' % d['code'], 'version': d['version'], 'doc': 'data'})
    ident = [['Razón social', company.get('name', '')], ['Actividad', company.get('specialty', '')], ['Sitio web', company.get('website', '')],
             ['Correo de soporte', company.get('support_email', '')], ['WhatsApp', company.get('whatsapp', '')]]
    return {'title': 'Aviso legal', 'identity': [x for x in ident if x[1]], 'documents': docs, 'sections': [],
            'notice': 'Identificación de la empresa y documentos vigentes de Órdenes Pro. Cada documento se abre en su versión publicada.'}


def document(c, doc, now):
    if doc not in DOCS:
        raise FooterError('Documento no disponible.')
    company = corporate.settings()
    if doc == 'privacy':
        out = _privacy(c, company)
    elif doc == 'terms':
        out = _terms(c, now)
    elif doc == 'warranty':
        out = _warranty()
    elif doc == 'data':
        out = _data_policy(c)
    elif doc == 'contact':
        out = _contact(company)
    else:
        out = _legal(c, now, company)
    out['doc'] = doc
    out.setdefault('available', True)
    return out
