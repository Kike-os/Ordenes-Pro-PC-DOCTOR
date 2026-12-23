# Identidad visual de Órdenes Pro

Los formularios de identidad y las superficies del portal de cuenta comparten los tokens de `local/static/design-tokens.css`. Los valores provienen de los estilos vigentes de presupuesto, seguimiento, citas y portal. Los componentes deben usar las variables de superficie, controles, borde, texto, acción, foco y estado. La tipografía del verificador se hereda de la página.

El tema predeterminado es oscuro. Cuando la página activa explícitamente `data-theme="light"` en el elemento raíz, los mismos componentes heredan la variante clara. Los colores del logotipo, los botones existentes y el tratamiento de documentos impresos se conservan.

La política en `AGENTS.md` aplica a Codex, Claude y cualquier cambio asistido desde ADI. Cambiar la paleta corporativa requiere autorización administrativa expresa. Para una superficie nueva, asigna los tokens existentes antes de considerar un cambio de paleta.

## Regresión visual

Con Python Playwright y Chromium instalados, ejecuta desde la raíz:

```bash
python -m unittest discover -s local/tests -p 'test_public_identity_visual.py'
```

La prueba renderiza plantillas del servidor con datos ficticios. Comprueba la superficie y el contraste de texto y controles en móvil, tableta y escritorio, el tema claro explícito, el foco, el avance entre casillas, el pegado y el modo de movimiento reducido. Los documentos de entrega usan la sesión del portal y su PDF conserva su hoja de estilos.

## Smart Action Buttons 4.0 — Enterprise Design System Global (v1.30.13)

Sistema único de botones del panel interno. Conserva eventos, permisos, validaciones y confirmaciones; solo cambia la presentación.

**Capa global (todas las secciones del panel, `body[data-page=dashboard]`).** Las clases existentes `.primary`, `.secondary` y `.danger`
reciben el estilo Enterprise Premium Soft: fondo suave semitransparente, borde de 1 px, radio de 8 px, 13 px de texto, 38 px de alto
(30 px en tablas), sin degradados ni sombras fuertes, transiciones de 160 ms y estados hover, active, focus, loading y disabled.
Las páginas públicas (inicio de sesión, citas, portal, PQRS) no cambian.

**Tono semántico (`data-sab`).** Se asigna automáticamente según la acción del botón, sin tocar su texto ni su evento:

| Tono | Uso | Ejemplos |
|---|---|---|
| `base` / primario azul | Acción principal y navegación | Abrir, Ver, Crear |
| `success` | Guardar, confirmar, cobrar, aprobar | Guardar cambios, Registrar pago |
| `whatsapp` | WhatsApp | Enviar por WhatsApp |
| `violet` | Historial y funciones inteligentes | Ver historial |
| `warning` | Pendientes y recordatorios | Recordar, Reenviar |
| `danger` | Eliminar, anular, descartar (con su confirmación existente) | Eliminar partida |
| `pdf` | Documentos PDF (coral, distinto del rojo de eliminar) | Ver PDF |
| `neutral` | Cancelar, cerrar, imprimir | Cancelar |
| `adi` | Funciones de ADI | Preguntar a ADI |

**Envíos duplicados.** `button()` ignora nuevos clics mientras la acción asíncrona está en curso (`aria-busy`). Los errores siguen
llegando al registro global.

**Componente Premium `smartAction()`** (clase `.sab`, `data-tone`): icono Lucide u oficial de WhatsApp, texto de 13 px, descripción de
11 px, 44–48 px de alto, tooltip informativo (`data-tip`, también con el teclado), carga con indicador, foco visible y deshabilitado.
Agrupación con `.sab-group` (separación de 8 px; dos columnas en móvil). Equivalencias con los nombres pedidos:

| Componente | Implementación |
|---|---|
| PrimaryButton / SecondaryButton | `button(texto, acción, 'primary' \| 'secondary')` |
| ActionButton | `smartAction({label, hint, icon, tone, run, tip})` |
| SuccessButton / WarningButton / DangerButton | tono `success` / `warning` / `danger` (automático o `data-sab`) |
| WhatsAppButton / PDFButton | `smartAction({icon:'whatsapp', tone:'whatsapp'})` / `smartAction({icon:'pdf', tone:'pdf', href})` |
| LoadingButton | `aria-busy` automático en `button()` y `smartAction()` |
| IconButton | `.icon-button` existente (sin cambios en esta versión) |
| ButtonGroup | `.sab-group` |

Primer uso Premium: acciones del **Resumen del presupuesto** (Presupuesto, Historial, WhatsApp, PDF).
Prueba: `tests/test_smart_action_buttons.py`.
