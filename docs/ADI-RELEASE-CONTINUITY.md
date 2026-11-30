# ADI Release Continuity 1.0

Procedimiento para continuar una publicación aunque se interrumpa la sesión.

1. Respaldo previo: guardar `HEAD`, diff completo y archivos sin seguimiento fuera del repositorio.
2. Suite por lotes: `python local/tools/release_continuity.py run --label vX.Y.Z --jobs 2`. Cada módulo se ejecuta en su propio proceso y deja un checkpoint en `output/release-continuity/` (no versionado).
3. Reanudar: repetir el mismo comando. Solo se omiten los módulos aprobados con la misma huella de código y pruebas.
4. Evidencia: `python local/tools/release_continuity.py summary --label vX.Y.Z`. Los fallos, pendientes y resultados de una huella anterior impiden el cierre.
5. No editar código durante la ejecución: si la huella cambia, el resultado se marca inválido.
6. Registrar en `docs/` la fase terminada, la evidencia y la siguiente tarea exacta.

La huella cubre la aplicación, las pruebas y los archivos de `local/data` versionados en Git; no lee bases ni datos locales.
