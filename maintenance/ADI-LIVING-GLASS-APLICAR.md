# ADI Living Glass — candidata en recuperación

La implementación completa se confirmó localmente (4f98a19). La subida de app.js y app.css fue bloqueada por el tamaño, por lo que se preservan aquí las modificaciones del frontend en dos parches. La rama aún NO está lista para integrar o desplegar. Los cambios de Python y las pruebas ya están presentes en la rama.

Desde la raíz de esta rama, sobre archivos frontend sin modificaciones:

```sh
git apply --unidiff-zero --check maintenance/adi-living-glass-js.patch maintenance/adi-living-glass-css.patch
git apply --unidiff-zero maintenance/adi-living-glass-js.patch maintenance/adi-living-glass-css.patch
node --check local/static/app.js
git diff --check
PYTHONPATH=local:local/tests python -m unittest test_adi_living_technical test_adi_executive test_adi_voice_remote test_adi_privacy_guard test_adi_assistant_premium_ui
```

27 pruebas de lógica pasaron en el código local. Chromium no arrancó por falta de su ejecutable; revisar responsive, voz y micrófono con hardware real. No publicar ni fusionar sin validación y autorización administrativa.