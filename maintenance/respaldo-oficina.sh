#!/usr/bin/env bash
# Backup Center 5.0 · lanzador de la copia local de la oficina (lo usa ordenes-pro-respaldo.service).
# Antes la unidad apuntaba a una versión fija de Node (…/node/26.10.0/bin/vercel): al actualizar Node con mise esa ruta deja de existir
# y la copia diaria falla en silencio. Aquí se busca la CLI de Vercel disponible y cada fallo queda en respaldos.log.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="${ORDENES_BACKUP_DIR:-$HOME/Respaldos-OrdenesPro}"
mkdir -p "$DIR" && chmod 700 "$DIR"
log() { printf '%s ERROR %s\n' "$(TZ=America/Guayaquil date +%Y-%m-%dT%H:%M:%S%:z)" "$1" >> "$DIR/respaldos.log"; }
VERCEL="$(command -v vercel 2>/dev/null || true)"
[ -z "$VERCEL" ] && command -v mise >/dev/null 2>&1 && VERCEL="$(mise which vercel 2>/dev/null || true)"
[ -z "$VERCEL" ] && VERCEL="$(ls -1d "$HOME"/.local/share/mise/installs/node/*/bin/vercel 2>/dev/null | sort -V | tail -n1)"
if [ -z "$VERCEL" ] || [ ! -x "$VERCEL" ]; then log "No se encontró la CLI de Vercel (instálala o revisa mise)."; exit 1; fi
export PATH="$(dirname "$VERCEL"):$PATH"
PY="$(command -v python3 || command -v python)"
cd "$ROOT" || { log "No existe la carpeta del proyecto $ROOT"; exit 1; }
"$VERCEL" env run -e production -- "$PY" maintenance/backup-cloud.py || { code=$?; log "vercel env run terminó con código $code (¿sesión de Vercel vencida? ejecuta: vercel login)"; exit $code; }
