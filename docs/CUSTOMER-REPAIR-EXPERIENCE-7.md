# Customer Repair Experience 7.0

Rediseño de la ficha de seguimiento (`/s/…`, `/seguimiento/…`) y del seguimiento verificado. Publicado en v1.16.0. No requiere migraciones.

## Qué cambia
- **Distribución** 72 % / 28 % desde 960 px; una columna en pantallas menores, sin desplazamiento horizontal (320–1440 px).
- **Encabezado**: logotipo original, orden, estado, última actualización, entrega estimada (solo confirmada) y conexión segura.
- **Progreso por estados reales** (`cre7.rail`): En Espera, Procesando, Esperando Respuesta, Aprobación de Presupuesto, En Espera de Entrega, Listo, Entregado y Revisión. «Registrado» exige un cambio guardado. Solo se anima la etapa activa. Las 6 etapas técnicas siguen en un desplegable.
- **Ficha técnica por tipo de equipo** (`customer_device.FIELDS`): se añaden sistema operativo, tarjeta gráfica, impresión, conectividad, pantalla, versión del sistema y accesorios recibidos (con autorización propia).
- **Batería**: los equipos «Notebook» estaban excluidos y no mostraban indicador ni animación; ahora se tratan como portátiles. Un portátil sin evaluar muestra «Diagnóstico pendiente». El motor 7.1 no cambia: al 0 % no hay movimiento, por la regla aprobada.
- **Informe técnico**: Diagnóstico, Fallas, Procedimientos, Componentes, Pruebas, Resultado, Recomendaciones y Próximas acciones. Solo mensajes autorizados; nunca notas internas.
- **Historial**: estados y novedades en una línea de tiempo, del más reciente al más antiguo, con historial completo plegable.
- **Finanzas** (solo con identidad comprobada y el permiso «Mostrar el saldo»): presupuesto aprobado, total, abonos, saldo, estado y comprobantes.
- **Avisos** en el flujo de la página, por importancia; nunca cubren contenido.
- **ADI Smart Repair Intelligence** (`cre7.advice`): solo hechos registrados.

## Conservado
Enlaces, QR, códigos, impresión A4, portal de 15 minutos, permisos por orden, límites por IP, errores genéricos, cancelaciones, mapa de repuestos, Smart Link Center y WhatsApp Business Center 4.1 (sin cambios).

## Configuración
El permiso «Mostrar diagnóstico pendiente» viene activado en instalaciones sin configuración guardada. Si la administración ya guardó los permisos del portal, hay que activarlo allí. Igual con ficha técnica, hardware, historial e informe.

## Reversión
Revertir los commits de la rama. No hay datos que migrar; los campos nuevos viven en `system_state` y la versión anterior los ignora.

## v1.16.1
- **Informe técnico:** «Componentes reemplazados» exige que el repuesto conste como instalado. Los seguimientos «Esperando repuesto» aparecen en «Repuestos en gestión» y las novedades en «Novedades informadas».
- **Pago desde el seguimiento verificado:** si el presupuesto aprobado admite comprobantes, el resumen financiero abre `/s/<enlace>/cuenta/pago/<presupuesto>` con las cuentas autorizadas y el formulario. Exige la sesión de esa orden, el permiso de saldo y las reglas de Smart Payment Delivery; recibir un comprobante no acredita el pago.

## v1.17.2 · Salud de batería visible en todos los portátiles
- En un portátil evaluado, la salud y el desgaste se muestran al cliente **verificado** siempre que «Mostrar salud de batería» esté activo en el portal. Ya no depende de una casilla por evaluación, así que las órdenes anteriores se corrigen solas, **sin modificar ningún registro**.
- El personal puede ocultarla en una evaluación concreta con «Ocultar salud y desgaste al cliente».
- La página pública sigue sin mostrar el porcentaje.

## v1.17.3 · Salud de batería en el seguimiento público
- El seguimiento público muestra la batería animada con salud y desgaste, y la advertencia de seguridad si existe, **sin los 4 dígitos**.
- Siguen protegidos con los 4 dígitos: mediciones, historial, recomendaciones, ficha técnica, informe, pagos y documentos.
- Se controla en Configuración → Portal del cliente → «Mostrar salud de batería en el seguimiento público», activada por defecto. «Ocultar salud y desgaste al cliente» en una evaluación también la oculta aquí.
