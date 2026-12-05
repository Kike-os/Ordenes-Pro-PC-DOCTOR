"""ADI Privacy Guard 2.0 — Data Protection & Confidentiality (PC-DOCTOR S.A.).

Módulo centralizado de protección de información personal y confidencial.
- Políticas versionadas PCD-POL-ST-001 (inmutables una vez publicadas).
- Autorizaciones granulares por orden (desactivadas por defecto).
- Indicadores de estado reales (sin estados ficticios).
- Auditoría de privacidad sin contraseñas ni contenido sensible.
- Derechos ARCO+/portabilidad, incidentes, retención y bóveda de credenciales temporales.
- Minimización para IA y exclusión de secretos en documentos públicos.
- 2.0: historial de autorizaciones, alertas de seguridad y enlaces seguros de consentimiento
  (migración 137, tablas opcionales: si faltan, 1.0 sigue funcionando).

No declara certificaciones de cumplimiento inexistentes. Conserva aceptaciones históricas.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POLICY_PATH = ROOT / 'data' / 'pcd-pol-st-001.json'
POLICY_CODE = 'PCD-POL-ST-001'
MODULE = 'ADI Privacy Guard 2.0'
DOC_VERSION = '1.1'

# Alcances independientes; todos inician desactivados / pendientes.
SCOPES = (
    ('os_access', 'Acceso técnico al sistema operativo',
     'Ingreso al sistema operativo para el servicio descrito.'),
    ('backup', 'Respaldo de información',
     'Copia de seguridad de datos específicos necesarios para el servicio.'),
    ('file_recovery', 'Recuperación de archivos',
     'Recuperación de archivos concretos autorizados por el cliente.'),
    ('migration', 'Migración de información',
     'Traslado de información entre medios o equipos autorizados.'),
    ('clone', 'Clonación de almacenamiento',
     'Clonado del medio de almacenamiento para diagnóstico o transferencia autorizada.'),
    ('format_reinstall', 'Formateo y reinstalación',
     'Formateo del medio y reinstalación del sistema cuando el servicio lo requiera.'),
    ('authorized_deletion', 'Eliminación de información autorizada',
     'Borrado de información expresamente autorizada por el cliente.'),
)
SCOPE_KEYS = tuple(k for k, _, _ in SCOPES)
SCOPE_LABELS = {k: label for k, label, _ in SCOPES}

# Mapeo desde autorizaciones históricas del enlace del cliente / recepción técnica.
LEGACY_MAP = {
    'operating_system': ('os_access',),
    'files': ('backup', 'file_recovery'),
    'data_operations': ('format_reinstall', 'authorized_deletion'),
    'service': (),
}

STATUS_LABELS = {
    'pending': 'Autorización pendiente',
    'authorized': 'Autorizado',
    'denied': 'No autorizado',
    'revoked': 'Revocado',
    'not_required': 'No requerido',
}

# Indicadores visuales reales (sección 6 del encargo).
INDICATORS = {
    'green': {'code': 'green', 'label': 'Autorizaciones registradas y controles verificados', 'tone': 'ok'},
    'blue': {'code': 'blue', 'label': 'Acceso técnico específicamente autorizado', 'tone': 'info'},
    'yellow': {'code': 'yellow', 'label': 'Autorización pendiente', 'tone': 'warn'},
    'red': {'code': 'red', 'label': 'Acceso no autorizado o incidencia detectada', 'tone': 'danger'},
    'gray': {'code': 'gray', 'label': 'Acceso a información personal no requerido', 'tone': 'muted'},
}

RIGHTS = {
    'access': 'Acceso a datos personales',
    'rectification': 'Rectificación',
    'update': 'Actualización',
    'erasure': 'Eliminación',
    'opposition': 'Oposición',
    'portability': 'Portabilidad',
    'suspension': 'Suspensión del tratamiento',
    'consent_revocation': 'Revocación del consentimiento',
}
RIGHT_STATUSES = {
    'received': 'Recibida',
    'in_review': 'En revisión',
    'in_progress': 'En trámite',
    'answered': 'Respondida',
    'closed': 'Cerrada',
    'rejected': 'Rechazada',
}

INCIDENT_CATEGORIES = {
    'unauthorized_access': 'Acceso indebido',
    'data_loss': 'Pérdida de información',
    'unauthorized_disclosure': 'Divulgación no autorizada',
    'data_leak': 'Filtración de datos',
    'credential_exposure': 'Exposición de credenciales',
    'security_breach': 'Vulneración de seguridad',
    'other': 'Otra incidencia',
}
INCIDENT_SEVERITY = {
    'low': 'Baja', 'medium': 'Media', 'high': 'Alta', 'critical': 'Crítica',
}
INCIDENT_STATUS = {
    'open': 'Abierta', 'contained': 'Contenida', 'mitigated': 'Mitigada', 'closed': 'Cerrada',
}

# Categorías de información privada protegida (referencia operativa; no se registran contenidos).
PROTECTED_CATEGORIES = (
    'Fotografías y videos personales',
    'Conversaciones privadas',
    'Correos electrónicos',
    'Información bancaria y financiera',
    'Documentos personales',
    'Información médica',
    'Credenciales y contraseñas',
    'Información empresarial confidencial',
    'Datos biométricos',
    'Información familiar e íntima',
    'Datos sensibles y confidenciales',
)

SENSITIVE_PATTERNS = (
    re.compile(r'(?i)\b(password|contraseñ[ao]s?|clave\s*(de\s*)?(acceso|wifi|router|bios|usuario)?|pin|token|secret|api[_-]?key)\b\s*[:=]\s*\S+'),
    re.compile(r'(?i)\b(cvv|cvc|pan|tarjeta)\b\s*[:=]?\s*\d{3,}'),
    re.compile(r'\b(?:\d[ -]*?){13,19}\b'),  # posibles PAN
    re.compile(r'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b'),
)

CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
DEFAULT_RETENTION = (
    ('order_admin', 'Registros administrativos de órdenes', 2555, 'orders', 1,
     'Conservación administrativa y de garantía; no se borra automáticamente.'),
    ('client_temp_copies', 'Copias técnicas temporales del cliente', 30, 'technical_copies', 0,
     'Copias de trabajo del taller. Solo se declaran eliminadas con evidencia verificable.'),
    ('credential_vault', 'Credenciales temporales cifradas', 7, 'privacy_credential_vault', 0,
     'Se eliminan al caducar o al dejar de ser necesarias.'),
    ('privacy_audit', 'Eventos de auditoría de privacidad', 2555, 'privacy_audit_events', 1,
     'Historial de auditoría protegido contra alteraciones no autorizadas.'),
)


class PrivacyError(ValueError):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.status = status
        self.fields = fields or {}


def stamp(now):
    return now.isoformat(timespec='seconds')


def as_user(user):
    """Normaliza el actor a dict: la sesión de app.py entrega sqlite3.Row sin .get()."""
    if user is None:
        return {}
    if isinstance(user, dict):
        return user
    try:
        return dict(user)
    except Exception:
        return {}


def clean(value, limit=2000, multiline=False):
    text = CONTROL.sub('', str(value or '')).replace('\r\n', '\n').replace('\r', '\n')
    text = text if multiline else re.sub(r'\s+', ' ', text).strip()
    if multiline:
        text = text.strip()
    return text[:limit]


def digest(value):
    return hashlib.sha256(str(value).encode('utf-8')).hexdigest()


def ip_hash(value):
    raw = (value or '').strip()
    if not raw:
        return ''
    salt = os.environ.get('PRIVACY_IP_SALT') or os.environ.get('APP_URL') or 'ordenes-pro'
    return hashlib.sha256((salt + '|' + raw).encode()).hexdigest()


@lru_cache(maxsize=1)
def load_policy_file():
    data = json.loads(POLICY_PATH.read_text(encoding='utf-8'))
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    data = dict(data)
    data['content_hash'] = hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    return data


def ensure_policy(c, user_id=None, now=None):
    """Publica la versión del archivo si aún no está en la base. No reescribe versiones previas."""
    policy = load_policy_file()
    existing = c.execute(
        'SELECT id FROM privacy_policy_versions WHERE code=? AND version=?',
        (policy['code'], policy['version']),
    ).fetchone()
    if existing:
        return dict(existing) if hasattr(existing, 'keys') else {'id': existing[0]}
    when = stamp(now or datetime.now())
    pid = secrets.token_hex(16)
    c.execute(
        'INSERT INTO privacy_policy_versions(id,code,version,effective_date,title,content_json,content_hash,published_at,published_by) '
        'VALUES (?,?,?,?,?,?,?,?,?)',
        (pid, policy['code'], policy['version'], policy['effective_date'], policy['title'],
         json.dumps(policy, ensure_ascii=False), policy['content_hash'], when, user_id),
    )
    return {'id': pid, 'version': policy['version'], 'content_hash': policy['content_hash']}


def current_policy(c, now=None):
    ensure_policy(c, now=now)
    row = c.execute(
        'SELECT * FROM privacy_policy_versions WHERE code=? ORDER BY effective_date DESC, published_at DESC LIMIT 1',
        (POLICY_CODE,),
    ).fetchone()
    if not row:
        return None
    data = dict(row)
    data['document'] = json.loads(data['content_json'])
    return data


def policy_public(c, now=None):
    row = current_policy(c, now=now)
    if not row:
        return None
    doc = row['document']
    return {
        'code': row['code'],
        'version': row['version'],
        'effective_date': row['effective_date'],
        'title': row['title'],
        'content_hash': row['content_hash'],
        'module': MODULE,
        'legal_basis': doc.get('legal_basis', []),
        'disclaimer': doc.get('disclaimer', ''),
        'sections': doc.get('sections', []),
        'authorization_scopes': [
            {'key': k, 'label': label, 'purpose': purpose} for k, label, purpose in SCOPES
        ],
        'protected_categories': list(PROTECTED_CATEGORIES),
        'indicators': INDICATORS,
    }


def ensure_retention_defaults(c, now):
    when = stamp(now)
    for key, label, days, applies, hold, notes in DEFAULT_RETENTION:
        if c.execute('SELECT 1 FROM privacy_retention_policies WHERE key=?', (key,)).fetchone():
            continue
        c.execute(
            'INSERT INTO privacy_retention_policies(key,label,days,applies_to,legal_hold,notes,updated_at,updated_by) '
            'VALUES (?,?,?,?,?,?,?,?)',
            (key, label, days, applies, hold, notes, when, None),
        )


def log_event(c, event_type, *, order_id=None, client_id=None, actor_id=None, detail='', ip='', now=None):
    """Registra un evento de privacidad. Nunca guarda contraseñas ni contenido sensible."""
    detail = clean(detail, 500)
    # Defensa en profundidad: si alguien intenta meter secretos en el detalle, se enmascaran.
    detail = minimize_text(detail)
    c.execute(
        'INSERT INTO privacy_audit_events(order_id,client_id,actor_id,event_type,detail,ip_hash,created_at) '
        'VALUES (?,?,?,?,?,?,?)',
        (order_id, client_id, actor_id, clean(event_type, 80), detail, ip_hash(ip), stamp(now or datetime.now())),
    )


def minimize_text(text, keep_emails=False):
    """Enmascara patrones sensibles antes de logs, IA o exportaciones."""
    out = str(text or '')
    for pattern in SENSITIVE_PATTERNS:
        if keep_emails and 'email' in pattern.pattern.lower() or '@' in pattern.pattern:
            if keep_emails and '@' in pattern.pattern:
                continue
        out = pattern.sub('[dato protegido]', out)
    # Correos: enmascarar salvo keep_emails
    if not keep_emails:
        out = re.sub(
            r'(?i)\b([A-Z0-9._%+-]{1,3})[A-Z0-9._%+-]*@([A-Z0-9.-]+\.[A-Z]{2,})\b',
            r'\1***@\2',
            out,
        )
    return out


def minimize_payload(data):
    """Copia superficial segura para proveedores de IA: sin claves ni identificadores completos."""
    if data is None:
        return None
    if isinstance(data, str):
        return minimize_text(data)
    if isinstance(data, (int, float, bool)):
        return data
    if isinstance(data, list):
        return [minimize_payload(item) for item in data[:50]]
    if isinstance(data, dict):
        blocked = {
            'password', 'password_hash', 'clave', 'pin', 'token', 'secret', 'api_key',
            'identification', 'email', 'phone', 'whatsapp', 'address', 'ciphertext',
            'access_key', 'serial', 'card', 'cvv', 'cvc',
        }
        out = {}
        for key, value in data.items():
            lk = str(key).lower()
            if lk in blocked or any(part in lk for part in ('password', 'secret', 'token', 'clave', 'credential')):
                out[key] = '[omitido]'
                continue
            if lk in ('name', 'client', 'customer_name') and isinstance(value, str) and value.strip():
                parts = value.strip().split()
                out[key] = (parts[0][:1] + '***') if parts else '[omitido]'
                continue
            if lk.endswith('_id') and isinstance(value, (int, str)):
                out[key] = 'id:' + digest(str(value))[:8]
                continue
            out[key] = minimize_payload(value)
        return out
    return '[omitido]'


def _rows_for_order(c, order_id):
    return [dict(r) for r in c.execute(
        'SELECT * FROM order_privacy_authorizations WHERE order_id=? ORDER BY id',
        (order_id,),
    ).fetchall()]


def _effective_rows(c, order_id):
    rows = {row['scope_key']: row for row in _rows_for_order(c, order_id)}
    recorded = c.execute(
        "SELECT id, decision, permissions, recorded_at FROM order_access_consents "
        "WHERE order_id=? AND action='technical' ORDER BY id DESC LIMIT 1",
        (order_id,),
    ).fetchone()
    if not recorded or recorded['decision'] != 'authorized':
        return rows
    permissions = json.loads(recorded['permissions'])
    for scope, permission in {'os_access': 'operating_system', 'backup': 'backup'}.items():
        row = rows.get(scope, {})
        if permissions.get(permission) is not True or row.get('status', 'pending') != 'pending' or row.get('evidence') or row.get('evidence_hash'):
            continue
        rows[scope] = {
            **row, 'scope_key': scope, 'status': 'authorized',
            'source': 'staff_intake', 'granted_at': recorded['recorded_at'],
            'purpose': '', 'policy_version': '', 'access_consent_id': recorded['id'],
        }
    return rows


def bootstrap_order(c, order, user=None, now=None, source='system'):
    """Crea filas pendientes para cada alcance si la orden aún no las tiene. No autoriza nada."""
    user = as_user(user)
    if not isinstance(order, dict):
        order = dict(order)
    ensure_policy(c, user_id=user.get('id'), now=now)
    ensure_retention_defaults(c, now or datetime.now())
    policy = current_policy(c, now=now)
    existing = {r['scope_key'] for r in _rows_for_order(c, order['id'])}
    when = stamp(now or datetime.now())
    created = []
    for key, label, purpose in SCOPES:
        if key in existing:
            continue
        c.execute(
            'INSERT INTO order_privacy_authorizations('
            'order_id,client_id,scope_key,status,purpose,policy_version,policy_hash,'
            'technician_id,source,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
            (
                order['id'], order.get('client_id'), key, 'pending', purpose,
                policy['version'] if policy else DOC_VERSION,
                policy['content_hash'] if policy else '',
                user.get('id'), source, when, when,
            ),
        )
        created.append(key)
    if created:
        log_event(
            c, 'authorizations_initialized',
            order_id=order['id'], client_id=order.get('client_id'),
            actor_id=user.get('id'),
            detail='Alcances pendientes: ' + ', '.join(created),
            now=now,
        )
    return created


def sync_from_legacy(c, order, decisions, *, user=None, now=None, source='client_link'):
    """Traduce decisiones firmadas del flujo histórico a alcances granulares sin borrar historial."""
    if not decisions:
        return []
    user = as_user(user)
    if not isinstance(order, dict):
        order = dict(order)
    bootstrap_order(c, order, user=user, now=now, source=source)
    when = stamp(now or datetime.now())
    policy = current_policy(c, now=now)
    changed = []
    for legacy_key, value in decisions.items():
        targets = LEGACY_MAP.get(legacy_key, ())
        if not targets or value not in ('authorized', 'denied'):
            continue
        for scope in targets:
            row = c.execute(
                'SELECT * FROM order_privacy_authorizations WHERE order_id=? AND scope_key=? '
                'ORDER BY id DESC LIMIT 1',
                (order['id'], scope),
            ).fetchone()
            if not row:
                continue
            row = dict(row)
            if row['status'] in ('authorized', 'denied', 'revoked') and row.get('source') == 'client_link':
                # No sobrescribe una decisión expresa previa del mismo canal.
                continue
            evidence = {
                'legacy_key': legacy_key,
                'decision': value,
                'synced_at': when,
                'source': source,
                'policy_version': policy['version'] if policy else DOC_VERSION,
            }
            blob = json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
            c.execute(
                'UPDATE order_privacy_authorizations SET status=?, evidence=?, evidence_hash=?, '
                'policy_version=?, policy_hash=?, granted_at=?, granted_by=?, updated_at=?, source=? '
                'WHERE id=?',
                (
                    value, blob, digest(blob),
                    policy['version'] if policy else DOC_VERSION,
                    policy['content_hash'] if policy else '',
                    when if value == 'authorized' else '',
                    user.get('id'), when, source, row['id'],
                ),
            )
            changed.append(scope)
            record_history(
                c, order['id'], row['id'], scope, row['status'], value,
                source=source, actor=user, purpose=row.get('purpose') or '',
                evidence_hash=digest(blob), policy_version=evidence['policy_version'],
                detail='Firma del cliente: ' + legacy_key, now=now,
            )
            log_event(
                c, 'authorization_' + value,
                order_id=order['id'], client_id=order.get('client_id'),
                actor_id=user.get('id'),
                detail=SCOPE_LABELS.get(scope, scope) + ' ← ' + legacy_key,
                now=now,
            )
    return changed


def set_authorization(c, order, scope_key, status, *, user, purpose='', notes='', now=None, source='staff', ip=''):
    user = as_user(user)
    if not isinstance(order, dict):
        order = dict(order)
    if scope_key not in SCOPE_KEYS:
        raise PrivacyError('Alcance de autorización no reconocido.')
    if status not in ('pending', 'authorized', 'denied', 'revoked', 'not_required'):
        raise PrivacyError('Estado de autorización inválido.')
    if not user or user.get('role') not in ('administrador', 'tecnico'):
        raise PrivacyError('No tiene permiso para gestionar autorizaciones de privacidad.', status=403)
    bootstrap_order(c, order, user=user, now=now, source='system')
    when = stamp(now or datetime.now())
    policy = current_policy(c, now=now)
    row = c.execute(
        'SELECT * FROM order_privacy_authorizations WHERE order_id=? AND scope_key=? ORDER BY id DESC LIMIT 1',
        (order['id'], scope_key),
    ).fetchone()
    if not row:
        raise PrivacyError('No se pudo inicializar la autorización.')
    row = dict(row)
    purpose = clean(purpose or row.get('purpose') or SCOPE_LABELS.get(scope_key, ''), 500)
    notes = clean(notes, 500)
    if status == 'authorized' and len(purpose) < 12:
        raise PrivacyError('Indique la finalidad del acceso autorizado (mínimo 12 caracteres).', fields={'purpose': 'finalidad'})
    evidence = {
        'scope': scope_key,
        'status': status,
        'purpose': purpose,
        'notes': notes,
        'actor': user.get('id'),
        'actor_role': user.get('role'),
        'at': when,
        'source': source,
        'policy_code': POLICY_CODE,
        'policy_version': policy['version'] if policy else DOC_VERSION,
        'previous_status': row['status'],
    }
    blob = json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    granted_at = when if status == 'authorized' else row.get('granted_at') or ''
    revoked_at = when if status == 'revoked' else (row.get('revoked_at') or '')
    c.execute(
        'UPDATE order_privacy_authorizations SET status=?, purpose=?, notes=?, evidence=?, evidence_hash=?, '
        'policy_version=?, policy_hash=?, granted_at=?, revoked_at=?, granted_by=?, revoked_by=?, '
        'technician_id=?, source=?, updated_at=? WHERE id=?',
        (
            status, purpose, notes, blob, digest(blob),
            policy['version'] if policy else DOC_VERSION,
            policy['content_hash'] if policy else '',
            granted_at, revoked_at,
            user['id'] if status == 'authorized' else row.get('granted_by'),
            user['id'] if status == 'revoked' else row.get('revoked_by'),
            user['id'], source, when, row['id'],
        ),
    )
    record_history(
        c, order['id'], row['id'], scope_key, row['status'], status,
        source=source, actor=user, purpose=purpose, evidence_hash=digest(blob),
        policy_version=evidence['policy_version'], detail=notes, now=now,
    )
    log_event(
        c, 'authorization_' + status,
        order_id=order['id'], client_id=order.get('client_id'), actor_id=user['id'],
        detail=SCOPE_LABELS.get(scope_key, scope_key), ip=ip, now=now,
    )
    return authorization_summary(c, order)


def indicator_for(rows, *, open_incidents=0, personal_access_needed=True):
    """Calcula el indicador visual a partir de estados reales registrados."""
    if open_incidents:
        return INDICATORS['red']
    if not personal_access_needed:
        return INDICATORS['gray']
    if not rows:
        return INDICATORS['yellow']
    statuses = {r['status'] for r in rows}
    authorized = [r for r in rows if r['status'] == 'authorized']
    if 'denied' in statuses and authorized:
        # Mezcla conflictiva: se prioriza la alerta.
        return INDICATORS['red']
    if statuses <= {'not_required'}:
        return INDICATORS['gray']
    if 'denied' in statuses and not authorized:
        return INDICATORS['red']
    if authorized:
        verified = all((r.get('evidence_hash') or '') for r in authorized)
        # Verde: sin pendientes ni revocaciones, con evidencia en cada autorización.
        if 'pending' not in statuses and 'revoked' not in statuses and verified:
            return INDICATORS['green']
        # Azul: hay acceso expresamente autorizado (p. ej. OS), aunque otros alcances sigan pendientes.
        return INDICATORS['blue']
    if 'revoked' in statuses:
        return INDICATORS['red']
    if 'pending' in statuses:
        return INDICATORS['yellow']
    return INDICATORS['yellow']


def authorization_summary(c, order):
    by_key = _effective_rows(c, order['id'])
    rows = list(by_key.values())
    open_incidents = c.execute(
        "SELECT COUNT(*) FROM privacy_incidents WHERE order_id=? AND status!='closed'",
        (order['id'],),
    ).fetchone()[0]
    # Si el perfil del equipo no requiere OS/files/risk, el acceso personal puede no ser necesario.
    profile = order.get('authorization_profile') or {}
    sections = profile.get('sections')
    personal_needed = True if sections is None else bool(set(sections or []) & {'os', 'files', 'risk'})
    indicator = indicator_for(rows, open_incidents=open_incidents, personal_access_needed=personal_needed)
    items = []
    for key, label, purpose in SCOPES:
        row = by_key.get(key)
        items.append({
            'key': key,
            'label': label,
            'default_purpose': purpose,
            'status': row['status'] if row else 'pending',
            'status_label': STATUS_LABELS.get(row['status'] if row else 'pending'),
            'purpose': (row or {}).get('purpose') or purpose,
            'notes': (row or {}).get('notes') or '',
            'granted_at': (row or {}).get('granted_at') or '',
            'revoked_at': (row or {}).get('revoked_at') or '',
            'evidence_hash': (row or {}).get('evidence_hash') or '',
            'policy_version': (row or {}).get('policy_version') or '',
            'source': (row or {}).get('source') or '',
            'access_consent_id': (row or {}).get('access_consent_id'),
            'updated_at': (row or {}).get('updated_at') or '',
        })
    return {
        'module': MODULE,
        'policy_code': POLICY_CODE,
        'policy_version': DOC_VERSION,
        'indicator': indicator,
        'open_incidents': open_incidents,
        'personal_access_needed': personal_needed,
        'items': items,
        'protected_categories': list(PROTECTED_CATEGORIES),
    }


def attach(c, order, user=None, now=None):
    """Adjunta el resumen de privacidad a la orden (API de detalle)."""
    try:
        bootstrap_order(c, order, user=user, now=now)
        order['privacy_guard'] = authorization_summary(c, order)
        policy = current_policy(c, now=now)
        order['privacy_policy'] = {
            'code': POLICY_CODE,
            'version': policy['version'] if policy else DOC_VERSION,
            'title': policy['title'] if policy else '',
            'content_hash': policy['content_hash'] if policy else '',
            'effective_date': policy['effective_date'] if policy else '',
        } if policy or True else None
    except Exception:
        # Nunca tumbar el detalle de la orden por un fallo de privacidad.
        order['privacy_guard'] = {
            'module': MODULE,
            'indicator': INDICATORS['yellow'],
            'items': [],
            'error': 'resumen_no_disponible',
        }
    return order


def list_audit(c, *, order_id=None, limit=100):
    limit = max(1, min(int(limit or 100), 500))
    if order_id:
        rows = c.execute(
            'SELECT e.*, u.name actor_name FROM privacy_audit_events e '
            'LEFT JOIN users u ON u.id=e.actor_id WHERE e.order_id=? ORDER BY e.id DESC LIMIT ?',
            (order_id, limit),
        ).fetchall()
    else:
        rows = c.execute(
            'SELECT e.*, u.name actor_name FROM privacy_audit_events e '
            'LEFT JOIN users u ON u.id=e.actor_id ORDER BY e.id DESC LIMIT ?',
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def create_rights_request(c, data, user, now):
    user = as_user(user)
    if not user or user.get('role') != 'administrador':
        raise PrivacyError('Solo administración gestiona solicitudes de derechos.', status=403)
    rtype = data.get('request_type')
    if rtype not in RIGHTS:
        raise PrivacyError('Tipo de solicitud no válido.')
    when = stamp(now)
    year = now.year
    seq = c.execute(
        "SELECT COUNT(*)+1 FROM privacy_rights_requests WHERE code LIKE ?",
        (f'ARCO-{year}-%',),
    ).fetchone()[0]
    code = f'ARCO-{year}-{seq:04d}'
    due = (now + timedelta(days=15)).date().isoformat()
    c.execute(
        'INSERT INTO privacy_rights_requests('
        'code,client_id,order_id,request_type,status,requester_name,requester_email,'
        'requester_id_masked,description,due_at,assigned_to,created_at,updated_at) '
        'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (
            code,
            data.get('client_id') or None,
            data.get('order_id') or None,
            rtype, 'received',
            clean(data.get('requester_name'), 120),
            clean(data.get('requester_email'), 120),
            clean(data.get('requester_id_masked'), 40),
            clean(data.get('description'), 2000, multiline=True),
            due, user['id'], when, when,
        ),
    )
    rid = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    log_event(
        c, 'rights_request_created', order_id=data.get('order_id'), client_id=data.get('client_id'),
        actor_id=user['id'], detail=code + ' · ' + RIGHTS[rtype], now=now,
    )
    return get_rights_request(c, rid)


def update_rights_request(c, request_id, data, user, now):
    user = as_user(user)
    if not user or user.get('role') != 'administrador':
        raise PrivacyError('Solo administración gestiona solicitudes de derechos.', status=403)
    row = c.execute('SELECT * FROM privacy_rights_requests WHERE id=?', (request_id,)).fetchone()
    if not row:
        raise PrivacyError('Solicitud no encontrada.', status=404)
    row = dict(row)
    status = data.get('status') or row['status']
    if status not in RIGHT_STATUSES:
        raise PrivacyError('Estado de solicitud inválido.')
    when = stamp(now)
    closed = when if status in ('closed', 'rejected', 'answered') and not row.get('closed_at') else row.get('closed_at') or ''
    c.execute(
        'UPDATE privacy_rights_requests SET status=?, response=?, assigned_to=?, updated_at=?, closed_at=? WHERE id=?',
        (
            status,
            clean(data.get('response', row.get('response')), 4000, multiline=True),
            data.get('assigned_to') or row.get('assigned_to') or user['id'],
            when, closed, request_id,
        ),
    )
    log_event(
        c, 'rights_request_updated', order_id=row.get('order_id'), client_id=row.get('client_id'),
        actor_id=user['id'], detail=row['code'] + ' → ' + status, now=now,
    )
    return get_rights_request(c, request_id)


def get_rights_request(c, request_id):
    row = c.execute('SELECT * FROM privacy_rights_requests WHERE id=?', (request_id,)).fetchone()
    if not row:
        return None
    data = dict(row)
    data['type_label'] = RIGHTS.get(data['request_type'], data['request_type'])
    data['status_label'] = RIGHT_STATUSES.get(data['status'], data['status'])
    return data


def list_rights_requests(c, limit=100):
    rows = c.execute(
        'SELECT * FROM privacy_rights_requests ORDER BY id DESC LIMIT ?',
        (max(1, min(int(limit or 100), 500)),),
    ).fetchall()
    out = []
    for row in rows:
        data = dict(row)
        data['type_label'] = RIGHTS.get(data['request_type'], data['request_type'])
        data['status_label'] = RIGHT_STATUSES.get(data['status'], data['status'])
        out.append(data)
    return out


def create_incident(c, data, user, now):
    user = as_user(user)
    if not user or user.get('role') not in ('administrador', 'tecnico'):
        raise PrivacyError('No tiene permiso para registrar incidencias.', status=403)
    category = data.get('category')
    if category not in INCIDENT_CATEGORIES:
        raise PrivacyError('Categoría de incidencia no válida.')
    severity = data.get('severity') or 'medium'
    if severity not in INCIDENT_SEVERITY:
        raise PrivacyError('Severidad no válida.')
    title = clean(data.get('title'), 160)
    if len(title) < 8:
        raise PrivacyError('Indique un título descriptivo de la incidencia.')
    when = stamp(now)
    year = now.year
    seq = c.execute(
        "SELECT COUNT(*)+1 FROM privacy_incidents WHERE code LIKE ?",
        (f'INC-{year}-%',),
    ).fetchone()[0]
    code = f'INC-{year}-{seq:04d}'
    c.execute(
        'INSERT INTO privacy_incidents('
        'code,severity,status,category,title,description,order_id,client_id,'
        'reported_by,assigned_to,detected_at,created_at,updated_at) '
        'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (
            code, severity, 'open', category, title,
            clean(data.get('description'), 4000, multiline=True),
            data.get('order_id') or None, data.get('client_id') or None,
            user['id'], user['id'],
            clean(data.get('detected_at') or when, 40), when, when,
        ),
    )
    iid = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    log_event(
        c, 'incident_opened', order_id=data.get('order_id'), client_id=data.get('client_id'),
        actor_id=user['id'], detail=code + ' · ' + severity, now=now,
    )
    if severity in ('high', 'critical'):
        raise_alert(
            c, 'incident_' + severity, severity, 'Incidencia de privacidad ' + code,
            detail=INCIDENT_CATEGORIES[category] + ' · ' + title,
            order_id=data.get('order_id'), client_id=data.get('client_id'),
            meta={'incident': code}, now=now,
        )
    return get_incident(c, iid)


def update_incident(c, incident_id, data, user, now):
    user = as_user(user)
    if not user or user.get('role') not in ('administrador', 'tecnico'):
        raise PrivacyError('No tiene permiso para actualizar incidencias.', status=403)
    row = c.execute('SELECT * FROM privacy_incidents WHERE id=?', (incident_id,)).fetchone()
    if not row:
        raise PrivacyError('Incidencia no encontrada.', status=404)
    row = dict(row)
    if user['role'] != 'administrador' and row.get('reported_by') not in (None, user['id']) and row.get('assigned_to') not in (None, user['id']):
        raise PrivacyError('Solo puede actualizar incidencias asignadas o reportadas por usted.', status=403)
    status = data.get('status') or row['status']
    if status not in INCIDENT_STATUS:
        raise PrivacyError('Estado de incidencia inválido.')
    severity = data.get('severity') or row['severity']
    if severity not in INCIDENT_SEVERITY:
        raise PrivacyError('Severidad no válida.')
    when = stamp(now)
    closed = when if status == 'closed' and not row.get('closed_at') else row.get('closed_at') or ''
    c.execute(
        'UPDATE privacy_incidents SET status=?, severity=?, containment=?, evaluation=?, mitigation=?, '
        'legal_notice=?, description=?, assigned_to=?, updated_at=?, closed_at=? WHERE id=?',
        (
            status, severity,
            clean(data.get('containment', row.get('containment')), 4000, multiline=True),
            clean(data.get('evaluation', row.get('evaluation')), 4000, multiline=True),
            clean(data.get('mitigation', row.get('mitigation')), 4000, multiline=True),
            clean(data.get('legal_notice', row.get('legal_notice')), 2000, multiline=True),
            clean(data.get('description', row.get('description')), 4000, multiline=True),
            data.get('assigned_to') or row.get('assigned_to') or user['id'],
            when, closed, incident_id,
        ),
    )
    log_event(
        c, 'incident_updated', order_id=row.get('order_id'), client_id=row.get('client_id'),
        actor_id=user['id'], detail=row['code'] + ' → ' + status, now=now,
    )
    return get_incident(c, incident_id)


def get_incident(c, incident_id):
    row = c.execute('SELECT * FROM privacy_incidents WHERE id=?', (incident_id,)).fetchone()
    if not row:
        return None
    data = dict(row)
    data['category_label'] = INCIDENT_CATEGORIES.get(data['category'], data['category'])
    data['severity_label'] = INCIDENT_SEVERITY.get(data['severity'], data['severity'])
    data['status_label'] = INCIDENT_STATUS.get(data['status'], data['status'])
    return data


def list_incidents(c, limit=100):
    rows = c.execute(
        'SELECT * FROM privacy_incidents ORDER BY id DESC LIMIT ?',
        (max(1, min(int(limit or 100), 500)),),
    ).fetchall()
    out = []
    for row in rows:
        data = dict(row)
        data['category_label'] = INCIDENT_CATEGORIES.get(data['category'], data['category'])
        data['severity_label'] = INCIDENT_SEVERITY.get(data['severity'], data['severity'])
        data['status_label'] = INCIDENT_STATUS.get(data['status'], data['status'])
        out.append(data)
    return out


# --- Bóveda de credenciales temporales (AES-256-GCM) -------------------------------------------------

def _vault_key():
    """Clave de 32 bytes derivada de secretos del entorno. No se guarda la contraseña en claro."""
    material = (
        os.environ.get('PRIVACY_VAULT_KEY')
        or os.environ.get('BACKUP_ENCRYPTION_KEY')
        or os.environ.get('APP_URL')
        or 'ordenes-pro-dev-only'
    ).encode('utf-8')
    return hashlib.sha256(b'adi-privacy-guard-vault-v1|' + material).digest()


def store_credential(c, order, label, secret, user, now, ttl_hours=72):
    user = as_user(user)
    if not isinstance(order, dict):
        order = dict(order)
    if not user or user.get('role') not in ('administrador', 'tecnico'):
        raise PrivacyError('No tiene permiso para guardar credenciales temporales.', status=403)
    secret = str(secret or '')
    if not secret or len(secret) > 500:
        raise PrivacyError('La credencial temporal es obligatoria y admite hasta 500 caracteres.')
    label = clean(label or 'Acceso técnico temporal', 80)
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:
        raise PrivacyError('Cifrado no disponible en este servidor (falta cryptography).', status=503) from exc
    nonce = secrets.token_bytes(12)
    aes = AESGCM(_vault_key())
    token = aes.encrypt(nonce, secret.encode('utf-8'), str(order['id']).encode('utf-8'))
    when = stamp(now)
    expires = (now + timedelta(hours=max(1, min(int(ttl_hours or 72), 168)))).isoformat(timespec='seconds')
    c.execute(
        'INSERT INTO privacy_credential_vault('
        'order_id,label,ciphertext,nonce,key_id,status,created_by,created_at,expires_at) '
        'VALUES (?,?,?,?,?,?,?,?,?)',
        (
            order['id'], label,
            base64.b64encode(token).decode('ascii'),
            base64.b64encode(nonce).decode('ascii'),
            'local-v1', 'active', user['id'], when, expires,
        ),
    )
    vid = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    log_event(
        c, 'credential_stored', order_id=order['id'], client_id=order.get('client_id'),
        actor_id=user['id'], detail='Etiqueta: ' + label + ' · id:' + str(vid), now=now,
    )
    return credential_meta(c, vid)


def reveal_credential(c, vault_id, user, now):
    user = as_user(user)
    if not user or user.get('role') not in ('administrador', 'tecnico'):
        raise PrivacyError('No tiene permiso para ver credenciales temporales.', status=403)
    row = c.execute('SELECT * FROM privacy_credential_vault WHERE id=?', (vault_id,)).fetchone()
    if not row:
        raise PrivacyError('Credencial no encontrada.', status=404)
    row = dict(row)
    if row['status'] == 'deleted':
        raise PrivacyError('La credencial ya fue eliminada.')
    if row.get('expires_at') and datetime.fromisoformat(row['expires_at']) < now:
        c.execute(
            "UPDATE privacy_credential_vault SET status='expired' WHERE id=? AND status='active'",
            (vault_id,),
        )
        raise PrivacyError('La credencial temporal caducó.')
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:
        raise PrivacyError('Cifrado no disponible en este servidor (falta cryptography).', status=503) from exc
    aes = AESGCM(_vault_key())
    try:
        plain = aes.decrypt(
            base64.b64decode(row['nonce']),
            base64.b64decode(row['ciphertext']),
            str(row['order_id']).encode('utf-8'),
        ).decode('utf-8')
    except Exception as exc:
        raise PrivacyError('No se pudo descifrar la credencial.', status=500) from exc
    when = stamp(now)
    c.execute(
        "UPDATE privacy_credential_vault SET status='viewed', last_viewed_at=?, last_viewed_by=? WHERE id=?",
        (when, user['id'], vault_id),
    )
    log_event(
        c, 'credential_viewed', order_id=row['order_id'], actor_id=user['id'],
        detail='id:' + str(vault_id), now=now,
    )
    _check_repeated_views(c, row, now)
    # Solo se devuelve una vez por petición; no se registra el valor en logs.
    meta = credential_meta(c, vault_id)
    meta['secret'] = plain
    meta['masked'] = mask_secret(plain)
    return meta


def delete_credential(c, vault_id, user, now):
    user = as_user(user)
    if not user or user.get('role') not in ('administrador', 'tecnico'):
        raise PrivacyError('No tiene permiso para eliminar credenciales temporales.', status=403)
    row = c.execute('SELECT * FROM privacy_credential_vault WHERE id=?', (vault_id,)).fetchone()
    if not row:
        raise PrivacyError('Credencial no encontrada.', status=404)
    row = dict(row)
    when = stamp(now)
    # Sobrescribe el cifrado con datos aleatorios antes de marcar eliminado (evidencia de borrado lógico reforzado).
    junk = base64.b64encode(secrets.token_bytes(64)).decode('ascii')
    c.execute(
        "UPDATE privacy_credential_vault SET ciphertext=?, nonce=?, status='deleted', deleted_at=?, deleted_by=? WHERE id=?",
        (junk, base64.b64encode(secrets.token_bytes(12)).decode('ascii'), when, user['id'], vault_id),
    )
    evidence_blob = json.dumps({
        'vault_id': vault_id, 'order_id': row['order_id'], 'at': when, 'actor': user['id'], 'method': 'crypto_shred',
    }, sort_keys=True, separators=(',', ':'))
    c.execute(
        'INSERT INTO privacy_deletion_evidence(order_id,target_type,target_ref,method,evidence_hash,verified,actor_id,created_at,notes) '
        'VALUES (?,?,?,?,?,?,?,?,?)',
        (
            row['order_id'], 'credential_vault', str(vault_id), 'crypto_shred',
            digest(evidence_blob), 1, user['id'], when,
            'Credencial temporal eliminada con sobrescritura del cifrado.',
        ),
    )
    log_event(
        c, 'credential_deleted', order_id=row['order_id'], actor_id=user['id'],
        detail='id:' + str(vault_id), now=now,
    )
    return {'ok': True, 'id': vault_id, 'deleted': True}


def mask_secret(value):
    text = str(value or '')
    if len(text) <= 2:
        return '••'
    if len(text) <= 6:
        return text[:1] + '•' * (len(text) - 1)
    return text[:2] + '•' * (len(text) - 4) + text[-2:]


def credential_meta(c, vault_id):
    row = c.execute(
        'SELECT id,order_id,label,status,created_at,expires_at,last_viewed_at,deleted_at,key_id '
        'FROM privacy_credential_vault WHERE id=?',
        (vault_id,),
    ).fetchone()
    return dict(row) if row else None


def list_credentials(c, order_id):
    rows = c.execute(
        'SELECT id,order_id,label,status,created_at,expires_at,last_viewed_at,deleted_at '
        'FROM privacy_credential_vault WHERE order_id=? ORDER BY id DESC',
        (order_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def retention_policies(c, now=None):
    ensure_retention_defaults(c, now or datetime.now())
    return [dict(r) for r in c.execute('SELECT * FROM privacy_retention_policies ORDER BY id').fetchall()]


def dashboard(c, now=None):
    """Resumen administrativo del centro de privacidad."""
    ensure_policy(c, now=now)
    ensure_retention_defaults(c, now or datetime.now())
    policy = current_policy(c, now=now)
    pending = c.execute(
        "SELECT COUNT(*) FROM order_privacy_authorizations WHERE status='pending'",
    ).fetchone()[0]
    authorized = c.execute(
        "SELECT COUNT(*) FROM order_privacy_authorizations WHERE status='authorized'",
    ).fetchone()[0]
    open_incidents = c.execute(
        "SELECT COUNT(*) FROM privacy_incidents WHERE status!='closed'",
    ).fetchone()[0]
    open_rights = c.execute(
        "SELECT COUNT(*) FROM privacy_rights_requests WHERE status NOT IN ('closed','rejected','answered')",
    ).fetchone()[0]
    active_creds = c.execute(
        "SELECT COUNT(*) FROM privacy_credential_vault WHERE status IN ('active','viewed')",
    ).fetchone()[0]
    v2 = v2_dashboard(c, now or datetime.now())
    return {
        'module': MODULE,
        'v2': v2,
        'policy': {
            'code': POLICY_CODE,
            'version': policy['version'] if policy else DOC_VERSION,
            'effective_date': policy['effective_date'] if policy else '',
            'content_hash': policy['content_hash'] if policy else '',
            'title': policy['title'] if policy else '',
        },
        'counts': {
            'pending_authorizations': pending,
            'authorized_scopes': authorized,
            'open_incidents': open_incidents,
            'open_rights_requests': open_rights,
            'active_credentials': active_creds,
            'open_alerts': v2['open_alerts'],
            'active_consent_links': v2['active_links'],
        },
        'indicators': INDICATORS,
        'scopes': [{'key': k, 'label': l, 'purpose': p} for k, l, p in SCOPES],
        'rights': RIGHTS,
        'incident_categories': INCIDENT_CATEGORIES,
        'retention': retention_policies(c, now=now),
        'recent_events': list_audit(c, limit=20),
        'disclaimer': load_policy_file().get('disclaimer', ''),
    }


def assert_scope_allowed(c, order_id, scope_key):
    """True solo si existe autorización expresa vigente para el alcance."""
    row = _effective_rows(c, order_id).get(scope_key)
    return bool(row and row['status'] == 'authorized')


def exclude_secrets_from_public(document: dict):
    """Elimina campos que nunca deben viajar a PDF públicos, tickets o notificaciones."""
    if not isinstance(document, dict):
        return document
    blocked = {
        'password', 'secret', 'clave', 'pin', 'token', 'ciphertext', 'credential',
        'credentials', 'vault', 'access_password', 'wifi_password',
    }
    return {k: v for k, v in document.items() if str(k).lower() not in blocked and 'password' not in str(k).lower()}


# --- ADI Privacy Guard 2.0 (migración 137) ------------------------------------------------------------
# Historial de autorizaciones, alertas de seguridad y enlaces seguros de consentimiento.
# Las tablas son aditivas: si una instalación aún no aplicó la migración 137, 2.0 se omite sin romper 1.0.

CONSENT_TTL_HOURS = 72
CONSENT_MAX_HOURS = 168
CONSENT_MAX_FAILURES = 5
# El enlace por identificación (últimos 4 dígitos) no basta para autorizar operaciones irreversibles:
# esas solo se pueden rechazar o revocar aquí; autorizarlas exige la autorización con código (/autorizar) o el taller.
CONSENT_DESTRUCTIVE = ('format_reinstall', 'authorized_deletion')
CONSENT_METHOD = 'Enlace seguro de un solo uso y últimos cuatro dígitos de la identificación registrada'
HISTORY_SOURCES = ('staff', 'client_link', 'system', 'import', 'client_portal')
LINK_STATUS = {'active': 'Activo', 'used': 'Utilizado', 'expired': 'Caducado', 'revoked': 'Revocado'}
ALERT_SEVERITY = {'info': 'Informativa', 'low': 'Baja', 'medium': 'Media', 'high': 'Alta', 'critical': 'Crítica'}
ALERT_STATUS = {'open': 'Abierta', 'acknowledged': 'En revisión', 'resolved': 'Resuelta', 'dismissed': 'Descartada'}
ALERT_TYPES = {
    'consent_link_locked': 'Enlace de consentimiento bloqueado por intentos fallidos',
    'consent_revoked_by_client': 'El cliente revocó una autorización',
    'credential_repeated_view': 'Credencial temporal consultada repetidamente',
    'credential_expired_not_deleted': 'Credencial caducada sin eliminar',
    'incident_high': 'Incidencia de privacidad alta',
    'incident_critical': 'Incidencia de privacidad crítica',
    'manual': 'Alerta registrada por administración',
    'license_repeated_view': 'Credencial de licencia consultada repetidamente',
    'smart_link_invalid': 'Enlace de seguimiento con errores de validación',
    'smart_link_exposure': 'Posible exposición de datos en un enlace público',
}
REPEATED_VIEW_LIMIT = 3


def v2_ready(c, table='privacy_auth_history'):
    try:
        return bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone())
    except Exception:
        return False


def record_history(c, order_id, authorization_id, scope_key, previous, new, *, source='staff', actor=None,
                   purpose='', evidence_hash='', policy_version='', detail='', now=None):
    """Asienta cada cambio de estado; nunca reescribe filas previas. Sin contraseñas ni datos sensibles."""
    if previous == new and source == 'staff' and not detail:
        return None
    if not v2_ready(c):
        return None
    actor = as_user(actor)
    label = clean(actor.get('name') or actor.get('username') or '', 80) if actor else ''
    if not label:
        label = {'client_link': 'Cliente (enlace seguro)', 'system': 'Sistema'}.get(source, '')
    c.execute(
        'INSERT INTO privacy_auth_history(order_id,authorization_id,scope_key,previous_status,new_status,source,'
        'actor_id,actor_label,purpose,evidence_hash,policy_version,detail,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (order_id, authorization_id, scope_key, previous or '', new,
         source if source in HISTORY_SOURCES else 'system', actor.get('id') if actor else None, label,
         clean(purpose, 500), evidence_hash or '', policy_version or '', minimize_text(clean(detail, 500)),
         stamp(now or datetime.now())),
    )
    return c.execute('SELECT last_insert_rowid()').fetchone()[0]


def list_history(c, order_id, limit=200):
    if not v2_ready(c):
        return []
    rows = c.execute(
        'SELECT id,order_id,scope_key,previous_status,new_status,source,actor_label,purpose,evidence_hash,'
        'policy_version,detail,created_at FROM privacy_auth_history WHERE order_id=? ORDER BY id DESC LIMIT ?',
        (order_id, max(1, min(int(limit or 200), 500))),
    ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item['scope_label'] = 'Enlace de consentimiento' if item['scope_key'] == '*' else SCOPE_LABELS.get(item['scope_key'], item['scope_key'])
        labels = LINK_STATUS if item['scope_key'] == '*' else STATUS_LABELS
        item['previous_label'] = labels.get(item['previous_status'], item['previous_status'] or '—')
        item['new_label'] = labels.get(item['new_status'], item['new_status'])
        out.append(item)
    return out


# Alertas de seguridad ---------------------------------------------------------------------------------

def raise_alert(c, alert_type, severity, title, *, detail='', order_id=None, client_id=None, meta=None, now=None, once=False):
    """Abre una alerta; si ya hay una abierta del mismo tipo para la orden, no la duplica."""
    if not v2_ready(c, 'privacy_security_alerts'):
        return None
    severity = severity if severity in ALERT_SEVERITY else 'medium'
    dup = c.execute(
        "SELECT id FROM privacy_security_alerts WHERE alert_type=? AND COALESCE(order_id,0)=COALESCE(?,0) "
        "AND COALESCE(meta_json,'')=? " + ('' if once else "AND status IN ('open','acknowledged') ") + 'LIMIT 1',
        (alert_type, order_id, json.dumps(meta or {}, sort_keys=True)),
    ).fetchone()
    if dup:
        return dup[0]
    when = stamp(now or datetime.now())
    c.execute(
        'INSERT INTO privacy_security_alerts(order_id,client_id,alert_type,severity,status,title,detail,meta_json,'
        'created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)',
        (order_id, client_id, clean(alert_type, 60), severity, 'open', clean(title, 160),
         minimize_text(clean(detail, 500)), json.dumps(meta or {}, sort_keys=True), when, when),
    )
    aid = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    log_event(c, 'security_alert_opened', order_id=order_id, client_id=client_id,
              detail=alert_type + ' · ' + severity, now=now)
    return aid


def _check_repeated_views(c, vault_row, now):
    since = stamp(now - timedelta(hours=24))
    views = c.execute(
        "SELECT COUNT(*) FROM privacy_audit_events WHERE event_type='credential_viewed' AND order_id=? "
        "AND detail=? AND created_at>=?",
        (vault_row['order_id'], 'id:' + str(vault_row['id']), since),
    ).fetchone()[0]
    if views >= REPEATED_VIEW_LIMIT:
        raise_alert(c, 'credential_repeated_view', 'medium', ALERT_TYPES['credential_repeated_view'],
                    detail='Credencial id:%d consultada %d veces en 24 horas.' % (vault_row['id'], views),
                    order_id=vault_row['order_id'], meta={'vault_id': vault_row['id']}, now=now)


def scan_alerts(c, now):
    """Revisión periódica (al abrir el centro): credenciales caducadas que siguen sin eliminarse."""
    if not v2_ready(c, 'privacy_security_alerts'):
        return 0
    rows = c.execute(
        "SELECT id,order_id FROM privacy_credential_vault WHERE status IN ('active','viewed','expired') "
        "AND expires_at!='' AND expires_at<?",
        (stamp(now),),
    ).fetchall()
    for row in rows:
        raise_alert(c, 'credential_expired_not_deleted', 'medium', ALERT_TYPES['credential_expired_not_deleted'],
                    detail='Credencial id:%d caducada. Elimínela con evidencia de borrado.' % row['id'],
                    order_id=row['order_id'], meta={'vault_id': row['id']}, now=now, once=True)
    return len(rows)


def _alert_view(row):
    data = dict(row)
    data.pop('meta_json', None)
    data['type_label'] = ALERT_TYPES.get(data['alert_type'], data['alert_type'])
    data['severity_label'] = ALERT_SEVERITY.get(data['severity'], data['severity'])
    data['status_label'] = ALERT_STATUS.get(data['status'], data['status'])
    return data


def list_alerts(c, *, status='active', order_id=None, limit=100):
    if not v2_ready(c, 'privacy_security_alerts'):
        return []
    sql, args = 'SELECT a.*, o.code order_code FROM privacy_security_alerts a LEFT JOIN orders o ON o.id=a.order_id WHERE 1=1', []
    if status == 'active':
        sql += " AND a.status IN ('open','acknowledged')"
    elif status in ALERT_STATUS:
        sql += ' AND a.status=?'
        args.append(status)
    if order_id:
        sql += ' AND a.order_id=?'
        args.append(order_id)
    sql += " ORDER BY CASE a.severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 WHEN 'low' THEN 3 ELSE 4 END, a.id DESC LIMIT ?"
    args.append(max(1, min(int(limit or 100), 500)))
    return [_alert_view(r) for r in c.execute(sql, args).fetchall()]


def create_alert(c, data, user, now):
    """Alta manual de una alerta (administración)."""
    user = as_user(user)
    if not user or user.get('role') != 'administrador':
        raise PrivacyError('Solo administración registra alertas de seguridad.', status=403)
    if not v2_ready(c, 'privacy_security_alerts'):
        raise PrivacyError('Aplique la migración 137 para usar las alertas de seguridad.', status=503)
    title = clean(data.get('title'), 160)
    severity = data.get('severity') or 'medium'
    if len(title) < 8:
        raise PrivacyError('Indique un título descriptivo de la alerta.')
    if severity not in ALERT_SEVERITY:
        raise PrivacyError('Severidad no válida.')
    order_id = int(data.get('order_id') or 0) or None
    if order_id and not c.execute('SELECT 1 FROM orders WHERE id=?', (order_id,)).fetchone():
        raise PrivacyError('Orden no disponible.', status=404)
    aid = raise_alert(c, 'manual', severity, minimize_text(title), detail=data.get('detail') or '', order_id=order_id,
                      meta={'by': user['id'], 'ref': secrets.token_hex(6)}, now=now)
    return _alert_view(c.execute('SELECT a.*, o.code order_code FROM privacy_security_alerts a '
                                 'LEFT JOIN orders o ON o.id=a.order_id WHERE a.id=?', (aid,)).fetchone())


def update_alert(c, alert_id, data, user, now):
    user = as_user(user)
    if not user or user.get('role') != 'administrador':
        raise PrivacyError('Solo administración gestiona las alertas de seguridad.', status=403)
    if not v2_ready(c, 'privacy_security_alerts'):
        raise PrivacyError('Aplique la migración 137 para usar las alertas de seguridad.', status=503)
    status = data.get('status')
    if status not in ('acknowledged', 'resolved', 'dismissed'):
        raise PrivacyError('Estado de alerta no válido.')
    row = c.execute('SELECT * FROM privacy_security_alerts WHERE id=?', (alert_id,)).fetchone()
    if not row:
        raise PrivacyError('Alerta no encontrada.', status=404)
    when = stamp(now)
    closing = status in ('resolved', 'dismissed')
    c.execute(
        'UPDATE privacy_security_alerts SET status=?,updated_at=?,resolved_at=?,resolved_by=? WHERE id=?',
        (status, when, when if closing else '', user['id'] if closing else None, alert_id),
    )
    log_event(c, 'security_alert_' + status, order_id=row['order_id'], actor_id=user['id'],
              detail=row['alert_type'] + ' · ' + clean(data.get('note'), 200), now=now)
    return _alert_view(c.execute('SELECT a.*, o.code order_code FROM privacy_security_alerts a '
                                 'LEFT JOIN orders o ON o.id=a.order_id WHERE a.id=?', (alert_id,)).fetchone())


# Enlaces seguros de consentimiento ---------------------------------------------------------------------

def _mask_name(name):
    parts = [p for p in str(name or '').split() if p]
    return ' '.join(p[:1] + '***' for p in parts[:2]) if parts else ''


def _link_history(c, link, previous, new, detail, now, *, actor=None, source='system'):
    """Ciclo de vida del enlace en el historial: alcance «*», nunca una autorización."""
    return record_history(c, link['order_id'], None, '*', previous, new, source=source, actor=actor,
                          policy_version=link['policy_version'], detail='Enlace #%d: %s' % (link['id'], detail), now=now)


def _link_view(row):
    data = dict(row)
    data.pop('token_hash', None)
    data['status_label'] = LINK_STATUS.get(data['status'], data['status'])
    return data


def consent_lookup(c, token, now):
    """Fila del enlace (sin token). Caduca al vuelo; None si no existe."""
    if not v2_ready(c, 'privacy_consent_links') or not re.fullmatch(r'[A-Za-z0-9_-]{20,80}', str(token or '')):
        return None
    row = c.execute('SELECT * FROM privacy_consent_links WHERE token_hash=?', (digest(token),)).fetchone()
    if not row:
        return None
    row = dict(row)
    expires = datetime.fromisoformat(row['expires_at'])
    if expires.tzinfo is None and now.tzinfo is not None:
        expires = expires.replace(tzinfo=now.tzinfo)
    elif expires.tzinfo is not None and now.tzinfo is None:
        expires = expires.replace(tzinfo=None)
    if row['status'] == 'active' and expires < now:
        c.execute("UPDATE privacy_consent_links SET status='expired' WHERE id=? AND status='active'", (row['id'],))
        row['status'] = 'expired'
        log_event(c, 'consent_link_expired', order_id=row['order_id'], client_id=row['client_id'], detail='Enlace id:%d' % row['id'], now=now)
        _link_history(c, row, 'active', 'expired', 'caducado', now)
    return row


def create_consent_link(c, order, user, now, ttl_hours=CONSENT_TTL_HOURS):
    """Crea un enlace de un solo uso y deja sin efecto los activos anteriores. El token solo existe en la respuesta."""
    user = as_user(user)
    if not isinstance(order, dict):
        order = dict(order)
    if not user or user.get('role') not in ('administrador', 'tecnico'):
        raise PrivacyError('No tiene permiso para generar enlaces de consentimiento.', status=403)
    if not v2_ready(c, 'privacy_consent_links'):
        raise PrivacyError('Aplique la migración 137 para usar los enlaces de consentimiento.', status=503)
    if len(re.sub(r'\D', '', str(order.get('identification') or ''))) < 4:
        raise PrivacyError('El cliente no tiene una identificación registrada con la que comprobar su identidad.')
    bootstrap_order(c, order, user=user, now=now)
    when = stamp(now)
    for old in c.execute("SELECT * FROM privacy_consent_links WHERE order_id=? AND status='active'", (order['id'],)).fetchall():
        _link_history(c, old, 'active', 'revoked', 'reemplazado por uno nuevo', now, actor=user, source='staff')
    c.execute("UPDATE privacy_consent_links SET status='revoked',revoked_at=?,revoked_by=? WHERE order_id=? AND status='active'",
              (when, user['id'], order['id']))
    token = secrets.token_urlsafe(32)
    hours = max(1, min(int(ttl_hours or CONSENT_TTL_HOURS), CONSENT_MAX_HOURS))
    policy = current_policy(c, now=now)
    c.execute(
        'INSERT INTO privacy_consent_links(order_id,client_id,token_hash,status,expires_at,created_by,created_at,'
        'client_name_masked,policy_version) VALUES (?,?,?,?,?,?,?,?,?)',
        (order['id'], order.get('client_id'), digest(token), 'active',
         stamp(now + timedelta(hours=hours)), user['id'], when, _mask_name(order.get('client') or order.get('client_name')),
         policy['version'] if policy else DOC_VERSION),
    )
    lid = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    log_event(c, 'consent_link_created', order_id=order['id'], client_id=order.get('client_id'),
              actor_id=user['id'], detail='Enlace id:%d · %d h' % (lid, hours), now=now)
    made = c.execute('SELECT * FROM privacy_consent_links WHERE id=?', (lid,)).fetchone()
    _link_history(c, made, '', 'active', 'emitido', now, actor=user, source='staff')
    return token, _link_view(made)


def revoke_consent_link(c, link_id, order_id, user, now):
    user = as_user(user)
    if not user or user.get('role') not in ('administrador', 'tecnico'):
        raise PrivacyError('No tiene permiso para revocar enlaces de consentimiento.', status=403)
    if not v2_ready(c, 'privacy_consent_links'):
        raise PrivacyError('Aplique la migración 137 para usar los enlaces de consentimiento.', status=503)
    row = c.execute('SELECT * FROM privacy_consent_links WHERE id=? AND order_id=?', (link_id, order_id)).fetchone()
    if not row:
        raise PrivacyError('Enlace no encontrado.', status=404)
    if row['status'] == 'active':
        c.execute("UPDATE privacy_consent_links SET status='revoked',revoked_at=?,revoked_by=? WHERE id=?",
                  (stamp(now), user['id'], link_id))
        log_event(c, 'consent_link_revoked', order_id=order_id, actor_id=user['id'], detail='Enlace id:%d' % link_id, now=now)
        _link_history(c, row, 'active', 'revoked', 'revocado por el personal', now, actor=user, source='staff')
    return _link_view(c.execute('SELECT * FROM privacy_consent_links WHERE id=?', (link_id,)).fetchone())


def expire_links(c, order_id, now):
    """Marca como caducados los enlaces vencidos de la orden, aunque nadie los haya vuelto a abrir."""
    if not v2_ready(c, 'privacy_consent_links'):
        return
    for row in c.execute("SELECT * FROM privacy_consent_links WHERE order_id=? AND status='active' AND expires_at<?", (order_id, stamp(now))).fetchall():
        c.execute("UPDATE privacy_consent_links SET status='expired' WHERE id=? AND status='active'", (row['id'],))
        log_event(c, 'consent_link_expired', order_id=order_id, client_id=row['client_id'], detail='Enlace id:%d' % row['id'], now=now)
        _link_history(c, row, 'active', 'expired', 'caducado', now)


def list_consent_links(c, order_id, limit=20):
    if not v2_ready(c, 'privacy_consent_links'):
        return []
    rows = c.execute('SELECT * FROM privacy_consent_links WHERE order_id=? ORDER BY id DESC LIMIT ?', (order_id, limit)).fetchall()
    return [_link_view(r) for r in rows]


def _attempt(c, link, kind, success, ip, now, detail=''):
    c.execute(
        'INSERT INTO privacy_consent_attempts(link_id,order_id,attempt_type,success,ip_hash,detail,created_at) VALUES (?,?,?,?,?,?,?)',
        (link['id'], link['order_id'], kind, 1 if success else 0, ip_hash(ip), clean(detail, 300), stamp(now)),
    )


def consent_access(c, link, ip, now):
    """Cuenta una apertura del enlace (sin datos personales)."""
    c.execute('UPDATE privacy_consent_links SET access_count=access_count+1,last_access_at=? WHERE id=?', (stamp(now), link['id']))
    _attempt(c, link, 'access', True, ip, now)


def consent_failures(c, link):
    return c.execute("SELECT COUNT(*) FROM privacy_consent_attempts WHERE link_id=? AND attempt_type='identity' AND success=0",
                     (link['id'],)).fetchone()[0]


def consent_items(c, order_id):
    """Alcances que se muestran al cliente con su estado actual y si puede autorizarlos desde el enlace."""
    by_key = _effective_rows(c, order_id)
    out = []
    for key, label, purpose in SCOPES:
        row = by_key.get(key) or {}
        status = row.get('status') or 'pending'
        if status == 'not_required':
            continue
        out.append({'key': key, 'label': label, 'purpose': row.get('purpose') or purpose, 'status': status,
                    'status_label': STATUS_LABELS.get(status, status), 'source': row.get('source', ''),
                    'can_authorize': key not in CONSENT_DESTRUCTIVE})
    return out


def consent_submit(c, link, order, form, ip, now):
    """Procesa el formulario público. Devuelve (estado, mensaje, cambios).

    estado: 'identity' (no coincide), 'locked', 'empty', 'ok'. Nada se autoriza por omisión."""
    import public_identity
    if not isinstance(order, dict):
        order = dict(order)
    if link['status'] != 'active':
        return 'locked', 'Este enlace ya no está disponible.', []
    matched = public_identity.matches(form.get('last4'), order.get('identification') or '')
    public_identity.record(c, 'privacy_consent', matched, link['order_id'])
    if not matched:
        _attempt(c, link, 'identity', False, ip, now)
        if consent_failures(c, link) >= CONSENT_MAX_FAILURES:
            c.execute("UPDATE privacy_consent_links SET status='revoked',revoked_at=?,notes=? WHERE id=?",
                      (stamp(now), 'Bloqueado por intentos fallidos de verificación', link['id']))
            raise_alert(c, 'consent_link_locked', 'high', ALERT_TYPES['consent_link_locked'],
                        detail='%d intentos fallidos de verificación de identidad.' % CONSENT_MAX_FAILURES,
                        order_id=link['order_id'], client_id=link.get('client_id'), meta={'link_id': link['id']}, now=now)
            log_event(c, 'consent_link_locked', order_id=link['order_id'], client_id=link.get('client_id'),
                      detail='Enlace id:%d' % link['id'], ip=ip, now=now)
            _link_history(c, link, 'active', 'revoked', 'bloqueado por intentos fallidos', now)
            return 'locked', 'El enlace se bloqueó por intentos fallidos. Solicite uno nuevo al taller.', []
        return 'identity', public_identity.MISMATCH + '.', []
    _attempt(c, link, 'identity', True, ip, now)
    current = {item['key']: item for item in consent_items(c, link['order_id'])}
    wanted = {}
    for key in current:
        value = str(form.get('scope_' + key) or '')
        if value in ('authorized', 'denied', 'revoked'):
            wanted[key] = value
    if form.get('confirm') != '1' or not wanted:
        return 'empty', 'Seleccione al menos una decisión y marque la confirmación para registrarla.', []
    errors = []
    for key, value in wanted.items():
        item = current[key]
        if value == 'authorized' and not item['can_authorize']:
            errors.append(item['label'])
        if value == 'revoked' and item['status'] != 'authorized':
            errors.append(item['label'])
    if errors:
        return 'empty', 'Revise estas decisiones: ' + ', '.join(errors) + '.', []
    policy = current_policy(c, now=now)
    when = stamp(now)
    # Un solo uso: se reclama el enlace antes de aplicar; un segundo envío simultáneo no encuentra la fila activa.
    if c.execute("UPDATE privacy_consent_links SET status='used',verified_at=? WHERE id=? AND status='active'", (when, link['id'])).rowcount != 1:
        return 'locked', 'Este enlace ya no está disponible.', []
    _link_history(c, link, 'active', 'used', 'decisiones registradas', now, source='client_link')
    changed = []
    for key, value in wanted.items():
        previous = current[key]['status']
        if previous == value and current[key]['source'] != 'staff_intake':
            continue
        row = dict(c.execute('SELECT * FROM order_privacy_authorizations WHERE order_id=? AND scope_key=? ORDER BY id DESC LIMIT 1',
                             (link['order_id'], key)).fetchone())
        evidence = {
            'scope': key, 'status': value, 'previous_status': previous, 'at': when, 'source': 'client_link',
            'method': CONSENT_METHOD, 'link_id': link['id'], 'ip_hash': ip_hash(ip),
            'policy_code': POLICY_CODE, 'policy_version': policy['version'] if policy else DOC_VERSION,
        }
        blob = json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
        c.execute(
            'UPDATE order_privacy_authorizations SET status=?,evidence=?,evidence_hash=?,policy_version=?,policy_hash=?,'
            'granted_at=?,revoked_at=?,source=?,updated_at=? WHERE id=?',
            (value, blob, digest(blob), evidence['policy_version'], policy['content_hash'] if policy else '',
             when if value == 'authorized' else row.get('granted_at') or '',
             when if value == 'revoked' else row.get('revoked_at') or '', 'client_link', when, row['id']),
        )
        record_history(c, link['order_id'], row['id'], key, previous, value, source='client_link',
                       purpose=row.get('purpose') or '', evidence_hash=digest(blob),
                       policy_version=evidence['policy_version'], detail=CONSENT_METHOD, now=now)
        log_event(c, 'authorization_' + value, order_id=link['order_id'], client_id=link.get('client_id'),
                  detail=SCOPE_LABELS[key] + ' · enlace seguro', ip=ip, now=now)
        if value == 'revoked' or (value == 'denied' and previous == 'authorized'):
            raise_alert(c, 'consent_revoked_by_client', 'low', ALERT_TYPES['consent_revoked_by_client'],
                        detail=SCOPE_LABELS[key] + '. Detenga cualquier operación de ese alcance.',
                        order_id=link['order_id'], client_id=link.get('client_id'), meta={'scope': key}, now=now)
        changed.append((key, value))
    _attempt(c, link, 'decision', True, ip, now, ', '.join(k + '=' + v for k, v in changed))
    return 'ok', 'Sus decisiones quedaron registradas.', changed


def consent_page(token, order, items, *, notice='', tone='', done=False):
    """Página pública: sin nombres completos, identificaciones, contactos ni datos de la orden más allá del código.
    Reutiliza el marcado y las clases del enlace de autorización (tracking.css: auth-card, auth-item, auth-options…)."""
    import html as _html
    import public_identity
    from corporate import settings
    from order_tracking import HEAD
    e = _html.escape
    company = settings()
    device = ' '.join(p for p in (order.get('brand') or '', order.get('model') or '') if p) or 'Equipo registrado'
    head = HEAD % ('Consentimiento de privacidad', e(company['specialty']))
    if notice and tone == 'ok':
        alert = '<p class="auth-hint" role="status"><strong>%s</strong></p>' % e(notice)
    else:
        alert = '<p class="auth-alert" role="alert">%s</p>' % e(notice) if notice else ''
    block = ('<small>CONSENTIMIENTO DE PRIVACIDAD</small><h1>Orden %s</h1><dl><div><dt>Equipo</dt><dd>%s</dd></div></dl>'
             % (e(order.get('code') or ''), e(device)))
    css = {'authorized': 'auth-authorized', 'denied': 'auth-denied', 'revoked': 'auth-denied'}
    if done or not token:
        rows = ''.join('<div><dt>%s</dt><dd class="%s">%s</dd></div>' % (e(i['label']), css.get(i['status'], 'auth-na'), e(i['status_label'].upper()))
                       for i in items)
        body = '<section class="tracking-card auth-card">' + block + alert + ('<dl>%s</dl>' % rows if rows else '') + '</section>'
    else:
        options = []
        for i in items:
            key = e(i['key'])
            radio = '<label><input type="radio" name="scope_%s" value="%s"%s><span>%s</span></label>'
            choices = [radio % (key, '', ' checked', 'Sin cambios')]
            if i['can_authorize']:
                choices.append(radio % (key, 'authorized', '', 'Autorizo'))
            choices.append(radio % (key, 'denied', '', 'No autorizo'))
            if i['status'] == 'authorized':
                choices.append(radio % (key, 'revoked', '', 'Revoco mi autorización'))
            note = '' if i['can_authorize'] else '<p class="auth-hint">Por ser irreversible, solo puede autorizarse con el código de verificación o en el taller. Aquí puede rechazarla.</p>'
            options.append('<fieldset class="auth-item"><legend>%s</legend><p>%s</p><p class="auth-hint">Estado actual: %s</p>%s<div class="auth-options">%s</div></fieldset>'
                           % (e(i['label']), e(i['purpose']), e(i['status_label']), note, ''.join(choices)))
        kind = public_identity.kind(order.get('identification'), order.get('document_type'))
        body = ('<section class="tracking-card auth-card">' + block + alert +
                '<form method="post" action="/consentimiento/%s" class="auth-form">%s%s'
                '<label class="auth-check"><input type="checkbox" name="confirm" value="1" required><span>Confirmo que soy el titular de la orden y que estas decisiones son expresas y mías.</span></label>'
                '<button type="submit">Registrar mis decisiones</button>'
                '<p class="auth-hint">Nada se autoriza por omisión. El enlace es de un solo uso y caduca automáticamente.</p></form></section>'
                ) % (e(token, quote=True), public_identity.fields(kind, total=1), ''.join(options))
    return head + body + ('<footer><p>WhatsApp: %s</p><p class="tracking-note">%s. No es una firma electrónica certificada; '
                          'sus decisiones quedan registradas con fecha, hora y el método de verificación utilizado.</p></footer></main></body></html>'
                          % (e(company['whatsapp']), e(CONSENT_METHOD)))


def missing_consent_page():
    from corporate import settings
    from order_tracking import HEAD
    import html as _html
    return (HEAD % ('Enlace no disponible', _html.escape(settings()['specialty'])) +
            '<section class="tracking-card"><h1>Enlace no disponible</h1><p>Este enlace de consentimiento no existe, caducó, ya se utilizó o fue revocado. '
            'Comuníquese con el taller para recibir uno nuevo.</p></section></main></body></html>')


def v2_dashboard(c, now):
    """Bloque 2.0 del centro: alertas activas y enlaces vigentes."""
    if not v2_ready(c, 'privacy_security_alerts'):
        return {'ready': False, 'alerts': [], 'open_alerts': 0, 'active_links': 0}
    scan_alerts(c, now)
    alerts = list_alerts(c, limit=50)
    links = c.execute("SELECT COUNT(*) FROM privacy_consent_links WHERE status='active' AND expires_at>=?", (stamp(now),)).fetchone()[0]
    return {'ready': True, 'alerts': alerts, 'open_alerts': len(alerts), 'active_links': links}
