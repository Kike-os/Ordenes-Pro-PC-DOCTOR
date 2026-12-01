# Smart Payment Delivery 4.0

Condiciones de pago, cuentas autorizadas y comprobantes por presupuesto. No hay otro administrador bancario ni otra contabilidad: las cuentas son las de Facturación → Cuentas bancarias y el dinero entra por los pagos de la orden.

## Uso
1. **Presupuesto → Condiciones de pago** (solo administración): modalidad (sin anticipo, porcentaje, importe fijo o pago total), cuentas activas y verificadas, y cuenta principal. La vista previa muestra el mensaje exacto.
2. **Envío**: el correo, el portal y el PDF incluyen total, anticipo, abonos confirmados, saldo, mensaje y cuentas. Nunca se pide un importe ya confirmado.
3. **Cliente**: en `/presupuesto/<enlace>/pago`, tras comprobar su identidad, copia las cuentas y adjunta JPG, PNG o PDF (3 MB). Recibirlo **no acredita** el pago.
4. **Administración**: toma en validación, confirma con el valor realmente recibido o rechaza con motivo. Confirmar registra un solo pago; si el personal ya lo registró, se vincula. El cliente recibe un correo con el resultado.
5. **Continuación**: con anticipo exigido, la orden espera hasta confirmarlo o registrar una **excepción** con motivo, usuario y fecha.
6. **WhatsApp**: «Solicitar por WhatsApp» usa el motor único de plantillas; sin plantilla propia aprobada no se envía.
7. **Proformas → Cuentas para pagar**: elige las cuentas visibles; los anticipos de la proforma no cambian.
8. **ADI Payment Intelligence** (Cuentas bancarias): comprobantes, coincidencias, anticipos, correos con fallo y recordatorios sugeridos. No acredita ni envía nada.

## Garantías
- Centavos enteros; el porcentaje se redondea al centavo y no supera el total.
- El mismo archivo o referencia no se acredita dos veces. Comprobantes, historial y excepciones no se modifican ni eliminan (triggers).
- Tras decidir el cliente, la modalidad no cambia. Una versión nueva copia condiciones, nunca comprobantes.
- Los PDF con guiones o archivos incrustados se rechazan. Nunca se piden contraseñas ni códigos.
- Azur y Datafast no intervienen.

## Publicación
Aplicar **141_payment_delivery.sql** desde Sistema, después de 139 y 140, con un respaldo reciente. Sin ella todo funciona como antes.
Plantilla de WhatsApp: asignar una aprobada por Meta al aviso «Solicitud de anticipo o depósito».
