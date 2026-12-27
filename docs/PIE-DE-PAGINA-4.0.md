# Corporate Footer Premium 4.0

Pie de página corporativo único para el acceso (inicio de sesión, recuperación y restablecimiento de contraseña) y para todas las ventanas internas del panel.

## Archivos

| Archivo | Función |
|---|---|
| `local/static/corporate-footer.js` | Componente único: montaje, año automático, idioma, conexión, ventanas de documentos y preferencias de privacidad. |
| `local/static/corporate-footer.css` | Estilos únicos con prefijo `.corp-footer` / `.cf-`. Tema oscuro por defecto y claro con `:root[data-theme=light]`. |
| `local/corporate_footer.py` | Arma los documentos públicos a partir de las fuentes oficiales existentes. Solo lectura. |
| `local/app.py` | `GET /api/public/legal?doc=…` (público, solo lectura; documento desconocido → 404). |
| `local/templates/*.html` | `<footer class="corp-footer" data-variant="public|internal">`. El panel sustituye el antiguo `system-footer`. |

## Variantes

- **Acceso (público).** Izquierda: Español (Ecuador), Preferencias de privacidad, Protección de datos personales. Derecha: Contáctanos, Privacidad, Aviso legal, Términos y condiciones, Garantías, © año PC-DOCTOR S.A.
- **Interior.** Izquierda: Español (Ecuador), ADI Privacy Guard, estado real de conexión y el ambiente (evaluación o producción), que ya mostraba el pie anterior. Derecha: Soporte técnico, Privacidad, Aviso legal, versión instalada (enlace a `/novedades`), © año PC-DOCTOR S.A.

## Documentos (sin textos legales nuevos)

| Enlace | Fuente |
|---|---|
| Privacidad | `privacy_center.public_view` (la misma de `/privacidad`). |
| Términos y condiciones | `service_terms.current`. Si no hay versión publicada se muestra el aviso «aún no han sido publicadas»; no se inventan cláusulas. |
| Garantías | `repair_policies.load()` (texto oficial «Políticas de reparaciones»). |
| Protección de datos personales | Versión vigente de `privacy_policy_versions` o, si no existe, la política PCD-POL-ST-001 de ADI Privacy Guard. |
| Contáctanos / Soporte técnico | Canales de `corporate.json` (WhatsApp, correo, sitio web), Agendar cita y PQRS. |
| Aviso legal | Identidad de la empresa registrada y la lista de documentos vigentes con su versión. |

## Año automático

`window.PCDYear` calcula el año con `Intl.DateTimeFormat` y la zona `America/Guayaquil`. Nunca se escribe un año fijo. Programa el cambio para las 00:00 del 1 de enero de Ecuador (05:00 UTC), aunque la página siga abierta. También revalida al recuperar el foco, al volver la pestaña visible, al volver de la caché (`pageshow`) y al recuperar la red. Al desmontar el pie se limpian los temporizadores y escuchas.

## Conexión real

El interior consulta `/api/public/ping` (respuesta liviana: no escribe en la base ni consulta el registro remoto) cada 60 s mientras la pestaña está visible, con un límite de 8 s por consulta. También reacciona a los eventos `online` y `offline`. Estados posibles: Comprobando, Conectado, Servidor sin respuesta y Sin conexión a internet. No hay estados simulados.

## Privacidad

- **ADI Privacy Guard:** para administración abre Configuración → Privacidad. Para el personal técnico abre la política de protección de datos.
- **Preferencias de privacidad:**
  - informa las cookies esenciales (sesión y CSRF);
  - cuenta las preferencias guardadas en este navegador (`ordenes-pro:*`);
  - permite borrarlas, con confirmación en dos pasos.
  - No guarda contraseñas ni registra aceptaciones.

## Diseño

- Medidas: alto exterior de 50 px e interior de 34 px; Inter de 12,5 px (12 px hasta 1500 px de ancho); iconos Lucide de 14–15 px; borde superior de 1 px; transiciones de 180 ms.
- Colocación: va en el flujo del documento, nunca fijo. Deja 72 px libres a la derecha para el botón de ADI y, en móvil, el espacio de la barra inferior de ADI.
- Ventanas compactas: `dialog.cf-modal`. Escape las cierra y el foco vuelve al enlace.
- Movimiento reducido: se respeta. Al imprimir, el pie se oculta.

## Pruebas

`local/tests/test_footer_40.py` comprueba:
- los documentos públicos sin secretos;
- un solo componente y ningún año fijo;
- el cambio 2026→2027 con reloj simulado;
- todas las ventanas y Escape;
- idioma, conexión real (incluido sin red), versión instalada y ADI Privacy Guard;
- ocho módulos del panel;
- anchos de 1366, 1920, 3840, 390 y 320 px sin desbordamiento ni choque con ADI;
- el tema claro.

Capturas con `FOOTER_CAPTURE_DIR=<carpeta>`.
