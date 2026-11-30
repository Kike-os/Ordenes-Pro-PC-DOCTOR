# Órdenes Pro v1.8.0 — cierre de publicación

## Evidencia previa al registro de versión

- Suite completa sobre la huella `24a627306ccad8ea`: 196/196 módulos, 1.264 pruebas, 0 fallos, 0 errores, 5 omitidas.
- Regresión de batería: 16/16 en Chrome, Edge y Firefox.
- Privacy Guard 2.0 revisado a 1280, 768, 390 y 320 px.
- Database Guardian: control previo sin problemas. Migración 137 aditiva.

## Excepciones autorizadas por administración (30/11/2026)

- **Prueba continua de batería de 30 minutos no completada.** Cuatro intentos de 16:11, 15:38, 16:09 y 13:18 minutos, sin reinicios de animación ni errores, cortados por reinicios del entorno. No equivalen a 30 minutos continuos.
- **Diseño de Battery Health Premium 7.0 aprobado.** La carcasa pasa de SVG a HTML/CSS y no conserva la geometría exacta anterior; las pruebas de geometría son menos estrictas.

## Pendiente para la siguiente versión

- Completar la prueba de 30 minutos en un equipo estable.
- Margen derecho de «SALUD DE BATERÍA» y medidas exactas en las pruebas: corregido en v1.8.1. La prueba de 30 minutos sigue pendiente; un quinto intento llegó a 16:19 y se cortó por un reinicio del entorno.

## Límite del consentimiento

El enlace comprueba cuatro dígitos y no permite autorizar formateo ni eliminación de datos.

## Publicación y recuperación

1. Subir el commit a `main` y la etiqueta `v1.8.0`; Vercel despliega desde `main`.
2. Verificar versión y compilación activas.
3. Administración aplica la migración 137 desde Sistema. Sin ella, las funciones 2.0 de privacidad no están disponibles y el resto funciona.
4. Recuperación: revertir el commit de publicación o volver en Vercel al despliegue de v1.7.2 (`de2904f`). Las tablas de la migración 137 son aditivas y pueden permanecer.
