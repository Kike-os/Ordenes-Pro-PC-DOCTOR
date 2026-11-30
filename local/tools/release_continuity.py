#!/usr/bin/env python3
"""ADI Release Continuity 1.0 — ejecución de la suite por lotes con checkpoints.

Cada módulo de `local/tests` se ejecuta en un proceso propio con límite de
tiempo. El resultado se guarda en `output/release-continuity/<etiqueta>/` junto
con la huella del código probado. Si se interrumpe, al relanzar solo se
ejecutan los módulos sin checkpoint válido para la huella actual: no se repite
trabajo ya validado sobre el mismo estado del código.

Uso (desde la raíz del repositorio):
    python local/tools/release_continuity.py run [--label v1.8.0] [--jobs 2]
                                                 [--timeout 900] [--only m1,m2]
    python local/tools/release_continuity.py summary [--label v1.8.0]

No envía mensajes, no imprime físicamente ni toca `local/data`: cada prueba
crea su propia base temporal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

LOCAL = Path(__file__).resolve().parents[1]
REPO = LOCAL.parent
TESTS = LOCAL / 'tests'
OUT_ROOT = REPO / 'output' / 'release-continuity'
SKIP_DIRS = {'var', 'tmp', 'public', '__pycache__', 'vendor', 'tools'}


def code_fingerprint() -> str:
    """Huella de la app y de toda la suite (las pruebas comparten ayudantes como test_app).

    De `local/data` solo entra lo versionado en Git; nunca se leen datos locales."""
    h = hashlib.sha256()
    tracked = set(subprocess.run(['git', 'ls-files', '-z', 'local/data'], cwd=REPO, capture_output=True,
                                 text=True, check=True).stdout.split('\0'))
    for path in sorted(LOCAL.rglob('*')):
        rel = path.relative_to(LOCAL)
        if not path.is_file() or rel.parts[0] in SKIP_DIRS or '__pycache__' in rel.parts:
            continue
        if rel.parts[0] == 'data' and 'local/' + rel.as_posix() not in tracked:
            continue
        if path.name.startswith(('_', 'tmp_', 'run_')) and path.suffix == '.py' and len(rel.parts) == 1:
            continue  # scripts auxiliares de sesión, no forman parte de la app
        if path.suffix not in {'.py', '.js', '.css', '.html', '.sql', '.json', '.svg'}:
            continue
        h.update(str(rel).encode())
        h.update(path.read_bytes())
    return h.hexdigest()[:16]


def module_fingerprint(app_fp: str, module: str) -> str:
    test_file = TESTS / f'{module}.py'
    data = test_file.read_bytes() if test_file.exists() else b''
    return hashlib.sha256(app_fp.encode() + data).hexdigest()[:16]


def discover() -> list[str]:
    return sorted(p.stem for p in TESTS.glob('test_*.py'))


def run_module(module: str, timeout: int) -> dict:
    env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(LOCAL), str(TESTS))), PYTHONDONTWRITEBYTECODE='1')
    started = time.perf_counter()
    cmd = [sys.executable, '-m', 'unittest', '-q', f'{module}']
    try:
        proc = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                              text=True, timeout=timeout)
        out = (proc.stdout or '') + (proc.stderr or '')
        code = proc.returncode
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        out = ((exc.stdout or b'').decode(errors='replace') if isinstance(exc.stdout, bytes) else (exc.stdout or '')) + \
              ((exc.stderr or b'').decode(errors='replace') if isinstance(exc.stderr, bytes) else (exc.stderr or ''))
        code = -1
        timed_out = True
    seconds = round(time.perf_counter() - started, 2)
    ran = failures = errors = skipped = 0
    for line in out.splitlines():
        line = line.strip()
        if line.startswith('Ran ') and ' test' in line:
            try:
                ran = int(line.split()[1])
            except ValueError:
                pass
        if line.startswith(('OK', 'FAILED')) and '(' in line:
            inner = line[line.index('(') + 1:line.rindex(')')]
            for part in inner.split(','):
                key, _, val = part.strip().partition('=')
                if val.isdigit():
                    if key == 'failures':
                        failures = int(val)
                    elif key == 'errors':
                        errors = int(val)
                    elif key == 'skipped':
                        skipped = int(val)
    ok = code == 0 and not timed_out
    return {
        'module': module, 'ok': ok, 'returncode': code, 'timed_out': timed_out,
        'ran': ran, 'failures': failures, 'errors': errors, 'skipped': skipped,
        'seconds': seconds,
        'finished_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'tail': '' if ok else out[-4000:],
    }


def cmd_run(args: argparse.Namespace) -> int:
    out_dir = OUT_ROOT / args.label / 'modules'
    out_dir.mkdir(parents=True, exist_ok=True)
    app_fp = code_fingerprint()
    modules = args.only.split(',') if args.only else discover()
    pending = []
    for m in modules:
        fp = module_fingerprint(app_fp, m)
        cp = out_dir / f'{m}.json'
        if cp.exists() and not args.force:
            try:
                prev = json.loads(cp.read_text(encoding='utf-8'))
                if prev.get('fingerprint') == fp and prev.get('ok'):
                    continue  # ya validado sobre esta misma huella
            except (OSError, ValueError):
                pass
        pending.append((m, fp))
    print(f'huella app={app_fp} · módulos={len(modules)} · pendientes={len(pending)}', flush=True)
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = {pool.submit(run_module, m, args.timeout): (m, fp) for m, fp in pending}
        for fut in as_completed(futures):
            m, fp = futures[fut]
            res = fut.result()
            if code_fingerprint() != app_fp:  # el código cambió durante la ejecución: el resultado no es evidencia
                res['ok'] = False
                res['tail'] = 'INVÁLIDO: el código cambió durante la ejecución.\n' + res['tail']
            res['fingerprint'] = fp
            res['app_fingerprint'] = app_fp
            (out_dir / f'{m}.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
            mark = 'OK ' if res['ok'] else ('TMO' if res['timed_out'] else 'ERR')
            print(f'[{mark}] {m} ran={res["ran"]} f={res["failures"]} e={res["errors"]} {res["seconds"]}s', flush=True)
    return cmd_summary(args)


def cmd_summary(args: argparse.Namespace) -> int:
    out_dir = OUT_ROOT / args.label / 'modules'
    app_fp = code_fingerprint()
    rows = []
    for m in discover():
        cp = out_dir / f'{m}.json'
        if not cp.exists():
            rows.append({'module': m, 'state': 'pendiente'})
            continue
        r = json.loads(cp.read_text(encoding='utf-8'))
        current = r.get('fingerprint') == module_fingerprint(app_fp, m)
        r['state'] = ('ok' if r['ok'] else 'fallo') + ('' if current else ' (huella antigua)')
        rows.append(r)
    total = {k: sum(r.get(k, 0) for r in rows) for k in ('ran', 'failures', 'errors', 'skipped')}
    summary = {
        'label': args.label, 'app_fingerprint': app_fp,
        'generated_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'modules': len(rows),
        'modules_ok_current': sum(1 for r in rows if r['state'] == 'ok'),
        'modules_failed': [r['module'] for r in rows if r['state'].startswith('fallo')],
        'modules_pending': [r['module'] for r in rows if r['state'] == 'pendiente'],
        'modules_stale': [r['module'] for r in rows if 'huella antigua' in r['state']],
        **total,
    }
    (OUT_ROOT / args.label).mkdir(parents=True, exist_ok=True)
    (OUT_ROOT / args.label / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0 if not summary['modules_failed'] and not summary['modules_pending'] and not summary['modules_stale'] else 1


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('--label', default='v1.8.0')
    r.add_argument('--jobs', type=int, default=2)
    r.add_argument('--timeout', type=int, default=900)
    r.add_argument('--only', default='')
    r.add_argument('--force', action='store_true')
    s = sub.add_parser('summary')
    s.add_argument('--label', default='v1.8.0')
    a = p.parse_args()
    return cmd_run(a) if a.cmd == 'run' else cmd_summary(a)


if __name__ == '__main__':
    raise SystemExit(main())
