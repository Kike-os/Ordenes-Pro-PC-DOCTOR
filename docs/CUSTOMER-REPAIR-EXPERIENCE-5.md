# Customer Repair Experience 5.0 — estado real (Órdenes Pro v1.7.1)

Documento de cierre post-publicación. Describe lo **realmente implementado y verificado**
frente a la experiencia de reparación del cliente. **No declara CDI 4.0 como equivalente
completo** de un producto comercial externo: solo lo que este repositorio entrega.

Fecha de cotejo: publicación oficial **v1.7.1** (commit `9bdd955`, etiqueta `v1.7.1`).
URL de producción: https://ordenes-pro.ecuadorpcdoctor.com

## Piezas en producción (implementadas)

| Capacidad | Estado | Evidencia principal |
| --- | --- | --- |
| Battery Health Premium **6.6.0** | Implementado | Motor único `battery-widget.js` / `.css`; `VERSION=6.6.0`; altura 84 px; `toneMeta`; cancelación de animaciones residuales; admin + portal + A4 |
| Customer Device Intelligence **4.0** (núcleo portal) | Implementado con límites | Ficha verificada, permisos por orden, informe autorizado, historial/comparación de batería, sincronización con aviso de datos desactualizados |
| Seguimiento verificado | Implementado | Etapas, historial, QR/barras, documentos, diseño A4, avión logístico conservado |
| Portal seguro del cliente | Implementado | Verificación por dígitos, sesión corta, solo lectura, auditoría |
| Smart Link Intelligence | Implementado | Rutas descriptivas HTTPS, previews institucionales sin token ni PII, catálogo en `smart_links.py` |
| ADI Privacy Guard **1.0** | Implementado | Alcances granulares, bóveda AES-GCM, política PCD-POL-ST-001 v1.1, APIs `/api/privacy*` protegidas |
| ADI Database Guardian | Implementado | Precheck de migraciones en `versioning.publish`; tarjeta administrativa; manifiesto |
| Identidad PC-DOCTOR | Conservada | Logotipo original, tokens corporativos, modo oscuro público por defecto |

## Customer Device Intelligence 4.0 — cobertura honesta

### Cumple

- Cabecera compacta del portal, franja de orden y seis etapas reutilizadas.
- Ficha técnica verificada con acciones según autorización (diagnóstico, reemplazo, garantía, historial, informe, presupuesto).
- Indicador de batería compartido; alerta crítica no queda oculta por salud alta.
- Reemplazo vinculado a repuesto/presupuesto/instalación registrados de la misma orden.
- Informe técnico solo con seguimientos marcados visibles; HTML/A4 con permisos.
- Sincronización parcial por huella; conserva última ficha válida si la consulta falla.
- Retiro de ficha al vencer o revocar la sesión (pantalla e impresión).
- Configuración en **Configuración → Portal del cliente** y controles por orden.

### No equivale a un “CDI 4.0 completo” genérico — pendientes reales

1. **Aprobación de presupuesto directa desde el seguimiento**  
   Sigue el flujo oficial por enlace original; no hay aprobación in-situ nueva en la ficha.

2. **Análisis automático nuevo de SSD / RAM / BIOS**  
   No se añadió motor automático fuera de los seguimientos técnicos ya autorizados.

3. **Baterías adicionales: flujo independiente de instalación y garantía**  
   Conservan mediciones, permisos e historial; el flujo completo de instalación/garantía sigue centrado en la batería principal.

4. **Customer Repair Experience 5.0 como marca de producto unificada**  
   Es la **capa de experiencia** que agrupa portal + CDI 4.0 + batería 6.6.0 + smart links + privacidad. No introduce un módulo Python nuevo con ese nombre en v1.7.1.

## v1.7.1 en esta experiencia

- Parche visual/funcional del indicador compartido (tipografía compacta, altura uniforme, salud/desgaste sincronizados).
- Sin migraciones nuevas.
- Sin cambios de logotipo ni de datos de clientes.

## Verificación asociada al cierre

- Registro: `local/data/releases.json` → `1.7.1`.
- Producción: `data-version="1.7.1"` y botón **v1.7.1** en el HTML público.
- Estáticos: `/static/battery-widget.js` y `.css` con marcadores `6.6.0` y `84px`.
- APIs sensibles (`/api/orders`, `/api/privacy`, facturación, WhatsApp, guardian): **401** sin sesión.
- Smart links de demostración: **401**, sin fuga de tokens.
- Pruebas locales de cierre: versionado, batería, CDI, Privacy Guard, Database Guardian, smart links — OK.
- WhatsApp Business y facturación electrónica: **no se generaron cobros ni comprobantes reales** en esta publicación (solo sondas GET autenticadas/protegidas y revisión documental; facturación permanece en modo de pruebas según `docs/FACTURACION.md`).

## Cómo hablarlo al cliente interno

- Correcto: «Portal de reparación verificado con CDI 4.0 parcial, Battery Health Premium 6.6.0 y protecciones ADI, en Órdenes Pro v1.7.1».
- Incorrecto: «CDI 4.0 completo al 100 % / CRE 5.0 como producto cerrado sin pendientes».
