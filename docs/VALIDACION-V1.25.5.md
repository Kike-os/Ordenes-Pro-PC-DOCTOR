# Validación de la candidata v1.25.5

El 6 de diciembre de 2026, `/api/public/version` informó v1.25.4 y compilación `7cbea16`. La rama remota `main` apuntaba al mismo commit. El registro de versiones y el CHANGELOG conservan esa publicación.

La candidata es un parche de Smart Notifications. Los cambios locales amplían el resumen de validación de formularios públicos y administrativos y permiten volver a los campos con errores. El diálogo administrativo también permite generar un borrador de alcance a partir de una decisión firmada. Las notas de validación están en la sección «Sin publicar» del registro.

## Evidencia

- Seis pruebas de identidad pública en Chromium con datos ficticios.
- Diez pruebas de notificaciones en Chromium, incluidas las superficies administrativas de autorización, presupuesto, ventas y Caja.
- Tres pruebas de integración WSGI, incluida la entrega de la hoja de estilos compartida.
- Quince pruebas de versionado y registro.
- Sintaxis de los siete archivos JavaScript modificados, compilación de los dos módulos Python modificados y `git diff --check`.

Las 34 pruebas de identidad pública, notificaciones, WSGI y versionado se repitieron el 6 de diciembre y terminaron con éxito. Durante las pruebas de navegador, el servidor de prueba registró desconexiones y accesos a una base temporal de solo lectura al cerrar sesiones de prueba.

## Suite completa

La suite con huella `b02fec39561611b2` terminó el 6 de diciembre de 2026 con los 232 módulos aprobados. De 1.513 pruebas, 1.508 pasaron y cinco se omitieron. Cuatro requieren un servidor libSQL local de pruebas y una requiere las herramientas `zbarimg` e ImageMagick para leer un QR.

Los resultados por módulo quedaron en `output/release-continuity/v1.25.5/`. Al terminar la suite se confirmó que producción seguía en v1.25.4, compilación `7cbea16`, y que `main` remoto apuntaba al mismo commit. La administración autorizó expresamente la publicación de la candidata en la sesión de Codex.
