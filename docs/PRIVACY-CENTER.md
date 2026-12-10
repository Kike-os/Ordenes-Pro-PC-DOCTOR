# PC-DOCTOR Privacy Center 2.0 (ADI Privacy Guard 2.0)

Centro de Privacidad público, aviso de privacidad por WhatsApp y panel administrativo en Seguridad.
El contenido de la política es un **borrador pendiente de revisión jurídica** y de validación de las prácticas reales de tratamiento.

## Componentes

| Pieza | Archivo |
| --- | --- |
| Motor (versiones, aviso, respuestas, preferencias, solicitudes, panel) | `local/privacy_center.py` |
| Contenido base de la política (borrador 2.0) | `local/data/privacy-center-base.json` |
| Página pública `/privacidad` | `privacy_center.render_page`, `local/static/privacy-center.css`, `local/static/privacy-center.js` |
| Aviso anterior v1.1 (trazabilidad) | `/privacidad/v1.1` → `local/templates/privacy.html` |
| WhatsApp entrante | `whatsapp_adi.handle` (aviso, botones, PRIVACIDAD, MIS DATOS) |
| Webhook de estados y BAJA/STOP | `whatsapp_business.webhook` |
| Panel administrativo | Seguridad → Privacidad y datos → «Centro de Privacidad 2.0» (`renderPrivacyCenter20` en `app.js`) |
| Migración | `local/migrations/149_privacy_center.sql` (riesgo bajo, solo tablas nuevas) |
| Pruebas | `local/tests/test_privacy_center.py` |

Se reutilizan:

- `privacy_rights_requests` para las solicitudes.
- `privacy_audit_events` para la auditoría.
- `whatsapp_consents` para BAJA y STOP.
- `whatsapp_handoff` para pasar la conversación a un asesor.

## Reglas del aviso por WhatsApp

- **Apagado por defecto.** Los modos disponibles son:
  - *Apagado*.
  - *Solo número de prueba*: escribe únicamente al número de prueba configurado en WhatsApp Business.
  - *Activo para clientes*: exige una versión publicada con revisión jurídica registrada y que administración escriba `ACTIVAR`.
- **Cuándo se envía.** Solo como respuesta a un mensaje del cliente, dentro de la ventana de 24 horas, una vez por contacto. Se repite únicamente si se publica una versión marcada como *cambio material*.
- **Envíos masivos.** No existen.
- **Formato del mensaje.**
  - Mensaje interactivo con el enlace en el cuerpo y tres botones de respuesta (límites de Meta: 3 botones y títulos de hasta 20 caracteres).
  - Botones: «Consultar privacidad», «Continuar atención» y «Hablar con un asesor».
- **Registro.** Enviado, entregado, leído, respuesta, fallido y omitido son eventos separados.
  - Son idempotentes ante los reintentos de Meta: la combinación `UNIQUE(meta_message_id,event)` no se repite.
  - Si un envío falla, la reserva se deshace y se reintenta en el siguiente mensaje del cliente.
- **Lo que no es consentimiento.** Leer el aviso, no responder o elegir «Continuar atención» no se registran como consentimiento. La publicidad requiere un consentimiento específico, registrado con su fuente y evidencia.
- **Palabras clave del cliente.**
  - `BAJA` o `STOP`: se registra en `whatsapp_consents` y revoca en las preferencias tanto los avisos como la publicidad.
  - `PRIVACIDAD`: responde con el resumen de la versión publicada y el enlace.
  - `MIS DATOS`: deriva a un asesor para verificar la identidad. Nunca muestra datos.
- **Datos que se guardan.** Los números se guardan como huella con sal del servidor y enmascarados (`•••• 1234`). No se guardan ni el número completo ni el texto del cliente.

## Publicar una versión de la política

1. Seguridad → Privacidad y datos → Centro de Privacidad 2.0 → *Versiones* → «Nueva versión».
2. Completa:
   - número mayor que la versión vigente;
   - título;
   - resumen de cambios;
   - si el cambio es material;
   - si requiere un nuevo consentimiento;
   - estado de la revisión jurídica;
   - contenido.
3. Guarda el borrador y publícalo escribiendo `PUBLICAR`.

Las versiones publicadas no se modifican ni se borran: lo impiden los triggers de la base. Todas las publicadas aparecen en el historial público.

## Despliegue

1. Crear un respaldo desde Sistema → Respaldos.
2. Publicar la versión (Vercel despliega `main`).
3. Aplicar la migración 149 desde Sistema → Base de datos. Producción no la aplica sola. Sin ella:
   - `/privacidad` muestra el borrador base;
   - el panel indica que falta la migración;
   - el aviso no se envía.
4. Revisar `/privacidad` en el móvil y en el escritorio.
5. Probar con el número autorizado en modo *Solo número de prueba*.
6. Activar el modo *Activo para clientes* solo cuando haya:
   - una versión publicada con revisión jurídica;
   - la autorización expresa de administración.

## Reversión

- **Inmediata.** Poner el modo en *Apagado*. No hace falta desplegar.
- **Del código.** Volver a la versión anterior (`git revert` del commit y publicar). Las tablas de la migración 149 quedan sin uso y no afectan a las demás funciones.
- **Del historial.** No se elimina: las tablas son de solo agregado. Si fuera imprescindible retirar las tablas, hacerlo solo tras un respaldo y con autorización:

  ```sql
  DROP TABLE privacy_communication_preferences;
  DROP TABLE privacy_notice_events;
  DROP TABLE privacy_contact_state;
  DROP TABLE privacy_center_versions;
  ```

## Pendientes que no son de código

- Revisión jurídica del contenido frente a:
  - la LOPDP;
  - su Reglamento General;
  - las disposiciones de la Superintendencia de Protección de Datos Personales.
- Validación de las prácticas reales de tratamiento.
- Inventario de proveedores y transferencias internacionales para confirmarlo y documentarlo:
  - alojamiento y base de datos: Vercel / Turso;
  - mensajería: Meta (WhatsApp);
  - inteligencia artificial: proveedor de la asistente ADI;
  - correo.
- Plazos de conservación concretos por categoría (hoy los declara ADI Privacy Guard en *Retención declarada*).
- Plantilla aprobada por Meta, solo si se decide informar fuera de la ventana de 24 horas. Hoy nunca se hace.
