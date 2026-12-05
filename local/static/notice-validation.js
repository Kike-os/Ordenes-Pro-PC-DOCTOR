'use strict';

const noticeValidation = (() => {
  const states = new WeakMap();
  const nativePending = new WeakSet();
  const translate = text => window.i18n?.tr(text) ?? text;

  function labelFor(field) {
    const labelled = (field.getAttribute('aria-labelledby') || '').split(/\s+/)
      .map(id => id && document.getElementById(id)?.textContent.trim()).filter(Boolean).join(' ');
    return field.getAttribute('aria-label') || labelled ||
      [...(field.labels || [])].map(label => {
        const copy = label.cloneNode(true);
        copy.querySelectorAll('input,select,textarea,[aria-hidden=true],.field-error').forEach(node => node.remove());
        return copy.textContent.trim();
      }).filter(Boolean).join(' ') ||
      field.closest('fieldset')?.querySelector('legend')?.textContent.trim() ||
      field.getAttribute('placeholder') || translate('Campo requerido');
  }

  function show(form, entries, {anchor, reveal} = {}) {
    const previous = states.get(form);
    if (!entries.length) {
      previous?.box.remove();
      states.delete(form);
      return;
    }
    const box = previous?.box || document.createElement('section');
    if (!previous) {
      box.className = 'notice-validation';
      box.setAttribute('aria-label', translate('Errores de validación'));
      if (anchor) anchor.before(box);
      else form.append(box);
    }
    const status = document.createElement('p');
    status.setAttribute('role', 'status');
    status.textContent = translate(entries.length === 1 ? 'Corrige el campo indicado' : 'Corrige los campos indicados');
    const list = document.createElement('ul');
    const others = document.createElement('ul');
    for (const [index, {field, text}] of entries.entries()) {
      const item = document.createElement('li');
      const control = document.createElement('button');
      control.type = 'button';
      control.textContent = labelFor(field) + (text ? ' · ' + text : '');
      control.addEventListener('click', () => {
        if (!field.isConnected || field.disabled) return;
        reveal?.(field);
        field.focus();
      });
      item.append(control);
      (index ? others : list).append(item);
    }
    box.replaceChildren(status, list);
    if (others.childElementCount) {
      const details = document.createElement('details');
      const summary = document.createElement('summary');
      summary.textContent = translate('Ver los demás campos');
      details.append(summary, others);
      box.append(details);
    }
    states.set(form, {box});
    if (!previous) document.dispatchEvent(new CustomEvent('ordenes:notice', {detail: {kind: 'warning'}}));
  }

  function report(form, errors, options = {}) {
    const entries = [];
    const fields = new Set();
    for (const [key, text] of Object.entries(errors || {})) {
      const field = options.resolve ? options.resolve(key) :
        [...form.elements].find(node => node.name === key && node.type !== 'hidden' && !node.disabled);
      if (field && !fields.has(field)) {
        fields.add(field);
        entries.push({field, text: String(text)});
      }
    }
    entries.sort((a, b) => a.field.compareDocumentPosition(b.field) & Node.DOCUMENT_POSITION_PRECEDING ? 1 : -1);
    show(form, entries, options);
  }

  document.addEventListener('invalid', event => {
    const form = event.target.form;
    if (!form || nativePending.has(form)) return;
    nativePending.add(form);
    queueMicrotask(() => {
      nativePending.delete(form);
      if (!form.isConnected) return;
      const entries = [...form.elements]
        .filter(field => field.willValidate && !field.validity.valid && field.getClientRects().length)
        .map(field => ({field, text: field.validationMessage}));
      show(form, entries, {anchor: form.querySelector('.message')});
    });
  }, true);
  document.addEventListener('reset', event => show(event.target, []));
  function reportMarked(form) {
    if (!form.isConnected || states.has(form)) return;
    const entries = [...form.querySelectorAll('input[aria-invalid=true],select[aria-invalid=true],textarea[aria-invalid=true]')]
      .filter(field => !field.disabled && field.type !== 'hidden' && field.getClientRects().length)
      .map(field => ({field, text: ''}));
    if (entries.length) show(form, entries, {anchor: form.querySelector('.message')});
  }

  return {report, reportMarked, clear: form => show(form, [])};
})();
