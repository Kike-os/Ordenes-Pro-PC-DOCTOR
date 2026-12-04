"""Páginas del cliente para condiciones de pago y comprobantes (Smart Payment Delivery 4.0).

Reutiliza la presentación, la identidad y la política de contenido del presupuesto: sin estilos ni guiones en línea. El formulario
funciona sin JavaScript (multipart). Las cuentas, los abonos y el saldo solo se muestran después de comprobar la identidad."""
import html

import payment_delivery as pd
import payment_inquiry
import public_identity
import quote_page
import quotes

E = html.escape
LOGOS = (('pichincha', 'pichincha'), ('guayaquil', 'guayaquil'), ('pacífico', 'pacifico'), ('pacifico', 'pacifico'), ('produbanco', 'produbanco'))


def logo(bank):
    name = next((file for key, file in LOGOS if key in str(bank).lower()), '')
    return '<img class="qp-bank-logo" src="/static/bancos/%s.png" alt="" width="34" height="34" decoding="async">' % name if name else '<span class="qp-bank-logo" aria-hidden="true">%s</span>' % E(''.join(w[0] for w in str(bank).split()[:2]).upper())


def account_cards(chosen):
    cards = ''
    for a in chosen:
        rows = ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (E(k), E(v)) for k, v in (('Tipo de cuenta', a['type_label']), ('Número', a['number']), ('Titular', a['holder']), ('Identificación', a['holder_id'])) if v)
        cards += ('<article class="qp-bank"><header>%s<strong>%s</strong>%s</header><dl>%s</dl><button type="button" class="qp-btn qp-btn-ghost qp-btn-s qp-noprint" data-copy-bank="%s" hidden>%s<span>Copiar datos</span></button></article>'
                  % (logo(a['bank']), E(a['bank']), '<em>Principal</em>' if a['is_main'] and len(chosen) > 1 else '', rows, E(a['copy_text'], quote=True), quote_page.icon('copy')))
    return '<div class="qp-banks">%s</div><p class="quote-bank-note" data-copy-status role="status"></p>' % cards if cards else ''


def money_rows(s):
    rows = [('Total', quotes.usd(s['total_cents']), '')]
    if s['required_cents']:
        rows.append(('Pago total requerido' if s['mode'] == 'total' else 'Anticipo requerido' + (' (%s %%)' % s['percent'] if s['percent'] else ''), quotes.usd(s['required_cents']), ''))
    if s['confirmed_cents']:
        rows.append(('Abonos confirmados', quotes.usd(s['confirmed_cents']), ''))
    if s['missing_cents']:
        rows.append(('Falta para continuar', quotes.usd(s['missing_cents']), ' class="qp-dl-total"'))
    rows.append(('Saldo', quotes.usd(s['balance_cents']), ''))
    return '<dl class="qp-dl">%s</dl>' % ''.join('<div%s><dt>%s</dt><dd>%s</dd></div>' % (cls, E(k), E(v)) for k, v, cls in rows)


def letter(s):
    return '<div class="qp-pay-text"><p>Estimado cliente:</p>%s</div>' % ''.join('<p>%s</p>' % E(t) for t in pd.message(s))


def terms_block(c, quote):
    """Sección de condiciones y cuentas bajo el resumen económico. '' si el presupuesto no tiene condiciones definidas."""
    s = pd.summary(c, quote)
    chosen = pd.accounts(c, 'presupuesto', quote['id'])
    if not s['configured'] or (s['mode'] == 'sin_anticipo' and not chosen):
        return ''
    return ('<section class="qp-pay" aria-label="Condiciones de pago"><h2 class="qp-h2">%sCondiciones de pago</h2><p class="qp-pay-state" data-tone="%s">%s</p>%s%s%s</section>'
            % (quote_page.icon('shield-check'), E(s['state']), E(s['state_label']), money_rows(s), letter(s), account_cards(chosen) if s['balance_cents'] else ''))


def result_block(c, quote, token):
    """Aviso en la pantalla de decisión registrada. Las cuentas y los importes de pago se consultan con la identidad comprobada."""
    s = pd.summary(c, quote)
    if not s['configured'] or quote['status'] not in ('aprobado', 'parcial') or (s['mode'] == 'sin_anticipo' and not pd.accounts(c, 'presupuesto', quote['id'])):
        return ''
    text = ('El pago requerido está confirmado.' if s['required_cents'] and not s['missing_cents'] else
            'Para continuar es necesario efectuar el pago indicado y adjuntar el comprobante.' if s['missing_cents'] else 'Puedes consultar las cuentas autorizadas y adjuntar tu comprobante.')
    return ('<section class="qp-pay qp-noprint" aria-label="Condiciones de pago"><h2 class="qp-h2">%sPago del servicio</h2><p class="qp-muted">%s</p>'
            '<a class="qp-btn qp-btn-primary" href="/presupuesto/%s/pago">%s<span>Ver cuentas y adjuntar comprobante</span></a></section>'
            % (quote_page.icon('shield-check'), E(text), E(token, quote=True), quote_page.icon('lock', 'qp-ico qp-ico-s')))


def _wa(quote, order):
    return 'Hola PC-DOCTOR, tengo una consulta sobre el pago del presupuesto %s (orden %s).' % (quote['code'], order.get('code', ''))


def identify(token, quote, order, error='', now=None):
    kind = public_identity.kind(order.get('identification'), order.get('document_type'))
    form = ('<section class="qp-panel qp-identify" aria-label="Verificación de identidad"><p class="qp-muted">Por tu seguridad, las cuentas y los importes se muestran después de esta comprobación.</p>'
            '<form class="qp-id-form" method="post" action="/presupuesto/%s/pago" autocomplete="off">%s%s<button class="qp-btn qp-btn-primary" type="submit">%s<span>Continuar</span></button></form></section>'
            ) % (E(token, quote=True), '<p class="qp-alert" role="alert">%s</p>' % E(error) if error else '', public_identity.fields(kind), quote_page.icon('lock', 'qp-ico qp-ico-s'))
    return quote_page.shell('Pago del presupuesto ' + quote['code'], quote_page.hero(quote, order, now) + form, wa_text=_wa(quote, order))


def unavailable(quote, order, now=None):
    body = ('<section class="qp-panel qp-notice" data-tone="info">%s<div><h2>Este presupuesto no recibe pagos desde este enlace</h2><p>Puede que todavía no esté aprobado, que exista una versión más reciente o que el enlace haya vencido. '
            'Comunícate con PC-DOCTOR S.A.</p></div></section>') % quote_page.icon('info')
    return quote_page.shell('Pago del presupuesto', body)


def pay_page(c, token, passkey, quote, order, errors=None, form=None, done='', now=None, action='', back='', inquiry=None):
    action = action or '/presupuesto/%s/pago' % token
    errors, form = errors or {}, form or {}
    s, chosen = pd.summary(c, quote), pd.accounts(c, 'presupuesto', quote['id'])
    bad = lambda key: '<p class="qp-alert" role="alert">%s</p>' % E(errors[key]) if errors.get(key) else ''
    value = lambda key: E(form.get(key, ''), quote=True)
    notice = ('<section class="qp-panel qp-notice" data-tone="ok" role="status">%s<div><h2>Comprobante recibido</h2><p>%s</p></div></section>' % (quote_page.icon('circle-check'), E(done))) if done else ''
    if errors.get('form'):
        notice = '<section class="qp-panel qp-notice" data-tone="warn" role="alert">%s<div><h2>No se recibió el comprobante</h2><p>%s</p></div></section>' % (quote_page.icon('triangle-alert'), E(errors['form']))
    rows = pd.proofs(c, quote['id'])
    history = ''.join('<li><span>%s · %s<small>%s%s</small></span><em data-tone="%s">%s</em></li>'
                      % (E(p['code']), E(quotes.usd(p['amount_cents'])), E(quote_page._day(p['created_at'])), (' · ' + E(p['review_note'])) if p['status'] == 'rechazado' and p['review_note'] else '', E(p['status']), E(pd.PROOF_STATUS[p['status']])) for p in rows)
    history = '<section class="qp-panel"><h2 class="qp-h2">%sTus comprobantes</h2><ul class="qp-result-list qp-proofs">%s</ul></section>' % (quote_page.icon('file-text'), history) if history else ''
    upload = ''
    if pd.can_upload(c, quote):
        options = ''.join('<option value="%d"%s>%s</option>' % (a['id'], ' selected' if str(a['id']) == form.get('account') or (not form.get('account') and a['is_main']) else '', E('%s · %s · %s' % (a['bank'], a['type_label'], a['masked']))) for a in chosen)
        upload = ('<section class="qp-panel" id="comprobante"><h2 class="qp-h2">%sAdjuntar comprobante</h2><p class="qp-help">Recibir el comprobante no acredita el pago: nuestro departamento administrativo lo verifica. '
                  'Nunca te pediremos contraseñas bancarias ni códigos de seguridad.</p>'
                  '<form class="qp-pay-form" method="post" action="%s" enctype="multipart/form-data" autocomplete="off"><input type="hidden" name="passkey" value="%s">'
                  '<div class="qp-fields"><div class="qp-field"><label class="qp-label" for="p-amount">Valor transferido (USD)</label><input id="p-amount" name="amount" inputmode="decimal" maxlength="12" value="%s" required>%s</div>'
                  '<div class="qp-field"><label class="qp-label" for="p-date">Fecha de la transferencia</label><input id="p-date" type="date" name="paid_on" max="%s" value="%s" required>%s</div>'
                  '<div class="qp-field"><label class="qp-label" for="p-account">Cuenta de destino</label><select id="p-account" name="account" required>%s</select>%s</div>'
                  '<div class="qp-field"><label class="qp-label" for="p-ref">Número de comprobante</label><input id="p-ref" name="reference" minlength="3" maxlength="60" value="%s" required>%s</div></div>'
                  '<div class="qp-field"><label class="qp-label" for="p-file">Comprobante (JPG, PNG o PDF, hasta 3 MB)</label><input id="p-file" type="file" name="file" accept="image/jpeg,image/png,application/pdf" required>%s</div>'
                  '<div class="qp-field"><label class="qp-label" for="p-note">Observación (opcional)</label><input id="p-note" name="note" maxlength="300" value="%s"></div>'
                  '<button class="qp-btn qp-btn-primary" type="submit" data-qp-submit>%s<span>Enviar comprobante</span></button></form></section>'
                  ) % (quote_page.icon('file-text'), E(action, quote=True), E(passkey, quote=True), value('amount') or E(('%d,%02d' % divmod(s['missing_cents'] or s['balance_cents'], 100))), bad('amount'),
                       (now.date().isoformat() if now else ''), value('paid_on'), bad('paid_on'), options, bad('account'), value('reference'), bad('reference'), bad('file'), value('note'), quote_page.icon('circle-check'))
    wa = quote_page.whatsapp(_wa(quote, order))
    # 1.24.1 · La consulta se registra en el Centro de Atenciones y el acuse sale por WhatsApp Business (payment_inquiry). Si no se pudo
    # registrar, se ofrece el enlace directo de WhatsApp como antes.
    if inquiry and not inquiry.get('recorded'):
        notice += ('<section class="qp-panel qp-notice" data-tone="warn" role="alert">%s<div><h2>No pudimos registrar su consulta automáticamente</h2>'
                   '<p>Escríbanos por WhatsApp con el botón «Escribir por WhatsApp» y le atenderemos.</p></div></section>') % quote_page.icon('triangle-alert')
        contact = ('<a class="qp-btn qp-btn-ghost qp-btn-s qp-noprint" href="%s" target="_blank" rel="noopener noreferrer">%s<span>Escribir por WhatsApp</span></a>'
                   % (E(wa, quote=True), quote_page.icon('message-circle'))) if wa else ''
    else:
        if inquiry:
            notice += ('<section class="qp-panel qp-notice" data-tone="ok" role="status">%s<div><h2>Consulta recibida</h2><p>%s</p></div></section>'
                       % (quote_page.icon('circle-check'), E(payment_inquiry.notice(inquiry))))
        contact = ('<form class="qp-noprint" method="post" action="%s" enctype="multipart/form-data"><input type="hidden" name="passkey" value="%s">'
                   '<input type="hidden" name="consulta" value="1"><button class="qp-btn qp-btn-ghost qp-btn-s" type="submit" data-qp-submit>%s<span>Consultar sobre mi transferencia</span></button></form>'
                   % (E(action, quote=True), E(passkey, quote=True), quote_page.icon('message-circle')))
    if back:
        contact += '<a class="qp-btn qp-btn-ghost qp-btn-s qp-noprint" href="%s"><span>Volver a mi seguimiento</span></a>' % E(back, quote=True)
    state = ('<section class="qp-panel qp-pay-panel"><h2 class="qp-h2">%sEstado del pago</h2><p class="qp-pay-state" data-tone="%s">%s</p>%s%s%s</section>'
             % (quote_page.icon('shield-check'), E(s['state']), E(s['state_label']), money_rows(s), letter(s), contact))
    banks = '<section class="qp-panel"><h2 class="qp-h2">%sCuentas autorizadas</h2>%s</section>' % (quote_page.icon('list-checks'), account_cards(chosen)) if chosen and s['balance_cents'] else ''
    return quote_page.shell('Pago del presupuesto ' + quote['code'], quote_page.hero(quote, order, now) + notice + '<div class="qp-pay-grid"><div>%s%s</div><div>%s%s</div></div>' % (state, history, banks, upload), wa_text=_wa(quote, order))


def handle(c, token, quote, link, order, form, upload, now, broken=''):
    """Formulario del cliente. Devuelve (página, id del comprobante nuevo o None). Las comprobaciones de identidad son las del presupuesto."""
    import secrets
    if not pd.link_usable(c, quote, link, now) or not pd.terms(c, 'presupuesto', quote['id']):
        return unavailable(quote, order, now), None
    passkey = str(form.get('passkey', ''))
    if not passkey:
        try:
            matched = quotes.verify(c, link, order.get('identification'), form.get('last4'), now)
        except quotes.QuoteError as error:
            return identify(token, quote, order, str(error), now), None
        if not matched:
            return identify(token, quote, order, public_identity.MISMATCH + '.', now), None
        passkey = secrets.token_urlsafe(24)
        c.execute('UPDATE quote_links SET verified_at=?,passkey_hash=?,failed=0 WHERE id=?', (pd.stamp(now), quotes.digest(passkey), link['id']))
        return public_identity.confirm(pay_page(c, token, passkey, quote, order, now=now)), None
    if not quotes.valid_passkey(link, passkey, now):
        return identify(token, quote, order, 'La comprobación de identidad caducó. Vuelve a escribir los cuatro dígitos.', now), None
    if form.get('consulta'):
        return pay_page(c, token, passkey, quote, order, now=now, inquiry=payment_inquiry.register(c, quote, now)), None
    if broken:
        return pay_page(c, token, passkey, quote, order, {'form': broken}, form, now=now), None
    try:
        proof_id, repeated = pd.receive(c, quote, form, upload, now)
    except pd.PaymentError as error:
        return pay_page(c, token, passkey, quote, order, dict(error.fields, form=str(error)), form, now=now), None
    code = pd.get_proof(c, proof_id)['code']
    done = ('Este comprobante ya estaba registrado como %s; no se duplicó.' if repeated else 'Lo registramos como %s. Te avisaremos cuando administración lo verifique.') % code
    return pay_page(c, token, passkey, quote, order, done=done, now=now), None if repeated else proof_id


def portal(c, tracking, oid, quote_id, order, now, form=None, upload=None):
    """Pago desde el seguimiento verificado (la sesión ya comprobó la identidad para ESTA orden). Devuelve (página, id nuevo) o (None, None)."""
    try:
        quote = quotes.get(c, quote_id)
    except quotes.QuoteError:
        return None, None
    if quote['order_id'] != oid or quote['deleted_at'] or quote['status'] not in ('aprobado', 'parcial') or quotes.newer(c, quote) or not pd.terms(c, 'presupuesto', quote_id):
        return None, None
    place = {'action': '/s/%s/cuenta/pago/%d' % (tracking, quote_id), 'back': '/s/%s/cuenta/seguimiento' % tracking}
    if form is None:
        return pay_page(c, '', '', quote, order, now=now, **place), None
    if form.get('consulta'):
        return pay_page(c, '', '', quote, order, now=now, inquiry=payment_inquiry.register(c, quote, now), **place), None
    try:
        proof_id, repeated = pd.receive(c, quote, form, upload, now)
    except pd.PaymentError as error:
        return pay_page(c, '', '', quote, order, dict(error.fields, form=str(error)), form, now=now, **place), None
    code = pd.get_proof(c, proof_id)['code']
    done = ('Este comprobante ya estaba registrado como %s; no se duplicó.' if repeated else 'Lo registramos como %s. Te avisaremos cuando administración lo verifique.') % code
    return pay_page(c, '', '', quote, order, done=done, now=now, **place), None if repeated else proof_id
