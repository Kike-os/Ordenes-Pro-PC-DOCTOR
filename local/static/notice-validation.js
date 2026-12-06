'use strict';

const noticeValidation = (() => {
  const states = new WeakMap();
  const visible = field => !field.disabled && field.type !== 'hidden' && field.getClientRects().length;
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
      field.getAttribute('placeholder') || translate('Campo');
  }

  function show(form, entries, options = {}) {
    const {anchor, reveal, section} = options;
    const previous = states.get(form);
    if (!entries.length) {
      previous?.box.remove();
      states.delete(form);
      return;
    }
    if (previous && previous.entries.length === entries.length &&
        entries.every(({field, text}, index) => field === previous.entries[index].field &&
          text === previous.entries[index].text)) {
      previous.refresh = options.refresh;
      previous.reveal = reveal;
      return;
    }
    const box = previous?.box || document.createElement('section');
    if (!previous) {
      box.className = 'notice-validation';
      box.setAttribute('aria-label', translate('Errores de validación'));
      box.setAttribute('tabindex', '-1');
      const actions = form.querySelector('[data-validation-actions], footer') ||
        [...(form.elements || [])].find(control => control.type === 'submit');
      const placement = anchor || actions;
      if (placement?.parentElement && !placement.closest('label')) placement.before(box);
      else form.append(box);
    }
    const status = previous?.status || document.createElement('p');
    status.setAttribute('role', 'status');
    const count = new Set(entries.map(entry => entry.field)).size;
    const title = count + ' ' + translate(count === 1 ? 'campo pendiente' : 'campos pendientes');
    if (status.textContent !== title) status.textContent = title;
    const list = document.createElement('ul');
    const others = document.createElement('ul');
    const expanded = box.querySelector('details')?.open;
    const focused = previous?.entries.find(({control}) => control === document.activeElement)?.field;
    const rows = [];
    for (const [index, {field, text}] of entries.entries()) {
      const item = document.createElement('li');
      const description = document.createElement('span');
      const area = section?.(field) || field.closest('[data-validation-section], section[aria-label], fieldset[aria-label]')
        ?.getAttribute('aria-label') || field.closest('fieldset')?.querySelector('legend')?.textContent.trim()
        || form.closest('dialog')?.getAttribute('aria-label') || translate('Formulario');
      const label = labelFor(field);
      description.textContent = [area, label, text].filter(Boolean).join(' · ');
      const control = document.createElement('button');
      control.type = 'button';
      control.textContent = translate('Corregir');
      control.setAttribute('aria-label', translate('Corregir') + ' ' + label);
      control.addEventListener('click', () => {
        if (!field.isConnected || field.disabled) return;
        states.get(form)?.reveal?.(field);
        field.focus({preventScroll: true});
        field.scrollIntoView({block: 'center', inline: 'nearest', behavior:
          matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'});
      });
      rows.push({field, text, control});
      item.append(description, control);
      (index ? others : list).append(item);
    }
    if (!previous) box.append(status);
    const summaryFocused = box.querySelector('summary') === document.activeElement;
    while (status.nextSibling) status.nextSibling.remove();
    box.append(list);
    if (others.childElementCount) {
      const details = document.createElement('details');
      details.open = !!expanded;
      const summary = document.createElement('summary');
      summary.textContent = translate('Ver los demás campos');
      details.append(summary, others);
      box.append(details);
    }
    states.set(form, {box, status, entries: rows, reveal, refresh: options.refresh});
    if (focused) (rows.find(row => row.field === focused)?.control || box).focus();
    if (summaryFocused) (box.querySelector('summary') || box).focus();
    if (!previous) document.dispatchEvent(new CustomEvent('ordenes:notice', {detail: {kind: 'warning'}}));
  }

  function report(form, errors, options = {}) {
    const entries = [];
    const fields = new Set();
    for (const [key, text] of Object.entries(errors || {})) {
      const field = options.resolve ? options.resolve(key) :
        [...form.elements].find(node => node.name === key && visible(node));
      if (field && !fields.has(field)) {
        fields.add(field);
        entries.push({field, text: String(text)});
      }
    }
    entries.sort((a, b) => a.field.compareDocumentPosition(b.field) & Node.DOCUMENT_POSITION_PRECEDING ? 1 : -1);
    show(form, entries, options);
  }

  function reportNative(form) {
    const fields = [...form.elements].filter(field => visible(field) && field.willValidate && !field.validity.valid);
    const entries = fields.filter((field, index) => field.type !== 'radio' || !field.name ||
      fields.findIndex(other => other.type === 'radio' && other.name === field.name) === index)
      .map(field => ({field, text: field.validationMessage}));
    show(form, entries, {refresh: () => reportNative(form)});
  }

  document.addEventListener('invalid', event => {
    const form = event.target.form;
    if (!form || nativePending.has(form)) return;
    nativePending.add(form);
    queueMicrotask(() => {
      nativePending.delete(form);
      if (form.isConnected) reportNative(form);
    });
  }, true);
  function refresh(event) {
    for (let root = event.target.form || event.target.parentElement; root; root = root.parentElement) {
      if (!states.has(root)) continue;
      const container = root;
      queueMicrotask(() => refreshActive(container));
      break;
    }
  }
  const refreshActive = root => states.get(root)?.refresh?.();
  document.addEventListener('input', refresh);
  document.addEventListener('change', refresh);
  document.addEventListener('reset', event => show(event.target, []));
  function reportMarked(form, update = false) {
    if (!form.isConnected || (!update && states.has(form))) return;
    const entries = [...form.elements]
      .filter(field => visible(field) && field.getAttribute('aria-invalid') === 'true')
      .map(field => ({field, text: (field.getAttribute('aria-describedby') || '').split(/\s+/)
        .map(id => document.getElementById(id)?.textContent.trim()).filter(Boolean).join(' ') ||
        field.closest('label')?.querySelector('.field-error,.license-field-error:not(.license-field-help)')?.textContent.trim() ||
        field.validationMessage})).filter(entry => entry.text);
    if (entries.length || update) show(form, entries, {refresh: () => reportMarked(form, true)});
  }

  return {report, reportMarked, show, refreshActive, clear: form => show(form, [])};
})();
