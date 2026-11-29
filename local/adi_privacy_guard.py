"""ADI Privacy Guard 1.0 — Data Protection & Confidentiality (PC-DOCTOR S.A.).

Módulo centralizado de protección de información personal y confidencial.
- Políticas versionadas PCD-POL-ST-001 (inmutables una vez publicadas).
- Autorizaciones granulares por orden (desactivadas por defecto).
- Indicadores de estado reales (sin estados ficticios).
- Auditoría de privacidad sin contraseñas ni contenido sensible.
- Derechos ARCO+/portabilidad, incidentes, retención y bóveda de credenciales temporales.
- Minimización para IA y exclusión de secretos en documentos públicos.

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
MODULE = 'ADI Privacy Guard 1.0'
DOC_VERSION = '1.1'

# Alcances independientes; todos inician desactivados / pendientes.
SCOPES = (
    ('os_access', 'Acceso técnico al sistema operativo',
     'Ingreso al sistema y pruebas de funcionamiento con la sesión autorizada.'),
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
    rows = _rows_for_order(c, order['id'])
    open_incidents = c.execute(
        "SELECT COUNT(*) FROM privacy_incidents WHERE order_id=? AND status!='closed'",
        (order['id'],),
    ).fetchone()[0]
    # Si el perfil del equipo no requiere OS/files/risk, el acceso personal puede no ser necesario.
    profile = order.get('authorization_profile') or {}
    sections = profile.get('sections')
    personal_needed = True if sections is None else bool(set(sections or []) & {'os', 'files', 'risk'})
    indicator = indicator_for(rows, open_incidents=open_incidents, personal_access_needed=personal_needed)
    by_key = {r['scope_key']: r for r in rows}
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
    return {
        'module': MODULE,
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
    row = c.execute(
        "SELECT status FROM order_privacy_authorizations WHERE order_id=? AND scope_key=? "
        "ORDER BY id DESC LIMIT 1",
        (order_id, scope_key),
    ).fetchone()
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
