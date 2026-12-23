#!/usr/bin/env python
"""Copia local verificada de la base central (libSQL/Turso) en el equipo de la oficina, y herramientas de recuperación.

El respaldo diario CIFRADO en Google Drive lo hace el servidor (tareas programadas de Vercel, local/backup_runner.py). Esta copia de la
oficina es independiente: si la nube falla, sigue habiendo una copia local verificada.

Uso (desde la raíz del proyecto, con las variables de producción):
    vercel env run -e production -- python maintenance/backup-cloud.py           # copia local (temporizador ordenes-pro-respaldo, 03:00)
    python maintenance/backup-cloud.py --verify <archivo>                          # prueba de restauración local en un entorno aislado
    python maintenance/backup-cloud.py --descifrar <archivo.enc> --salida <base.sqlite3>  # recuperar un respaldo antiguo (solo la base)
    python maintenance/backup-cloud.py --descifrar-completo <archivo-completo.tar.gz.enc> --salida <carpeta-nueva>  # respaldo completo

Nunca imprime datos de clientes: solo recuentos. Solo lee la base de producción; escribe únicamente el historial de respaldos.
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'local'))
from backup_runner import ECUADOR, backup, decrypt, verify, _summary  # noqa: E402
DEFAULT_DIR = Path.home() / 'Respaldos-OrdenesPro'


def main():
    parser = argparse.ArgumentParser(description='Respaldo de la base de datos central de Órdenes Pro.')
    parser.add_argument('--dir', type=Path, default=Path(os.getenv('ORDENES_BACKUP_DIR', DEFAULT_DIR)))
    parser.add_argument('--verify', type=Path)
    parser.add_argument('--descifrar', type=Path)
    parser.add_argument('--salida', type=Path)
    parser.add_argument('--descifrar-completo', type=Path)
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify(args.verify), ensure_ascii=False))
        return
    if args.descifrar_completo:
        # Respaldo COMPLETO: descifra, comprueba la huella de cada archivo y extrae base, código, configuración e instrucciones.
        import backup_runner
        if not args.salida or args.salida.exists():
            raise SystemExit('Indica con --salida una carpeta NUEVA (nunca se sobrescribe nada).')
        old_mask = os.umask(0o077)
        try:
            args.salida.mkdir(parents=True)
            sha, inspected = backup_runner.inspect_archive(args.descifrar_completo.read_bytes(), extract_to=args.salida)
        finally:
            os.umask(old_mask)
        print(json.dumps({'completo': inspected['completo'], 'faltantes': inspected['faltantes'], 'archivos_comprobados': inspected.get('files_checked', 0),
                          'variables': inspected.get('env_vars', 0), 'base': _summary(inspected['db']), 'carpeta': str(args.salida)}, ensure_ascii=False))
        return
    if args.descifrar:
        if not args.salida or args.salida.exists():
            raise SystemExit('Indica con --salida un archivo NUEVO para la base descifrada (nunca se sobrescribe nada).')
        plain = decrypt(args.descifrar.read_bytes())
        old_mask = os.umask(0o077)
        try:
            args.salida.write_bytes(plain)
        finally:
            os.umask(old_mask)
        print(json.dumps(_summary(verify(args.salida)), ensure_ascii=False))
        return
    log = args.dir / 'respaldos.log'
    try:
        result = backup(args.dir)
    except BaseException as error:
        args.dir.mkdir(parents=True, exist_ok=True)
        with open(log, 'a', encoding='utf-8') as handle:
            handle.write(datetime.now(ECUADOR).isoformat(timespec='seconds') + ' ERROR ' + type(error).__name__ + ': ' + str(error)[:200] + '\n')
        _report_failure(error)
        raise
    with open(log, 'a', encoding='utf-8') as handle:
        handle.write(result['at'] + ' OK ' + result['file'] + ' ' + str(result['bytes']) + ' bytes clientes=' + str(result['clients']) + ' ordenes=' + str(result['orders']) + ' sha256=' + result['sha256'] + '\n')
    os.chmod(log, 0o600)
    print(json.dumps(result, ensure_ascii=False))


def _report_failure(error):
    """Backup Center 5.0: el fallo de la copia de la oficina también queda en la base central, para que el panel muestre la causa real
    (antes solo constaba en respaldos.log de este equipo y el panel seguía mostrando la última fecha correcta sin explicación).
    Nunca incluye datos de clientes ni credenciales; si la base central no responde, no se puede informar y solo queda el registro local."""
    try:
        import app
        import backup_runner
        if not backup_runner._central():
            return
        with app.connect() as c:
            c.execute("INSERT INTO system_state(key,value) VALUES ('office_backup_error',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (json.dumps({'at': datetime.now(ECUADOR).isoformat(timespec='seconds'), 'error': (type(error).__name__ + ': ' + str(error))[:240]}, ensure_ascii=False),))
            c.commit()
    except Exception:
        pass


if __name__ == '__main__':
    main()
