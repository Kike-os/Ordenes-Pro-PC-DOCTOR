# Customer Repair Experience 6.0 — registro de progreso

Documento vivo de cierre de **FASE 1A**, **FASE 1B**, **FASE 2** y **FASE 3**. Actualizar al final de cada sesión.
No sustituye a `docs/CUSTOMER-REPAIR-EXPERIENCE-5.md` (estado real de v1.7.1).

**Edición:** CUSTOMER REPAIR EXPERIENCE 6.0  
**Cache bust de estáticos:** `cre-6.0` (seguimiento/ticket) · `slc-3.0` (dashboard `app.css` / `app.js`)  
**Producción objetivo:** pendiente (no publicar v1.8.0 en esta fase)  
**Última actualización de este registro:** sesión FASE 3 — ADI Smart Link Center 3.0 (52/52 + CSS OK + 4 capturas)

---

## Objetivo de la fase

Cerrar el acabado visual y la sincronización del seguimiento público / portal
verificado bajo la marca **Customer Repair Experience 6.0**, conservando:

- logotipo original de PC-DOCTOR S.A.
- reglas `.lgx` del mapa de ruta de repuestos
- impresión A4
- enlaces largos legados y slugs cortos nuevos
- controles de seguridad del seguimiento (sin credenciales en cliente, huella opaca)
- Battery Health Premium 7.0 y su regresión visual
- ADI Smart Link Center 3.0 en la ficha de orden (Enterprise Compact)

---

## Completado en FASE 3 — ADI Smart Link Center 3.0

### 1. Estilos `.slc-*` en `local/static/app.css`

- Bloque único `/* ADI Smart Link Center 3.0 — Enterprise Compact (ficha de orden). */`
- **1** ocurrencia del comentario (sin duplicación)
- Llaves balanceadas del bloque: **51 / 51**
- **0** reglas vacías
- **15** clases `.slc-*`: `btn`, `chip`, `desc`, `history`, `link-item`, `link-list`,
  `link-meta`, `link-top`, `mail`, `mark`, `service`, `slug`, `status`, `version`, `wa`
- Media queries: 720 px, 420 px y `prefers-reduced-motion`
- Estados de enlace: activo / caducado|vencido / revocado|desactivado
- Evidencia: `output/fase3-slc-css.json` · `ok: true`

### 2. Cache busting en `dashboard.html`

- Mecanismo existente: query string `?v=` (mismo patrón que favicons `?v=2` y
  `ticket.css?v=cre-6.0`)
- Actualizado:
  - `/static/app.css?v=slc-3.0`
  - `/static/app.js?v=slc-3.0`
- Battery Health Premium 7.0 y assets públicos CRE **sin** cambio de versión en esta pasada

### 3. Pruebas ejecutadas (resultados reales de esta sesión)

Runners: `local/run_fase3_batch.py`  
Evidencia agregada: `output/fase3-slc-summary.json`

| Lote | Módulos | Resultado |
| --- | --- | --- |
| `fase3-core` | `test_smart_links`, `test_client_portal`, `test_login_security`, `test_public_identity` | **21 ran · 0 fail · 0 err · ok · 35,2 s** |
| `fase3-device-battery` | `test_customer_device`, `test_order_battery`, `test_battery_diagnostics` | **15 ran · 0 fail · 0 err · ok · 15,6 s** |
| `fase3-battery-visual` | `test_order_battery_visual` | **16 ran · 0 fail · 0 err · ok · 19,9 s** |

- **Total FASE 3:** **52 ran · 0 failures · 0 errors · 0 skipped · ok: true**
- Cobertura pedida cubierta:
  - `test_smart_links` (enlaces públicos + legados + OG + inventario sin tokens)
  - Seguimiento de reparación / portal verificado (`test_client_portal`, `test_customer_device`)
  - Seguridad y autenticación (`test_login_security`, permisos/sesión del portal)
  - Compatibilidad con enlaces anteriores (rutas largas + `/s/{token}` + QR legado)
- **Conservado FASE 1B:** módulos 1B re-ejecutados **41/41** (`fase1b_ok: true`)
- **Conservado FASE 2:** módulos 2 re-ejecutados **31/31** (`fase2_ok: true`)
- Sin reducir cobertura; sin fallos que corregir en esta pasada

### 4. Capturas reales Smart Link Center 3.0

Runner: `local/run_fase3_captures.py`  
Evidencia: `output/fase3-slc-captures.json` y `output/smart-link-center-3.0/capturas.json`  
**4/4 capturas OK** — badge `3.0`, título Smart Link Center, `.slc-mark` presente.

| Archivo | Escenario |
| --- | --- |
| `slc-escritorio-1280-dark.png` | Enlace activo + historial, escritorio 1280 |
| `slc-movil-390-dark.png` | Enlace activo + historial, móvil 390 |
| `slc-escritorio-1280-inactivo.png` | Enlace desactivado, escritorio 1280 |
| `slc-movil-390-inactivo.png` | Enlace desactivado, móvil 390 |

Marcadores DOM verificados en activo: `versionText=3.0`, slug `/seguimiento`, historial abierto.

### 5. Condición de cierre FASE 3

- [x] Bloque CSS `.slc-*` verificado (sintaxis, sin duplicados)
- [x] Cache bust `app.css` / `app.js` en `dashboard.html` (`?v=slc-3.0`)
- [x] Pruebas smart links + seguimiento + seguridad + públicos/legados en verde
- [x] FASE 1B **41/41** y FASE 2 **31/31** conservadas en re-ejecución
- [x] Sin tocar Battery Health Premium 7.0 ni reglas `.lgx` ni logotipo
- [x] Capturas reales escritorio y móvil generadas (4/4)
- [x] `docs/CRE-6.0-PROGRESS.md` actualizado con resultados exactos
- [x] **FASE 3 declarada completada**
- [ ] FASE 4 — **no iniciada**
- [ ] Publicación v1.8.0 — **no** en esta sesión

---

## Completado en FASE 2 — Battery Health Premium 7.0

### 1. Motor gráfico HTML/CSS 7.0

- Motor compartido en `local/static/battery-widget.js` y `local/static/battery-widget.css`.
- `VERSION = '7.0'` y `data-battery-engine="7.0"` en cada instancia.
- Carcasa 3D HTML/CSS (`.equip-battery-case`, rim, chamber, glass, terminal).
- **Sin SVG de segmentos** ni `defs` compartidos (0 colisiones de IDs).
- Cinco segmentos con relleno `--battery-fill`, brillo y glow escalonado.
- Altura fija del widget: **84 px**.
- Preferencias de movimiento, pausa fuera de viewport y `prefers-reduced-motion`.

### 2. Animaciones simultáneas en órdenes

- Perfiles por tono (onda / pulso interior) con ciclo unificado **3,6 s**.
- Retardo escalonado estable por segmento (`--battery-delay`).
- Suite visual: 1 / varios / muchos widgets sin colisiones SVG.
- Captura real de **25 indicadores** simultáneos:
  `output/battery-health-7.0/simultaneas-25-1280-dark.png`.

### 3. Salud, desgaste, estado crítico y riesgo físico

| Condición | Comportamiento verificado |
| --- | --- |
| Salud + desgaste | Sincronizados (p. ej. 45 % → desgaste 55 %) |
| Bandas de tono | rojo / naranja / amarillo / verde / esmeralda en bordes exactos |
| Estado crítico (capacidad baja) | tono rojo + pulso interior; **sin** contorno de alerta |
| Riesgo físico (`data-battery-safety`) | título «Riesgo crítico», contorno/terminal de alerta, glow reforzado |
| Pendiente / no evaluada / ausente | sin % ni relleno; animaciones residuales canceladas |

Evidencia visual: `critico-vs-riesgo-1280-dark.png`, matrices de tonos dark/light.

### 4. Integración portal CRE 6.0 / Customer Device

- Montaje del widget en nodo ya presente en el documento (portal).
- Suite `test_customer_device`: proyección pública, seguridad independiente,
  logo original y **reglas `.lgx`** (hashes de avión + CSS de ruta intactos).
- Panel verificado + A4 estático (`test_verified_panel_refresh_and_static_a4`).
- Captura portal: `output/battery-health-7.0/portal-cre-768-dark.png`.
- Diálogo Enterprise Compact (1280 / 390) con etiqueta **Battery Health Premium 7.0**.

### 5. Cuatro suites ejecutadas (resultados reales)

Runner: `local/run_fase2_battery.py`  
Evidencia: `output/fase2-battery-tests.json`

| Módulo | Resultado |
| --- | --- |
| `test_order_battery` | OK |
| `test_battery_diagnostics` | OK |
| `test_order_battery_visual` | OK |
| `test_customer_device` | OK |

- **31 ran · 0 failures · 0 errors · 0 skipped · ok: true · ~56,5 s**

### 6. Correcciones en esta sesión

- No se requirieron parches del motor 7.0 ni de CRE: la regresión entró en verde.
- Se añadieron runners locales de evidencia:
  - `local/run_fase2_battery.py` (lote de las 4 suites)
  - `local/run_fase2_captures.py` (capturas Playwright)

### 7. Capturas reales del diseño 7.0

Runner: `local/run_fase2_captures.py`  
Evidencia: `output/fase2-captures.json` y `output/battery-health-7.0/capturas.json`  
**7/7 capturas OK** — motor 7.0, 5 segmentos, 0 SVG en todos los escenarios.

| Archivo | Escenario |
| --- | --- |
| `matriz-tonos-1280-dark.png` | 7 tonos (100→pendiente) escritorio oscuro |
| `matriz-tonos-390-light.png` | mismos tonos, móvil claro |
| `critico-vs-riesgo-1280-dark.png` | salud crítica vs riesgo físico |
| `simultaneas-25-1280-dark.png` | 25 widgets simultáneos |
| `portal-cre-768-dark.png` | portal CRE 6.0 |
| `dialogo-enterprise-1280-dark.png` | diálogo Enterprise 1280 |
| `dialogo-enterprise-390-dark.png` | diálogo Enterprise 390 |

### Condición de cierre FASE 2

- [x] Motor HTML/CSS 7.0 verificado (`data-battery-engine=7.0`, sin SVG de segmentos)
- [x] Animaciones simultáneas en listados de órdenes
- [x] Salud / desgaste / crítico / riesgo físico validados
- [x] Integración portal CRE 6.0 + Customer Device + A4
- [x] Cuatro suites de batería/Customer Device **31/31**
- [x] Sin errores que corregir en el motor en esta pasada
- [x] Capturas reales generadas (7/7)
- [x] `docs/CRE-6.0-PROGRESS.md` actualizado
- [x] Mejoras previas y reglas `.lgx` conservadas
- [ ] Publicación v1.8.0 — **no** en esta sesión (explícitamente aplazada)

---

## Completado en FASE 1A

### 1. `local/static/ticket.css` — estilos finales CRE 6.0

- Bloque final **CUSTOMER REPAIR EXPERIENCE 6.0** añadido al final del archivo.
- Distribución **74 % / 26 %** (`.cre-layout`, `.cre-main`, `.cre-side`, y
  `.tw-body.tw-two` en contenedor ≥ 860 px).
- Ficha del equipo (`.cre-device-card`, marca, tipografía, foto/icono).
- Línea de tiempo (`.cre-timeline`, novedades e historial del estado).
- Avisos, sincronización, presupuesto pendiente, peligro e iconos de etiqueta.
- Animaciones con respeto a `prefers-reduced-motion`.
- Diseño móvil (≤ 859 / 560 / 420 px): ficha arriba, una columna, áreas táctiles.
- Impresión A4 / papel: fondos claros, sin animaciones ni controles interactivos.
- **Reglas `.lgx` intactas** (no se modificó el bloque del mapa de ruta).
- Logotipo original conservado (sin cambios de asset ni recorte corporativo).

### 2. `local/static/ticket.js` — sincronización con slugs cortos

- Regex de ruta ampliada:
  - cortos: `seguimiento`, `ticket`, `repuestos`
  - legados: `s`, `seguimiento-reparacion`, `ticket-digital`, `seguimiento-repuestos`
- Compatibilidad con `/cuenta/seguimiento`.
- Endpoint de huella sin cambio de contrato: `GET /s/<token>/estado`.
- Validación extra del token (`8–64` `[A-Za-z0-9_-]`).
- `encodeURIComponent` en la petición de estado.
- Controles de seguridad previos conservados: `credentials:'omit'`, sin recarga
  con diálogo/visor/formulario abiertos, backoff ante 429/5xx, aviso de
  desactualización.

### 3. Registro persistente

- Creado este archivo: `docs/CRE-6.0-PROGRESS.md`.

---

## Completado en FASE 1B — cierre definitivo

### Corrección: Open Graph en slugs cortos canónicos

**Problema:** `test_preview_images_and_mail_fallback` fallaba en **11** subcasos.
Las rutas largas (`/seguimiento-reparacion`, `/ticket-digital`, …) devolvían HTTP 200
con metadatos OG; las rutas cortas canónicas sin token
(`/seguimiento`, `/ticket`, `/repuestos`, `/cuenta`, `/factura`, `/cita`,
`/entrega`, `/condiciones`, `/informe`, `/diagnostico`, `/recibo`) devolvían
**401 Unauthorized** y sin `og:description`.

**Causa:** en `Handler.do_GET` (`local/app.py`) la vista previa genérica solo
aceptaba claves de `smart_links.SERVICES` (slugs largos). Los slugs de
`smart_links.SHORT` no entraban al catálogo de previews.

**Cambio (exclusivo):**

- Archivo: `local/app.py`
- La ruta bare (sin token) usa `smart_links.service_for_slug(bare)` para mapear
  **corto y largo** al servicio interno.
- Respuesta: HTTP 200 + `smart_links.service_page(service_key)` + decoración OG
  (`og:title`, `og:description`, `og:image`, `og:url`) vía `smart_links.decorate`.
- Sin datos personales, órdenes, saldos ni tokens en la vista previa.
- Autenticación de rutas protegidas, validación / caducidad / revocación de
  tokens y controladores existentes **sin cambios**.
- Battery Health Premium 7.0 y reglas `.lgx` **intactas**.

### Validación ejecutada (resultados reales)

1. Diagnóstico previo (`local/tmp_debug_preview.py`): 11 slugs cortos en 401.
2. Tras el parche: todos los slugs cortos y largos del catálogo → **200** con OG.
3. Prueba aislada:
   - `test_smart_links.SmartLinkTests.test_preview_images_and_mail_fallback`
   - **OK** (1/1, ~1,7 s) — evidencia: `output/preview-test.json`
4. Lote completo FASE 1B (`local/tmp_run_fase1b.py`):
   - Módulos: `test_order_battery`, `test_battery_diagnostics`,
     `test_order_battery_visual`, `test_customer_device`, `test_smart_links`,
     `test_client_portal`
   - **41 ran · 0 failures · 0 errors · 0 skipped · ok: true · ~57,5 s**
   - Evidencia: `output/fase1b-tests.json`

### Condición de cierre FASE 1B

- [x] 11 fallos de preview OG en slugs cortos corregidos
- [x] Rutas sin token → HTTP 200 + vista previa pública genérica + metadatos OG
- [x] Comportamiento alineado con rutas largas ya funcionales
- [x] Sin exposición de datos confidenciales en previews
- [x] Auth / tokens / revocación conservados
- [x] Battery Health Premium 7.0 y `.lgx` sin tocar
- [x] Lote FASE 1B **41/41** aprobado
- [x] `docs/CRE-6.0-PROGRESS.md` actualizado con resultados reales
- [x] **FASE 1B declarada completada**
- [ ] Publicación v1.8.0 — **no** en esta sesión (explícitamente aplazada)

---

## Ya existía en el árbol de trabajo (sesiones previas, sin publicar)

| Área | Archivos | Notas |
| --- | --- | --- |
| Marcado CRE 6.0 en seguimiento | `local/order_tracking.py` | `ASSET_V=cre-6.0`, etiqueta CRE 6.0, timeline HTML, portal `data-cre="6.0"` |
| Layout 74/26 + ficha + timeline CDI | `local/customer_device.py`, `local/static/customer-device.css` | `_device_panel`, `cre-layout`, historial timeline |
| Smart Link slugs cortos | `local/smart_links.py` | `SHORT`, alias, `path_for` emite slug corto |
| Battery widget / pruebas | `battery-widget.*`, tests, `app.js` | Battery Health Premium 7.0 — FASE 2 en verde |

---

## Punto exacto de continuación (próxima sesión)

1. **FASE 1B y FASE 2 cerradas** — no reabrir salvo regresión nueva.
2. **No** publicar v1.8.0 hasta autorización administrativa expresa y checklist de release.
3. Antes de release: integrar con la rama principal, conservar entrada de versión
   anterior en registro/CHANGELOG, verificar versión y compilación activas.
4. Opcional: consolidar runners `local/run_fase2_*.py` en CI local o retirarlos
   si se sustituyen por el flujo de release.

---

## Condición de cierre FASE 1A (sesión previa)

- [x] `ticket.css` modificado con estilos CRE 6.0
- [x] `ticket.js` admite slugs cortos sin romper legados
- [x] `docs/CRE-6.0-PROGRESS.md` creado y actualizado
- [x] Demostración con `git diff` de archivos tocados en esta sesión

---

## Fuera de alcance explícito

- Publicación v1.8.0
- Auditoría general del repositorio
- Refactor amplio adicional de Battery Health Premium 7.0 (ya validado en FASE 2)
- Cambio de logotipo o paleta corporativa

---

## Cierre por v1.8.0

Fases 4 a 6 verificadas en la suite final. Evidencia, excepciones y recuperación: [RELEASE-1.8.0.md](RELEASE-1.8.0.md). La clave de caché vigente de `app.css` y `app.js` es `?v=1.8.0`.
