// PC-DOCTOR Privacy Center 2.0 · página pública. Modo claro/oscuro, navegación con teclado y formulario de solicitudes.
// Solo se guarda en el navegador la preferencia de tema; nunca datos del formulario.
(function () {
  'use strict';
  const root = document.documentElement;
  const toasts = document.querySelector('.pc-toasts');
  const theme = document.querySelector('.pc-theme');
  const stored = (() => { try { return localStorage.getItem('pc-theme'); } catch (e) { return null; } })();
  const prefersLight = window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches;
  function applyTheme(mode) {
    if (mode === 'light') root.dataset.theme = 'light'; else delete root.dataset.theme;
    if (theme) {
      theme.setAttribute('aria-pressed', mode === 'light' ? 'true' : 'false');
      theme.setAttribute('aria-label', mode === 'light' ? 'Cambiar a modo oscuro' : 'Cambiar a modo claro');
    }
  }
  applyTheme(stored || (prefersLight ? 'light' : 'dark'));
  theme && theme.addEventListener('click', () => {
    const next = root.dataset.theme === 'light' ? 'dark' : 'light';
    applyTheme(next);
    try { localStorage.setItem('pc-theme', next); } catch (e) { /* sin almacenamiento: solo esta visita */ }
  });

  function toast(text, kind) {
    if (!toasts) return;
    const item = document.createElement('div');
    item.className = 'pc-toast ' + (kind || '');
    item.textContent = text;
    toasts.append(item);
    setTimeout(() => item.remove(), 6000);
  }

  // Sección activa en el índice lateral.
  const links = Array.from(document.querySelectorAll('.pc-nav a'));
  if ('IntersectionObserver' in window && links.length) {
    const map = new Map(links.map(a => [a.getAttribute('href').slice(1), a]));
    const seen = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        links.forEach(a => a.removeAttribute('aria-current'));
        const link = map.get(entry.target.id);
        if (link) link.setAttribute('aria-current', 'true');
      });
    }, {rootMargin: '-20% 0px -70% 0px'});
    document.querySelectorAll('.pc-card[id]').forEach(card => seen.observe(card));
  }
  links.forEach(a => a.addEventListener('click', () => {
    const target = document.getElementById(a.getAttribute('href').slice(1));
    if (target) { target.setAttribute('tabindex', '-1'); setTimeout(() => target.focus({preventScroll: true}), 0); }
  }));

  const form = document.getElementById('privacy-request');
  if (!form) return;
  const status = form.querySelector('.pc-form-status');
  const button = form.querySelector('button[type=submit]');
  function clearErrors() {
    form.querySelectorAll('.pc-error').forEach(n => n.remove());
    form.querySelectorAll('[aria-invalid]').forEach(n => { n.removeAttribute('aria-invalid'); n.removeAttribute('aria-errormessage'); });
  }
  function showErrors(fields) {
    let first = null;
    Object.entries(fields || {}).forEach(([name, message]) => {
      const input = form.elements[name];
      if (!input) return;
      const note = document.createElement('span');
      note.className = 'pc-error';
      note.id = 'pr-err-' + name;
      note.textContent = message;
      input.setAttribute('aria-invalid', 'true');
      input.setAttribute('aria-errormessage', note.id);
      (input.closest('.pc-field') || input.closest('label')).append(note);
      first = first || input;
    });
    if (first) first.focus();
  }
  form.addEventListener('submit', async event => {
    event.preventDefault();
    clearErrors();
    const data = {
      name: form.elements.name.value.trim(),
      email: form.elements.email.value.trim(),
      request_type: form.elements.request_type.value,
      description: form.elements.description.value.trim(),
      website: form.elements.website.value,
      accept: form.elements.accept.checked ? 'true' : 'false'
    };
    const local = {};
    if (data.name.length < 3) local.name = 'Escribe tu nombre.';
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(data.email)) local.email = 'Escribe un correo válido para responderte.';
    if (!data.request_type) local.request_type = 'Elige el tipo de solicitud.';
    if (data.description.length < 10) local.description = 'Describe tu solicitud (mínimo 10 caracteres).';
    if (data.accept !== 'true') local.accept = 'Confirma que leíste cómo tratamos esta solicitud.';
    if (Object.keys(local).length) { showErrors(local); status.textContent = 'Revisa los campos marcados.'; return; }
    button.disabled = true;
    status.textContent = 'Enviando…';
    try {
      const response = await fetch('/api/public/privacy/request', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, credentials: 'same-origin', body: JSON.stringify(data)
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        showErrors(body.fields);
        status.textContent = body.error || 'No pudimos registrar la solicitud. Intenta más tarde.';
        toast(status.textContent, 'error');
        return;
      }
      form.reset();
      status.textContent = body.code ? 'Solicitud registrada con el código ' + body.code + '. Guárdalo para tu seguimiento.' : 'Solicitud recibida.';
      toast(status.textContent, 'ok');
    } catch (error) {
      status.textContent = 'No hay conexión. Intenta nuevamente.';
      toast(status.textContent, 'error');
    } finally {
      button.disabled = false;
    }
  });
})();
