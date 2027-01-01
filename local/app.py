"""Evaluación local de ÓRDENES PRO. Loopback por defecto; LAN mediante configuración explícita."""
import argparse
import base64
import unicodedata
import getpass
import hashlib
import hmac
import html
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import smtplib
import sqlite3
import ssl
import time
import threading
try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerificationError, InvalidHashError
    ARGON2 = PasswordHasher(time_cost=3,memory_cost=65536,parallelism=1)
except ImportError:
    ARGON2 = None
from email.message import EmailMessage
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit, unquote, urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError
from reception import (stored_category, valid_ecuador_phone, DEVICE_TYPES, validate_order, order_code, legacy_type, remember_brand, qr_image, production_enabled, reception_now, order_url, public_base_url)

import remote_db
import mail_tracking
import reception
import public_identity
import smart_links
import licenses
import license_sales
import no_show
import trusted_devices
import service_terms
import order_drafts
import live_support
import reports
import order_search
import stay
import technical_access
import device_authorizations
import adi_privacy_guard
import thermal_printing
import tempfile
import subprocess
import order_workspace
import equipment
import two_factor
import quotes
import corporate
import client_registry
import client_import
import maintenance
import appointments
import appointment_mail
import adi
import versioning
import notifications
import pending_center
import mail_pro
from weather import current_weather
from geography import initialize_catalog, search as search_geography, METADATA as GEO_METADATA

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'var'
DB = DATA / 'ordenes.sqlite3'


def load_env():
    path = ROOT / '.env'
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.lstrip().startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip())


class Connection(sqlite3.Connection):
    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()


def connect():
    if remote_db.configured():
        return remote_db.connect()
    c = sqlite3.connect(DB, timeout=10, factory=Connection)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c


# 1.5.271: los generadores de PDF leen la firma visual empresarial con su propia conexión (no reciben la base de datos).
import business_signature as _business_signature
_business_signature.CONNECT=connect


def make_backup():
    """Copia completa de la base antes de un cambio masivo. Devuelve el nombre del archivo o falla sin modificar nada."""
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = DATA / f'backup-{time.time_ns()}.sqlite3'
    try:
        if remote_db.configured():
            with remote_db.connect() as source:
                remote_db.backup(source, backup)
        else:
            source = sqlite3.connect(DB, timeout=10)
            target = sqlite3.connect(backup)
            try:
                source.backup(target)
            finally:
                target.close()
                source.close()
        backup.chmod(0o600)
        check = sqlite3.connect(backup)
        try:
            if check.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise OSError('integridad')
        finally:
            check.close()
    except (OSError, sqlite3.Error, ValueError):
        raise client_import.ImportError_('No se pudo crear la copia de seguridad; no se importó nada. En el hosting sin disco persistente, importa desde el equipo de administración.')
    return backup.name


def migrate():
    remote = remote_db.configured()
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    with connect() as c:
        c.execute('CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY)')
        for p in sorted((ROOT / 'migrations').glob('*.sql')):
            if not c.execute('SELECT 1 FROM migrations WHERE name=?', (p.name,)).fetchone():
                if (remote or DB.exists()) and c.execute('SELECT COUNT(*) FROM migrations').fetchone()[0]:
                    backup = DATA / f'backup-{time.time_ns()}.sqlite3'
                    if remote:
                        remote_db.backup(c, backup)
                    else:
                        target = sqlite3.connect(backup)
                        try:
                            c.backup(target)
                        finally:
                            target.close()
                    backup.chmod(0o600)
                name = p.name.replace("'", "''")
                c.executescript('BEGIN IMMEDIATE;\n' + p.read_text() + f"\nINSERT INTO migrations VALUES ('{name}');\nCOMMIT;")
        initialize_catalog(c)
        quotes.seed_thermal_once(c,reception_now())
        snapshot_rows = c.execute("SELECT o.id,c.name client,c.identification,c.document_type,c.trade_name,c.phone,c.email,c.province,c.province_code,c.canton,c.canton_code,c.parish,c.parish_code,c.city,c.locality_code,c.address,c.main_street,c.secondary_street,c.building_number,c.location_reference,c.geo_version,COALESCE(NULLIF(d.kind,''),d.category) type,d.brand,d.model,d.serial,d.color,o.accessories,o.physical_condition,o.problem,o.technician_notes FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients c ON c.id=d.client_id WHERE o.reception_snapshot='' ").fetchall()
        for order in snapshot_rows:
            snapshot=dict(order)
            oid=snapshot.pop('id')
            c.execute('UPDATE orders SET reception_snapshot=? WHERE id=?',(json.dumps(snapshot,ensure_ascii=False),oid))
        for order in c.execute("SELECT id,code FROM orders WHERE qr_url=''").fetchall():
            c.execute('UPDATE orders SET qr_url=? WHERE id=?',(order_url(order['code']),order['id']))
    if not remote:
        DB.chmod(0o600)


def password_hash(password):
    if ARGON2 is not None:return ARGON2.hash(password)
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=3, maxmem=64*1024*1024)
    return 'scrypt$32768$8$3$' + base64.b64encode(salt).decode() + '$' + base64.b64encode(digest).decode()


def password_ok(password, encoded):
    if encoded.startswith('$argon2id$'):
        if ARGON2 is None:return False
        try:return ARGON2.verify(encoded,password)
        except (VerificationError,InvalidHashError):return False
    try:
        kind, n, r, p, salt, expected = encoded.split('$')
        if kind != 'scrypt' or (n, r, p) != ('32768', '8', '3'):
            return False
        actual = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), maxmem=64*1024*1024)
        return hmac.compare_digest(actual, base64.b64decode(expected))
    except (ValueError, TypeError):
        return False


DUMMY_HASH = password_hash(secrets.token_urlsafe(32))


def allowed_request_origin(origin, expected):
    if origin == expected:
        return True
    # Alias explícitos solo para el servidor local; nunca confiar en Host/Forwarded.
    configured=urlsplit(expected)
    if configured.scheme=='http' and configured.hostname in ('127.0.0.1','localhost'):
        port=f':{configured.port}' if configured.port else ''
        allowed = {f'http://127.0.0.1{port}', f'http://localhost{port}'}
        # El servidor de desarrollo puede recibir peticiones por el puerto reenviado de Codespaces.
        name = os.getenv('CODESPACE_NAME', '').strip()
        domain = os.getenv('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN', '').strip()
        if (
            os.getenv('ORDENES_ENTORNO') == 'codespaces'
            and not os.getenv('VERCEL')
            and configured.port
            and re.fullmatch(r'[a-z0-9-]{1,100}', name)
            and re.fullmatch(r'[a-z0-9.-]{1,100}', domain)
        ):
            allowed.add(f'https://{name}-{configured.port}.{domain}')
        return origin in allowed
    return False


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


UI_LANGUAGES = ('es-EC', 'en-US')  # idiomas de la interfaz (1.5.273); español de Ecuador por defecto


def audit(c, user_id, action, entity_id=None):
    c.execute('INSERT INTO audit(user_id,action,entity_id,created_at) VALUES (?,?,?,?)', (user_id, action, entity_id, int(time.time())))


def limited(c, bucket, limit=8, window=900):
    now = int(time.time())
    c.execute('DELETE FROM attempts WHERE expires<=?', (now,))
    c.execute('INSERT INTO attempts VALUES (?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=count+1,expires=CASE WHEN attempts.expires<=? THEN excluded.expires ELSE attempts.expires END', (bucket, now+window, now))
    return c.execute('SELECT count FROM attempts WHERE bucket=?', (bucket,)).fetchone()[0] > limit

def limit_reached(c,bucket):
    now=int(time.time());c.execute('DELETE FROM attempts WHERE expires<=?',(now,))
    row=c.execute('SELECT count FROM attempts WHERE bucket=? AND expires>?',(bucket,now)).fetchone()
    return bool(row and row[0]>=5)

def auth_policy(c):
    defaults = {'lockout_seconds': login_lockout_window(), 'session_hours': 8, 'remember_days': 30, 'password_min': 6}
    defaults.update({r['key']: r['value'] for r in c.execute('SELECT key,value FROM auth_policy')})
    return defaults


def verify_bot(token, action):
    if not token or len(token)>2048:
        return False
    payload=urlencode({'secret':os.getenv('TURNSTILE_SECRET_KEY',''),'response':token}).encode()
    try:
        with urlopen(Request('https://challenges.cloudflare.com/turnstile/v0/siteverify',data=payload),timeout=8) as response:
            result=json.loads(response.read(16384))
        return result.get('success') is True and result.get('hostname')==urlsplit(os.getenv('APP_URL','')).hostname and result.get('action')==action
    except (OSError, URLError, ValueError):
        return False


def bot_always():
    # Con las claves configuradas, el acceso exige verificación en cada intento salvo TURNSTILE_LOGIN_MODE=adaptive.
    return bool(os.getenv('TURNSTILE_SITE_KEY') and os.getenv('TURNSTILE_SECRET_KEY')) and os.getenv('TURNSTILE_LOGIN_MODE','always').strip().lower()!='adaptive'


CAPTCHA_BITS = 16
CAPTCHA_SECONDS = 300


def captcha_mode():
    # Turnstile si hay claves; si no, verificación propia y silenciosa (prueba de trabajo de un solo uso) salvo LOGIN_CAPTCHA=off.
    if os.getenv('TURNSTILE_SITE_KEY') and os.getenv('TURNSTILE_SECRET_KEY'):
        return 'turnstile' if bot_always() else ''
    return '' if os.getenv('LOGIN_CAPTCHA','on').strip().lower() in ('off','false','0','no') else 'local'


def captcha_always():
    # LOGIN_CAPTCHA=always exige la verificación en cada intento; por defecto solo se pide cuando hay fallos recientes.
    return os.getenv('LOGIN_CAPTCHA','on').strip().lower()=='always'


def new_captcha(c):
    nonce=secrets.token_urlsafe(24)
    c.execute('INSERT INTO attempts VALUES (?,0,?)',('captcha:'+digest(nonce),int(time.time())+CAPTCHA_SECONDS))
    return {'nonce':nonce,'bits':CAPTCHA_BITS,'seconds':CAPTCHA_SECONDS}


def verify_captcha(c, token):
    # Reto de un solo uso emitido por este servidor y resuelto con prueba de trabajo SHA-256.
    match=re.fullmatch(r'local:([A-Za-z0-9_-]{20,64}):([0-9]{1,12})',token or '')
    if not match:
        return False
    bucket='captcha:'+digest(match[1])
    if not c.execute('SELECT 1 FROM attempts WHERE bucket=? AND expires>?',(bucket,int(time.time()))).fetchone():
        return False
    c.execute('DELETE FROM attempts WHERE bucket=?',(bucket,))
    word=int.from_bytes(hashlib.sha256((match[1]+':'+match[2]).encode()).digest()[:4],'big')
    return word>>(32-CAPTCHA_BITS)==0


ORDER_PHOTO_LIMIT=12  # 1.5.262: fotos activas por orden (recepción, diagnóstico, reparación y entrega); las eliminadas se conservan aparte


def adi_public_state(conv):
    # Estado que ve el cliente: solo se informa «asesor conectado» cuando un usuario real tomó la conversación.
    mode=conv['mode'] if conv else 'adi'
    return 'closed' if mode=='closed' else ('advisor' if conv['assigned_to'] else 'waiting') if mode=='human' else 'adi'


def terms_required():
    """Exigir condiciones publicadas para registrar órdenes es una decisión expresa de la instalación (REQUIRE_SERVICE_TERMS=true)."""
    return os.environ.get('REQUIRE_SERVICE_TERMS','').strip().lower() in ('1','true','si','sí','yes')
def mail_order_candidates(c,addresses):
    """Órdenes no entregadas del único cliente al que corresponden todos los destinatarios; sin relación inequívoca no propone nada."""
    found=set()
    for address in dict.fromkeys(addresses[:20]):
        owners=[r['id'] for r in c.execute("SELECT id FROM clients WHERE email!='' AND lower(email)=?",(address,))]
        if len(owners)!=1:return {'client':None,'orders':[],'reason':'unknown' if not owners else 'ambiguous'}
        found.add(owners[0])
    if len(found)!=1:return {'client':None,'orders':[],'reason':'none' if not found else 'several'}
    client=c.execute('SELECT id,name FROM clients WHERE id=?',(found.pop(),)).fetchone()
    orders=[dict(r) for r in c.execute("SELECT o.id,o.code,o.status,COALESCE(NULLIF(d.kind,''),d.category) type,d.brand,d.model FROM orders o JOIN devices d ON d.id=o.device_id WHERE d.client_id=? AND o.status!='entregado' ORDER BY o.id DESC LIMIT 20",(client['id'],))]
    return {'client':dict(client),'orders':orders,'reason':''}
def mail_allowed(user):
    # El buzón compartido es de administración; los técnicos solo acceden si el servidor lo habilita.
    try:
        ready=mail_pro.configured()
    except mail_pro.MailError:
        return False
    return ready and (user['role']=='administrador' or (user['role']=='tecnico' and os.getenv('MAIL_ALLOW_TECHNICIANS','').lower() in ('1','true','yes')))


def order_communications(c, oid, user):
    import mailing
    data = {'mail_history': mailing.history(c, oid), 'messages': [], 'mail': None}
    if user['role'] in ('administrador', 'tecnico'):
        import order_followups
        data['messages'] = [
            dict(row, status_label=order_followups.message_label(row['channel'], row['status']))
            for row in c.execute(
                "SELECT id,channel,template,recipient,status,error,attempts,created_at,updated_at "
                "FROM order_messages WHERE order_id=? AND channel!='correo' ORDER BY id DESC LIMIT 100", (oid,)
            )
        ]
    if mail_allowed(user):
        data['mail'] = [dict(row) for row in c.execute(
            'SELECT id,subject,correspondent,direction,sent_at,folder,uid FROM mail_links '
            'WHERE order_id=? ORDER BY id DESC LIMIT 30', (oid,)
        )]
    return data


def order_document(c,oid):
    """Datos completos de una orden para sus documentos (misma composición que usan los PDF del detalle)."""
    row=c.execute('SELECT o.*,COALESCE(NULLIF(d.kind,\'\'),d.category) type,d.brand,d.model,d.serial,d.color,c.id client_id,c.name client,c.identification,c.document_type,c.phone,c.email,c.province,c.city,c.address,c.location_reference,s.label status_label FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients c ON c.id=d.client_id JOIN statuses s ON s.code=o.status WHERE o.id=?',(oid,)).fetchone()
    if not row:return None
    order=dict(row);order['current_problem']=row['problem']
    if row['reception_snapshot']:
        snapshot = json.loads(row['reception_snapshot'])
        order.update(snapshot)
        if 'document_type' not in snapshot and order['identification'] != row['identification']:
            order['document_type'] = ''
    order['code']=row['code'] or 'OP-'+str(row['id']).zfill(5);order['email']=row['email'] or ''
    service_terms.attach(c,order);technical_access.attach(c,order);order_workspace.attach(c,order)
    device_authorizations.attach(c,order,row['type'])
    import repair_stages  # 1.5.252: las mismas 6 etapas del seguimiento público y de la hoja A4
    order['repair_stages']=repair_stages.compute(c,row['id']);order['repair_signature']=repair_stages.signature(c,row['id'])
    return order


def part_notice_mail(c,oid,to,subject,body):
    """Correo de un aviso de repuesto: el envío institucional de siempre (archivo, seguimiento de entrega y vínculo con la orden)."""
    send_institutional(c,'repuesto',subject,to,subject,body,oid,None,review=False)


def status_notice_mail(c,oid,to,subject,body):
    """Correo de un aviso de estado (1.5.257): el mismo envío institucional que los avisos de repuestos."""
    send_institutional(c,'estado',subject,to,subject,body,oid,None,review=False)


def status_notify(c,oid,now):
    """Envía los avisos de estado pendientes de la orden, después de confirmar el cambio. Un fallo del canal nunca deshace el cambio:
    el aviso queda «fallido» para reintentar (tarea diaria)."""
    import repair_status
    try:
        c.commit();ids=repair_status.pending_ids(c,oid)
        if ids:repair_status.deliver(c,ids,now,status_notice_mail);c.commit()
    except Exception as error:
        print('status-notice',type(error).__name__,flush=True)
        try:c.rollback()
        except Exception:pass


def part_notify(c,rid,notice,now):
    """Avisos automáticos de un evento ya guardado. Un fallo del canal nunca deshace lo registrado: queda «fallido» para reintentar."""
    import part_notices
    try:
        row=c.execute('SELECT * FROM order_part_requests WHERE id=?',(rid,)).fetchone()
        ids=part_notices.emit(c,row,notice[0],notice[1],now);c.commit()
        if ids:part_notices.deliver(c,ids,now,part_notice_mail);c.commit()
    except Exception as error:
        print('part-notice',type(error).__name__,flush=True)
        try:c.rollback()
        except Exception:pass


def receipt_suffix(order):
    """Sufijo del nombre del archivo: «-R2» para la versión corregida de un comprobante; el original conserva su nombre."""
    fixes=order.get('receipt_corrections') or []
    return '-R%d'%fixes[-1]['revision'] if fixes and order.get('receipt_layout')=='dinamico' else ''


def receipt_mail_status(c,oid):
    rows=[dict(r) for r in c.execute('SELECT m.mode,m.recipient,m.result,m.detail,m.created_at,u.name actor FROM order_receipt_mail m LEFT JOIN users u ON u.id=m.actor_id WHERE m.order_id=? ORDER BY m.id DESC LIMIT 8',(oid,))]
    auto=c.execute("SELECT value FROM system_state WHERE key='receipt_mail_auto'").fetchone()
    return {'history':rows,'sent':any(r['result']=='sent' for r in rows),'auto':not (auto and auto['value']=='off'),'configured':mail_pro.configured()}


def order_from_text(c,*texts):
    """Orden a la que se refiere un texto, solo si menciona un único número de orden existente."""
    codes={match.upper() for text in texts for match in re.findall(r'\b'+reception.ORDER_CODE_PATTERN,str(text or ''),re.I)}
    if len(codes)!=1:return None
    row=c.execute('SELECT id FROM orders WHERE code=?',(reception.current_order_code(c,codes.pop()),)).fetchone()
    return row['id'] if row else None


def send_institutional(c,kind,title,recipient,subject,body,order_id=None,actor=None,attachments=None,review=True,private=(),signed=True,account='',outbox_key=''):
    """Correo institucional: revisión de ADI, plantilla común, firma autorizada, copia exacta y vínculo con la orden.

    Lanza mail_pro.MailError si el servidor no acepta el mensaje (queda registrado como error). «enviado» significa aceptado por el servidor."""
    import mailing
    now=reception_now();final,adi=mailing.review(c,body,now) if review else (body,'plantilla')
    config=mail_pro.settings();card=mail_signature_send(c)
    if account=='facturacion' and os.environ.get('FACTURACION_MAIL_USERNAME','').strip() and os.environ.get('FACTURACION_MAIL_PASSWORD',''):
        # Las facturas salen del buzón de facturación (mismo servidor, credenciales propias en variables de entorno).
        config=dict(config,username=os.environ['FACTURACION_MAIL_USERNAME'].strip(),password=os.environ['FACTURACION_MAIL_PASSWORD'])
    message,recipients=mail_pro.build_message(config,{'to':recipient,'subject':subject,'body':final,'from_name':corporate.settings()['name'],'attachments':attachments or [],'layout':{'title':title}},card if signed and card.get('enabled') else '')
    if outbox_key:
        timestamp=now.isoformat(timespec='seconds')
        c.execute("INSERT INTO mail_outbox(request_key,user_id,status,message_id,created_at,updated_at) VALUES (?,?,'sending',?,?,?) "
                  "ON CONFLICT(request_key) DO UPDATE SET user_id=excluded.user_id,status='sending',message_id=excluded.message_id,"
                  "updated_at=excluded.updated_at", (outbox_key,actor,str(message['Message-ID']),timestamp,timestamp))
    archive_id=mailing.archive(c,kind,order_id,recipient,subject,message,adi,actor,now,[str(item.get('name','')) for item in attachments or []],private)
    # Seguimiento de entrega: un registro por destinatario, con su historial de eventos reales.
    tracked=mail_tracking.start(c,recipients,kind=kind,subject=str(message['Subject'] or subject),now=now,archive_id=archive_id,outbox_key=outbox_key,order_id=order_id,actor_id=actor,
                                sender=config['username'] if outbox_key else '',message_id=str(message['Message-ID']) if outbox_key else '')
    # La copia queda guardada como «preparado» antes de hablar con el servidor de correo.
    c.commit()
    # Los envíos automáticos no se repiten hacia direcciones declaradas inválidas por un rebote permanente.
    refusal=next((reason for reason in (mail_tracking.blocked(c,address) for address in recipients) if reason),'') if actor is None else ''
    try:
        if refusal:raise mail_pro.MailError('destinatario',refusal+' No se reintenta automáticamente: corrige la dirección del destinatario.')
        result=mail_pro.deliver(config,message,recipients)
    except mail_pro.MailError as error:
        def fail(db):
            unconfirmed=bool(outbox_key and error.kind=='sin_confirmacion')
            if outbox_key and not unconfirmed:
                db.execute("UPDATE mail_outbox SET status='failed',updated_at=? WHERE request_key=?",
                           (reception_now().isoformat(timespec='seconds'),outbox_key))
            mailing.mark(db,archive_id,'preparado' if unconfirmed else 'error',str(error),
                         str(message['Message-ID']) if outbox_key else '')
            mail_tracking.failed(db,tracked,error,reception_now())
        try:mail_tracking.settle(c,fail)
        except sqlite3.Error as failure:note_runtime_error('MAIL','/mail/'+kind,failure)
        raise
    message_id=str(message['Message-ID'] or '');sent=reception_now()
    def record(db):
        if outbox_key:
            db.execute("UPDATE mail_outbox SET status='sent',updated_at=? WHERE request_key=?",
                       (sent.isoformat(timespec='seconds'),outbox_key))
        mailing.mark(db,archive_id,'enviado','El servidor de correo aceptó el mensaje.',message_id,sent)
        mail_tracking.accepted(db,tracked,message_id,sent,result)
        if order_id and message_id:
            # Vinculación automática: el mensaje nace unido a su orden y las respuestas del cliente se reconocen por esta referencia.
            db.execute('INSERT OR IGNORE INTO mail_links(message_id,folder,uid,order_id,subject,correspondent,direction,sent_at,created_by,created_at) VALUES (?,?,0,?,?,?,?,?,?,?)',(message_id,'',order_id,subject[:300],recipient,'out',sent.isoformat(timespec='seconds'),actor,sent.isoformat(timespec='seconds')))
    # El servidor de correo ya aceptó el mensaje: si anotarlo falla (conexión con la base cortada) se repite; si aun así no se puede, se
    # registra el fallo técnico. Nunca se informa como no enviado un correo que sí salió.
    try:mail_tracking.settle(c,record)
    except sqlite3.Error as error:note_runtime_error('MAIL','/mail/'+kind,error)
    return {'archive_id':archive_id,'adi':adi,'message_id':message_id}


def invoice_autosend(c,invoice_id,user,now):
    """Al autorizarse una factura se envían su RIDE y su XML desde la cuenta de facturación. En PRUEBAS solo a la dirección de prueba
    configurada (nunca al cliente). Un fallo del correo no cambia la autorización: queda registrado y se puede reenviar."""
    import invoice_documents as docs,invoicing,emission_lock
    if emission_lock.is_locked(c):return {'sent':False,'error':emission_lock.BANNER}
    kind='prueba' if invoicing.TEST_MODE else 'cliente'
    deliver=lambda kind_,title,to,subject,body,files:send_institutional(c,kind_,title,to,subject,body,None,user['id'] if user else None,attachments=files,review=False,account='facturacion')
    try:
        docs.send(c,invoice_id,kind,user,now,deliver);c.commit();return {'sent':True,'kind':kind}
    except (docs.DocumentError,mail_pro.MailError) as error:
        c.rollback();invoicing.event(c,invoice_id,'correo_pendiente','Autorizada, pero el correo automático no salió: %s'%error,now,user);c.commit()
        return {'sent':False,'error':str(error)}


def order_tracking_active(c,oid):
    import order_tracking
    return order_tracking.active(c,oid)


def order_followup_mail(c,oid,data,user,now):
    """Actualización técnica por correo (Mail Pro): texto preparado, evidencias VISIBLES para el cliente elegidas y, si se pide, el PDF del
    presupuesto. «enviado» = aceptado por el servidor de correo; queda en el historial de mensajes y en el archivo de correo de la orden."""
    import order_followups
    order=order_followups._order(c,oid)
    to=str(data.get('recipient','') or order['email'] or '').strip()
    if not re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(\.[^\s@<>.]+)+',to):return 400,{'error':'El cliente no tiene un correo válido.','fields':{'recipient':'Correo no válido.'}}
    if not mail_pro.configured():return 409,{'error':'El correo no está configurado en Mail Pro.'}
    key=str(data.get('request_key','') or '')[:64]
    same=c.execute('SELECT * FROM order_messages WHERE request_key=?',(key,)).fetchone() if key else None
    if same and same['status']!='error':return 200,{'ok':True,'message':dict(same),'duplicate':True}
    try:
        order_followups.message_body(data);order_followups.message_sources(c,oid,data)
    except order_followups.FollowupError as error:return error.status,{'error':str(error),'fields':error.fields}
    ids=[int(x) for x in str(data.get('file_ids','') or '').split(',') if x.isdigit()][:3]
    files=[]
    import order_evidence
    state=order_evidence.states(c,oid)
    for fid in ids:
        if not state.get(fid) or not state[fid]['visible'] or state[fid]['retired']:return 400,{'error':'Solo se envían evidencias marcadas como visibles para el cliente.'}
        name,mime,raw=order_evidence.whole(c,oid,fid)
        files.append({'name':name,'type':mime,'data':base64.b64encode(raw).decode()})
    if str(data.get('quote_id','') or '').isdigit():
        # Solo un presupuesto ya comunicable (no borrador ni cancelado), con la identificación enmascarada como en su envío habitual.
        import quote_pdf
        found=c.execute("SELECT * FROM quotes WHERE id=? AND order_id=? AND deleted_at=''",(int(data['quote_id']),oid)).fetchone()
        if not found or found['status'] in ('borrador','cancelado'):return 400,{'error':'Solo se adjunta un presupuesto enviado o decidido (no un borrador).'}
        document=order_document(c,oid);number=re.sub(r'\D','',str(document.get('identification') or ''))
        pdf=quote_pdf.render(quotes.with_pdf_photos(c,quotes.detail(c,quotes.get(c,found['id']))),dict(document,identification=number[:2]+'*'*max(0,len(number)-2) if number else ''),None)
        files.append({'name':found['code']+'-PRESUPUESTO.pdf','type':'application/pdf','data':base64.b64encode(pdf).decode()})
    body=order_followups.message_body(data)
    subject=order_followups._text(data.get('subject'),150) or 'PC-DOCTOR · Orden %s · %s'%(order['code'],order_followups.TEMPLATES.get(str(data.get('template','')),'Actualización de su servicio'))
    data=dict(data,subject=subject)
    if same:body,subject=same['body'],same['subject'] or subject  # reintento de un fallido: el mismo texto registrado
    try:
        send_institutional(c,'seguimiento',subject,to,subject,body,oid,user['id'],attachments=files,review=False)
        row=order_followups.retry(c,same['id'],'enviado','','',now) if same else order_followups.record(c,oid,dict(data,channel='correo'),user,now,'enviado',recipient=to)[0]
    except mail_pro.MailError as error:
        row=order_followups.retry(c,same['id'],'error','',str(error),now) if same else order_followups.record(c,oid,dict(data,channel='correo'),user,now,'error',error=str(error),recipient=to)[0]
    if row['status']!='error':order_followups.draft_discard(c,oid,user)
    c.commit();audit(c,user['id'],'order_followup_mail',oid)
    return (200 if row['status']=='enviado' else 502),{'ok':row['status']=='enviado','message':row,'error':row['error']}


def send_receipt_mail(c,oid,user,mode):
    """Envía por SMTP el comprobante A4 (con las Políticas de Reparaciones) al correo del cliente y registra el resultado.

    «sent» significa que el servidor de correo aceptó el mensaje, no que el cliente lo haya recibido o leído.
    """
    import repair_policies
    from receipt_pdf import render_receipt
    order=order_document(c,oid)
    if not order:return 404,{'error':'Orden no disponible.'}
    now=reception_now().isoformat(timespec='seconds');policies=repair_policies.load()
    def log(result,detail='',recipient='',sha=''):
        c.execute('INSERT INTO order_receipt_mail(order_id,mode,recipient,result,detail,document_sha256,policies_version,actor_id,created_at) VALUES (?,?,?,?,?,?,?,?,?)',(oid,mode,recipient,result,detail[:300],sha,policies['version'],user['id'],now))
    # El envío automático ocurre una sola vez por orden; los reenvíos son siempre una acción expresa del personal.
    if mode=='auto':
        state=receipt_mail_status(c,oid)
        if not state['auto']:return 200,{'result':'disabled','message':'El envío automático del comprobante está desactivado.'}
        if state['history']:return 200,{'result':'already','message':'El comprobante de esta orden ya fue gestionado.'}
    email=(order.get('email') or '').strip()
    if not email or not re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+',email):
        log('no_email');return 200,{'result':'no_email','message':'Pendiente de envío — Sin correo electrónico. Puedes descargar o imprimir el comprobante.'}
    try:ready=mail_pro.configured()
    except mail_pro.MailError:ready=False
    if not ready:
        log('not_configured','',email);return 200,{'result':'not_configured','message':'El correo del sistema no está configurado: el comprobante no se envió.'}
    pdf=render_receipt(order);sha=hashlib.sha256(pdf).hexdigest()
    body=('Estimado/a '+order['client']+':\n\nLe confirmamos que su equipo ha sido recibido correctamente en nuestro centro de servicio técnico PC-DOCTOR S.A.\n\n'
          'Adjuntamos el comprobante de recepción correspondiente a su orden de reparación N.º '+order['code']+'.\n\n'
          'En este documento podrá consultar la información registrada del equipo, el servicio solicitado y las condiciones de recepción.\n\n'
          'Gracias por confiar en nuestro servicio técnico.\n\nAtentamente,\n\nDepartamento de Servicio Técnico\nPC-DOCTOR S.A.\nwww.ecuadorpcdoctor.com')
    try:
        send_institutional(c,'receipt','Confirmación de recepción',email,'PC-DOCTOR S.A. | Confirmación de recepción — Orden N.º '+order['code'],body,oid,user['id'],
            [{'name':order['code']+'-COMPROBANTE-DE-RECEPCION.pdf','type':'application/pdf','data':base64.b64encode(pdf).decode()}])
    except mail_pro.MailError as error:
        print('receipt-mail',error.kind,flush=True);log('failed',str(error),email,sha)
        return 200,{'result':'failed','message':'La orden está guardada, pero el correo no se pudo enviar: '+str(error)}
    log('sent','El servidor de correo aceptó el mensaje.',email,sha)
    order_workspace.event(c,oid,user['id'],reception_now(),'follow_up','Comprobante de recepción enviado por correo a '+email+'.')
    audit(c,user['id'],'receipt_mail_sent',oid)
    return 200,{'result':'sent','recipient':email,'message':'Comprobante enviado a '+email+'. El servidor de correo aceptó el mensaje.'}


def authorization_mail_status(c,oid):
    row=c.execute('SELECT recipient,result,detail,created_at FROM order_authorization_mail WHERE order_id=? ORDER BY id DESC LIMIT 1',(oid,)).fetchone()
    return dict(row) if row else None


def send_authorization_mail(c,oid,user):
    """Avisa al correo administrativo del sistema de la autorización recién registrada y deja constancia del resultado.

    Un aviso por decisión registrada: si ya se envió el de esta decisión no se repite. «sent» significa que el servidor de
    correo aceptó el mensaje. Nunca interrumpe el registro de la orden.
    """
    order=order_document(c,oid)
    if not order:return None
    technical_access.attach(c,order);consent=order.get('access_revision') or 0
    if not consent:return None
    if c.execute("SELECT 1 FROM order_authorization_mail WHERE order_id=? AND consent_id=? AND result='sent'",(oid,consent)).fetchone():return {'result':'already'}
    now=reception_now()
    def log(result,detail='',recipient=''):
        c.execute('INSERT INTO order_authorization_mail(order_id,consent_id,recipient,result,detail,actor_id,created_at) VALUES (?,?,?,?,?,?,?)',(oid,consent,recipient,result,detail[:300],user['id'],now.isoformat(timespec='seconds')))
    try:ready=mail_pro.configured()
    except mail_pro.MailError:ready=False
    if not ready:
        log('not_configured');return {'result':'not_configured'}
    proof=order.get('access_authorization') or order.get('destructive_authorization');rows=technical_access.summary(order.get('access_authorization'),order.get('destructive_authorization'),order['authorization_profile']['sections'])
    device=' '.join(part for part in (DEVICE_TYPES.get(order.get('type'),order.get('type') or ''),order.get('brand') or '',order.get('model') or '') if part) or 'Equipo sin especificar'
    when=appointments.datetime.fromisoformat(proof['recorded_at']).astimezone(reception.ECUADOR_TZ).strftime('%d/%m/%Y %H:%M') if proof else now.strftime('%d/%m/%Y %H:%M')
    states={state for _,state,_ in rows};overall='Con operaciones NO AUTORIZADAS' if 'denied' in states else 'Autorizado' if states=={'authorized'} else 'Autorizado parcialmente (hay apartados pendientes)' if 'authorized' in states else 'Pendiente'
    body='\n'.join(['PC-DOCTOR S.A. — Autorización registrada','','Orden: '+order['code'],'Cliente: '+order['client'],'Equipo: '+device+(' · Serie '+order['serial'] if order.get('serial') else ''),'Estado: '+overall,'Fecha: '+when+' (Ecuador)','Registrada por: '+((proof or {}).get('operator') or user.get('name') or 'Personal del taller'),'']
        +[title+': '+technical_access.STATE_LABELS[state]+'\n  '+detail for title,state,detail in rows]
        +['','La decisión fue expresada por el cliente y registrada en pantalla por el personal en recepción; no es una firma del cliente.','','Consultar la autorización (requiere iniciar sesión en Órdenes Pro):',public_base_url().rstrip('/')+'/#orders?id='+str(oid)])
    try:
        recipient=mail_pro.settings()['username']
        send_institutional(c,'authorization_notice','Autorización registrada',recipient,'PC-DOCTOR S.A. | Autorización registrada — Orden N.º '+order['code'],body,oid,user['id'],review=False,signed=False)
    except mail_pro.MailError as error:
        print('authorization-mail',error.kind,flush=True);log('failed',str(error));return {'result':'failed','message':str(error)}
    log('sent','El servidor de correo aceptó el mensaje.',recipient)
    order_workspace.event(c,oid,user['id'],now,'follow_up','Aviso de autorización enviado al correo administrativo.')
    return {'result':'sent','recipient':recipient}


PROFILE_PHOTO_LIMIT=300000


def image_kind(content):
    """Tipo real de una imagen según su cabecera (no según lo que diga el navegador). Solo PNG, JPEG y WebP."""
    if content[:8]==b'\x89PNG\r\n\x1a\n':return 'image/png'
    if content[:3]==b'\xff\xd8\xff' and content[-2:]==b'\xff\xd9':return 'image/jpeg'
    if content[:4]==b'RIFF' and content[8:12]==b'WEBP':return 'image/webp'
    return None


def profile_photo_stamp(c,uid):
    row=c.execute('SELECT updated_at FROM user_photos WHERE user_id=?',(uid,)).fetchone()
    return row['updated_at'] if row else ''


def maintenance_deliver(recipient,subject,body):
    """Envío de un recordatorio de mantenimiento por el correo del sistema; lanza MailError si el servidor no lo acepta."""
    with connect() as archive:
        send_institutional(archive,'maintenance','Mantenimiento preventivo',recipient,subject,body,order_from_text(archive,subject,body))


def maintenance_reminders_tick(c,now):
    """Envío periódico sin tarea programada: como mucho cada diez minutos, en horario diurno y por tandas pequeñas."""
    import maintenance_reminders
    if not maintenance_reminders.enabled(c) or not 8<=now.hour<19:return
    last=c.execute("SELECT value FROM system_state WHERE key='maintenance_reminders_tick'").fetchone()
    if last and last['value']>(now-appointments.timedelta(minutes=10)).isoformat(timespec='seconds'):return
    c.execute("INSERT INTO system_state(key,value) VALUES ('maintenance_reminders_tick',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(now.isoformat(timespec='seconds'),));c.commit()
    try:
        if mail_pro.configured():maintenance_reminders.run(c,now,maintenance_deliver)
    except Exception as error:print('maintenance-reminders',type(error).__name__,flush=True)


def stay_deliver(recipient,subject,body):
    """Envío de un aviso de permanencia por el correo del sistema; devuelve el Message-ID aceptado por el servidor."""
    with connect() as archive:
        return send_institutional(archive,'stay','Aviso de permanencia del equipo',recipient,subject,body,order_from_text(archive,subject,body))['message_id']


def send_license_mail(c,kind,data,actor,order_id=None,subject=None,intro=None,today=None):
    """Correo de Licencias Pro (aviso de renovación, información o prueba) con la plantilla corporativa, archivado y con seguimiento de
    entrega. Devuelve {'status': 'enviado'|'error', 'label', 'archive_id', 'error'}. «Enviado» = aceptado por el servidor de correo."""
    import license_mail,mailing
    now=reception_now();config=mail_pro.settings()
    message,title,_=license_mail.build(config,data,today or now.date(),'info' if kind=='license_info' else 'renewal',subject if kind!='license_info' else None,intro if kind!='license_info' else None)
    recipient=data['email'];archive_id=mailing.archive(c,kind,order_id,recipient,title,message,'plantilla',actor,now)
    tracked=mail_tracking.start(c,[recipient],kind=kind,subject=title,now=now,archive_id=archive_id,order_id=order_id,actor_id=actor);c.commit()
    try:
        refusal=mail_tracking.blocked(c,recipient) if actor is None else ''
        if refusal:raise mail_pro.MailError('destinatario',refusal)
        result=mail_pro.deliver(config,message,[recipient])
    except mail_pro.MailError as error:
        try:mail_tracking.settle(c,lambda db:(mailing.mark(db,archive_id,'error',str(error)),mail_tracking.failed(db,tracked,error,reception_now())))
        except sqlite3.Error as failure:note_runtime_error('MAIL','/mail/'+kind,failure)
        return {'status':'error','label':'Error de envío','archive_id':archive_id,'error':str(error)[:300]}
    message_id=str(message['Message-ID'] or '');sent=reception_now()
    try:mail_tracking.settle(c,lambda db:(mailing.mark(db,archive_id,'enviado','El servidor de correo aceptó el mensaje.',message_id,sent),mail_tracking.accepted(db,tracked,message_id,sent,result)))
    except sqlite3.Error as failure:note_runtime_error('MAIL','/mail/'+kind,failure)
    return {'status':'enviado','label':'Aceptado por el servidor de correo','archive_id':archive_id,'error':''}


def no_show_notify(c,row,token,rectify=False):
    """Correo de servicio al cliente: «Reagenda tu cita técnica» (o rectificación si la inasistencia se registró por error), con la
    plantilla institucional y la firma corporativa original. Devuelve (estado, detalle) para el registro del enlace."""
    if not mail_pro.configured():return 'error','El correo del sistema no está configurado.'
    when=appointments.datetime.fromisoformat(row['starts_at']).astimezone(appointments.TZ)
    service=(c.execute('SELECT label FROM appointment_services WHERE code=?',(row['service_code'],)).fetchone() or {'label':'Servicio técnico'})['label']
    if rectify:
        subject='PC-DOCTOR S.A. | Rectificación sobre tu cita técnica'
        lines=['Estimado/a '+row['customer_name']+':','','Le escribimos para rectificar un aviso anterior: por un error en nuestro registro le indicamos que no se registró su asistencia a la cita. Su cita sigue vigente y no necesita reagendarla.','',
               'Número de cita: '+row['public_code'],'Servicio: '+service,'Fecha y hora: '+when.strftime('%d/%m/%Y, %H:%M')+' (hora de Ecuador)','','Disculpe las molestias.']
        link=None
    else:
        link=smart_links.url('cita-tecnica', token)
        subject='PC-DOCTOR S.A. | Reagenda tu cita técnica'
        lines=['Estimado/a '+row['customer_name']+':','','No se registró su asistencia a la cita técnica reservada. Nos gustaría atenderle en otra fecha: puede elegir un nuevo horario disponible desde su enlace privado.','',
               'Número de cita: '+row['public_code'],'Servicio: '+service,'Fecha y hora reservadas: '+when.strftime('%d/%m/%Y, %H:%M')+' (hora de Ecuador)','','[Reagendar mi cita]('+link+')','',
               'El enlace es personal y vence en %d días. Si necesita ayuda, escríbanos por WhatsApp al +593 98 746 0591.'%no_show.settings(c)['link_days']]
    lines+=['','Atentamente,','','Departamento de Servicio Técnico','PC-DOCTOR S.A.']
    try:
        send_institutional(c,'appointment','Reagenda tu cita técnica' if not rectify else 'Rectificación de su cita',row['email'],subject,'\n'.join(lines),None,None,review=False,private=(link,) if link else ())
    except mail_pro.MailError as error:
        return 'error',str(error)[:200]
    return 'enviado','Aceptado por el servidor de correo.'


def no_show_tick(c,now,force=False):
    """Revisión de inasistencias: la tarea diaria y, como mucho cada 5 minutos, la actividad del personal la ejecutan. Idempotente."""
    if not force:
        last=c.execute("SELECT value FROM system_state WHERE key='no_show_tick'").fetchone()
        if last and last['value']>(now-appointments.timedelta(minutes=5)).isoformat(timespec='seconds'):return None
    c.execute("INSERT INTO system_state(key,value) VALUES ('no_show_tick',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(now.isoformat(timespec='seconds'),))
    try:
        summary=no_show.sweep(c,now,no_show_notify)
    except Exception as error:
        # Los errores quedan registrados para revisión administrativa; la tarea no se detiene ni repite cambios.
        audit(c,None,'no_show_error');print('no-show',type(error).__name__,flush=True);return None
    if summary['marked'] or summary['failed']:audit(c,None,'no_show_sweep')
    return summary


def license_notices_tick(c,now):
    """Tarea diaria: crea los avisos de renovación que tocan hoy (hora de Ecuador) y los envía, con reintentos controlados.
    Sin correo configurado o con los avisos desactivados no envía nada."""
    import license_mail
    licenses.tick(c,now);due=license_mail.plan(c,now);c.commit()
    if not due or not mail_pro.configured() or not license_mail.settings(c)['enabled']:return 0
    config=license_mail.settings(c);sent=0
    for notice in due:
        data=license_mail.context(c,notice['unit_id'],notice['days'])
        if not data or data['expires_at']!=notice['expires_at']:
            c.execute("UPDATE license_notices SET status='cancelado',last_error='La licencia cambió de vencimiento' WHERE id=?",(notice['id'],));continue
        result=send_license_mail(c,'license_renewal',data,None,None,config['subject'],config['intro'])
        attempts=notice['attempts']+1;retry=(now+appointments.timedelta(hours=license_mail.RETRY_HOURS*attempts)).isoformat(timespec='seconds')
        c.execute('UPDATE license_notices SET status=?,attempts=?,last_error=?,archive_id=?,sent_at=?,next_retry_at=? WHERE id=?',
                  (result['status'],attempts,result['error'],result['archive_id'],licenses.stamp(now) if result['status']=='enviado' else '',retry if result['status']=='error' else '',notice['id']))
        licenses.event(c,'aviso_enviado' if result['status']=='enviado' else 'aviso_error',now,'Aviso de renovación (%d días) al cliente: %s.'%(notice['days'],result['label']),notice['unit_id'],client=notice['client_id'])
        c.commit();sent+=result['status']=='enviado'
    return sent


def license_sale_mail_lines(c,sale_id,link):
    """Cuerpo del correo de entrega de una venta: número, productos, pagos, enlace privado e instrucciones de activación. Sin claves."""
    sale=license_sales.detail(c,sale_id,reception_now())
    lines=['Estimado/a '+sale['client']+':','','Le confirmamos la entrega de su compra de licencias digitales.','','Número de venta: '+sale['code'],'Fecha de entrega: '+sale['delivered_at'][:10],'']
    for item in sale['items']:lines.append('• %d × %s'%(item['quantity'],item['product_name']))
    lines+=['','Total: '+licenses.usd(sale['total_cents'])+' · Pagado: '+licenses.usd(sale['paid_cents'])+(' · Saldo pendiente: '+licenses.usd(sale['balance_cents']) if sale['balance_cents'] else ''),'',
            'Para consultar sus claves ingrese al siguiente enlace privado (válido %d horas):'%licenses.LINK_HOURS,link,'',
            'Por su seguridad se le pedirá su número de identificación y un código que enviaremos a este correo. Este mensaje no contiene usuarios, contraseñas ni seriales.']
    guides=[]
    for row in c.execute("SELECT i.name,MAX(u.instructions) instructions,MAX(u.download_url) url FROM license_units u JOIN catalog_items i ON i.id=u.product_id WHERE u.sale_id=? AND u.status='entregada' GROUP BY u.product_id ORDER BY i.name",(sale_id,)):
        if row['instructions'] or row['url']:guides+=['',row['name']+':']+([row['instructions'][:600]] if row['instructions'] else [])+(['Descarga oficial: '+row['url']] if row['url'] else [])
    lines+=['','Instrucciones de activación'+(':' if guides else ': instale el programa desde el sitio oficial del fabricante e ingrese la clave que verá en su enlace privado. Si necesita ayuda, escríbanos.')]+guides
    return lines


def license_delivery_reply(c,delivery,token,user,send_mail,sale=None):
    """Enlace privado de la entrega y, si se pide, correo al cliente con el enlace (nunca con credenciales)."""
    link=smart_links.url('licencias', token);row=licenses.delivery_row(c,delivery)
    client=c.execute('SELECT name,email FROM clients WHERE id=?',(row['client_id'],)).fetchone() if row['client_id'] else None
    c.commit();result='not_requested'
    email=(client['email'] or '').strip() if client else ''
    if send_mail:
        result='no_email'
        if re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+',email):
            result='not_configured'
            try:
                if mail_pro.configured():
                    head=license_sale_mail_lines(c,sale,link) if sale else ['Estimado/a '+client['name']+':','','Le confirmamos la entrega de sus licencias digitales.','',
                        'Para consultar sus credenciales ingrese al siguiente enlace privado (válido %d horas):'%licenses.LINK_HOURS,link,'',
                        'Por su seguridad se le pedirá su número de identificación y un código que enviaremos a este correo. Este mensaje no contiene usuarios, contraseñas ni seriales.']
                    body='\n'.join(head+['','Atentamente,','','Departamento de Licencias y Soporte Técnico','PC-DOCTOR S.A.','WhatsApp '+licenses.CONTACT['phone']+' · '+licenses.CONTACT['email']])
                    subject='PC-DOCTOR S.A. | Entrega de licencias · venta '+license_sales.sale_row(c,sale)['code'] if sale else 'PC-DOCTOR S.A. | Entrega de licencias digitales'
                    send_institutional(c,'license','Entrega de licencias digitales',email,subject,body,row['order_id'],user['id'],private=(link,));result='sent'
            except mail_pro.MailError as error:
                print('license-mail',error.kind,flush=True);result='failed'
    return {'ok':True,'delivery':delivery,'link':link,'mail':result,'expires_at':licenses.delivery_row(c,delivery)['token_expires_at'],'has_email':bool(email)}


def send_verification_code(recipient,code,minutes,where,context=''):
    """Correo corporativo con un código de un solo uso, por el buzón del sistema. Lanza MailError si el servidor no lo acepta."""
    import verification_mail
    config=mail_pro.settings()
    mail_pro.deliver(config,verification_mail.build(config,recipient,code,minutes,where,context),[recipient])


def extension_deliver(recipient,subject,body,order_id=None):
    """Aviso de prórroga por el correo del sistema (plantilla institucional, archivado y vinculado a la orden); devuelve el Message-ID."""
    with connect() as archive:
        return send_institutional(archive,'prorroga','Prórroga del plazo de retiro',recipient,subject,body,order_id)['message_id']


def extension_reminders_tick(c,now):
    """Recordatorios antes del nuevo plazo de una prórroga (solo si administración los activó), sin tarea programada: como mucho cada diez
    minutos, en horario diurno y por tandas pequeñas. Cada aviso se registra una sola vez por prórroga y anticipación."""
    import order_extensions
    if not 8<=now.hour<19 or not order_extensions.ready(c) or not order_extensions.settings(c)['reminders']:return
    last=c.execute("SELECT value FROM system_state WHERE key='extension_reminders_tick'").fetchone()
    if last and last['value']>(now-appointments.timedelta(minutes=10)).isoformat(timespec='seconds'):return
    c.execute("INSERT INTO system_state(key,value) VALUES ('extension_reminders_tick',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(now.isoformat(timespec='seconds'),));c.commit()
    try:
        if not mail_pro.configured():return
        ids=order_extensions.plan_reminders(c,now);c.commit()
        for nid in ids[:3]:order_extensions.send_mail(c,nid,now,extension_deliver)
    except Exception as error:print('extension-reminders',type(error).__name__,flush=True)


def stay_reminders_tick(c,now):
    """Avisos de permanencia sin tarea programada: como mucho cada diez minutos, en horario diurno y por tandas pequeñas."""
    import stay_reminders
    if not stay.settings(c)['mail'] or not 8<=now.hour<19:return
    last=c.execute("SELECT value FROM system_state WHERE key='stay_reminders_tick'").fetchone()
    if last and last['value']>(now-appointments.timedelta(minutes=10)).isoformat(timespec='seconds'):return
    c.execute("INSERT INTO system_state(key,value) VALUES ('stay_reminders_tick',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(now.isoformat(timespec='seconds'),));c.commit()
    try:
        if mail_pro.configured():stay_reminders.run(c,now,stay_deliver)
    except Exception as error:print('stay-reminders',type(error).__name__,flush=True)


def client_authorization_auto(c):
    row=c.execute("SELECT value FROM system_state WHERE key='client_authorization_auto'").fetchone()
    return bool(row and row['value']=='on')


def send_client_authorization(c,oid,user):
    """Crea el enlace de autorización del cliente y lo envía a su correo con un código QR. Devuelve el resultado para el personal.

    El enlace solo se entrega aquí: en la base queda únicamente su huella. Un fallo del correo no borra el enlace creado."""
    import client_authorization
    order=order_document(c,oid)
    if not order:return 404,{'error':'Orden no disponible.'}
    try:ready=mail_pro.configured()
    except mail_pro.MailError:ready=False
    if not ready:return 409,{'error':'El correo del sistema no está configurado: no se puede enviar el enlace al cliente.'}
    now=reception_now()
    try:token=client_authorization.create(c,order,user,now)
    except client_authorization.AuthorizationError as error:return 400,{'error':str(error)}
    url=client_authorization.link(token);c.commit()
    body=('Estimado/a '+order['client']+':\n\nPara continuar con el servicio de su equipo (orden N.º '+order['code']+') necesitamos su autorización.\n\n'
          'Abre este enlace seguro y sigue los pasos. '+public_identity.instruction(public_identity.kind(order.get('identification'), order.get('document_type'))).rstrip('.')+'. Luego ingresa el código que enviaremos a este mismo correo:\n\n'+url+'\n\n'
          'También puede escanear el código QR adjunto. El enlace es personal y caduca en '+str(client_authorization.EXPIRES_DAYS)+' días. Si usted no solicitó este servicio, ignore este mensaje.\n\n'
          'Atentamente,\n\nDepartamento de Servicio Técnico\nPC-DOCTOR S.A.')
    try:
        send_institutional(c,'client_authorization','Autorización de servicio',order['email'],'PC-DOCTOR S.A. | Autorización de servicio — Orden N.º '+order['code'],body,oid,user['id'] if user else None,
            [{'name':order['code']+'-QR-AUTORIZACION.png','type':'image/png','data':base64.b64encode(qr_image(url,'png')).decode()}],private=(url,));result='sent'
    except mail_pro.MailError as error:
        print('client-authorization-mail',error.kind,flush=True);result='failed: '+str(error)[:200]
    c.execute('UPDATE client_authorizations SET mail_result=? WHERE token_hash=?',(result,client_authorization.digest(token)))
    if result=='sent':order_workspace.event(c,oid,user['id'] if user else None,now,'follow_up','Enlace de autorización enviado al correo del cliente.')
    return 200,{'result':'sent' if result=='sent' else 'failed','message':'Enlace enviado al correo del cliente.' if result=='sent' else 'El enlace se creó, pero el correo no se pudo enviar: '+result[8:],'url':url,'authorization':client_authorization.summary(c,oid)}


def content_disposition(filename):
    """Nombre de descarga: versión ASCII para cualquier navegador y, si tiene espacios o tildes, el nombre exacto en UTF-8 (RFC 5987)."""
    import unicodedata
    from urllib.parse import quote
    plain=''.join(ch for ch in unicodedata.normalize('NFD',filename) if not unicodedata.combining(ch));safe=re.sub(r'[^A-Za-z0-9._-]','-',plain)
    header='inline; filename="'+safe+'"'
    if safe!=filename:header+="; filename*=UTF-8''"+quote(filename,safe='')
    return header


def resend_delivery(c,row,address,user):
    """«Corregir destinatario y reenviar»: un intento NUEVO vinculado al original, que queda tal cual con su motivo de fallo.

    Correos del sistema: se recompone el mismo texto archivado con la plantilla y la firma vigentes. Mensajes de Mail Pro: se reenvía
    la copia exacta guardada en Enviados (con sus adjuntos) solo al destinatario corregido. Devuelve (estado HTTP, respuesta)."""
    import mailing,email
    from email import policy
    from email.utils import formatdate,make_msgid
    config=mail_pro.settings();now=reception_now()
    if row['archive_id']:
        archived=c.execute('SELECT * FROM mail_archive WHERE id=?',(row['archive_id'],)).fetchone()
        body,signed=archived['body_text'],False
        if '\n-- \n' in body:body,signed=body.split('\n-- \n',1)[0].rstrip(),True
        card=mail_signature_send(c)
        message,recipients=mail_pro.build_message(config,{'to':address,'subject':archived['subject'],'body':body,'from_name':corporate.settings()['name'],'layout':{'title':mailing.LABELS.get(archived['kind'],archived['subject'])}},card if signed and card.get('enabled') else '')
        archive_id=mailing.archive(c,archived['kind'],archived['order_id'],address,archived['subject'],message,archived['adi'],user['id'],now)
        outbox=''
    else:
        client=mail_pro.open_imap()
        try:
            folders=mail_pro.list_folders(client);sent=mail_pro.by_role(folders,'sent')
            found=None
            if sent:
                client.select(mail_pro.quoted(sent),readonly=True)
                code,data=client.uid('SEARCH',None,'HEADER','Message-ID',row['message_id'])
                uids=(data[0] or b'').split() if code=='OK' and data else []
                if uids:
                    code,data=client.uid('FETCH',uids[-1],'(BODY.PEEK[])')
                    raw=next((part[1] for part in data or [] if isinstance(part,tuple)),None)
                    found=email.message_from_bytes(raw,policy=policy.default) if raw else None
        finally:mail_pro.close_imap(client)
        if not found:return 409,{'error':'No se encontró la copia del mensaje original en la carpeta Enviados: redáctalo de nuevo para el destinatario corregido.'}
        for header in ('To','Cc','Bcc','Message-ID','Date','In-Reply-To','References','X-OrdenesPro-Resend-Of'):
            del found[header]
        found['To']=address;found['Date']=formatdate(localtime=True);found['Message-ID']=make_msgid(domain=config['username'].split('@')[-1]);found['X-OrdenesPro-Resend-Of']=row['message_id']
        message,recipients,archive_id,outbox=found,[address],None,'reenvio-'+str(row['id'])+'-'+secrets.token_hex(4)
    tracked=mail_tracking.start(c,recipients,kind=row['kind'],subject=str(message['Subject'] or row['subject']),now=now,archive_id=archive_id,outbox_key=outbox,order_id=row['order_id'],actor_id=user['id'],retry_of=row['id'])
    # Solo se añade un evento al historial del intento original: su estado, código y motivo no cambian.
    mail_tracking.note(c,row['id'],row['status'],'reenvio','personal',('Reenviado a '+address+' por '+user['name']+' (nuevo intento).')[:300],now,'resend:'+str(row['id'])+':'+str(next(iter(tracked.values()))))
    c.execute("UPDATE mail_deliveries SET resolved_at=?,resolved_by=? WHERE id=? AND resolved_at=''",(now.isoformat(timespec='seconds'),user['id'],row['id']))
    c.commit()
    try:result=mail_pro.deliver(config,message,recipients)
    except mail_pro.MailError as error:
        def lost(db):
            if archive_id:mailing.mark(db,archive_id,'error',str(error))
            mail_tracking.failed(db,tracked,error,reception_now());audit(db,user['id'],'mail_resend_failed')
        try:mail_tracking.settle(c,lost)
        except sqlite3.Error as failure:note_runtime_error('MAIL','/mail/resend',failure,user)
        return 200,{'ok':False,'error':'No se reenvió: '+str(error),'id':next(iter(tracked.values()))}
    message_id=str(message['Message-ID'] or '')
    def done(db):
        if archive_id:mailing.mark(db,archive_id,'enviado','El servidor de correo aceptó el mensaje.',message_id,reception_now())
        mail_tracking.accepted(db,tracked,message_id,reception_now(),result)
    try:mail_tracking.settle(c,done)
    except sqlite3.Error as failure:note_runtime_error('MAIL','/mail/resend',failure,user)
    if not archive_id:
        try:
            client=mail_pro.open_imap();sent=mail_pro.by_role(mail_pro.list_folders(client),'sent')
            if sent:mail_pro.store(client,sent,message,'(\\Seen)')
            mail_pro.close_imap(client)
        except Exception:pass
    audit(c,user['id'],'mail_resent');c.commit()
    return 200,{'ok':True,'id':next(iter(tracked.values())),'status':c.execute('SELECT status FROM mail_deliveries WHERE id=?',(next(iter(tracked.values())),)).fetchone()['status']}


DEFAULT_CSP="default-src 'self'; media-src 'self' blob:; frame-src 'self' blob: https://challenges.cloudflare.com; script-src 'self' https://challenges.cloudflare.com; style-src 'self'; img-src 'self' blob:; connect-src 'self' https://challenges.cloudflare.com https://api.openai.com; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"


def note_runtime_error(method,path,error,user=None,status=500):
    """ADI AutoCare: registra el error de ejecución clasificado (sin datos de la petición). Nunca interrumpe la respuesta."""
    try:
        import autocare
        print('runtime-error',method,re.sub(r'/\d+','/:id',path.split('?',1)[0]),type(error).__name__,getattr(error,'operation',''),flush=True)
        with connect() as log:autocare.record_error(log,method,path,error,reception_now(),user=user,status=status)
    except Exception as failure:print('autocare registro',type(failure).__name__,flush=True)


def claim_slot(c,key,seconds):
    """Reserva atómica y temporal (p. ej. un envío en curso): False si otra petición ya la tiene. Caduca sola si la petición se corta."""
    now=time.time()
    taken=c.execute('INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value WHERE CAST(system_state.value AS REAL)<?',(key,str(now+seconds),now)).rowcount
    c.commit();return taken>0


def release_slot(key):
    try:
        with connect() as db:db.execute('DELETE FROM system_state WHERE key=?',(key,))
    except sqlite3.Error as error:print('slot',type(error).__name__,flush=True)


def mail_signature_send(c):
    # Firma corporativa del buzón remitente lista para ENVIAR (incluye los bytes de la firma gráfica original si está activa).
    return mail_pro.load_signature(c,mail_pro.settings()['username'])


def mail_signature_card(c):
    # La misma firma para MOSTRAR o responder al navegador: sus datos y las medidas de la imagen, nunca sus bytes.
    return mail_pro.public_signature(mail_signature_send(c))


def mail_signature(c):
    row=c.execute("SELECT value FROM system_state WHERE key='mail_signature'").fetchone()
    return row['value'] if row else corporate.settings()['name']+'\n'+corporate.settings()['specialty']+'\nWhatsApp '+corporate.settings()['whatsapp']


def registration_enabled():
    """El alta pública de cuentas se retiró (12/10/2026): las cuentas las crea administración desde Gestión de Usuarios y Accesos."""
    return False


INVITE_HOURS=72


def access_link(c,uid,hours=INVITE_HOURS):
    """Enlace temporal de un solo uso para que la persona establezca su propia contraseña. Sustituye a cualquier enlace anterior."""
    base=os.getenv('APP_URL','http://127.0.0.1:8010').rstrip('/')
    if urlsplit(base).scheme!='https' and urlsplit(base).hostname not in ('127.0.0.1','localhost'):raise RuntimeError('La invitación requiere HTTPS')
    token=secrets.token_urlsafe(32)
    c.execute('DELETE FROM reset_tokens WHERE user_id=?',(uid,))
    c.execute('INSERT INTO reset_tokens VALUES (?,?,?)',(digest(token),uid,int(time.time())+hours*3600))
    return base+'/reset?token='+token


def send_access_mail(email,name,url,invite=True,hours=INVITE_HOURS):
    """Correo de invitación o de restablecimiento de acceso. Nunca incluye contraseñas: solo el enlace temporal."""
    company=corporate.settings();e=html.escape
    title='Activa tu cuenta de Órdenes Pro' if invite else 'Restablece tu acceso a Órdenes Pro'
    lead=('Administración de '+company['name']+' creó una cuenta para ti en Órdenes Pro.' if invite else 'Administración de '+company['name']+' generó un enlace para que restablezcas tu acceso a Órdenes Pro.')
    text='\n'.join([company['name'],'',title,'','Hola, '+name+':',lead,'','Establece tu contraseña desde este enlace:',url,'','El enlace caduca en %d horas y solo puede usarse una vez. Nadie conoce tu contraseña: la eliges tú.'%hours,'Si no esperabas este mensaje, ignóralo.','',company['name'],company['website']])
    font="font-family:'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
    import verification_mail
    markup=('<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"></head><body style="margin:0;padding:0;background-color:#eef2f8">'
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#eef2f8"><tr><td align="center" style="padding:28px 12px">'
            '<table role="presentation" width="560" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:560px;background-color:#ffffff;border:1px solid #d9e2ef;border-radius:14px">'
            '<tr><td align="center" style="padding:26px 24px 14px"><div style="font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:18px;letter-spacing:2px;font-weight:bold;color:#1d5fb0;">PC-DOCTOR S.A.</div>'
            '<div style="'+font+';font-size:18px;line-height:24px;font-weight:700;color:#143f77;padding-top:10px">'+e(company['name'])+'</div></td></tr>'
            '<tr><td style="padding:0 24px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td height="3" bgcolor="#143f77" style="height:3px;line-height:3px;font-size:0">&nbsp;</td><td width="64" height="3" bgcolor="#d94049" style="width:64px;height:3px;line-height:3px;font-size:0">&nbsp;</td></tr></table></td></tr>'
            '<tr><td align="center" style="padding:26px 28px 6px"><h1 style="margin:0;'+font+';font-size:22px;line-height:30px;color:#102744">'+e(title)+'</h1>'
            '<p style="margin:12px 0 0;'+font+';font-size:15px;line-height:23px;color:#33435a">Hola, '+e(name)+'.<br>'+e(lead)+'</p></td></tr>'
            '<tr><td align="center" style="padding:20px 28px 8px"><a href="'+e(url)+'" style="display:inline-block;background-color:#2359ac;color:#ffffff;'+font+';font-size:15px;font-weight:700;text-decoration:none;padding:13px 26px;border-radius:10px">Establecer mi contraseña</a></td></tr>'
            '<tr><td align="center" style="padding:8px 28px 4px;'+font+';font-size:13px;line-height:21px;color:#4a5a70">El enlace caduca en <strong style="color:#102744">%d horas</strong> y solo puede usarse una vez.<br>Nadie conoce tu contraseña: la eliges tú.</td></tr>'%hours+
            '<tr><td style="padding:16px 28px 6px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#fff7f7" style="border-left:3px solid #d94049"><tr><td style="padding:11px 14px;'+font+';font-size:13px;line-height:20px;color:#4a5a70">Si no esperabas este mensaje, ignóralo. Si el botón no funciona, copia este enlace en tu navegador:<br><span style="word-break:break-all;color:#2359ac">'+e(url)+'</span></td></tr></table></td></tr>'
            '<tr><td align="center" style="padding:20px 28px 24px;border-top:1px solid #e3e9f1;'+font+';font-size:12px;line-height:19px;color:#68768a"><strong style="color:#143f77">'+e(company['name'])+'</strong><br>'+e(re.sub(r'^https?://|/$','',company['website']))+'<br>Mensaje automático de seguridad de Órdenes Pro.</td></tr>'
            '</table></td></tr></table></body></html>')
    send_security_mail(email,('Activa tu cuenta' if invite else 'Restablece tu acceso')+' | '+company['name'],text,markup)


def deliver_access(c,uid,email,name,invite):
    """Genera el enlace y lo envía. Devuelve (resultado, enlace): el enlace solo se entrega a administración cuando el correo no pudo salir."""
    url=access_link(c,uid);c.commit()
    if not security_mail_ready():return 'unavailable',url
    try:send_access_mail(email,name,url,invite)
    except (OSError,RuntimeError,smtplib.SMTPException,mail_pro.MailError):return 'failed',url
    return 'sent',''


def bot_required(c, ip_key):
    row=c.execute('SELECT count FROM attempts WHERE bucket=? AND expires>?',(ip_key,int(time.time()))).fetchone()
    return bool(os.getenv('TURNSTILE_SITE_KEY') and os.getenv('TURNSTILE_SECRET_KEY') and row and row[0]>=2)


def login_lockout_window():
    try:return max(900,min(86400,int(os.getenv('LOGIN_LOCKOUT_SECONDS','900'))))
    except ValueError:return 900

def auth_event(c,account_hash,ip_hash,result):
    account_key='login-user:'+account_hash;ip_key='login-ip:'+ip_hash
    account=c.execute('SELECT count FROM attempts WHERE bucket=?',(account_key,)).fetchone()
    ip=c.execute('SELECT count FROM attempts WHERE bucket=?',(ip_key,)).fetchone()
    c.execute('INSERT INTO login_attempt_events(account_hash,ip_hash,result,account_attempt,ip_attempt,created_at) VALUES (?,?,?,?,?,?)',(account_hash,ip_hash,result,account[0] if account else 0,ip[0] if ip else 0,int(time.time())))
    c.execute('DELETE FROM login_attempt_events WHERE created_at<?',(int(time.time())-90*86400,))


# Cierre por inactividad: una sesión sin actividad real de la persona durante IDLE_SECONDS deja de ser válida en el servidor.
# El navegador avisa IDLE_WARNING segundos antes. Las sesiones con «Recordar mi sesión» no caducan por inactividad: duran hasta 30 días.
IDLE_SECONDS = 15*60
IDLE_WARNING = 2*60
# El navegador lleva la cuenta exacta y avisa al servidor de la actividad como mucho una vez por minuto: el servidor concede ese margen
# antes de invalidar la sesión por su cuenta, para no cortar a quien todavía ve la cuenta atrás.
IDLE_GRACE = 75
# Esperas progresivas tras intentos fallidos consecutivos (segundos según el número de fallos acumulados).
LOGIN_WAITS = {2:3, 3:8, 4:20}
LOGIN_USER_MAX = 50
LOGIN_EMAIL_MAX = 254
PASSWORD_MAX = 128          # contraseñas nuevas
PASSWORD_LOGIN_MAX = 256    # el acceso sigue aceptando las contraseñas que ya existían


def login_wait(c, keys):
    """Segundos que faltan para poder volver a intentar el acceso con esta cuenta u origen."""
    now=int(time.time());left=0
    for key in keys:
        row=c.execute('SELECT expires FROM attempts WHERE bucket=? AND expires>?',('wait:'+key,now)).fetchone()
        if row:left=max(left,row[0]-now)
    return left


def login_risky(c, keys):
    """Hay fallos recientes con esta cuenta u origen: se exige la verificación adicional (prueba de trabajo de un solo uso)."""
    now=int(time.time())
    return any((c.execute('SELECT count FROM attempts WHERE bucket=? AND expires>?',(key,now)).fetchone() or [0])[0]>=2 for key in keys)


def make_session(c, user_id, remember=False, agent=''):
    """Sesión nueva. «Recordar mi sesión» la mantiene hasta remember_days (máximo 30) aunque se cierre el navegador; una sesión normal
    dura como mucho session_hours, termina al cerrar el navegador y se cierra tras IDLE_SECONDS sin actividad."""
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    policy=auth_policy(c)
    age = min(policy['remember_days'],30)*86400 if remember else policy['session_hours']*3600
    now=int(time.time())
    c.execute('DELETE FROM sessions WHERE expires<? OR (remember=0 AND last_activity<?)', (now,now-IDLE_SECONDS-IDLE_GRACE))
    browser,system=trusted_devices.describe(agent)
    c.execute('INSERT INTO sessions(token_hash,user_id,csrf,expires,last_activity,remember,created_at,device) VALUES (?,?,?,?,?,?,?,?)', (digest(token), user_id, csrf, now+age, now, 1 if remember else 0, now, browser+' en '+system))
    return token, csrf, age


def dispatch_security_job(job):
    # SMTP nunca forma parte del tiempo de respuesta público: evita enumeración por latencia.
    thread=threading.Thread(target=job,daemon=True,name='security-mail');thread.start()
    # En funciones sin servidor el proceso se congela al responder y el hilo no llega a enviar: allí se espera al envío.
    if os.getenv('VERCEL'):thread.join(15)


def deliver_reset(email, token, uid):
    try:
        send_reset(email,token)
        with connect() as c:audit(c,uid,'reset_email_sent')
    except (OSError,RuntimeError,smtplib.SMTPException):
        with connect() as c:
            c.execute('DELETE FROM reset_tokens WHERE token_hash=?',(digest(token),))
            audit(c,None,'reset_delivery_failed')


def deliver_change_notice(email, uid):
    try:
        send_security_mail(email,'Contraseña actualizada — PC-DOCTOR S.A.','PC-DOCTOR S.A.\nTu contraseña de Órdenes Pro se ha actualizado. Se cerraron todas las sesiones. Si no realizaste el cambio, contacta a administración inmediatamente.')
        result='password_change_notified'
    except (OSError,RuntimeError,smtplib.SMTPException):
        result='password_notification_failed'
    with connect() as c:audit(c,uid,result)


def security_mail_ready():
    """El correo de seguridad (recuperación de contraseña, avisos de cuenta) puede salir por SMTP_* o, si no está definido, por el correo del sistema (MAIL_*)."""
    if all(os.getenv(name) for name in ('SMTP_HOST','SMTP_FROM','SMTP_USER','SMTP_PASSWORD')):return 'smtp'
    try:return 'mail' if mail_pro.configured() else ''
    except mail_pro.MailError:return ''


def send_security_mail(email, subject, text, markup=None):
    route=security_mail_ready()
    if route=='mail':
        # Mismo buzón que usa Mail Pro: evita depender de una segunda configuración de correo.
        config=mail_pro.settings()
        message,recipients=mail_pro.build_message(config,{'to':email,'subject':subject,'body':text,'from_name':corporate.settings()['name']},'')
        try:mail_pro.deliver(config,message,recipients)
        except mail_pro.MailError as error:raise RuntimeError('No se pudo enviar el correo de seguridad: '+str(error))
        return
    host, sender = os.getenv('SMTP_HOST'), os.getenv('SMTP_FROM')
    if route!='smtp':
        raise RuntimeError('SMTP autenticado no configurado')
    msg=EmailMessage()
    msg['Subject'], msg['From'], msg['To']=subject,sender,email
    msg.set_content(text)
    if markup:msg.add_alternative(markup,subtype='html')
    with smtplib.SMTP(host,int(os.getenv('SMTP_PORT','587')),timeout=15) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD'])
        smtp.send_message(msg)


def send_reset(email, token):
    base=os.getenv('APP_URL','http://127.0.0.1:8010').rstrip('/')
    if urlsplit(base).scheme!='https' and urlsplit(base).hostname not in ('127.0.0.1','localhost'):
        raise RuntimeError('La recuperación requiere HTTPS')
    url=base+'/reset?token='+token
    text=f'PC-DOCTOR S.A.\nSolicitaste recuperar el acceso a Órdenes Pro.\n{url}\nEl enlace vence en 20 minutos y es de un solo uso. Si no realizaste esta solicitud, ignora el mensaje.'
    markup=f'<html lang="es"><body style="font-family:Arial;color:#142239"><h1>PC-DOCTOR S.A.</h1><h2>Recupera tu acceso a Órdenes Pro</h2><p>Recibimos una solicitud para restablecer tu contraseña.</p><p><a style="background:#2359ac;color:white;padding:14px;display:inline-block" href="{html.escape(url,quote=True)}">Restablecer contraseña</a></p><p>Este enlace vence en 20 minutos y solo se puede usar una vez.</p><p>Si no realizaste la solicitud, ignora este mensaje.</p></body></html>'
    send_security_mail(email,'Restablecer contraseña — PC-DOCTOR S.A.',text,markup)


# Órdenes de Reparación Premium 6.0: grupos de estados de los indicadores. Todos los estados existentes pertenecen a un solo grupo.
ORDER_GROUPS = {'diagnostico': ('pendiente', 'diagnostico', 'revision_recurrente'), 'aprobar': ('presupuesto', 'esperando_cliente'),
                'reparacion': ('reparacion', 'esperando_repuesto', 'pruebas'), 'retirar': ('listo', 'espera_entrega'), 'entregadas': ('entregado',)}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # No registrar URL de recuperación, contraseñas, tokens ni datos personales.
        pass

    def smart_link_response(self, status, body, content_type):
        service = getattr(self, 'smart_link_service', '')
        headers = [('X-Robots-Tag', 'noindex, nofollow, noarchive')] if service else []
        location = getattr(self, 'smart_link_location', '')
        if status == 303 and location:
            headers.append(('Location', location))
        if service and status == 200 and isinstance(body, str) and content_type.startswith('text/html'):
            body = smart_links.decorate(body, service)
        return body, headers

    QUOTE_COOKIE = 'pcdoctor_pres'
    PREVIEW_AGENTS = ('whatsapp', 'facebookexternalhit', 'facebot', 'twitterbot', 'telegrambot', 'slackbot', 'linkedinbot', 'discordbot', 'skypeuripreview')

    def quote_alias(self):
        """Presupuesto con dirección limpia (v1.24.1): /presupuesto/<número de orden>[/pago|/documento.pdf|/imagen/N].
        · El enlace enviado (/presupuesto/<orden>/<identificador>) se verifica, guarda el identificador en una cookie protegida (HttpOnly,
          SameSite=Lax, solo para /presupuesto/<orden>) y lleva al navegador a la dirección limpia, como /seguimiento.
        · La dirección limpia solo abre con esa cookie y si el identificador pertenece a ESA orden: escribir un número de orden no muestra nada.
        · Los enlaces anteriores /presupuesto/<identificador> siguen funcionando. Devuelve True si ya respondió (redirección)."""
        self.quote_alias_parts = None
        path, query = urlsplit(self.path).path, urlsplit(self.path).query
        parts = smart_links.split_quote_alias(path)
        clean = None if parts else re.fullmatch(r'/presupuesto/(' + smart_links.ORDER_CODE + r')(/pago|/documento\.pdf|/imagen/[0-9]{1,9})?', path)
        if not parts and not clean:
            return False
        code, token, rest = parts if parts else (clean[1], '', clean[2] or '')
        if not token:
            jar = self.request_cookies()
            token = jar[self.QUOTE_COOKIE].value if self.QUOTE_COOKIE in jar else ''
        found = None
        if re.fullmatch(r'[A-Za-z0-9_-]{30,80}', token or ''):
            try:
                with connect() as c:
                    found = c.execute('SELECT o.code FROM quote_links l JOIN quotes q ON q.id=l.quote_id JOIN orders o ON o.id=q.order_id WHERE l.token_hash=?', (digest(token),)).fetchone()
            except Exception:
                found = None
        if not found or found[0] != code:
            self.path = '/presupuesto/' + '0' * 40 + rest  # sin enlace válido para ESA orden: misma respuesta que un enlace inexistente
            return False
        agent = (self.headers.get('User-Agent', '') or '').lower()
        if parts and getattr(self, 'command', '') == 'GET' and self.browser_navigation() and not any(bot in agent for bot in self.PREVIEW_AGENTS):
            secure = '; Secure' if self.secure_cookies() else ''
            cookie = '%s=%s; Path=/presupuesto/%s; HttpOnly; SameSite=Lax; Max-Age=%d%s' % (self.QUOTE_COOKIE, token, code, 30 * 86400, secure)
            self.smart_link_location = '/presupuesto/' + code + rest + ('?' + query if query else '')
            self.reply(303, b'', 'text/plain; charset=utf-8', cookie=[cookie])
            return True
        self.quote_alias_parts = (code, token)
        self.path = '/presupuesto/' + token + rest + ('?' + query if query else '')
        return False

    def reply(self, status, body, content_type='application/json; charset=utf-8', cookie=None, filename=None):
        parts = getattr(self, 'quote_alias_parts', None)
        if parts and isinstance(body, (str, bytes)) and str(content_type).startswith('text/html'):
            # Los botones y formularios de la página conservan el número de orden en la dirección.
            old, new = '/presupuesto/' + parts[1], '/presupuesto/' + parts[0]  # botones y formularios con la dirección limpia
            body = body.replace(old, new) if isinstance(body, str) else body.replace(old.encode(), new.encode())
        body, extra_headers = self.smart_link_response(status, body, content_type)
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        # Nombre con el número real de la orden cuando el documento se guarda o descarga desde el navegador.
        if filename:self.send_header('Content-Disposition',content_disposition(filename))
        self.send_header('Content-Length', str(len(body)))
        # Por defecto nada se guarda en caché; una respuesta puede fijar su política una sola vez (se reinicia tras enviarla).
        policy,self.cache_policy=getattr(self,'cache_policy',None),None
        self.send_header('Cache-Control', policy or 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', getattr(self,'content_policy',None) or DEFAULT_CSP)
        for key, value in extra_headers:
            self.send_header(key, value)
        if cookie:
            for value in (cookie if isinstance(cookie, (list, tuple)) else [cookie]):
                self.send_header('Set-Cookie', value)
        self.end_headers()
        self.wfile.write(body)

    def cookie(self, token, age=None):
        value = f'pcdoctor_session={token}; Path=/; HttpOnly; SameSite=Strict'
        if self.secure_cookies():
            value += '; Secure'
        if age is not None:
            value += f'; Max-Age={age}'
        return value

    def session(self, c):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get('Cookie', ''))
            token = cookies['pcdoctor_session'].value if 'pcdoctor_session' in cookies else ''
        except Exception:
            token = ''
        now=int(time.time())
        # Las sesiones recordadas no caducan por inactividad (sí al llegar a su vencimiento, de 30 días como máximo).
        return c.execute('SELECT u.id,u.username,u.name,u.email,u.role,s.csrf,s.remember FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>? AND (s.remember=1 OR s.last_activity IS NULL OR s.last_activity>?) AND u.active=1', (digest(token), now, now-IDLE_SECONDS-IDLE_GRACE)).fetchone(), token

    def secure_cookies(self):
        return os.getenv('SESSION_SECURE', 'false').lower() == 'true' or urlsplit(os.getenv('APP_URL','')).scheme=='https'

    def trust_token(self):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get('Cookie', ''))
            return cookies[trusted_devices.COOKIE].value if trusted_devices.COOKIE in cookies else ''
        except Exception:
            return ''

    def agent(self):
        return (self.headers.get('User-Agent') or '')[:400]

    def page(self, name):
        content = (ROOT / 'templates' / name).read_text()
        notice = '' if production_enabled() else '<p class="evaluation-notice">Esta versión es de evaluación. Utiliza únicamente datos ficticios.</p>'
        with connect() as c:minimum=auth_policy(c)['password_min']
        content = content.replace('{{password_min}}',str(minimum)).replace('{{access_environment}}','ACCESO SEGURO' if production_enabled() else 'ENTORNO LOCAL')
        content = content.replace('{{turnstile_sitekey}}',html.escape(os.getenv('TURNSTILE_SITE_KEY',''),quote=True) if bot_always() else '').replace('{{captcha_mode}}',captcha_mode())
        content = content.replace('{{register_captcha}}','local' if captcha_mode()=='local' else '').replace('{{register_hidden}}','' if registration_enabled() else ' hidden')
        try:installed=versioning.load()['releases'][0]['version']
        except (versioning.RegistryError,IndexError):installed='—'
        pending=''
        try:
            with connect() as c:row=c.execute("SELECT value FROM system_state WHERE key='available_update'").fetchone()
            if row and installed!='—' and versioning.parse(json.loads(row['value'])['version'])>versioning.parse(installed):pending=json.loads(row['value'])['version']
        except (sqlite3.Error,ValueError,KeyError,versioning.RegistryError):pending=''
        # Con una versión posterior detectada, el indicador lo señala antes de iniciar sesión.
        content = content.replace('{{release_class}}',' has-update' if pending else '').replace('{{release_aria}}',', actualización disponible '+html.escape(pending) if pending else '').replace('{{release_note}}','<span class="release-pending">Actualización disponible · v'+html.escape(pending)+'</span>' if pending else '')
        content = content.replace('{{app_version}}',html.escape(installed))
        try:published=versioning.load()['releases'][0]['date'][:10];published='/'.join(reversed(published.split('-')))
        except (versioning.RegistryError,IndexError,KeyError):published=''
        content = content.replace('{{app_date}}',html.escape(published))
        content = content.replace('{{evaluation_notice}}', notice).replace('{{environment_label}}', 'Servicio técnico' if production_enabled() else 'Evaluación local · Usa datos ficticios')
        self.reply(200, content, 'text/html; charset=utf-8')

    def portal_session(self,c,token):
        """Sesión verificada del portal para el enlace: (orden, configuración, vencimiento, respuesta de rechazo o None)."""
        import order_tracking,client_portal
        html_type='text/html; charset=utf-8';oid=order_tracking.lookup_id(c,token);cfg=client_portal.settings(c)
        if not oid:return None,cfg,None,(404,order_tracking.missing_page(),html_type)
        if not cfg['enabled'] or not cfg['balance'] or not client_portal.installed(c):return None,cfg,None,(503,client_portal.unavailable_page(),html_type)
        jar=SimpleCookie()
        try:jar.load(self.headers.get('Cookie',''))
        except Exception:pass
        expiry=client_portal.session_expiry(c,jar[client_portal.COOKIE].value if client_portal.COOKIE in jar else '',oid,token,reception_now())
        if expiry:return oid,cfg,expiry,None
        code=c.execute("SELECT COALESCE(code,'OP-'||printf('%05d',id)) FROM orders WHERE id=?",(oid,)).fetchone()[0]
        return None,cfg,None,(403,client_portal.form_page(token,code,'Tu acceso venció. Confirma de nuevo los últimos cuatro dígitos.','error',document_kind=client_portal.document_kind(c,oid)),html_type)

    # Smart Link Center 4.1 — dirección limpia /seguimiento. El enlace seguro del cliente (QR, WhatsApp, correo, PDF) se canjea por una
    # sesión de seguimiento (cookie HttpOnly, SameSite=Lax, ruta /seguimiento) y el navegador queda en /seguimiento sin códigos visibles.
    # La verificación de identidad abre la misma sesión protegida de 15 minutos del portal, también válida en /seguimiento.
    def browser_navigation(self):
        """Navegación de nivel superior de un navegador (no fetch, imágenes ni clientes de prueba)."""
        mode=self.headers.get('Sec-Fetch-Mode','')
        if mode:return mode=='navigate'
        return 'text/html' in (self.headers.get('Accept','') or '')

    def request_cookies(self):
        jar=SimpleCookie()
        try:jar.load(self.headers.get('Cookie',''))
        except Exception:pass
        return jar

    def clean_cookies(self,token=None,portal=None,portal_path=None):
        """Cookies de la sesión limpia: token=None no toca el seguimiento, ''/vacío las borra."""
        secure='; Secure' if self.secure_cookies() else ''
        out=[]
        if token is not None:
            out.append('%s=%s; Path=%s; HttpOnly; SameSite=Lax; Max-Age=%d%s'%(smart_links.CLEAN_COOKIE,token,smart_links.CLEAN_PATH,smart_links.CLEAN_DAYS*86400 if token else 0,secure))
        if portal is not None:
            import client_portal
            age=client_portal.MINUTES*60 if portal else 0
            for where in filter(None,(smart_links.CLEAN_PATH,portal_path)):
                out.append('%s=%s; Path=%s; HttpOnly; SameSite=Strict; Max-Age=%d%s'%(client_portal.COOKIE,portal,where,age,secure))
        return out

    def tracking_public_html(self,c,found,token,clean=False):
        import order_tracking,client_portal
        portal_on=client_portal.installed(c) and client_portal.settings(c)['enabled']
        if portal_on:
            try:found['public_battery']=__import__('customer_device').public_battery(c,found['id'],client_portal.settings(c))
            except Exception as error:print('public-battery',type(error).__name__,flush=True)
        try:found['cancellation']=__import__('order_cancellations').public_state(c,found['id']) if __import__('order_cancellations').installed(c) else None
        except Exception:found['cancellation']=None
        return order_tracking.public_page(found,token,portal=portal_on,clean=clean)

    def tracking_verified_html(self,c,token,oid,cfg,expiry,now,clean=False):
        import order_tracking,customer_device,order_cancellations
        found=order_tracking.lookup(c,token)
        if not found:return None
        found['cancellation']=order_cancellations.public_state(c,oid) if order_cancellations.installed(c) else None
        found['customer_device']=customer_device.view(c,oid,token,cfg)
        found['customer_device_print']=cfg['cdi_print']
        found['customer_device_checked']=now.isoformat(timespec='seconds')
        found['customer_device_expiry']=expiry.isoformat(timespec='seconds')
        return order_tracking.public_page(found,token,portal=True,clean=clean)

    def clean_tracking_get(self,c):
        """GET /seguimiento: sesión de seguimiento → ficha (verificada si la sesión del portal sigue vigente); sin sesión → consulta."""
        import order_tracking,client_portal
        html_type='text/html; charset=utf-8'
        self.smart_link_service='seguimiento-reparacion'
        # Contador propio: las imágenes QR/código de barras de la página no deben agotar las aperturas de /seguimiento.
        if limited(c,'seguimiento-ip:'+digest(self.client_address[0]),60,300):
            c.commit();return self.reply(429,client_portal.lookup_page('Demasiadas consultas desde esta conexión. Espera unos minutos y vuelve a intentarlo.','error'),html_type)
        jar=self.request_cookies()
        token=jar[smart_links.CLEAN_COOKIE].value if smart_links.CLEAN_COOKIE in jar else ''
        found=order_tracking.lookup(c,token) if token else None
        if not found:
            # Sin sesión (o enlace revocado): se pide el número de orden y la verificación de identidad. Una cookie inválida se borra.
            return self.reply(200,client_portal.lookup_page(),html_type,cookie=self.clean_cookies('') if token else None)
        cfg=client_portal.settings(c)
        if client_portal.installed(c) and cfg['enabled']:
            now=reception_now()
            expiry=client_portal.session_expiry(c,jar[client_portal.COOKIE].value if client_portal.COOKIE in jar else '',found['id'],token,now)
            if expiry:
                page=self.tracking_verified_html(c,token,found['id'],cfg,expiry,now,clean=True)
                if page:
                    audit(c,None,'portal_tracking_view',found['id']);c.commit()
                    return self.reply(200,page,html_type)
        return self.reply(200,self.tracking_public_html(c,found,token,clean=True),html_type)

    def clean_tracking_post(self):
        """POST /seguimiento: consulta por número de orden + 4 dígitos, o verificación de identidad de la sesión de seguimiento."""
        import order_tracking,client_portal
        html_type='text/html; charset=utf-8'
        self.smart_link_service='seguimiento-reparacion'
        origin=self.headers.get('Origin')
        # Formularios enviados desde sitios ajenos: rechazados. Con «no-referrer» el navegador envía Origin: null, por eso manda
        # Sec-Fetch-Site cuando existe; si no, un Origin explícito debe ser el de la petición o el configurado.
        fetch_site=self.headers.get('Sec-Fetch-Site','')
        if fetch_site:
            if fetch_site not in ('same-origin','none'):return self.reply(403,{'error':'Solicitud no autorizada.'})
        elif origin and origin!='null' and not (urlsplit(origin).netloc==(self.headers.get('Host') or '') or allowed_request_origin(origin,os.getenv('APP_URL','http://127.0.0.1:8010').rstrip('/'))):
            return self.reply(403,{'error':'Solicitud no autorizada.'})
        try:length=int(self.headers.get('Content-Length','0') or 0)
        except ValueError:length=0
        if length<0 or length>2000:return self.reply(400,{'error':'Solicitud inválida.'})
        form={key:values[0] for key,values in parse_qs(self.rfile.read(length).decode('utf-8','replace') if length else '',keep_blank_values=True).items()}
        action=form.get('accion','')
        jar=self.request_cookies()
        with connect() as c:
            cfg=client_portal.settings(c);portal_on=client_portal.installed(c) and cfg['enabled']
            if action=='consultar':
                if limited(c,'seguimiento-try-ip:'+digest(self.client_address[0]),20,3600):
                    c.commit();return self.reply(429,client_portal.lookup_page('Demasiados intentos. Espera unos minutos o comunícate con PC-DOCTOR S.A.','error'),html_type)
                oid,token=client_portal.find_link(c,form.get('orden',''))
                if oid and limited(c,'portal-try:'+digest(token),6,900):
                    c.commit();return self.reply(429,client_portal.lookup_page('Demasiados intentos. Espera unos minutos o comunícate con PC-DOCTOR S.A.','error'),html_type)
                # Mensaje genérico: no revela si la orden existe, si tiene enlace activo o identificación registrada.
                if not oid or client_portal.verify(c,oid,form.get('last4',''))!='ok':
                    if oid:audit(c,None,'portal_failed',oid)
                    c.commit();return self.reply(400,client_portal.lookup_page('No encontramos una orden con esos datos. Revisa el número de orden y los dígitos.','error'),html_type)
            elif action in ('identidad','verificar'):
                token=jar[smart_links.CLEAN_COOKIE].value if smart_links.CLEAN_COOKIE in jar else ''
                oid=order_tracking.lookup_id(c,token)
                if not oid:
                    self.smart_link_location=smart_links.CLEAN_PATH
                    return self.reply(303,b'','text/plain; charset=utf-8',cookie=self.clean_cookies('') if token else None)
                if not portal_on:return self.reply(503,client_portal.unavailable_page(),html_type)
                code=c.execute("SELECT COALESCE(code,'OP-'||printf('%05d',id)) FROM orders WHERE id=?",(oid,)).fetchone()[0]
                kind=client_portal.document_kind(c,oid)
                now=reception_now()
                if client_portal.session_expiry(c,jar[client_portal.COOKIE].value if client_portal.COOKIE in jar else '',oid,token,now):
                    self.smart_link_location=smart_links.CLEAN_PATH   # ya verificado: directo a la ficha
                    return self.reply(303,b'','text/plain; charset=utf-8')
                if action=='identidad':
                    return self.reply(200,client_portal.form_page(token,code,document_kind=kind,clean=True),html_type)
                if limited(c,'portal-try:'+digest(token),6,900) or limited(c,'portal-try-ip:'+digest(self.client_address[0]),20,3600):
                    c.commit();return self.reply(429,client_portal.form_page(token,code,'Demasiados intentos. Espera unos minutos o comunícate con PC-DOCTOR S.A.','error',document_kind=kind,clean=True),html_type)
                result=client_portal.verify(c,oid,form.get('last4',''))
                if result!='ok':
                    audit(c,None,'portal_failed',oid);c.commit()
                    text=public_identity.MISMATCH + '.' if result=='no' else 'La orden no tiene una identificación registrada. Comunícate con PC-DOCTOR S.A.'
                    return self.reply(400,client_portal.form_page(token,code,text,'error',document_kind=kind,clean=True),html_type)
            else:
                return self.reply(400,client_portal.lookup_page('Solicitud inválida.','error'),html_type)
            # Identidad comprobada: sesión de seguimiento + sesión protegida del portal (si está activo) y vuelta a /seguimiento.
            cookies=self.clean_cookies(token)
            if portal_on:
                now=reception_now();session=client_portal.open_session(c,oid,token,now,self.client_address[0])
                cookies+=self.clean_cookies(portal=session,portal_path='/s/'+token+'/cuenta')
                audit(c,None,'portal_verified',oid)
            else:
                audit(c,None,'tracking_lookup_verified',oid)
            c.commit()
            self.smart_link_location=smart_links.CLEAN_PATH
            return self.reply(303,b'','text/plain; charset=utf-8',cookie=cookies)

    def do_GET(self):
        self.hide_costs=False   # 1.5.291: se decide en cada petición (una conexión puede atender varias)
        self.smart_link_location = ''
        if self.quote_alias():
            return
        path = urlsplit(self.path).path
        service, path, redirect = smart_links.resolve(path)
        self.smart_link_service = service
        self.smart_link_location = ''
        if redirect:
            query = urlsplit(self.path).query
            # Conserva los parámetros (p. ej. ?ir=seguimiento) al pasar de la ruta corta a la canónica; sin saltos de línea.
            self.smart_link_location = path + ('?' + query if query and not re.search(r'[\r\n]', query) else '')
            return self.reply(303, b'', 'text/plain; charset=utf-8')
        if path in (smart_links.CLEAN_PATH,smart_links.CLEAN_PATH+'/'):
            with connect() as c:return self.clean_tracking_get(c)
        # Vista previa pública genérica (OG) para slugs canónicos cortos y largos, sin token.
        bare = path.removeprefix('/').rstrip('/')
        service_key = smart_links.service_for_slug(bare)
        if service_key and '/' not in bare:
            self.smart_link_service = service_key
            return self.reply(200, smart_links.service_page(service_key), 'text/html; charset=utf-8')
        image = re.fullmatch(r'/static/link-previews/([a-z-]+)\.png', path)
        if image and image[1] in smart_links.SERVICES:
            preview = ROOT / 'static' / 'link-previews' / (image[1] + '.png')
            if preview.is_file():
                self.cache_policy = 'public, max-age=86400'
                return self.reply(200, preview.read_bytes(), 'image/png')
            return self.reply(404, {'error': 'Imagen no disponible.'})
        files = {**{'/static/'+name:name for name in ('battery-widget.js','battery-widget.css','customer-device.js','customer-device.css','cre7.css','smart-links.css','notice-validation.js','notice-validation.css','privacy-center.js','privacy-center.css','corporate-footer.js','corporate-footer.css','live-guests.css','live-guests.js','live-control.js')}, '/static/label.css':'label.css','/static/tracking.css':'tracking.css','/static/design-tokens.css':'design-tokens.css','/static/public-identity.css':'public-identity.css','/static/public-identity.js':'public-identity.js','/static/licencias.css':'licencias.css','/static/licencias-5.css':'licencias-5.css','/static/app.css':'app.css','/static/app.js':'app.js','/static/i18n.js':'i18n.js','/static/service-picker.js':'service-picker.js','/static/licenses.js':'licenses.js','/static/inventory.js':'inventory.js','/static/sales.js':'sales.js','/static/reschedule.js':'reschedule.js','/static/form-validation.js':'form-validation.js','/static/appointments.js':'appointments.js','/static/pqrs.js':'pqrs.js','/static/pqrs-admin.js':'pqrs-admin.js','/static/adi-widget.js':'adi-widget.js','/static/booking-premium.js':'booking-premium.js','/static/adi-realtime.js':'adi-realtime.js','/static/adi-orb.js':'adi-orb.js','/static/ui-select.js':'ui-select.js','/static/ticket.css':'ticket.css','/static/phone-input.js':'phone-input.js','/static/phone-input.css':'phone-input.css','/static/libphonenumber-max.js':'libphonenumber-max.js','/static/seguimiento-a4.css':'seguimiento-a4.css','/static/seguimiento-informe-a4.css':'seguimiento-informe-a4.css','/static/portal.css':'portal.css','/static/ticket.js':'ticket.js','/static/quote.css':'quote.css','/static/quote-sign.js':'quote-sign.js','/static/quote-premium.css':'quote-premium.css','/static/quote-premium.js':'quote-premium.js','/static/echarts.min.js':'echarts.min.js','/static/logo-original.png':'logo-original.png',
                 '/favicon.ico':'favicon.ico','/static/favicon.ico':'favicon.ico','/static/favicon-16.png':'favicon-16.png','/static/favicon-32.png':'favicon-32.png','/static/logo-firma.png':'logo-firma.png','/static/favicon-48.png':'favicon-48.png',
                 '/apple-touch-icon.png':'apple-touch-icon.png','/apple-touch-icon-precomposed.png':'apple-touch-icon.png','/static/apple-touch-icon.png':'apple-touch-icon.png'}
        # Logotipos de marcas: solo nombres simples dentro de static/brands; si el archivo no existe la interfaz usa un icono genérico.
        # Banderas del selector de teléfono (1.5.251, country-flag-icons, MIT): solo códigos de país de dos letras en SVG.
        # Iconos del clima Meteocons «fill» (MIT, static/meteocons/meteocons-MIT.txt): animados (SMIL) o quietos para movimiento reducido.
        # Solo nombres simples de la carpeta; se guardan en caché del navegador (el nombre cambia con ?v= al publicar otra versión).
        meteocon = re.fullmatch(r'/static/meteocons/(fill|estatico)/([a-z0-9-]{2,60})\.svg', path)
        if meteocon:
            file = ROOT / 'static' / 'meteocons' / meteocon[1] / (meteocon[2] + '.svg')
            if not file.is_file():
                return self.reply(404, {'error':'Archivo no disponible.'})
            self.cache_policy = 'public, max-age=604800'
            return self.reply(200, file.read_bytes(), 'image/svg+xml')
        flag = re.fullmatch(r'/static/flags/([A-Z]{2})\.svg', path)
        if flag:
            file = ROOT / 'static' / 'flags' / (flag[1] + '.svg')
            if not file.is_file():
                return self.reply(404, {'error':'Archivo no disponible.'})
            return self.reply(200, file.read_bytes(), 'image/svg+xml')
        # Logotipos de bancos (static/bancos, procedencia en su README): solo nombres simples en PNG.
        bank_logo = re.fullmatch(r'/static/bancos/([a-z0-9]+)\.png', path)
        if bank_logo:
            file = ROOT / 'static' / 'bancos' / (bank_logo[1][:40] + '.png')
            if not file.is_file():
                return self.reply(404, {'error':'Archivo no disponible.'})
            return self.reply(200, file.read_bytes(), 'image/png')
        brand_logo = re.fullmatch(r'/static/brands/([a-z0-9]+(?:-[a-z0-9]+)*)\.(svg|png)', path)
        if brand_logo:
            file = ROOT / 'static' / 'brands' / (brand_logo[1][:60] + '.' + brand_logo[2])
            if not file.is_file():
                return self.reply(404, {'error':'Archivo no disponible.'})
            return self.reply(200, file.read_bytes(), 'image/svg+xml' if brand_logo[2] == 'svg' else 'image/png')
        crystal_assets = {
            '/static/adi-crystal/avatar.js': 'text/javascript; charset=utf-8',
            '/static/adi-crystal/engine.js': 'text/javascript; charset=utf-8',
            '/static/adi-crystal/living.js': 'text/javascript; charset=utf-8',
            '/static/adi-crystal/adi.glb': 'model/gltf-binary',
            '/static/adi-crystal/adi.webp': 'image/webp',
            '/static/adi-crystal/adi-sleep.webp': 'image/webp',
        }
        if path in crystal_assets:
            file = ROOT / path.lstrip('/')
            if not file.is_file():
                return self.reply(404, {'error': 'Archivo no disponible.'})
            return self.reply(200, file.read_bytes(), crystal_assets[path])
        if path in files:
            file = ROOT / 'static' / files[path]
            if not file.is_file():
                return self.reply(404, {'error':'Archivo no disponible.'})
            content_type = 'image/png' if file.suffix == '.png' else 'image/x-icon' if file.suffix == '.ico' else ('text/css; charset=utf-8' if file.suffix == '.css' else 'text/javascript; charset=utf-8')
            return self.reply(200, file.read_bytes(), content_type)
        with connect() as c:
            if path == '/api/backups/google/callback':
                # 1.5.312 · Vuelta desde Google tras conectar Google Drive. La valida el «state» (aleatorio, de un solo uso, 10 minutos y
                # ligado al administrador que la inició). La página vuelve a Configuración desde el propio sitio, donde la sesión sí viaja.
                import gdrive_backup
                query=parse_qs(urlsplit(self.path).query);ok=False
                if query.get('error'):message=gdrive_backup.explain(query.get('error',[''])[0][:80],query.get('error_description',[''])[0][:300])+' No se guardó nada.'
                else:
                    try:
                        link=gdrive_backup.finish_link(c,query.get('state',[''])[0],query.get('code',[''])[0]);ok=True
                        audit(c,link['linked_by'],'gdrive_linked');message='Google Drive quedó conectado con la cuenta '+link['account']+'. Carpeta: '+gdrive_backup.FOLDER+'.'
                    except gdrive_backup.BackupError as error:message=str(error)
                target='/#settings?tab=backups&gdrive='+('ok' if ok else 'error')
                page=('<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                      '<meta http-equiv="refresh" content="3;url='+html.escape(target)+'"><title>Respaldos en Google Drive · Órdenes Pro</title>'
                      '<link rel="stylesheet" href="/static/app.css"></head><body class="auth-page onedrive-return"><main class="onedrive-return-card" role="status">'
                      '<h1>'+('Google Drive conectado' if ok else 'No se pudo conectar Google Drive')+'</h1><p>'+html.escape(message)+'</p>'
                      '<p><a class="primary" href="'+html.escape(target)+'">Volver a Configuración → Respaldos</a></p></main></body></html>')
                return self.reply(200 if ok else 400,page,'text/html; charset=utf-8')
            if path == '/citas':
                return self.page('appointments.html')
            if path in ('/directo','/directo/control'):
                # Entrar al Directo: turno del seguidor y panel de administración (los datos del panel exigen sesión en la API).
                return self.page('live-guests.html' if path=='/directo' else 'live-control.html')
            if path in ('/api/public/live','/api/public/live/turn'):
                import live_guests
                if path=='/api/public/live':return self.reply(200,{'open':live_guests.is_open(c)})
                try:result=live_guests.view(c,self.headers.get('X-Live-Token',''),reception_now());c.commit();return self.reply(200,result)
                except live_guests.LiveError as error:return self.reply(error.status,{'error':str(error)})
            if path in ('/pqrs','/pqrs/seguimiento'):
                # 1.5.278 · PQRS públicas: formulario y seguimiento (la misma página; el script elige la vista por la ruta).
                return self.page('pqrs.html')
            if re.fullmatch(r'/reagendar/[A-Za-z0-9_-]{20,80}',path) or path=='/reagendar':
                # Página pública de reagendamiento: los datos de la cita se piden por la API con el token (nunca en la URL de la página).
                return self.page('reschedule.html')
            if path == '/novedades':
                # Historial público: solo el registro de versiones ya publicado; sin datos internos ni de clientes.
                try:registry=versioning.load()
                except versioning.RegistryError:return self.reply(404,{'error':'Historial no disponible.'})
                parts=[]
                for index,release in enumerate(registry['releases']):
                    groups=''.join('<h3>'+html.escape(title)+'</h3><ul>'+''.join('<li>'+html.escape(item)+'</li>' for item in release['changes'][key])+'</ul>' for key,title in versioning.CATEGORIES.items() if release['changes'][key])
                    parts.append('<section><h2><span>v'+html.escape(release['version'])+'</span>'+('<em>Última versión</em>' if index==0 else '')+'<small>'+html.escape(release['date'][:10])+'</small></h2>'+('<p>'+html.escape(release['summary'])+'</p>' if release['summary'] else '')+groups+'</section>')
                page='<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#060d19"><title>Novedades | Órdenes Pro</title><link rel="icon" href="/favicon.ico?v=2" sizes="48x48"><link rel="icon" type="image/png" sizes="16x16" href="/static/favicon-16.png?v=2"><link rel="icon" type="image/png" sizes="32x32" href="/static/favicon-32.png?v=2"><link rel="icon" type="image/png" sizes="48x48" href="/static/favicon-48.png?v=2"><link rel="apple-touch-icon" sizes="180x180" href="/static/apple-touch-icon.png?v=2"><link rel="stylesheet" href="/static/app.css"></head><body data-page="conditions"><main class="conditions-document privacy-document changelog-document"><header><img src="/static/logo-original.png" alt="Logotipo oficial PC-DOCTOR" width="2826" height="2049"><div><span class="eyebrow">ÓRDENES PRO · PC-DOCTOR S.A.</span><h1>Novedades del sistema</h1></div></header><p class="conditions-version">Historial de versiones publicadas</p>'+''.join(parts)+'<footer><p><a href="/">Volver al inicio de sesión</a></p></footer></main></body></html>'
                return self.reply(200,page,'text/html; charset=utf-8')
            if path == '/privacidad':
                # Privacy Center 2.0: versión publicada o borrador base marcado. Sin la migración 149 se muestra el borrador base.
                import privacy_center
                return self.reply(200,privacy_center.render_page(privacy_center.public_view(c),corporate.settings()),'text/html; charset=utf-8')
            if path == '/api/public/legal':
                # Corporate Footer Premium 4.0: documentos existentes que abre el pie de página (solo lectura, sin datos personales).
                import corporate_footer
                try:return self.reply(200,corporate_footer.document(c,(parse_qs(urlsplit(self.path).query).get('doc',[''])[0] or '')[:20],reception_now()))
                except corporate_footer.FooterError as error:return self.reply(404,{'error':str(error)})
            if path == '/api/public/privacy':
                import privacy_center
                view=privacy_center.public_view(c)
                return self.reply(200,{k:view[k] for k in ('version','title','published_at','draft','legal_review','content','history')})
            if path == '/privacidad/v1.1':
                company=corporate.settings();content=(ROOT/'templates'/'privacy.html').read_text()
                for key,value in (('company',company['name']),('whatsapp',company['whatsapp']),('support_email',company['support_email'])):content=content.replace('{{'+key+'}}',html.escape(value,quote=True))
                return self.reply(200,content,'text/html; charset=utf-8')
            if path == '/api/public/pqrs/options':
                import pqrs
                return self.reply(200,pqrs.options(c))
            if path == '/api/public/hours':
                # Horarios vigentes para las páginas públicas: los mismos que usa ADI.
                import business_hours
                now=reception_now();info=business_hours.public(c,now)
                info['en']=business_hours.public_en(c,now)  # 1.5.277: la Agenda de Citas los muestra en inglés con English elegido
                # Agenda 8.0: dirección pública del establecimiento y WhatsApp corporativo (los mismos del seguimiento impreso) para la pantalla final.
                import tracking_print as place_print
                info['place']={'address':place_print.ADDRESS,'city':place_print.CITY,'whatsapp':corporate.settings().get('whatsapp','')}
                return self.reply(200,info)
            if path == '/api/public/versions':
                # Historial público de versiones (las mismas notas que ya muestra /novedades), por páginas. Sin datos técnicos ni credenciales.
                try:releases=versioning.load()['releases']
                except versioning.RegistryError:return self.reply(503,{'error':'No se pudo leer el historial de versiones.'})
                page=parse_qs(urlsplit(self.path).query).get('page',['1'])[0];page=int(page) if page.isdigit() and 1<=int(page)<=10000 else 1
                size=12;pages=max(1,(len(releases)+size-1)//size);page=min(page,pages)
                rows=[{'version':item['version'],'date':item.get('date',''),'type':versioning.TYPES.get(item.get('type'),item.get('type','')),'summary':item.get('summary',''),
                       'notes':[{'key':key,'title':title,'items':item.get('changes',{}).get(key,[])} for key,title in versioning.CATEGORIES.items() if item.get('changes',{}).get(key)]} for item in releases[(page-1)*size:page*size]]
                return self.reply(200,{'rows':rows,'page':page,'pages':pages,'total':len(releases)})
            if path == '/api/public/stability':
                # Estabilidad de la versión instalada (acceso y barra superior). Verificaciones de solo lectura; como mucho una cada 30 minutos.
                import stability
                now=reception_now()
                try:
                    if stability.due(c,now):stability.run(c,now)
                    return self.reply(200,stability.status(c,now))
                except versioning.RegistryError:return self.reply(503,{'error':'No se pudo leer la versión instalada.'})
            if path == '/api/public/ping':
                # Corporate Footer 4.0: comprobación liviana del estado de conexión. Sin sesión, sin escrituras ni consultas externas.
                return self.reply(200,{'ok':True,'server_time':reception_now().isoformat(timespec='seconds')})
            if path == '/api/public/version':
                # Estado real de la versión, sin sesión: la instalada (la del código desplegado) frente al registro publicado. Solo expone notas ya públicas.
                # La comprobación se guarda 20 minutos para no consultar el registro en cada visita; «refresh=1» la repite (con límite).
                try:registry=versioning.load();installed=registry['releases'][0]
                except (versioning.RegistryError,IndexError):return self.reply(503,{'error':'No se pudo leer la versión instalada.'})
                now=reception_now();cached=None;refresh=parse_qs(urlsplit(self.path).query).get('refresh',[''])[0]=='1'
                try:
                    row=c.execute("SELECT value FROM system_state WHERE key='public_version_check'").fetchone();cached=json.loads(row['value']) if row else None
                except (ValueError,TypeError):cached=None
                fresh=cached and cached.get('installed')==installed['version'] and cached.get('at','')>(now-appointments.timedelta(minutes=20)).isoformat(timespec='seconds')
                if refresh and limited(c,'version-check:'+digest(self.client_address[0]),6,300):refresh=False
                if not fresh or refresh:
                    try:
                        found=versioning.check(registry,now);pending=found['pending']
                        important=any(item['type'] in ('major','minor') or item['changes'].get('security') for item in pending)
                        cached={'installed':installed['version'],'at':now.isoformat(timespec='seconds'),'state':('important' if important else 'available') if pending else 'updated','latest':found['latest']['version'] if found['latest'] else installed['version'],'pending':len(pending),'source':found['source']}
                    except versioning.RegistryError:
                        cached={'installed':installed['version'],'at':now.isoformat(timespec='seconds'),'state':'error','latest':'','pending':0,'source':'remote'}
                    c.execute("INSERT INTO system_state(key,value) VALUES ('public_version_check',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(cached),));c.commit()
                notes=[{'key':key,'title':title,'items':installed['changes'].get(key,[])} for key,title in versioning.CATEGORIES.items() if installed['changes'].get(key)]
                return self.reply(200,{'version':installed['version'],'date':installed['date'],'type':versioning.TYPES.get(installed['type'],installed['type']),'summary':installed.get('summary',''),'notes':notes,
                                       'state':cached['state'],'latest':cached['latest'],'pending':cached['pending'],'checked_at':cached['at'],'source':cached['source'],'history':len(registry['releases']),
                                       # Identificador del despliegue en ejecución (lo define la plataforma al compilar); no es un secreto.
                                       'build':(os.getenv('VERCEL_GIT_COMMIT_SHA','') or 'local')[:7],'deployment':(os.getenv('VERCEL_DEPLOYMENT_ID','') or '')[-8:],'server_time':now.isoformat(timespec='seconds')})
            if path=='/api/cron/live-support':
                # Live Support 4.0: barrido de cierres y avisos por inactividad. Lo puede llamar cada minuto un programador externo autorizado
                # (con CRON_SECRET). Sin él, los cierres igual se aplican con su hora exacta en cuanto cualquier evento toca el sistema.
                expected=os.getenv('CRON_SECRET','')
                if not expected or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+expected):return self.reply(404,{'error':'No encontrado.'})
                import support_sessions
                result=support_sessions.sweep(c,reception_now(),force=True);c.commit()
                return self.reply(200,{'ok':True,**{k:v for k,v in result.items() if k in ('closed','warned')}})
            if path in ('/api/cron/stability','/api/cron/stability-night'):
                # Tarea programada de Vercel (vercel.json): verificación de estabilidad desde el servidor, sin depender de visitas.
                # Solo responde a la llamada autenticada de la plataforma (CRON_SECRET); no devuelve detalles.
                expected=os.getenv('CRON_SECRET','')
                if not expected or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+expected):return self.reply(404,{'error':'No encontrado.'})
                import stability,migration_engine
                now=reception_now()
                # ADI Auto Migration 5.0: reconciliación programada antes de verificar (solo si hay pendientes; nunca rompe esta tarea).
                migration_engine.scheduled(c,now,path.rsplit('/',1)[-1])
                stability.scheduled_run(c,now,path.rsplit('/',1)[-1])
                try:
                    import support_sessions
                    support_sessions.sweep(c,now,force=True);c.commit()
                except Exception as error:print('support-sweep cron',type(error).__name__,flush=True)
                try:
                    import adi_exec
                    adi_exec.refresh_scheduled_insights(c,now);c.commit()
                except Exception as error:print('adi-monitor cron',type(error).__name__,flush=True)
                try:
                    import campaigns
                    for campaign in campaigns.queued(c)[:2]:
                        owner=c.execute('SELECT confirmed_by FROM mail_campaigns WHERE id=?',(campaign,)).fetchone()['confirmed_by']
                        campaigns.process(c,campaign,now,owner,lambda conn,subject,text,title,email,actor,private:send_institutional(conn,'campaign',title,email,subject,text,None,actor,review=False,private=private)['archive_id'],budget=8)
                except Exception as error:print('campaigns cron',type(error).__name__,flush=True)
                return self.reply(200,{'ok':True})
            if path in ('/api/cron/backup','/api/cron/backup-reintento-1','/api/cron/backup-reintento-2'):
                # 1.5.312 · Respaldo diario en Google Drive (vercel.json: 07:00 UTC = 02:00 Ecuador) y reintentos (04:00 y 07:00), en una
                # función propia de hasta 300 s. Solo responde a la plataforma (CRON_SECRET). Sin Google Drive listo anota por qué no se hizo.
                expected=os.getenv('CRON_SECRET','')
                if not expected or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+expected):return self.reply(404,{'error':'No encontrado.'})
                import gdrive_backup
                outcome=gdrive_backup.scheduled(c,1 if path=='/api/cron/backup' else int(path[-1])+1)
                # ADI Auto Migration 5.0: justo después del respaldo verificado del día se aplican las migraciones pendientes autorizadas.
                import migration_engine
                migration_engine.scheduled(c,reception_now(),path.rsplit('/',1)[-1])
                return self.reply(200,{'ok':outcome.get('status')!='error'})
            if path == '/api/cron/reminders':
                # Con CRON_SECRET definido solo responde a la llamada autenticada de la plataforma. No envía nada si los avisos están apagados.
                expected=os.getenv('CRON_SECRET','')
                if expected and not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+expected):return self.reply(404,{'error':'No encontrado.'})
                now=reception_now();maintenance_reminders_tick(c,now);stay_reminders_tick(c,now)
                # Inasistencias: registra las vencidas y envía los avisos pendientes (también lo hace la actividad del personal cada 5 minutos).
                try:no_show_tick(c,now,force=True)
                except Exception as error:print('no-show cron',type(error).__name__,flush=True)
                # Smart Catalog Cleanup (diario, en el servidor): en simulación solo registra qué depuraría; en modo activo archiva.
                try:
                    import catalog_smart
                    if catalog_smart.installed(c):catalog_smart.run(c,now);c.commit()
                except Exception as error:print('smart-catalog cron',type(error).__name__,flush=True)
                # Avisos de repuestos fallidos: reintento controlado (hasta 3 intentos, el mismo texto).
                try:
                    import part_notices
                    part_notices.retry_failed(c,now,part_notice_mail);c.commit()
                except Exception as error:print('part-notices cron',type(error).__name__,flush=True)
                # Avisos de cambios de estado pendientes o fallidos (1.5.257): envío y reintento controlado (hasta 3 intentos).
                try:
                    import repair_status
                    ids=repair_status.pending_ids(c)
                    if ids:repair_status.deliver(c,ids,now,status_notice_mail);c.commit()
                except Exception as error:print('status-notices cron',type(error).__name__,flush=True)
                # WhatsApp Business (1.5.275): recordatorios de entrega y avisos pendientes o con reintento programado.
                try:
                    import whatsapp_business
                    whatsapp_business.tick(c,now,force=True);c.commit()
                except Exception as error:print('whatsapp cron',type(error).__name__,flush=True)
                # Licencias Pro: avisos internos y correos de renovación a clientes (una vez al día, hora de Ecuador).
                try:license_notices_tick(c,now)
                except Exception as error:print('license-notices cron',type(error).__name__,flush=True)
                # Facturas enviadas a AZUR que siguen pendientes: se consulta su estado (nunca se reenvían); al autorizarse se envía el correo.
                try:
                    import azur_invoicing,emission_lock
                    if not emission_lock.is_locked(c) and azur_invoicing.readiness(c)['ready']:
                        for invoice_id in azur_invoicing.pending(c):
                            if azur_invoicing.sync(c,invoice_id,None,now,quiet=True).get('newly_authorized'):invoice_autosend(c,invoice_id,None,now)
                except Exception as error:print('azur cron',type(error).__name__,flush=True)
                # Seguimiento de correos: envíos sin respuesta registrada y lectura de informes de rebote o demora del buzón.
                try:
                    mail_tracking.sweep(c,now);c.commit()
                    if mail_pro.configured():notifications.mail_status(c,now,0)
                except Exception as error:print('mail-tracking cron',type(error).__name__,flush=True)
                # Comunicados ya confirmados por administración que quedaron en cola: se continúa el envío por lotes.
                try:
                    import campaigns
                    for campaign in campaigns.queued(c)[:2]:
                        owner=c.execute('SELECT confirmed_by FROM mail_campaigns WHERE id=?',(campaign,)).fetchone()['confirmed_by']
                        campaigns.process(c,campaign,now,owner,lambda conn,subject,text,title,email,actor,private:send_institutional(conn,'campaign',title,email,subject,text,None,actor,review=False,private=private)['archive_id'],budget=8)
                except Exception as error:print('campaigns cron',type(error).__name__,flush=True)
                # Verificación de estabilidad, independiente del correo: un fallo de un servicio no impide la otra tarea.
                try:
                    import stability
                    stability.scheduled_run(c,now,'reminders')
                except Exception as error:print('stability cron',type(error).__name__,flush=True)
                return self.reply(200,{'ok':True})
            if path == '/api/public/appointments/services':
                # Catálogo público para la reserva: servicios, tipos de equipo y marcas con su logotipo local. Sin datos de clientes.
                brand_files={f.stem:f.name for f in sorted((ROOT / 'static' / 'brands').glob('*')) if f.suffix in ('.svg','.png') and re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', f.stem)}
                brand_names=sorted({r['name'] for r in c.execute('SELECT name FROM brands')},key=str.lower)
                return self.reply(200, {'services':appointments.services(c),'device_types':DEVICE_TYPES,'timezone':'America/Guayaquil','brands':brand_names,'brand_logos':brand_files,
                                         'license_code':appointments.LICENSE,'license_categories':appointments.LICENSE_CATEGORIES,
                                         'terms':(lambda row:{key:row[key] for key in ('id','version')}|{'local_url':'/conditions/'+row['id']} if row else None)(appointments.current_terms(c))})
            if path == '/api/public/appointments/pulse':
                # Señal ligera para sincronizar calendarios abiertos: cambia cuando cambia la agenda. Sin datos de citas ni de clientes.
                return self.reply(200,{'pulse':appointments.pulse(c),'buffer':appointments.buffer_minutes(c),'server_time':reception_now().isoformat(timespec='seconds')})
            if path == '/api/public/appointments/availability':
                query=parse_qs(urlsplit(self.path).query)
                try: rows=appointments.available_slots(c,query.get('date',[''])[0],query.get('service',[''])[0])
                except ValueError as error:return self.reply(400,{'error':str(error)})
                # Si la fecha es feriado, la página lo nombra (solo el nombre y el modo de atención; nada interno).
                import holidays
                found=holidays.on(c,appointments.date.fromisoformat(query.get('date',[''])[0]))
                return self.reply(200,{'slots':[{'time':r['time']} for r in rows],'busy':appointments.busy_slots(c,query.get('date',[''])[0],query.get('service',[''])[0]),'holiday':{'label':found['label'],'mode':found['mode'],'scope':found['scope']} if found else None})
            reschedule_info=re.fullmatch(r'/api/public/reschedule/([A-Za-z0-9_-]{20,80})',path)
            if reschedule_info:
                # Enlace privado de reagendamiento: estado de la cita, días con horarios realmente libres y, con ?date=, sus horarios.
                if limited(c,'reschedule-ip:'+digest(self.client_address[0]),120,900):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                now=reception_now();state,row,link=no_show.find(c,reschedule_info[1],now)
                if state!='ok':return self.reply({'invalid':404,'expired':410}.get(state,409),{'error':no_show.MESSAGES[state],'state':state,'appointment':no_show.public(row) if row and state in ('used','closed','expired','limit') else None})
                query=parse_qs(urlsplit(self.path).query);day=query.get('date',[''])[0]
                if day:
                    try:slots=[slot['time'] for slot in appointments.available_slots(c,day,row['service_code'])]
                    except ValueError as error:return self.reply(400,{'error':str(error)})
                    import holidays
                    found=holidays.on(c,appointments.date.fromisoformat(day))
                    return self.reply(200,{'slots':slots,'holiday':{'label':found['label'],'mode':found['mode']} if found else None})
                days=[]
                for offset in range(1,31):
                    current=(now.date()+appointments.timedelta(days=offset)).isoformat()
                    try:count=len(appointments.available_slots(c,current,row['service_code']))
                    except ValueError:count=0
                    days.append({'date':current,'slots':count})
                return self.reply(200,{'state':'ok','appointment':no_show.public(row,link),'days':days})
            if path == '/api/public/appointments/manage':
                query=parse_qs(urlsplit(self.path).query);code=query.get('code',[''])[0][:40];token=query.get('token',[''])[0]
                row=c.execute('SELECT id,public_code,customer_name,device_type,brand,model,service_code,starts_at,status,generation,manage_token_hash FROM appointments WHERE deleted_at IS NULL AND public_code=?',(code,)).fetchone()
                if not row or not secrets.compare_digest(row['manage_token_hash'],appointments.token_hash(token)):
                    return self.reply(404,{'error':'No encontramos una cita válida con ese enlace.'})
                result=dict(row);result.pop('manage_token_hash');return self.reply(200,{'appointment':result})
            if path == '/api/public/adi/voice':
                import adi_voice
                return self.reply(200,adi_voice.public_config(c,reception_now()))
            if path == '/api/public/adi/messages':
                cookies=SimpleCookie()
                try:cookies.load(self.headers.get('Cookie',''))
                except Exception:pass
                token=cookies['pcdoctor_adi'].value if 'pcdoctor_adi' in cookies else ''
                conv=c.execute('SELECT id,mode,assigned_to FROM adi_conversations WHERE token_hash=?',(digest(token),)).fetchone()
                if not conv:return self.reply(200,{'messages':[],'mode':'adi','state':'adi'})
                after=parse_qs(urlsplit(self.path).query).get('after',['0'])[0]
                try:after=max(0,int(after))
                except ValueError:after=0
                # Live Support 4.0: la consulta periódica NO reinicia el contador; solo aplica en el servidor el aviso o el cierre que ya correspondan.
                import support_sessions as ss
                try:ss.sweep_one(c,conv['id'],reception_now());conv=c.execute('SELECT id,mode,assigned_to FROM adi_conversations WHERE id=?',(conv['id'],)).fetchone()
                except Exception as error:print('support-session',type(error).__name__,flush=True)
                rows=[dict(r) for r in c.execute("SELECT id,author,content,created_at FROM adi_messages WHERE conversation_id=? AND visibility='public' AND id>? ORDER BY id LIMIT 100",(conv['id'],after))]
                c.execute('UPDATE adi_conversations SET last_seen_client=? WHERE id=?',(appointments.stamp(appointments.now()),conv['id']))
                # Live Read Receipts: lo que el widget recibe queda «entregado»; los estados de sus propios mensajes viajan aparte (sin reiniciar el cierre).
                import message_status
                outs=[r['id'] for r in rows if r['author']!='client']
                if outs:message_status.web_delivered(c,conv['id'],max(outs),reception_now())
                receipts={k:{'status':v['status'],'read_at':v['read_at'],'sent_at':v['sent_at'],'delivered_at':v['delivered_at']} for k,v in (message_status.recent(c,conv['id'],40) or {}).items() if v['direction']=='entrante'}
                return self.reply(200,{'messages':rows,'mode':conv['mode'],'state':adi_public_state(conv),'receipts':receipts})
            optout=re.fullmatch(r'/baja/([A-Za-z0-9_-]{16,64})',path)
            if optout:
                # Baja de comunicados (enlace personal del correo). Solo comunicados; los correos de servicio no cambian.
                import campaigns
                self.content_policy="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
                found=campaigns.unsubscribe_lookup(c,optout[1])
                return self.reply(200 if found else 404,campaigns.page(found),'text/html; charset=utf-8')
            preference=re.fullmatch(r'/maintenance-preferences/([A-Za-z0-9_-]{40,60})',path)
            if preference:
                row=c.execute('SELECT consent FROM maintenance WHERE unsubscribe_token=?',(preference[1],)).fetchone()
                if not row:return self.reply(404,{'error':'Enlace no disponible.'})
                token=preference[1]
                body='<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Preferencias de recordatorios</title><h1>PC-DOCTOR S.A.</h1><p>Puede dejar de recibir recordatorios de mantenimiento. Esta acción no modifica su reparación.</p><form method="post" action="/maintenance-preferences/'+token+'"><button type="submit">Dejar de recibir recordatorios</button></form></html>'
                return self.reply(200,body,'text/html; charset=utf-8')
            maintenance_page=re.fullmatch(r'/mantenimiento/([A-Za-z0-9_-]{40,60})',path)
            if maintenance_page:
                # Página del cliente para su mantenimiento preventivo: confirmar la fecha, pedir otro horario o dejar de recibir avisos.
                import maintenance_reminders
                if limited(c,'maint-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                found=maintenance_reminders.lookup(c,maintenance_page[1])
                return self.reply(200 if found else 404,maintenance_reminders.page(found,maintenance_page[1]) if found else maintenance_reminders.missing_page(),'text/html; charset=utf-8')
            # Autorización electrónica del cliente por enlace aleatorio. La respuesta es idéntica para enlaces inexistentes.
            license_page=re.fullmatch(r'/licencias/([A-Za-z0-9_-]{30,80})(?:/logo/([0-9]{1,9}))?',path)
            if license_page:
                # Entrega de licencias por enlace privado: identificación y código antes de mostrar nada. El logo solo de productos de esa entrega.
                import license_pages
                if limited(c,'license-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                delivery=licenses.lookup(c,license_page[1],reception_now())
                if not delivery:return self.reply(404,license_pages.missing_page(),'text/html; charset=utf-8')
                if license_page[2]:
                    owned=c.execute('SELECT 1 FROM license_units WHERE delivery_id=? AND product_id=?',(delivery['id'],int(license_page[2]))).fetchone()
                    picture=c.execute('SELECT mime,data FROM catalog_images WHERE item_id=?',(int(license_page[2]),)).fetchone() if owned else None
                    if not picture:return self.reply(404,{'error':'Sin imagen.'})
                    return self.reply(200,bytes(picture['data']),picture['mime'])
                client=c.execute('SELECT identification,document_type FROM clients WHERE id=?',(delivery['client_id'],)).fetchone()
                kind=public_identity.kind(client['identification'],client['document_type']) if client else ''
                return self.reply(200,license_pages.identify_page(license_page[1],document_kind=kind),'text/html; charset=utf-8')
            proforma_page=re.fullmatch(r'/proforma/([A-Za-z0-9_-]{30,80})(/documento\.pdf)?',path)
            if proforma_page:
                # Proforma por enlace privado: identidad (últimos cuatro dígitos) antes de mostrar importes; el PDF exige esa comprobación.
                import proformas
                if limited(c,'proforma-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                now=reception_now();row,link=proformas.lookup(c,proforma_page[1],now)
                if not row:return self.reply(404,proformas.missing_page(),'text/html; charset=utf-8')
                if proforma_page[2]:
                    if not proformas.identity_installed(c):return self.reply(503,proformas.identity_unavailable(),'text/html; charset=utf-8')
                    if not proformas.valid_passkey(c,link,parse_qs(urlsplit(self.path).query).get('k',[''])[0],now):return self.reply(404,proformas.missing_page(),'text/html; charset=utf-8')
                    return self.reply(200,proformas.pdf(c,row['id'],now,public=True),'application/pdf',filename=__import__('document_style').filename('PROFORMA',row['code']))
                if link['usable'] and not proformas.identity_installed(c):return self.reply(503,proformas.identity_unavailable(),'text/html; charset=utf-8')
                if not link['usable']:return self.reply(200 if row['status'] in ('aprobada','parcial','rechazada','modificacion','convertida') else 404,proformas.result_page(row,row['status']) if row['status'] in ('aprobada','parcial','rechazada','modificacion','convertida') else proformas.missing_page(),'text/html; charset=utf-8')
                return self.reply(200,proformas.identify_page(proforma_page[1],row),'text/html; charset=utf-8')
            quote_page=re.fullmatch(r'/presupuesto/([A-Za-z0-9_-]{30,80})(/documento\.pdf|/imagen/([0-9]{1,9}))?',path)
            if quote_page:
                # Presupuesto por enlace privado: identidad con los últimos cuatro dígitos antes de mostrar importes; el PDF exige esa comprobación o una decisión ya registrada.
                if limited(c,'quote-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                now=reception_now();quote,link=quotes.lookup(c,quote_page[1],now)
                if not quote:return self.reply(404,quotes.missing_page(),'text/html; charset=utf-8')
                document=order_document(c,quote['order_id'])
                if quote_page[3]:
                    # Fotografía del catálogo de una partida DE ESTE presupuesto, con la misma comprobación que el PDF (1.5.282).
                    if quote['status']=='enviado' and not (link['usable'] and quotes.valid_passkey(link,parse_qs(urlsplit(self.path).query).get('k',[''])[0],now)):return self.reply(404,{'error':'Sin imagen.'})
                    if quote['status'] in ('borrador','cancelado','modificacion'):return self.reply(404,{'error':'Sin imagen.'})
                    owned=c.execute("SELECT 1 FROM quote_items WHERE quote_id=? AND catalog_id=? AND status!='cancelado'",(quote['id'],int(quote_page[3]))).fetchone()
                    picture=c.execute('SELECT mime,data FROM catalog_images WHERE item_id=?',(int(quote_page[3]),)).fetchone() if owned else None
                    if not picture:return self.reply(404,{'error':'Sin imagen.'})
                    return self.reply(200,bytes(picture['data']),picture['mime'])
                if quote_page[2]:
                    if quote['status']=='enviado' and not (link['usable'] and quotes.valid_passkey(link,parse_qs(urlsplit(self.path).query).get('k',[''])[0],now)):return self.reply(404,quotes.missing_page(),'text/html; charset=utf-8')
                    if quote['status'] in ('borrador','cancelado','modificacion'):return self.reply(404,quotes.missing_page(),'text/html; charset=utf-8')
                    import quote_pdf
                    number=re.sub(r'\D','',str(document.get('identification') or ''))
                    live=quotes.active_link(c,quote,quote_page[1],now)
                    return self.reply(200,quote_pdf.render(quotes.with_pdf_photos(c,quotes.detail(c,quote)),dict(document,identification=number[:2]+'*'*max(0,len(number)-2) if number else ''),dict(live,url=smart_links.quote_url(quote_page[1],document.get('code'))) if live else None),'application/pdf',filename=quote['code']+'-PRESUPUESTO.pdf')
                if quote['status']!='enviado':
                    rows=quotes.items_of(c,quote['id'])
                    return self.reply(200,quotes.result_page(quote_page[1],quote,document,rows,quotes.bank_section(c,quote,quote_page[1]),__import__('quote_page').extras(c,rows),now,quotes.successor(c,quote),quotes.newer(c,quote)),'text/html; charset=utf-8')
                if not link['usable']:return self.reply(404,quotes.missing_page(),'text/html; charset=utf-8')
                return self.reply(200,quotes.identify_page(quote_page[1],quote,document,'',now),'text/html; charset=utf-8')
            pay_page=re.fullmatch(r'/presupuesto/([A-Za-z0-9_-]{30,80})/pago',path)
            if pay_page:
                # Pago del presupuesto aprobado: identidad antes de mostrar cuentas, importes o recibir comprobantes.
                import payment_page,payment_delivery
                if limited(c,'quote-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                now=reception_now();quote,link=quotes.lookup(c,pay_page[1],now)
                if not quote:return self.reply(404,quotes.missing_page(),'text/html; charset=utf-8')
                document=order_document(c,quote['order_id'])
                if not payment_delivery.terms(c,'presupuesto',quote['id']) or not payment_delivery.link_usable(c,quote,link,now):return self.reply(404,payment_page.unavailable(quote,document,now),'text/html; charset=utf-8')
                return self.reply(200,payment_page.identify(pay_page[1],quote,document,'',now),'text/html; charset=utf-8')
            authorize_page=re.fullmatch(r'/autorizar/([A-Za-z0-9_-]{20,80})(/comprobante\.pdf)?',path)
            if authorize_page:
                import client_authorization
                if limited(c,'cauth-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                found=client_authorization.lookup(c,authorize_page[1],reception_now())
                if not found:return self.reply(404,client_authorization.missing_page(),'text/html; charset=utf-8')
                document=dict(order_document(c,found['order_id']),pending_quotes=quotes.pending_codes(c,found['order_id']))
                if authorize_page[2]:
                    if found['status'] not in ('signed','rejected'):return self.reply(404,client_authorization.missing_page(),'text/html; charset=utf-8')
                    return self.reply(200,client_authorization.render_pdf(found),'application/pdf',filename=document['code']+'-AUTORIZACION.pdf')
                return self.reply(200,client_authorization.start_page(c,authorize_page[1],found,document),'text/html; charset=utf-8')
            # ADI Privacy Guard 2.0 · enlace seguro de consentimiento (respuesta idéntica si no existe, caducó o se usó).
            consent_page=re.fullmatch(r'/consentimiento/([A-Za-z0-9_-]{20,80})',path)
            if consent_page:
                if limited(c,'pconsent-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                now=reception_now();found=adi_privacy_guard.consent_lookup(c,consent_page[1],now)
                if not found or found['status']!='active':
                    c.commit();return self.reply(404,adi_privacy_guard.missing_consent_page(),'text/html; charset=utf-8')
                document=order_document(c,found['order_id'])
                forwarded=(self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
                adi_privacy_guard.consent_access(c,found,(forwarded or self.client_address[0])[:60],now);c.commit()
                return self.reply(200,adi_privacy_guard.consent_page(consent_page[1],document,adi_privacy_guard.consent_items(c,found['order_id'])),'text/html; charset=utf-8')
            # Seguimiento público por enlace aleatorio: respuesta idéntica para enlaces inexistentes o revocados.
            if path=='/api/public/whatsapp/webhook':
                import whatsapp_business
                answer=whatsapp_business.verify({k:v[0] for k,v in parse_qs(urlsplit(self.path).query).items()})
                return self.reply(200,answer,'text/plain; charset=utf-8') if answer is not None else self.reply(403,{'error':'No autorizado.'})
            tracking_file=re.fullmatch(r'/s/([A-Za-z0-9_-]{1,64})/files/([0-9]{1,9})(/meta|/thumb)?',path)
            if tracking_file:
                # Evidencias del enlace público: solo las visibles y no retiradas de la orden de ese enlace (las demás, «no disponible»).
                import order_tracking,order_evidence
                # Contador propio: las miniaturas y las partes de los originales no deben agotar el límite de la página de seguimiento.
                if limited(c,'tracking-files-ip:'+digest(self.client_address[0]),240,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                found=order_tracking.lookup(c,tracking_file[1])
                if not found:return self.reply(404,{'error':'Archivo no disponible.'})
                try:
                    fid=int(tracking_file[2])
                    if tracking_file[3]=='/meta':
                        info=order_evidence.meta(c,found['id'],fid,public=True);return self.reply(200,{k:info[k] for k in ('id','name','mime','size','parts','thumb')})
                    if tracking_file[3]=='/thumb':name,mime,raw=order_evidence.thumb(c,found['id'],fid,public=True)
                    else:
                        q=parse_qs(urlsplit(self.path).query);n=(q.get('part',['0'])[0] or '0')
                        name,mime,raw=order_evidence.part(c,found['id'],fid,int(n) if n.isdigit() else -1,public=True)
                except order_evidence.EvidenceError as error:return self.reply(404,{'error':'Archivo no disponible.'})
                return self.reply(200,raw,mime,filename=name)
            tracking_state=re.fullmatch(r'/s/([A-Za-z0-9_-]{1,64})/estado',path)
            if tracking_state:
                # Actualización automática del seguimiento (1.5.252): solo una huella opaca del estado; la página se recarga si cambia.
                import order_tracking,repair_stages
                if limited(c,'tracking-state-ip:'+digest(self.client_address[0]),90,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                found=order_tracking.lookup_id(c,tracking_state[1])
                if not found:return self.reply(404,{'error':'Enlace no disponible.'})
                return self.reply(200,{'v':repair_stages.signature(c,found)})
            portal_pay=re.fullmatch(r'/s/([A-Za-z0-9_-]{1,64})/cuenta/pago/([0-9]{1,9})',path)
            if portal_pay:
                # Cuentas y comprobante desde el seguimiento verificado: misma sesión de la orden y las mismas reglas del pago del presupuesto.
                import order_tracking,client_portal,payment_page
                if limited(c,'portal-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                oid,_,_,denied=self.portal_session(c,portal_pay[1])
                if denied:return self.reply(*denied)
                page,_=payment_page.portal(c,portal_pay[1],oid,int(portal_pay[2]),order_document(c,oid),reception_now())
                if not page:return self.reply(404,order_tracking.missing_page(),'text/html; charset=utf-8')
                audit(c,None,'portal_payment_view',oid);c.commit()
                return self.reply(200,page,'text/html; charset=utf-8')
            portal_route=re.fullmatch(r'/s/([A-Za-z0-9_-]{1,64})/cuenta(?:/(recibo/[0-9]{1,9}|entrega|factura/[0-9]{1,9}|estado|presupuesto)\.pdf|/(seguimiento|ficha|informe))?',path)
            if portal_route:
                # Portal seguro del cliente: enlace de seguimiento activo + últimos 4 dígitos de la identificación (sesión de 15 min). Solo lectura.
                import order_tracking,client_portal
                if limited(c,'portal-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                token=portal_route[1];oid=order_tracking.lookup_id(c,token);cfg=client_portal.settings(c)
                if not oid:return self.reply(404,order_tracking.missing_page(),'text/html; charset=utf-8')
                if not cfg['enabled'] or not client_portal.installed(c):
                    if portal_route[3]=='ficha':return self.reply(403,{'error':'Consulta no disponible.'})
                    return self.reply(503,client_portal.unavailable_page(),'text/html; charset=utf-8')
                code=c.execute("SELECT COALESCE(code,'OP-'||printf('%05d',id)) FROM orders WHERE id=?",(oid,)).fetchone()[0]
                jar=SimpleCookie()
                try:jar.load(self.headers.get('Cookie',''))
                except Exception:pass
                now=reception_now();expiry=client_portal.session_expiry(c,jar[client_portal.COOKIE].value if client_portal.COOKIE in jar else '',oid,token,now)
                if not (portal_route[2] or portal_route[3]):
                    if not expiry:
                        expired=client_portal.COOKIE in jar or parse_qs(urlsplit(self.path).query).get('sesion')==['vencida']
                        notice='Tu acceso venció. Vuelve a comprobar tu identidad.' if expired else ''
                        return self.reply(200,client_portal.form_page(token,code,notice,'error' if expired else 'info',
                                                                    document_kind=client_portal.document_kind(c,oid),follow=parse_qs(urlsplit(self.path).query).get('ir')==['seguimiento']),'text/html; charset=utf-8')
                    if parse_qs(urlsplit(self.path).query).get('ir')==['seguimiento']:
                        if self.browser_navigation():
                            self.smart_link_location=smart_links.CLEAN_PATH;return self.reply(303,b'','text/plain; charset=utf-8',cookie=self.clean_cookies(token,jar[client_portal.COOKIE].value))
                        self.smart_link_location='/s/%s/cuenta/seguimiento'%token;return self.reply(303,b'','text/plain; charset=utf-8')   # sesión vigente: directo al seguimiento
                    audit(c,None,'portal_view',oid);c.commit()
                    return self.reply(200,client_portal.account_page(token,client_portal.data(c,oid,now),cfg,expires_at=expiry),'text/html; charset=utf-8')
                if not expiry:return self.reply(403,client_portal.form_page(token,code,'Tu acceso venció. Confirma de nuevo los últimos cuatro dígitos.','error',document_kind=client_portal.document_kind(c,oid)),'text/html; charset=utf-8')
                if portal_route[3]:
                    import customer_device
                    info=customer_device.view(c,oid,token,cfg)
                    if portal_route[3]=='informe':
                        if not info['report']:return self.reply(404,{'error':'Informe no disponible.'})
                        return self.reply(200,customer_device.report_document(code,info['report']),
                                          'text/html; charset=utf-8',filename='INFORME-'+code+'.html')
                    if portal_route[3]=='ficha':
                        parts=customer_device.screen(info);rendered=parts['main'];side=parts['side']
                        printed=customer_device.render(info,printing=True) if cfg['cdi_print'] else ''
                        return self.reply(200,{'html':rendered,'side':side,'print':printed,'snapshot':digest(rendered+side+printed),
                                               'quote_pending':(info.get('quote') or {}).get('status')=='enviado',
                                               'checked_at':now.isoformat(timespec='seconds')})
                    if self.browser_navigation():
                        self.smart_link_service='seguimiento-reparacion';self.smart_link_location=smart_links.CLEAN_PATH
                        return self.reply(303,b'','text/plain; charset=utf-8',cookie=self.clean_cookies(token,jar[client_portal.COOKIE].value))
                    page=self.tracking_verified_html(c,token,oid,cfg,expiry,now)
                    if not page:return self.reply(404,order_tracking.missing_page(),'text/html; charset=utf-8')
                    return self.reply(200,page,'text/html; charset=utf-8')
                doc=portal_route[2]
                import vouchers
                if doc.startswith('recibo/'):
                    if not cfg['receipts']:return self.reply(403,{'error':'Descarga no disponible.'})
                    found=vouchers.payment(c,oid,int(doc.split('/')[1]))
                    if not found or found['payment']['voided_at']:return self.reply(404,{'error':'Recibo no disponible.'})
                    import payment_pdf
                    pdf=payment_pdf.render(found['order'],found['payment'],found['account'],equipment.METHODS,now,found['tracking'],found['invoice']);name=payment_pdf.number(found['payment'])+'-'+found['order']['code']+'.pdf'
                elif doc=='presupuesto':
                    import customer_device,quote_pdf
                    if not customer_device.order_settings(c,oid).get('quote_approved'):
                        return self.reply(404,{'error':'Presupuesto no disponible.'})
                    selected=customer_device.public_quote(c,oid)
                    if not selected:return self.reply(404,{'error':'Presupuesto no disponible.'})
                    quote=quotes.get(c,selected['id'])
                    document=order_document(c,oid)
                    number=re.sub(r'\D','',str(document.get('identification') or ''))
                    document=dict(document,identification='•'*len(number),serial='')
                    pdf=quote_pdf.render(quotes.with_pdf_photos(c,quotes.detail(c,quote)),document)
                    name=selected['code']+'-PRESUPUESTO.pdf'
                elif doc=='entrega':
                    if not cfg['delivery']:return self.reply(403,{'error':'Descarga no disponible.'})
                    info=vouchers.delivery(c,oid)
                    if not isinstance(info,dict):return self.reply(404,{'error':'La orden todavía no se entregó.'})
                    pdf=vouchers.delivery_pdf(info,now);name='ENTREGA-'+code+'.pdf'
                elif doc.startswith('factura/'):
                    if not cfg['invoices']:return self.reply(403,{'error':'Descarga no disponible.'})
                    iid=int(doc.split('/')[1])
                    inv=c.execute("SELECT id FROM invoices WHERE id=? AND order_id=? AND status='autorizado' AND environment='2'",(iid,oid)).fetchone()
                    if not inv:return self.reply(404,{'error':'Factura no disponible.'})
                    import azur_invoicing as azur_portal
                    try:pdf=azur_portal.file_for(c,iid,'pdf')
                    except azur_portal.invoicing.InvoiceError:return self.reply(404,{'error':'El RIDE todavía no está disponible.'})
                    name='FACTURA-'+str(iid)+'.pdf'
                else:
                    if not cfg['statement']:return self.reply(403,{'error':'Descarga no disponible.'})
                    import account_statement as st
                    client_id=c.execute('SELECT d.client_id FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?',(oid,)).fetchone()[0]
                    pdf=st.render(st.data_for(c,client_id,now,False),'a4');name='ESTADO-DE-CUENTA.pdf'
                audit(c,None,'portal_download_'+doc.split('/')[0],oid);c.commit()
                return self.reply(200,pdf,'application/pdf',filename=name)
            tracking_page=re.fullmatch(r'/s/([A-Za-z0-9_-]{1,64})(/qr\.svg|/barcode\.svg)?',path)
            if tracking_page:
                import order_tracking
                if limited(c,'tracking-ip:'+digest(self.client_address[0]),120 if tracking_page[2] else 40,300):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                found=order_tracking.lookup(c,tracking_page[1])
                if found and not tracking_page[2] and self.browser_navigation():
                    # Enlaces del QR, WhatsApp, correo y PDF (cortos o históricos): el navegador queda en /seguimiento, sin el código en la dirección.
                    self.smart_link_service='seguimiento-reparacion';self.smart_link_location=smart_links.CLEAN_PATH
                    return self.reply(303,b'','text/plain; charset=utf-8',cookie=self.clean_cookies(tracking_page[1]))
                if tracking_page[2]:
                    # Códigos reales de la tarjeta pública: el QR lleva al propio enlace de seguimiento y el de barras al número de la orden.
                    if not found:return self.reply(404,{'error':'Enlace no disponible.'})
                    if tracking_page[2]=='/qr.svg':return self.reply(200,qr_image(order_tracking.legacy_url(tracking_page[1])+'#'+found['code'],'svg'),'image/svg+xml')
                    import barcode128
                    return self.reply(200,barcode128.svg(found['code']),'image/svg+xml')
                return self.reply(200 if found else 404,self.tracking_public_html(c,found,tracking_page[1]) if found else order_tracking.missing_page(),'text/html; charset=utf-8')
            if path == '/conditions':
                active=service_terms.current(c,reception_now())
                if not active:return self.reply(404,{'error':'Las condiciones vigentes aún no han sido publicadas.'})
                return self.reply(200,service_terms.public_page(active),'text/html; charset=utf-8')
            signed_public=re.fullmatch(r'/conditions/([a-f0-9]{32})/firmado\.pdf',path)
            if signed_public:
                # 1.5.271: original firmado electrónicamente de una versión publicada, tal como se recibió (documento público, sin datos personales).
                import conditions_signed
                found=conditions_signed.file(c,terms_id=signed_public[1])
                if not found:return self.reply(404,{'error':'Esta versión no tiene un original firmado.'})
                return self.reply(200,found[1],'application/pdf',filename='CONDICIONES DE RECEPCIÓN Y SERVICIOS (firmado).pdf')
            terms_pdf=re.fullmatch(r'/conditions/([a-f0-9]{32})\.pdf',path)
            if terms_pdf:
                # PDF oficial de una versión publicada: mismo contenido público que la página, sin datos personales.
                row=c.execute('SELECT * FROM service_terms WHERE id=?',(terms_pdf[1],)).fetchone()
                if not row:return self.reply(404,{'error':'Versión de condiciones no disponible.'})
                import conditions_pdf
                return self.reply(200,conditions_pdf.render_conditions(dict(row)),'application/pdf',filename=conditions_pdf.FILE_NAME)
            public_terms=re.fullmatch(r'/conditions/([a-f0-9]{32})',path)
            if public_terms:
                row=c.execute('SELECT * FROM service_terms WHERE id=?',(public_terms[1],)).fetchone()
                if not row:return self.reply(404,{'error':'Versión de condiciones no disponible.'})
                import conditions_signed
                signed=conditions_signed.latest(c,row['id'])
                return self.reply(200,service_terms.public_page(row,signed if signed and signed['verified'] in ('valida','no_verificable') else None),'text/html; charset=utf-8')
            user, _ = self.session(c)
            if path in ('/', '/login') or re.fullmatch(r'/orders/[^/]{1,80}',path):
                return self.page('dashboard.html' if user else 'login.html')
            staff_a4=re.fullmatch(r'/tarjeta/([0-9]{1,12})/a4',path)
            if staff_a4:
                # Seguimiento A4 con la información interna (1.5.248): solo administración y técnicos, como los paneles de repuestos y seguimientos.
                if not user:return self.page('login.html')
                if user['role'] not in ('administrador','tecnico'):return self.reply(404,{'error':'Página no disponible.'})
                import order_tracking,tracking_print
                oid=int(staff_a4[1])
                page=tracking_print.staff_page(c,oid,'/api/orders/%d/tracking-qr.png'%oid if order_tracking.active(c,oid)['active'] else '')
                if not page:return self.reply(404,{'error':'Orden no disponible.'})
                return self.reply(200,page,'text/html; charset=utf-8')
            staff_card=re.fullmatch(r'/tarjeta/([0-9]{1,12})',path)
            if staff_card:
                # Tarjeta de seguimiento para imprimir o guardar como PDF, con los datos internos: exige sesión.
                if not user:return self.page('login.html')
                import order_tracking
                found=order_tracking.staff_data(c,int(staff_card[1]))
                if not found:return self.reply(404,{'error':'Orden no disponible.'})
                return self.reply(200,order_tracking.card_page(found,'/api/orders/%d/tracking-qr.png'%found['id'] if order_tracking.active(c,found['id'])['active'] else '',False),'text/html; charset=utf-8')
            if path == '/forgot':
                return self.page('forgot.html')
            if path == '/registro':
                if not user or user['role']!='administrador':return self.reply(404,{'error':'Página no disponible.'})
                return self.reply(200,'<!doctype html><html lang="es"><head><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=/#settings?tab=users"><title>Gestión de Usuarios y Accesos</title></head><body><p><a href="/#settings?tab=users">Ir a Gestión de Usuarios y Accesos</a></p></body></html>','text/html; charset=utf-8')
            if path == '/reset':
                return self.page('reset.html')
            if not user:
                return self.reply(401, {'error':'Inicia sesión para continuar.'})
            agenda_item=re.fullmatch(r'/api/appointments/([0-9]+)',path)
            if agenda_item:
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                found=appointments.detail(c,int(agenda_item[1]),user['role']=='administrador')
                return self.reply(200,{'appointment':found}) if found else self.reply(404,{'error':'Cita no disponible.'})
            if path == '/api/appointments/availability':
                # Horarios para el personal: incluye el día de hoy (la reserva pública empieza mañana).
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                query=parse_qs(urlsplit(self.path).query)
                try: rows=appointments.available_slots(c,query.get('date',[''])[0],query.get('service',[''])[0],staff=True)
                except ValueError as error:return self.reply(400,{'error':str(error)})
                return self.reply(200,{'slots':[{'time':r['time']} for r in rows],'busy':appointments.busy_slots(c,query.get('date',[''])[0],query.get('service',[''])[0],staff=True)})
            if path in ('/api/holidays','/api/holidays/today'):
                # Feriados: nacionales calculados y los definidos por administración, con su modo de atención y los conflictos con citas vigentes.
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                import holidays
                today=appointments.now().date()
                if path.endswith('/today'):return self.reply(200,{'notice':holidays.notice(c,today),'reminders':holidays.reminders(c,today) if user['role']=='administrador' else [],'conflicts':len(holidays.conflicts(c,today)) if user['role']=='administrador' else 0})
                year=parse_qs(urlsplit(self.path).query).get('year',[''])[0]
                if year and not (year.isdigit() and today.year-1<=int(year)<=today.year+5):return self.reply(400,{'error':'Año no válido.'})
                year=int(year or today.year)
                return self.reply(200,{'year':year,'today':today.isoformat(),'rows':holidays.between(c,appointments.date(year,1,1),appointments.date(year,12,31)),'hidden':holidays.hidden(c,year),'modes':holidays.MODES,'scopes':holidays.SCOPES,
                    'conflicts':holidays.conflicts(c,today),'notice':holidays.notice(c,today),'can_edit':user['role']=='administrador'})
            if path == '/api/agenda':
                # Agenda de Mantenimientos de Clientes: citas (misma tabla que la reserva en línea) y mantenimientos preventivos.
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                query=parse_qs(urlsplit(self.path).query);today=appointments.now().date()
                try:
                    first=appointments.date.fromisoformat(query.get('from',[''])[0]) if query.get('from',[''])[0] else today-appointments.timedelta(days=7)
                    last=appointments.date.fromisoformat(query.get('to',[''])[0]) if query.get('to',[''])[0] else today+appointments.timedelta(days=60)
                except ValueError:return self.reply(400,{'error':'Fecha no válida.'})
                if last<first or (last-first).days>400:return self.reply(400,{'error':'El período admite hasta 400 días.'})
                rows,summary=appointments.agenda(c,appointments.stamp(appointments.datetime.combine(first,appointments.time.min,appointments.TZ)),appointments.stamp(appointments.datetime.combine(last+appointments.timedelta(days=1),appointments.time.min,appointments.TZ)))
                preventive=maintenance.rows(c)
                summary['preventive']=sum(1 for r in preventive if r['state']=='scheduled' and r['due_date']>=today.isoformat())
                summary['overdue']=sum(1 for r in preventive if r['state']=='scheduled' and r['due_date']<today.isoformat())
                import holidays
                return self.reply(200,{'holidays':holidays.between(c,first,last),'holiday_notice':holidays.notice(c,today),'holiday_reminders':holidays.reminders(c,today) if user['role']=='administrador' else [],'appointments':rows,'maintenance':preventive,'summary':summary,'today':today.isoformat(),'from':first.isoformat(),'to':last.isoformat(),'statuses':appointments.STATUSES,'services':appointments.services(c),'device_types':DEVICE_TYPES,'confirmation':appointments.confirmation_mode(c),'settings':appointments.settings(c) if user['role']=='administrador' else None})
            if path == '/api/appointments':
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                query=parse_qs(urlsplit(self.path).query);view=query.get('view',['day'])[0];raw=query.get('date',[''])[0]
                try:day=appointments.date.fromisoformat(raw) if raw else appointments.now().date()
                except ValueError:return self.reply(400,{'error':'Fecha inválida.'})
                if view=='month':start=appointments.datetime(day.year,day.month,1,tzinfo=appointments.TZ);next_month=appointments.date(day.year+(day.month==12),day.month%12+1,1);end=appointments.datetime.combine(next_month,appointments.time.min,appointments.TZ)
                elif view=='week':start=appointments.datetime.combine(day-appointments.timedelta(days=day.weekday()),appointments.time.min,appointments.TZ);end=start+appointments.timedelta(days=7)
                elif view=='day':start=appointments.datetime.combine(day,appointments.time.min,appointments.TZ);end=start+appointments.timedelta(days=1)
                else:return self.reply(400,{'error':'Vista de agenda inválida.'})
                rows=appointments.admin_rows(c,appointments.stamp(start),appointments.stamp(end))
                return self.reply(200,{'rows':rows,'view':view,'date':day.isoformat(),'settings':appointments.settings(c) if user['role']=='administrador' else None})
            device_route=re.fullmatch(r'/api/orders/([0-9]{1,9})/customer-device',path)
            if device_route:
                import customer_device
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                oid=int(device_route[1])
                if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                quote=customer_device.public_quote(c,oid)
                return self.reply(200,{'data':customer_device.order_settings(c,oid),
                                       'photos':customer_device.photos(c,oid),'labels':customer_device.fields_for(c.execute("SELECT COALESCE(NULLIF(d.kind,''),d.category) FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?",(oid,)).fetchone()[0]),
                                       'replacement_parts':[{'id':p['id'],'name':p['name']} for p in customer_device.replacement_parts(c,oid)],
                                       'replacement_quote':dict(quote) if quote else None})
            battery_route=re.fullmatch(r'/api/orders/([0-9]{1,9})/battery(?:/image/([0-9]{1,12}))?',path)
            if battery_route:
                import order_battery
                if user['role'] not in ('administrador','tecnico'):
                    return self.reply(403,{'error':'Acceso no permitido.'})
                oid=int(battery_route[1])
                try:
                    if battery_route[2]:
                        mime,image=order_battery.image(c,oid,int(battery_route[2]))
                        return self.reply(200,image,mime)
                    before=parse_qs(urlsplit(self.path).query).get('before',[''])[0]
                    if before and not re.fullmatch(r'[0-9]{1,12}',before):
                        return self.reply(400,{'error':'Página de historial inválida.'})
                    return self.reply(200,order_battery.read(c,oid,int(before) if before else None))
                except order_battery.BatteryError as error:return self.reply(error.status,{'error':str(error)})
            # ADI Privacy Guard 2.0 · consultas de política, centro, alertas y ficha por orden.
            privacy_order_get=re.fullmatch(r'/api/orders/([0-9]{1,9})/privacy(?:/(audit|credentials|incidents|rights|history|links|alerts))?',path)
            if path in ('/api/privacy/center','/api/privacy/center/events','/api/privacy/center/preferences'):
                if user['role']!='administrador':
                    return self.reply(403,{'error':'Solo administración consulta el Centro de Privacidad.'})
                import privacy_center
                query=parse_qs(urlsplit(self.path).query)
                if path=='/api/privacy/center/events':
                    try:offset=max(0,int(query.get('offset',['0'])[0]))
                    except ValueError:offset=0
                    return self.reply(200,privacy_center.list_events(c,event=query.get('event',[''])[0],q=query.get('q',[''])[0],offset=offset))
                if path=='/api/privacy/center/preferences':
                    return self.reply(200,privacy_center.list_preferences(c,purpose=query.get('purpose',[''])[0],q=query.get('q',[''])[0]))
                return self.reply(200,privacy_center.dashboard(c,reception_now()))
            if path in ('/api/privacy','/api/privacy/policy','/api/privacy/dashboard','/api/privacy/alerts') or privacy_order_get:
                if user['role'] not in ('administrador','tecnico'):
                    return self.reply(403,{'error':'Acceso no permitido.'})
                now=reception_now()
                try:
                    if path=='/api/privacy/policy':
                        return self.reply(200,{'policy':adi_privacy_guard.policy_public(c,now=now)})
                    if path in ('/api/privacy','/api/privacy/dashboard'):
                        if user['role']!='administrador':
                            return self.reply(403,{'error':'Solo administración consulta el centro de privacidad.'})
                        data=adi_privacy_guard.dashboard(c,now=now);c.commit()
                        return self.reply(200,data)
                    if path=='/api/privacy/alerts':
                        if user['role']!='administrador':
                            return self.reply(403,{'error':'Solo administración consulta las alertas de seguridad.'})
                        state=parse_qs(urlsplit(self.path).query).get('status',['active'])[0]
                        if state not in ('active','open','acknowledged','resolved','dismissed','all'):
                            return self.reply(400,{'error':'Filtro de alertas inválido.'})
                        return self.reply(200,{'alerts':adi_privacy_guard.list_alerts(c,status=state,limit=200)})
                    oid=int(privacy_order_get[1])
                    order=c.execute('SELECT o.*,d.client_id FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?',(oid,)).fetchone()
                    if not order:return self.reply(404,{'error':'Orden no disponible.'})
                    order=dict(order)
                    device_authorizations.attach(c,order,c.execute("SELECT COALESCE(NULLIF(kind,''),category) t FROM devices WHERE id=?",(order['device_id'],)).fetchone()['t'] if order.get('device_id') else '')
                    section=privacy_order_get[2] or ''
                    if section=='audit':
                        return self.reply(200,{'events':adi_privacy_guard.list_audit(c,order_id=oid,limit=100)})
                    if section=='credentials':
                        return self.reply(200,{'credentials':adi_privacy_guard.list_credentials(c,oid)})
                    if section=='incidents':
                        rows=[r for r in adi_privacy_guard.list_incidents(c,limit=200) if r.get('order_id')==oid]
                        return self.reply(200,{'incidents':rows})
                    if section=='rights':
                        rows=[r for r in adi_privacy_guard.list_rights_requests(c,limit=200) if r.get('order_id')==oid]
                        return self.reply(200,{'requests':rows})
                    if section=='history':
                        return self.reply(200,{'history':adi_privacy_guard.list_history(c,oid)})
                    if section=='links':
                        adi_privacy_guard.expire_links(c,oid,now);c.commit()
                        return self.reply(200,{'links':adi_privacy_guard.list_consent_links(c,oid),'ready':adi_privacy_guard.v2_ready(c,'privacy_consent_links')})
                    if section=='alerts':
                        return self.reply(200,{'alerts':adi_privacy_guard.list_alerts(c,status='all',order_id=oid,limit=100)})
                    adi_privacy_guard.attach(c,order,user=user,now=now)
                    return self.reply(200,{
                        'privacy_guard':order.get('privacy_guard'),
                        'privacy_policy':order.get('privacy_policy'),
                        'credentials':adi_privacy_guard.list_credentials(c,oid),
                    })
                except adi_privacy_guard.PrivacyError as error:
                    return self.reply(error.status,{'error':str(error),'fields':error.fields})
            lab_original=re.fullmatch(r'/api/adi/lab/knowledge/([0-9]{1,9})/original',path)
            if lab_original:
                import adi_lab
                try:
                    name, original=adi_lab.original(c,int(lab_original[1]),user)
                    return self.reply(200,original,'application/octet-stream',filename=name)
                except adi_lab.LabError as error:return self.reply(error.status,{'error':str(error)})
            lab_order=re.fullmatch(r'/api/orders/([0-9]{1,9})/adi-lab',path)
            if lab_order or path=='/api/adi/lab/knowledge':
                import adi_lab
                query=parse_qs(urlsplit(self.path).query)
                category=query.get('category',[''])[0]
                term=query.get('q',[''])[0]
                try:
                    adi_lab.require_staff(user)
                    if limited(c,'adi-lab-read:'+str(user['id']),60,60):
                        return self.reply(429,{'error':'Demasiadas consultas de laboratorio. Espera un minuto.'})
                    if lab_order and query.get('diagnoses',[''])[0]=='1':
                        return self.reply(200,adi_lab.diagnosis_history(c,int(lab_order[1]),user))
                    if lab_order:
                        return self.reply(200,adi_lab.draft(c,int(lab_order[1]),user,category,term,reception_now()))
                    rows=adi_lab.search(c,user,term,category,query.get('review',[''])[0]=='1')
                    return self.reply(200,{'rows':rows})
                except adi_lab.LabError as error:
                    return self.reply(error.status,{'error':str(error)})
            if path == '/api/adi/status':
                # Estado real de ADI para la redacción y los canales; no expone claves.
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                import adi_ai
                usage=c.execute("SELECT COUNT(*) n FROM adi_actions WHERE action='writing_improve' AND created_at>=?",(reception_now().date().isoformat(),)).fetchone()['n']
                auto_receipt=c.execute("SELECT value FROM system_state WHERE key='receipt_mail_auto'").fetchone()
                return self.reply(200,{'writing':adi_ai.status(c),'today':usage,'channels':{'mail':mail_allowed(user),'web_chat':True,'whatsapp':__import__('whatsapp_business').ready()},'receipt_mail_auto':not (auto_receipt and auto_receipt['value']=='off')})
            if path == '/api/adi/voice':
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración configura la voz de ADI.'})
                import adi_voice
                return self.reply(200,adi_voice.admin_status(c,reception_now()))
            if path == '/api/adi/realtime':
                # ADI Voice Premium 9.0: estado, preferencias de voz de este usuario, consumo mensual y costo estimado. No expone claves.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la voz de ADI.'})
                import adi_realtime
                return self.reply(200,adi_realtime.status(c,reception_now(),user['id']))
            if path == '/api/adi/assistant/prefs':
                # ADI 8.0: preferencias del asistente de este usuario (solo presentación y comportamiento; no dan permisos).
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                import adi_prefs
                return self.reply(200,adi_prefs.payload(c,user['id']))
            if path == '/api/adi/admin/summary':
                # ADI 8.0: resumen gerencial por período (hoy, semana, mes). Solo administración; solo lectura.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                import adi_executive
                data=adi_executive.summary(c,reception_now(),parse_qs(urlsplit(self.path).query).get('period',['hoy'])[0])
                return self.reply(200,{'answer':adi_executive.text(data),'card':adi_executive.card(data)})
            if path == '/api/adi/admin/alerts':
                # Trabajos atrasados y pendientes para el aviso de ADI al abrir el asistente. Solo administración; solo lectura.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                import adi_admin
                import adi_cards,adi_modes
                found=adi_admin.alerts(c,reception_now())
                # ADI 8.0: el mismo aviso en forma de tarjeta inteligente (resumen superior y una tarjeta por orden).
                found['card']=adi_cards.enrich(c,adi_modes.alert_card(found),reception_now().date())
                return self.reply(200,found)
            if path == '/api/adi/admin':
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                import adi_ai
                import adi_exec,adi_lab
                return self.reply(200,{'enabled':bool(adi_ai.openai_key()),'message':'ADI responde consultas operativas desde datos autorizados.','live':adi.snapshot(c,reception_now()),'service':adi_exec.service(c,reception_now()),
                                       'user':{'first_name':(user['name'] or '').split(' ')[0]},'history_ready':adi_exec.installed(c),
                                       'integrations':adi_exec.integrations_status(c,reception_now()),
                                       'extra':{'lab_installed':adi_lab.installed(c),'transfers_pending':c.execute("SELECT COUNT(*) FROM bank_transfers WHERE status='pendiente'").fetchone()[0]}})
            if path == '/api/portal/settings':
                # Portal seguro del cliente: qué puede ver y descargar el cliente (permisos independientes por acción). Solo administración.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración configura el portal del cliente.'})
                import client_portal
                return self.reply(200,{'settings':client_portal.settings(c),'labels':client_portal.LABELS,'installed':client_portal.installed(c)})
            if path in ('/api/adi/admin/forecast','/api/adi/admin/operational-brief'):
                import adi_exec
                tool='pronostico_ordenes' if path.endswith('/forecast') else 'resumen_coordinado'
                if not adi_exec.allowed(user,tool):
                    return self.reply(403,{'error':'Solo administración consulta el pronóstico de ADI.'})
                result=adi_exec.run(c,reception_now(),tool,{},user)
                if result.get('error'):
                    return self.reply(503,{'error':'No se pudo calcular el pronóstico.'})
                return self.reply(200,result)
            if path == '/api/adi/admin/insights':
                # ADI Intelligence Insights: recomendaciones verificables (solo lectura). Solo administración.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                import adi_exec
                return self.reply(200,adi_exec.monitor_insights(c,reception_now()))
            adi_conversation=re.fullmatch(r'/api/adi/conversations(?:/([0-9]+))?',path)
            if adi_conversation:
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                if adi_conversation[1]:
                    # Cada conversación solo es visible para quien la creó.
                    row=c.execute('SELECT id,title,created_at,updated_at FROM adi_admin_conversations WHERE id=? AND user_id=?',(int(adi_conversation[1]),user['id'])).fetchone()
                    if not row:return self.reply(404,{'error':'Conversación no disponible.'})
                    import adi_exec
                    messages=[{'id':m['id'],'role':m['role'],'content':m['content'],'links':json.loads(m['links'] or '[]'),'created_at':m['created_at']} for m in c.execute('SELECT * FROM adi_admin_messages WHERE conversation_id=? ORDER BY id',(row['id'],))]
                    flags={'favorite':False,'archived':False}
                    if adi_exec.installed(c):
                        metas={r['message_id']:r for r in c.execute('SELECT * FROM adi_admin_meta WHERE message_id IN (SELECT id FROM adi_admin_messages WHERE conversation_id=?)',(row['id'],))}
                        rates={r['message_id']:r['rating'] for r in c.execute('SELECT message_id,rating FROM adi_admin_feedback WHERE user_id=? AND message_id IN (SELECT id FROM adi_admin_messages WHERE conversation_id=?)',(user['id'],row['id']))}
                        for m in messages:
                            meta=metas.get(m['id'])
                            if meta:m.update(steps=json.loads(meta['steps']),sources=json.loads(meta['sources']),consulted_at=meta['consulted_at'])
                            if m['id'] in rates:m['rating']=rates[m['id']]
                        f=c.execute('SELECT favorite,archived FROM adi_admin_flags WHERE conversation_id=?',(row['id'],)).fetchone()
                        if f:flags={'favorite':bool(f['favorite']),'archived':bool(f['archived'])}
                    return self.reply(200,{'conversation':dict(row,**flags),'messages':messages})
                import adi_exec
                qs=parse_qs(urlsplit(self.path).query);term=qs.get('q',[''])[0].strip()[:100];view=qs.get('view',['recientes'])[0]
                ready=adi_exec.installed(c)
                cols='v.id,v.title,v.updated_at'+(',COALESCE(f.favorite,0) favorite,COALESCE(f.archived,0) archived' if ready else ',0 favorite,0 archived')
                join=' LEFT JOIN adi_admin_flags f ON f.conversation_id=v.id' if ready else ''
                cond=' AND COALESCE(f.archived,0)=1' if ready and view=='archivadas' else ' AND COALESCE(f.favorite,0)=1 AND COALESCE(f.archived,0)=0' if ready and view=='favoritas' else (' AND COALESCE(f.archived,0)=0' if ready else '')
                if term:rows=c.execute('SELECT DISTINCT '+cols+' FROM adi_admin_conversations v'+join+' LEFT JOIN adi_admin_messages m ON m.conversation_id=v.id WHERE v.user_id=? AND (instr(lower(v.title),lower(?))>0 OR instr(lower(m.content),lower(?))>0)'+cond+' ORDER BY v.updated_at DESC LIMIT 60',(user['id'],term,term))
                else:rows=c.execute('SELECT '+cols+' FROM adi_admin_conversations v'+join+' WHERE v.user_id=?'+cond+' ORDER BY v.updated_at DESC LIMIT 80',(user['id'],))
                return self.reply(200,{'rows':[dict(r,favorite=bool(r['favorite']),archived=bool(r['archived'])) for r in rows],'view':view,'history_ready':ready})
            if path == '/api/adi/live':
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                q_live=parse_qs(urlsplit(self.path).query);arg_live=lambda k,d='':(q_live.get(k,[d])[0] or d)[:30]
                import support_sessions
                # Customer Care 6.0: el listado aplica los cierres vencidos (como mucho cada 15 s) para no mostrar sesiones vencidas como activas.
                try:support_sessions.sweep(c,reception_now());c.commit()
                except Exception as error:print('support-sweep live',type(error).__name__,flush=True)
                result=live_support.rows(c,arg_live('scope','active'),arg_live('filter'),arg_live('channel'))
                return self.reply(200,{'rows':result,'server_time':appointments.stamp(appointments.now()),'filters':live_support.FILTERS,'metrics':live_support.metrics(c),
                                       'support':{'installed':support_sessions.installed(c),'settings':support_sessions.settings(c)},'missed':__import__('whatsapp_adi').missed(c) if user['role']=='administrador' else 0})
            if path == '/api/adi/live/stats':
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                q_st=parse_qs(urlsplit(self.path).query);today=reception_now().date()
                def pick(k,d):
                    v=q_st.get(k,[''])[0].strip()
                    if not v:return d
                    try:return appointments.date.fromisoformat(v).isoformat() if re.fullmatch(r'\d{4}-\d{2}-\d{2}',v) else None
                    except ValueError:return None
                start,end=pick("from",(today-appointments.timedelta(days=6)).isoformat()),pick("to",today.isoformat())
                if not start or not end:return self.reply(400,{'error':'Rango de fechas no válido.'})
                if start>end:start,end=end,start
                return self.reply(200,live_support.stats(c,start,end))
            if path == '/api/adi/live/settings':
                import support_sessions
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración configura el centro de atención.'})
                now_ls=reception_now()
                return self.reply(200,{'installed':support_sessions.installed(c),'settings':support_sessions.settings(c),'events':[e for e in support_sessions.events(c,0,30)],
                                       'simulation':support_sessions.simulate_activation(c,now_ls),'message':'' if support_sessions.installed(c) else support_sessions.NOT_INSTALLED})
            live_match=re.fullmatch(r'/api/adi/live/([0-9]+)',path)
            if live_match:
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                conv=c.execute('SELECT * FROM adi_conversations WHERE id=?',(int(live_match[1]),)).fetchone()
                if not conv:return self.reply(404,{'error':'Conversación no disponible.'})
                try:after=max(0,int(parse_qs(urlsplit(self.path).query).get('after',['0'])[0]))
                except ValueError:after=0
                return self.reply(200,live_support.detail(c,conv,after,appointments.stamp(appointments.now()),user))
            if path=='/api/live-guests':
                import live_guests
                try:return self.reply(200,live_guests.panel(c,user,reception_now()))
                except live_guests.LiveError as error:return self.reply(error.status,{'error':str(error)})
            # 1.5.278 · PQRS en el panel: administración, todas; técnicos, solo las asignadas (lo decide pqrs.py, no la interfaz).
            if path=='/api/pqrs' or path.startswith('/api/pqrs/'):
                import pqrs
                query={k:v[0] for k,v in parse_qs(urlsplit(self.path).query).items()}
                try:
                    if path=='/api/pqrs':return self.reply(200,pqrs.list_cases(c,user,query,reception_now()))
                    if path=='/api/pqrs/count':return self.reply(200,{'new':pqrs.new_count(c,user)})
                    if path=='/api/pqrs/settings':
                        if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                        return self.reply(200,pqrs.settings(c))
                    if path=='/api/pqrs/export.csv':
                        text=pqrs.export_csv(c,user,query);audit(c,user['id'],'pqrs_exported');c.commit()
                        return self.reply(200,text,'text/csv; charset=utf-8',filename='pqrs-'+reception_now().strftime('%Y%m%d')+'.csv')
                    found=re.fullmatch(r'/api/pqrs/([0-9]+)(?:/files/([0-9]+)(?:/([0-9]+))?)?',path)
                    if not found:return self.reply(404,{'error':'No encontrado.'})
                    cid=int(found[1])
                    if found[3] is not None:return self.reply(200,pqrs.file_part(c,user,cid,int(found[2]),int(found[3])))
                    if found[2]:return self.reply(200,pqrs.file_meta(c,user,cid,int(found[2])))
                    return self.reply(200,pqrs.detail(c,user,cid))
                except pqrs.PqrsError as error:
                    return self.reply(error.status,{'error':str(error),'fields':error.fields})
            # 1.5.275 · WhatsApp Business: configuración e historial (solo administración) y avisos de una orden (administración y técnicos).
            if path=='/api/whatsapp':
                import whatsapp_business
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                return self.reply(200,whatsapp_business.overview(c,os.getenv('APP_URL','http://127.0.0.1:8010')))
            attempts_match=re.fullmatch(r'/api/whatsapp/outbox/([0-9]+)/attempts',path)
            if attempts_match:
                # ADI Smart Notifications 3.0: historial de intentos y respuestas del proveedor de un aviso (solo lectura; personal).
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                import whatsapp_business as wa_
                row=c.execute('SELECT * FROM whatsapp_outbox WHERE id=?',(int(attempts_match[1]),)).fetchone()
                if not row:return self.reply(404,{'error':'Aviso no encontrado.'})
                return self.reply(200,{'attempts':wa_.attempts_of(c,row['id']),'adi':wa_.diagnose(row),'logged':bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='whatsapp_outbox_attempts'").fetchone())})
            if path=='/api/whatsapp/history':
                import whatsapp_business
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                return self.reply(200,whatsapp_business.history(c,{k:v[0] for k,v in parse_qs(urlsplit(self.path).query).items()}))
            wa_order=re.fullmatch(r'/api/orders/([0-9]+)/whatsapp',path)
            if wa_order:
                import whatsapp_business
                try:return self.reply(200,whatsapp_business.for_order(c,int(wa_order[1]),user))
                except whatsapp_business.WhatsAppError as error:return self.reply(error.status,{'error':str(error)})
            identity_order=re.fullmatch(r'/api/orders/([0-9]+)/identity',path)
            if identity_order:
                # Verificación de identidad por WhatsApp (contactos autorizados, sesiones, intentos y alertas). Solo administración.
                import whatsapp_identity
                try:return self.reply(200,whatsapp_identity.overview(c,int(identity_order[1]),user,reception_now()))
                except whatsapp_identity.IdentityError as error:return self.reply(error.status,{'error':str(error)})
            if path == '/api/me':
                prefs=c.execute('SELECT value FROM system_state WHERE key=?',('mail_prefs:'+str(user['id']),)).fetchone() if mail_allowed(user) else None
                lang=c.execute('SELECT value FROM system_state WHERE key=?',('ui_lang:'+str(user['id']),)).fetchone()
                return self.reply(200, {'idle':None if user['remember'] else {'seconds':IDLE_SECONDS,'warning':IDLE_WARNING},'user':dict(user,lang=lang['value'] if lang and lang['value'] in UI_LANGUAGES else None,photo=profile_photo_stamp(c,user['id']),mail=mail_allowed(user),mail_prefs=json.loads(prefs['value']) if prefs else None,mail_signature=mail_signature_card(c) if mail_allowed(user) else None,storage='cloud' if remote_db.configured() else 'local'),'server_time':time.time()})
            if path == '/api/deliveries':
                # Próximas Entregas: solo equipos terminados (listos o en espera de retiro) y entregas recientes; nunca órdenes en reparación.
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                today=reception_now().date();since=(today-appointments.timedelta(days=30)).isoformat()
                rows=[dict(r) for r in c.execute("SELECT o.id,o.code,o.status,o.estimated_delivery,o.updated_at,o.delivered_at,o.assigned_to,COALESCE((SELECT name FROM users WHERE id=o.assigned_to),'Sin asignar') responsible,cl.id client_id,cl.name client,cl.phone,cl.email,COALESCE(NULLIF(d.kind,''),d.category) type,d.brand,d.model,d.serial,(SELECT e.comment FROM order_history e WHERE e.order_id=o.id AND e.comment!='' ORDER BY e.id DESC LIMIT 1) note FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.status IN ('listo','espera_entrega') OR (o.status='entregado' AND o.delivered_at>=?) ORDER BY CASE o.status WHEN 'entregado' THEN 1 ELSE 0 END,CASE WHEN o.estimated_delivery='' THEN 1 ELSE 0 END,o.estimated_delivery,o.id LIMIT 400",(since,))]
                for row in rows:
                    due=row['estimated_delivery'] or '';since_ready=row['updated_at'][:10] if row['status']!='entregado' else ''
                    row['waiting_days']=(today-appointments.date.fromisoformat(since_ready)).days if since_ready else None
                    # Estado de entrega derivado de datos reales: estado de la orden y fecha estimada.
                    row['delivery']='delivered' if row['status']=='entregado' else 'pickup' if row['status']=='espera_entrega' else 'overdue' if due and due<today.isoformat() else 'scheduled' if due>today.isoformat() else 'ready'
                    row['today']=row['status']!='entregado' and due==today.isoformat()
                return self.reply(200,{'rows':rows,'today':today.isoformat()})
            if path == '/api/receipt-mail/history':
                # Últimos envíos de comprobantes (todas las órdenes), para revisar resultados y errores.
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                rows=[dict(r) for r in c.execute('SELECT m.order_id,o.code,m.mode,m.recipient,m.result,m.detail,m.created_at,u.name actor FROM order_receipt_mail m JOIN orders o ON o.id=m.order_id LEFT JOIN users u ON u.id=m.actor_id ORDER BY m.id DESC LIMIT 30')]
                try:sender=mail_pro.settings()['username'] if mail_pro.configured() else ''
                except mail_pro.MailError:sender=''
                return self.reply(200,{'rows':rows,'sender':sender,'configured':bool(sender)})
            if path == '/api/order-draft':
                # Borrador de Nueva orden del propio usuario.
                return self.reply(200,{'draft':order_drafts.read(c,user)})
            if path == '/api/weather':
                return self.reply(200, current_weather(force=parse_qs(urlsplit(self.path).query).get('fresh',[''])[0]=='1'))
            if path == '/api/time':
                return self.reply(200, {'server_time':time.time(),'timezone':'America/Guayaquil'})
            if path == '/api/thermal-printer':return self.reply(200,thermal_printing.capability())
            if path == '/api/corporate':return self.reply(200,corporate.settings())
            if path in ('/api/conditions/draft','/api/conditions/draft.pdf'):
                draft=corporate.terms_draft()
                if path.endswith('.pdf'):
                    import conditions_pdf
                    return self.reply(200,conditions_pdf.render_conditions(draft),'application/pdf',filename=conditions_pdf.DRAFT_FILE_NAME)
                return self.reply(200,draft)
            if path == '/api/conditions/current':
                active=service_terms.current(c,reception_now())
                return self.reply(200,{'terms':({**service_terms.metadata(active),'full_text':active['full_text']} if active else None),'required':terms_required()})
            if path == '/api/authorization-profiles':
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede consultar esta configuración.'})
                return self.reply(200,{'groups':device_authorizations.load(c),'device_types':DEVICE_TYPES,'sections':device_authorizations.SECTIONS,'changes':device_authorizations.changes(c)})
            if path.startswith('/api/business-signature'):
                # 1.5.271 · Firma empresarial visual: solo administración. Es una imagen de identificación, no una firma electrónica.
                import business_signature
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona la firma empresarial.'})
                bs_query=parse_qs(urlsplit(self.path).query)
                try:
                    if path=='/api/business-signature':return self.reply(200,business_signature.overview(c))
                    if path=='/api/business-signature/preview.pdf':
                        target=bs_query.get('doc',['a4'])[0]
                        target=target if target in ('a4','ticket','ticket-digital') else 'a4'
                        return self.reply(200,business_signature.preview_pdf(c,target),'application/pdf',filename='vista-previa-firma-'+target+'.pdf')
                    bs_file=re.fullmatch(r'/api/business-signature/([0-9]{1,9})/(original|ticket\.png)',path)
                    if bs_file:
                        if bs_file[2]=='original':
                            found=business_signature.original(c,int(bs_file[1]))
                            if not found:return self.reply(404,{'error':'Versión no encontrada.'})
                            return self.reply(200,found[1],found[0],filename=found[2])
                        width=bs_query.get('w',['48'])[0]
                        if not width.isdigit() or int(width) not in business_signature.TICKET_WIDTHS:return self.reply(400,{'error':'Ancho no válido.'})
                        return self.reply(200,business_signature.thermal_preview(c,int(bs_file[1]),int(width)),'image/png')
                except business_signature.SignatureError as error:return self.reply(error.status,{'error':str(error)})
                return self.reply(404,{'error':'No encontrado.'})
            if path == '/api/conditions':
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede consultar el historial de publicación.'})
                return self.reply(200,service_terms.overview(c,reception_now()))
            signed_file=re.fullmatch(r'/api/conditions/signed/([0-9]{1,9})\.pdf',path)
            if signed_file:
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                import conditions_signed
                found=conditions_signed.file(c,rid=int(signed_file[1]))
                if not found:return self.reply(404,{'error':'Original firmado no encontrado.'})
                return self.reply(200,found[1],'application/pdf',filename=found[0])
            terms_compare=re.fullmatch(r'/api/conditions/compare/([0-9a-f]{32})',path)
            if terms_compare:
                # Diferencias de una versión publicada frente a la inmediatamente anterior.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede comparar versiones.'})
                row=c.execute('SELECT * FROM service_terms WHERE id=?',(terms_compare[1],)).fetchone()
                if not row:return self.reply(404,{'error':'Versión no disponible.'})
                older=c.execute('SELECT * FROM service_terms WHERE published_at<? ORDER BY published_at DESC LIMIT 1',(row['published_at'],)).fetchone()
                return self.reply(200,{'version':row['version'],'previous':older['version'] if older else '','diff':service_terms.compare(older['full_text'] if older else '',row['full_text'])})
            if path == '/api/document-logo.png':
                from document_logo import monochrome_png
                return self.reply(200,monochrome_png(),'image/png')
            if path == '/api/reception-options':
                brands = [dict(r) for r in c.execute('SELECT name,category FROM brands ORDER BY name COLLATE NOCASE')]
                # SVG primero: al ordenar por nombre, «marca.png» queda antes y «marca.svg» lo reemplaza.
                logos = {f.stem:f.name for f in sorted((ROOT / 'static' / 'brands').glob('*')) if f.suffix in ('.svg','.png') and re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', f.stem)}
                import device_brands,device_manufacturers
                return self.reply(200, {'reception_catalog':__import__('reception_details').catalog(),'geo_metadata':GEO_METADATA,'device_types':DEVICE_TYPES,'brands':brands,'brand_logos':logos,'manufacturers':device_brands.catalog(device_manufacturers.configured(),device_manufacturers.statuses()),'authorization_catalog':device_authorizations.catalog(c)})
            if path.startswith('/api/geo/'):
                query=parse_qs(urlsplit(self.path).query)
                get=lambda key:query.get(key,[''])[0][:150]
                level=path[len('/api/geo/'):]
                if level not in ('provinces','cantons','parishes','localities'):
                    return self.reply(404, {'error':'Catálogo no disponible.'})
                return self.reply(200, {'rows':search_geography(level,get('province'),get('canton'),get('parish'),get('q')),'metadata':GEO_METADATA})
            if path.startswith('/api/order-by-code/'):
                code = unquote(path[len('/api/order-by-code/'):])
                row = c.execute('SELECT id FROM orders WHERE code=?',(reception.current_order_code(c,code),)).fetchone()
                if not row:
                    return self.reply(404, {'error':'Orden no disponible.'})
                return self.reply(200, {'id':row['id']})
            photo_view=re.fullmatch(r'/api/users/([0-9]+)/photo',path)
            if photo_view:
                # Foto de perfil de una cuenta del equipo: solo para sesiones iniciadas.
                picture=c.execute('SELECT mime,data FROM user_photos WHERE user_id=?',(int(photo_view[1]),)).fetchone()
                if not picture:return self.reply(404,{'error':'Sin foto de perfil.'})
                return self.reply(200,base64.b64decode(picture['data']),picture['mime'])
            staff_authorization=re.fullmatch(r'/api/orders/([0-9]+)/client-authorization\.pdf',path)
            if staff_authorization:
                import client_authorization
                signed=c.execute("SELECT a.*,COALESCE(o.code,'OP-'||printf('%05d',o.id)) code FROM client_authorizations a JOIN orders o ON o.id=a.order_id WHERE a.order_id=? AND a.status IN ('signed','rejected') ORDER BY a.id DESC LIMIT 1",(int(staff_authorization[1]),)).fetchone()
                if not signed:return self.reply(404,{'error':'Esta orden no tiene una autorización firmada por el cliente.'})
                return self.reply(200,client_authorization.render_pdf(dict(signed)),'application/pdf',filename=signed['code']+'-AUTORIZACION.pdf')
            device_detail=re.fullmatch(r'/api/devices/([0-9]+)',path)
            if device_detail:
                # Ficha del equipo con su historial técnico: todas las órdenes del dispositivo, de la más reciente a la más antigua. Solo lectura.
                device=c.execute("SELECT d.id,d.code,d.client_id,COALESCE(NULLIF(d.kind,''),d.category) type,d.brand,d.model,d.serial,d.color,c.name client,c.phone,c.identification FROM devices d JOIN clients c ON c.id=d.client_id WHERE d.id=?",(int(device_detail[1]),)).fetchone()
                if not device:return self.reply(404,{'error':'Equipo no disponible.'})
                device=dict(device)
                history=[dict(r) for r in c.execute("SELECT o.id,COALESCE(o.code,'OP-'||printf('%05d',o.id)) code,o.created_at,o.received_at,o.delivered_at,o.status status_code,s.label status,o.problem,o.findings,o.recommendations,COALESCE((SELECT name FROM users WHERE id=o.assigned_to),'Sin asignar') responsible FROM orders o JOIN statuses s ON s.code=o.status WHERE o.device_id=? ORDER BY o.id DESC LIMIT 200",(device['id'],))]
                same=[dict(r) for r in c.execute("SELECT x.id,x.brand,x.model,x.serial,cl.name client,(SELECT COUNT(*) FROM orders o WHERE o.device_id=x.id) orders FROM devices x JOIN clients cl ON cl.id=x.client_id WHERE x.id!=? AND ?!='' AND lower(TRIM(COALESCE(x.serial,'')))=lower(?) ORDER BY x.id LIMIT 20",(device['id'],(device['serial'] or '').strip(),(device['serial'] or '').strip()))]
                return self.reply(200,{'device':device,'history':history,'duplicates':same,'summary':{'orders':len(history),'delivered':sum(1 for h in history if h['status_code']=='entregado'),'open':sum(1 for h in history if h['status_code']!='entregado'),'first':history[-1]['created_at'] if history else None,'last':history[0]['created_at'] if history else None}})
            stages_get=re.fullmatch(r'/api/orders/([0-9]+)/stages',path)
            if stages_get:
                # Etapas de la reparación de una orden (1.5.252, panel): la misma fuente que el seguimiento público; con huella para sincronizar.
                import repair_stages
                found=repair_stages.compute(c,int(stages_get[1]))
                if not found:return self.reply(404,{'error':'Orden no disponible.'})
                return self.reply(200,{**found,'signature':repair_stages.signature(c,int(stages_get[1]))})
            adi_get=re.fullmatch(r'/api/orders/([0-9]+)/adi',path)
            if adi_get:
                # 1.5.265: panel «Adi — Asistencia inteligente» de la orden (solo lectura, con los datos registrados).
                import adi_order
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                try:return self.reply(200,adi_order.panel(c,int(adi_get[1]),user,reception_now().replace(tzinfo=None)))
                except adi_order.AdiOrderError as error:return self.reply(error.status,{'error':str(error)})
            photo_name_get=re.fullmatch(r'/api/orders/([0-9]+)/photo-name',path)
            if photo_name_get:
                # 1.5.265: nombre descriptivo sugerido para una foto (el mismo que aplicará el servidor si no se escribe otro).
                import reception_details
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                oid=int(photo_name_get[1]);query=parse_qs(urlsplit(self.path).query)
                if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                category=query.get('category',[''])[0];category=category if category in reception_details.PHOTO_CATEGORIES else 'recepcion'
                subject=re.sub(r'\s+',' ',query.get('subject',[''])[0]).strip()[:40]
                return self.reply(200,{'filename':reception_details.photo_name(c,oid,category,subject)})
            parts_get=re.fullmatch(r'/api/orders/([0-9]+)/part-requests',path)
            if parts_get:
                # Pedidos de repuestos de la orden (panel del taller): etapas, historial, asociaciones y opciones para asociar sin duplicar.
                import order_part_requests  # sin alias: «parts» ya es una variable en otras ramas de do_GET
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                oid=int(parts_get[1])
                if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                return self.reply(200,{'rows':order_part_requests.listing(c,oid,reception_now().date().isoformat()),**order_part_requests.options(c)})
            followups_get=re.fullmatch(r'/api/orders/([0-9]+)/followups(?:/files/([0-9]+)(/meta|/thumb)?)?',path)
            if followups_get:
                import order_followups,quotes as quotes_mod  # alias: un «import quotes» aquí ocultaría el módulo en todo do_GET
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                oid=int(followups_get[1])
                try:
                    if followups_get[2]:
                        import order_evidence
                        try:
                            fid=int(followups_get[2])
                            if followups_get[3]=='/meta':return self.reply(200,order_evidence.meta(c,oid,fid))
                            if followups_get[3]=='/thumb':name,mime,raw=order_evidence.thumb(c,oid,fid)
                            else:
                                q=parse_qs(urlsplit(self.path).query);n=(q.get('part',['0'])[0] or '0')
                                name,mime,raw=order_evidence.part(c,oid,fid,int(n) if n.isdigit() else -1)
                        except order_evidence.EvidenceError as error:return self.reply(error.status,{'error':str(error)})
                        return self.reply(200,raw,mime,filename=name)
                    order=order_followups._order(c,oid)
                    import order_evidence
                    data=order_followups.listing(c,oid);data['draft']=order_followups.draft_for(c,oid,user);data['followup_draft']=order_evidence.draft_get(c,oid,user)
                    try:versions=quotes_mod.for_order(c,oid)['versions']
                    except Exception:versions=[]
                    data.update(order={'id':oid,'code':order['code'],'status':order['status'],'status_label':order['status_label'],'client':order['client'],'email':order['email'] or '','phone':order['phone'] or '',
                                       'brand':order['brand'] or '','model':order['model'] or '','kind':order['kind'] or '','technician':order['technician'],
                                       'findings':order['findings'] or '','recommendations':order['recommendations'] or ''},
                                quotes=[{'id':v['id'],'code':v['code'],'status':v['status'],'status_label':v['status_label'],'quoted_cents':v.get('quoted_cents',0),'approved_cents':v.get('approved_cents',0)} for v in versions],tracking=order_tracking_active(c,oid),
                                mail=mail_pro.configured(),budget=order_followups.budget_card(c,oid,reception_now()),company=order_followups.company_card(),battery=order_followups.battery_card(c,oid))
                    return self.reply(200,data)
                except order_followups.FollowupError as error:return self.reply(error.status,{'error':str(error)})
            consent_route=re.fullmatch(r'/api/clients/([0-9]{1,9})/whatsapp/consent',path)
            if consent_route:
                import whatsapp_business
                try:return self.reply(200,whatsapp_business.client_consent(c,int(consent_route[1]),user))
                except whatsapp_business.WhatsAppError as error:return self.reply(error.status,{'error':str(error)})
            client_detail=re.fullmatch(r'/api/clients/([0-9]+)',path)
            if client_detail:
                row=c.execute('SELECT * FROM clients WHERE id=?',(int(client_detail[1]),)).fetchone()
                if not row:return self.reply(404,{'error':'Cliente no disponible.'})
                devices=[dict(r) for r in c.execute('SELECT * FROM devices WHERE client_id=?',(row['id'],))]
                orders=[dict(r) for r in c.execute("SELECT o.id,o.code,o.created_at,o.received_at,o.status status_code,s.label status,o.problem,o.findings,o.recommendations,o.delivered_at,COALESCE(NULLIF(d.kind,''),d.category) type,d.brand,d.model,d.serial,COALESCE((SELECT labor_cents+parts_cents+services_cents+digital_cents FROM order_budget b WHERE b.order_id=o.id),0) total_cents FROM orders o JOIN devices d ON d.id=o.device_id JOIN statuses s ON s.code=o.status WHERE d.client_id=? ORDER BY o.id DESC",(row['id'],))]
                batch=c.execute('SELECT filename,created_at FROM client_import_batches WHERE id=?',(row['import_batch_id'],)).fetchone() if row['import_batch_id'] else None
                # Citas del cliente y última atención registrada (entrega más reciente o, si no hay, último ingreso).
                dates=[dict(r) for r in c.execute("SELECT a.id,a.public_code,a.starts_at,a.status,a.duration_minutes,COALESCE(NULLIF(a.services_summary,''),s.label,a.service_code) service,a.brand,a.model FROM appointments a LEFT JOIN appointment_services s ON s.code=a.service_code WHERE a.client_id=? AND a.deleted_at IS NULL ORDER BY a.starts_at DESC LIMIT 30",(row['id'],))]
                last=max((item['delivered_at'] or item['received_at'] or '' for item in orders),default='')
                # Ficha rápida: pagos registrados (órdenes y ventas de licencias) y ventas de licencias, solo para administración; los documentos
                # vinculados son los comprobantes de cada orden.
                money_view=user['role']=='administrador'
                payments=[dict(r) for r in c.execute("SELECT 'orden' source,p.id,o.code reference,p.amount_cents,p.method,p.kind,p.created_at,p.voided_at!='' voided FROM order_payments p JOIN orders o ON o.id=p.order_id JOIN devices d ON d.id=o.device_id WHERE d.client_id=? "
                    "UNION ALL SELECT 'licencia',p.id,s.code,p.amount_cents,p.method,p.status,p.created_at,p.status='anulado' FROM license_sale_payments p JOIN license_sales s ON s.id=p.sale_id WHERE s.client_id=? ORDER BY 7 DESC LIMIT 30",(row['id'],row['id']))] if money_view else None
                sales=[dict(r) for r in c.execute("SELECT id,code,total_cents,payment_status,delivery_status,created_at FROM license_sales WHERE client_id=? ORDER BY id DESC LIMIT 20",(row['id'],))] if money_view else None
                return self.reply(200,{'client':client_registry.profile(row),'devices':devices,'orders':orders,'appointments':dates,'equipment':equipment.client_history(c,row['id']),'last_service':last,'missing':client_registry.missing(row) if row['needs_review'] else [],'imported':dict(batch) if batch else None,'can_edit':user['role']=='administrador' or bool(row['needs_review']),'payments':payments,'license_sales':sales})
            if path in ('/api/clients/export.csv','/api/clients/import-report.csv'):
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede exportar clientes.'})
                if path=='/api/clients/export.csv':
                    audit(c,user['id'],'clients_exported');c.commit()
                    return self.reply(200,client_import.export_csv(c),'text/csv; charset=utf-8')
                batch=parse_qs(urlsplit(self.path).query).get('batch',[''])[0]
                if not batch.isdigit() or not c.execute('SELECT 1 FROM client_import_batches WHERE id=?',(batch,)).fetchone():return self.reply(404,{'error':'Importación no disponible.'})
                return self.reply(200,client_import.report_csv(c,int(batch)),'text/csv; charset=utf-8')
            if path == '/api/clients/imports':
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede consultar importaciones.'})
                return self.reply(200,{'rows':[dict(r) for r in c.execute('SELECT b.id,b.filename,b.created_at,b.total,b.imported,b.merged,b.duplicates,b.skipped,b.errors,u.name actor FROM client_import_batches b LEFT JOIN users u ON u.id=b.actor_id ORDER BY b.id DESC LIMIT 20')]})
            if path == '/api/client-search':
                term=parse_qs(urlsplit(self.path).query).get('q',[''])[0][:150]
                rows=[dict(r) for r in c.execute("SELECT id,name,identification,document_type,phone,phone_secondary,email,trade_name,city,needs_review FROM clients WHERE instr(lower(name||' '||COALESCE(identification,'')||' '||COALESCE(phone,'')||' '||phone_secondary||' '||COALESCE(email,'')||' '||trade_name),lower(?))>0 ORDER BY name COLLATE NOCASE LIMIT 20",(term.strip(),))] if term.strip() else []
                return self.reply(200,{'rows':rows})
            if path == '/api/mail/order-link':
                # Orden activa del destinatario: el cliente se identifica por la coincidencia exacta y única de su correo, nunca por nombre.
                if not mail_allowed(user):return self.reply(403,{'error':'No tienes acceso al correo o todavía no está configurado en el servidor.'})
                if limited(c,'mail-order-link:'+str(user['id']),limit=240,window=300):return self.reply(429,{'error':'Demasiadas consultas seguidas. Espera un momento.'})
                addresses=[a.strip().lower() for a in re.split(r'[,;\s]+',parse_qs(urlsplit(self.path).query).get('to',[''])[0][:2000]) if a.strip()]
                return self.reply(200,mail_order_candidates(c,addresses))
            if path == '/api/mail/contacts':
                # Sugerencias de destinatarios: solo nombre, correo y nombre comercial de clientes reales; búsqueda acotada en el servidor.
                if not mail_allowed(user):return self.reply(403,{'error':'No tienes acceso al correo o todavía no está configurado en el servidor.'})
                if limited(c,'mail-contacts:'+str(user['id']),limit=240,window=300):return self.reply(429,{'error':'Demasiadas búsquedas seguidas. Espera un momento.'})
                term=parse_qs(urlsplit(self.path).query).get('q',[''])[0][:80].strip()
                if parse_qs(urlsplit(self.path).query).get('all',[''])[0]=='1':
                    # Libreta completa: clientes con correo válido del registro de clientes, uno por dirección, con su estado de baja.
                    import campaigns
                    rows,stats=campaigns.contacts(c)
                    return self.reply(200,{'rows':[{key:row[key] for key in ('id','name','email','trade_name','opted_out')}|{'duplicates':len(row['also'])} for row in rows],'stats':stats})
                if parse_qs(urlsplit(self.path).query).get('recent',[''])[0]=='1':
                    # Contactos frecuentes del propio usuario: destinatarios de sus últimos envíos.
                    saved=c.execute('SELECT value FROM system_state WHERE key=?',('mail_recent:'+str(user['id']),)).fetchone()
                    try:recent=json.loads(saved['value']) if saved else []
                    except ValueError:recent=[]
                    return self.reply(200,{'rows':recent[:6],'recent':True})
                if len(term)<2:return self.reply(200,{'rows':[]})
                plain=lambda text:''.join(ch for ch in unicodedata.normalize('NFD',str(text or '').lower()) if unicodedata.category(ch)!='Mn')
                term=plain(term);matches=[]
                for row in c.execute("SELECT id,name,email,trade_name,identification FROM clients ORDER BY name COLLATE NOCASE"):
                    name,mail,trade=plain(row['name']),plain(row['email']),plain(row['trade_name'])
                    if term in name or term in mail or term in trade or (term.isdigit() and len(term)>=4 and term in str(row['identification'] or '')):
                        rank=0 if name.startswith(term) or mail.startswith(term) else 1 if any(part.startswith(term) for part in name.split()) else 2
                        matches.append((0 if row['email'] else 1,rank,name,{'id':row['id'],'name':row['name'],'email':row['email'] or '','trade_name':row['trade_name'] or ''}))
                matches.sort(key=lambda item:item[:3])
                return self.reply(200,{'rows':[item[3] for item in matches[:8]],'more':len(matches)>8})
            if path == '/api/order-options':
                return self.reply(200, {'statuses':order_workspace.STATUSES,'status_catalog':__import__('repair_status').catalog(),'status_notices_auto':__import__('repair_status').enabled(c),'users':[dict(r) for r in c.execute('SELECT id,name FROM users WHERE active=1 ORDER BY name')]})
            photo = re.fullmatch(r'/api/order-photo/([0-9]+)', path)
            if photo:
                # Evidencia de recepción: solo con sesión; se entrega como imagen JPEG ya validada al guardarla.
                row = c.execute('SELECT data,annotated,deleted_at FROM order_photos WHERE id=?', (int(photo[1]),)).fetchone()
                if row and row['deleted_at'] and user['role']!='administrador':row=None  # eliminada: solo administración la ve en el historial
                if row and parse_qs(urlsplit(self.path).query).get('marcas',[''])[0]=='1' and row['annotated']:return self.reply(200,base64.b64decode(row['annotated']),'image/jpeg')
                if not row:
                    return self.reply(404, {'error':'Foto no disponible.'})
                return self.reply(200, base64.b64decode(row['data']), 'image/jpeg')
            pay_receipt = re.fullmatch(r'/api/orders/([0-9]+)/payments/([0-9]+)/receipt\.pdf', path)
            if pay_receipt:
                # Recibo de un pago, abono o devolución de esta orden, en PDF. Solo personal con sesión.
                # A5 por defecto; ?formato=termico para el ticket de 80 mm. Solo lectura: no cambia el pago ni el saldo.
                import payment_pdf,vouchers
                found = vouchers.payment(c, int(pay_receipt[1]), int(pay_receipt[2]))
                if not found:return self.reply(404, {'error':'Recibo no disponible.'})
                name=payment_pdf.number(found['payment'])+'-'+found['order']['code']
                if parse_qs(urlsplit(self.path).query).get('formato',[''])[0]=='termico':return self.reply(200, vouchers.payment_ticket(found, equipment.METHODS, reception_now()), 'application/pdf', filename=name+'-80MM.pdf')
                return self.reply(200, payment_pdf.render(found['order'], found['payment'], found['account'], equipment.METHODS, reception_now(), found['tracking'], found['invoice']), 'application/pdf', filename=name+'.pdf')
            cancel_doc = re.fullmatch(r'/api/orders/([0-9]+)/cancellation(?:/(acta\.pdf|files/([0-9]{1,9})))?', path)
            if cancel_doc:
                # Cancelación de la reparación: panel, evidencia y acta (solo personal con sesión; solo lectura).
                import order_cancellations
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                oid=int(cancel_doc[1])
                try:
                    if not cancel_doc[2]:return self.reply(200,order_cancellations.detail(c,oid,user))
                    row=order_cancellations.current(c,oid)
                    if not row:return self.reply(404,{'error':'La orden no tiene una cancelación.'})
                    if cancel_doc[3]:
                        f=c.execute('SELECT * FROM order_cancellation_files WHERE id=? AND cancellation_id=?',(int(cancel_doc[3]),row['id'])).fetchone()
                        if not f:return self.reply(404,{'error':'Archivo no disponible.'})
                        return self.reply(200,base64.b64decode(f['content']),f['mime'],filename=f['name'])
                    import vouchers
                    return self.reply(200,order_cancellations.acta_pdf(c,oid,reception_now()),'application/pdf',filename='ACTA-CANCELACION-'+(order_cancellations._order(c,oid)['code'] or str(oid))+'.pdf')
                except order_cancellations.CancelError as error:return self.reply(error.status,{'error':str(error)})
            if path == '/api/cancellations/stats':
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración.'})
                import order_cancellations
                q=parse_qs(urlsplit(self.path).query)
                return self.reply(200,order_cancellations.stats(c,(q.get('from',[''])[0] or '')[:10],(q.get('to',[''])[0] or '')[:10]))
            delivery_doc = re.fullmatch(r'/api/orders/([0-9]+)/delivery\.pdf', path)
            if delivery_doc:
                # Comprobante de entrega (A4 o ?formato=termico). Solo de órdenes entregadas; solo lectura.
                import vouchers
                info = vouchers.delivery(c, int(delivery_doc[1]))
                if info is None:return self.reply(404, {'error':'Orden no disponible.'})
                if info=='no_entregada':return self.reply(409, {'error':'El comprobante de entrega se genera cuando la orden está entregada.'})
                code=info['order']['code']
                if parse_qs(urlsplit(self.path).query).get('formato',[''])[0]=='termico':return self.reply(200, vouchers.delivery_ticket(info, reception_now()), 'application/pdf', filename='ENTREGA-'+code+'-80MM.pdf')
                return self.reply(200, vouchers.delivery_pdf(info, reception_now()), 'application/pdf', filename='ENTREGA-'+code+'.pdf')
            finance_route = re.fullmatch(r'/api/orders/([0-9]+)/finance', path)
            if finance_route:
                # Saldo del equipo y saldo general de su orden: lo consulta la tarjeta financiera tras un pago, anulación o devolución.
                summary = equipment.finance(c, int(finance_route[1]))
                return self.reply(200, {'finance':summary}) if summary else self.reply(404, {'error':'Orden no disponible.'})
            communications = re.fullmatch(r'/api/orders/([0-9]+)/communications', path)
            if communications:
                oid = int(communications[1])
                if not c.execute('SELECT 1 FROM orders WHERE id=?', (oid,)).fetchone():
                    return self.reply(404, {'error':'Orden no disponible.'})
                return self.reply(200, order_communications(c, oid, user))
            smart_link=re.fullmatch(r'/api/orders/([0-9]{1,9})/smart-link',path)
            if smart_link:
                # ADI Smart Link Intelligence 4.0: validación e historial sin tokens; solo personal.
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                if not c.execute('SELECT 1 FROM orders WHERE id=?',(int(smart_link[1]),)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                if limited(c,'smart-link:'+str(user['id']),90,60):return self.reply(429,{'error':'Demasiadas consultas. Espera un minuto.'})
                import smart_link_intelligence
                result=smart_link_intelligence.report(c,int(smart_link[1]),reception_now());c.commit()
                return self.reply(200,result)
            detail = re.fullmatch(r'/api/orders/([0-9]+)(?:/(qr\.(svg|png)|tracking-qr\.png|receipt\.pdf|thermal\.pdf|service\.pdf|label\.pdf|stay\.pdf|barcode\.svg|tracking-card))?', path)
            if detail:
                row = c.execute('SELECT o.*,COALESCE(NULLIF(d.kind,\'\'),d.category) type,d.brand,d.model,d.serial,d.color,d.code device_code,c.id client_id,c.name client,c.identification,c.phone,c.email,c.province,c.city,c.address,c.location_reference,s.label status_label FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients c ON c.id=d.client_id JOIN statuses s ON s.code=o.status WHERE o.id=?',(int(detail[1]),)).fetchone()
                if not row:
                    return self.reply(404, {'error':'Orden no disponible.'})
                code = row['code'] or 'OP-'+str(row['id']).zfill(5)
                if detail[2]=='barcode.svg':
                    import barcode128
                    return self.reply(200,barcode128.svg(code),'image/svg+xml')
                if detail[2]=='tracking-card':
                    # Tarjeta Digital de Seguimiento Técnico: el mismo fragmento que se imprime, con los datos actuales de la orden.
                    import order_tracking
                    link=order_tracking.active(c,row['id'])
                    return self.reply(200,{'html':order_tracking.card(order_tracking.staff_data(c,row['id']),'/api/orders/%d/tracking-qr.png'%row['id'] if link['active'] else '',False),'code':code,'public_url':link['url'],'active':link['active'],'print_url':'/tarjeta/%d'%row['id'],'print_a4_url':'/tarjeta/%d/a4'%row['id']})
                if detail[2]=='tracking-qr.png':
                    # QR del enlace público de seguimiento vigente: el mismo enlace que se copia y que imprime el ticket.
                    import order_tracking
                    link=order_tracking.active(c,row['id'])
                    if not link['active']:return self.reply(404,{'error':'La orden no tiene un enlace de seguimiento activo.'})
                    return self.reply(200, qr_image(link['qr_url']+'#'+code,'png'), 'image/png')
                if detail[3]:
                    return self.reply(200, qr_image(row['qr_url'],detail[3]), 'image/svg+xml' if detail[3]=='svg' else 'image/png')
                if detail[2]=='stay.pdf':
                    # Informe de permanencia: fechas registradas de ingreso y entrega frente al plazo vigente.
                    import stay_pdf
                    import order_extensions
                    info=stay.compute(dict(row,status_code=row['status']),reception_now(),stay.settings(c),order_extensions.live_map(c).get(row['id']))
                    if not info:return self.reply(404,{'error':'La orden no tiene fecha de ingreso registrada.'})
                    return self.reply(200,stay_pdf.render(dict(row,code=code),info,stay.delivery(c,row['id']),reception_now()),'application/pdf',filename=code+'-PERMANENCIA.pdf')
                if detail[2] in ('receipt.pdf','thermal.pdf','service.pdf','label.pdf'):
                    from receipt_pdf import render_receipt
                    pdf_order=dict(row)
                    pdf_order['current_problem']=row['problem']
                    if row['reception_snapshot']:
                        pdf_order.update(json.loads(row['reception_snapshot']))
                    service_terms.attach(c,pdf_order)
                    technical_access.attach(c,pdf_order)
                    order_workspace.attach(c,pdf_order)
                    device_authorizations.attach(c,pdf_order,row['type'])
                    # Comprobante original (tal como se emitió) de una orden con versión corregida: se conserva y se puede consultar.
                    if parse_qs(urlsplit(self.path).query).get('original',['0'])[0]=='1' and pdf_order['receipt_corrections']:pdf_order['receipt_layout']='original'
                    if detail[2]=='label.pdf':
                        from label_pdf import dimensions,render_label
                        query=parse_qs(urlsplit(self.path).query)
                        try:
                            width,height=dimensions(query)
                            return self.reply(200,render_label(pdf_order,width,height,query.get('client',['0'])[0]=='1',query.get('mono',['0'])[0]=='1'),'application/pdf')
                        except ValueError as error:return self.reply(400,{'error':str(error)})
                    if detail[2]=='service.pdf':
                        from service_pdf import render_service
                        return self.reply(200,render_service(pdf_order),'application/pdf')
                    if detail[2]=='thermal.pdf':
                        from thermal_pdf import render_thermal
                        import order_tracking
                        ticket_query=parse_qs(urlsplit(self.path).query);copy=ticket_query.get('copy',['cliente'])[0]
                        if copy not in ('cliente','taller','ambas'):return self.reply(400,{'error':'Copia inválida.'})
                        pdf_order['tracking_url']=order_tracking.active(c,row['id']).get('qr_url','')
                        # 1.5.272: «modo=digital» para ver o compartir (firma visual a color); sin él, el ticket para la impresora térmica.
                        digital=ticket_query.get('modo',[''])[0]=='digital'
                        return self.reply(200,render_thermal(pdf_order,copy,digital),'application/pdf',filename='TICKET-'+code+('-DIGITAL' if digital else '')+receipt_suffix(pdf_order)+'.pdf')
                    return self.reply(200, render_receipt(pdf_order), 'application/pdf',filename=code+'-COMPROBANTE-DE-RECEPCION'+receipt_suffix(pdf_order)+'.pdf')
                result = dict(row)
                import order_tracking
                result['tracking']=order_tracking.active(c,row['id'])
                if user['role'] in ('administrador','tecnico'):
                    result['smart_links']=smart_links.order_inventory(c,row['id'],reception_now())
                # Equipos de la orden, identidad permanente del equipo y pagos de este ingreso.
                result['group']=equipment.group(c,row['id']);
                if user['role'] in ('administrador','tecnico') and result['group']:
                    import order_battery
                    order_battery.attach(c,result['group']['units'])
                for unit in (result['group'] or {}).get('units',[]):unit['quote']=quotes.brief(c,unit['id']);unit['proformas']=quotes.linked_proformas(c,unit['id']);unit['type_label']=DEVICE_TYPES.get(unit['type'],unit['type'] or '')  # presupuesto de cada equipo, para distinguirlo del resumen general
                result['device_code']=row['device_code'] or ''
                found=quotes.authorized(c,row['id']);result['authorized_items']=found['items'] if found else [];result['authorization']=quotes.authorization(c,row['id'],row['status'])
                result['unit_code']=next((unit['unit_code'] for unit in result['group']['units'] if unit['id']==row['id']),'') if result['group']['multiple'] else ''
                result['payments']=equipment.payments(c,row['id']);result['money']=equipment.status_detail(c,row['id'],reception_now()) or equipment.money(c,row['id']);
                import refund_requests
                result['refund_requests']=refund_requests.listing(c,row['id']) if user['role'] in ('administrador','tecnico') else None
                result['payment_methods']=equipment.METHODS;result['pay_methods']=equipment.PAY_METHODS
                try:
                    import banking as _banking
                    result['statuses']=equipment.statuses(c,row['id']);result['bank_accounts']=_banking.listing(c,active_only=True)
                except sqlite3.OperationalError:pass
                result['receipt_mail']=receipt_mail_status(c,row['id'])
                result['authorization_mail']=authorization_mail_status(c,row['id'])
                import client_authorization
                result['client_authorization']=client_authorization.summary(c,row['id']);result['client_authorization_auto']=client_authorization_auto(c)
                import order_extensions
                result['stay']=stay.compute(dict(result,status_code=result['status']),reception_now(),stay.settings(c),order_extensions.live_map(c).get(result['id']));result['stay_settings']=stay.settings(c);result['stay_delivery']=stay.delivery(c,row['id']) if result['status']=='entregado' else None
                import stay_reminders
                result['stay_reminders']=stay_reminders.for_order(c,row['id'])
                if result['stay']:
                    # Permanencia 4.0 · próxima notificación (solo lectura) para la tarjeta y el panel informativo.
                    sent=[item['stage'] for item in result['stay_reminders']]
                    mail_row=c.execute('SELECT COALESCE(cl.email,\'\') email FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.id=?',(row['id'],)).fetchone()
                    result['stay']['next_notice']=stay_reminders.schedule(result['stay'],mail_row['email'] if mail_row else '',result['stay_settings'],row['id'] in order_extensions.live_map(c),max(sent) if sent else None)
                result.pop('request_key', None)
                if result['reception_snapshot']:
                    result.update(json.loads(result['reception_snapshot']))
                    # Los datos de contacto se muestran vigentes (los mismos que usan los correos y presupuestos); si cambiaron desde la
                    # recepción, el valor de entonces se conserva aparte. Los documentos de recepción siguen usando su copia original.
                    for key in ('phone','email'):
                        if (row[key] or '')!=(result.get(key) or ''):result['reception_'+key]=result.get(key) or '';result[key]=row[key] or ''
                result.pop('reception_snapshot',None)
                result['code'] = code
                service_terms.attach(c,result)
                technical_access.attach(c,result)
                order_workspace.attach(c,result)
                device_authorizations.attach(c,result,row['type'])
                # ADI Privacy Guard 1.0: resumen real de autorizaciones granulares (sin inventar estados).
                if user['role'] in ('administrador','tecnico'):
                    adi_privacy_guard.attach(c,result,user=user,now=reception_now())
                    result['privacy_credentials']=adi_privacy_guard.list_credentials(c,result['id'])
                result['current_problem']=row['problem']
                result['previous_codes']=[r[0] for r in c.execute('SELECT code FROM order_code_aliases WHERE order_id=? ORDER BY created_at,code',(result['id'],))]
                # Versión oficial vigente, para consultarla desde órdenes sin aceptación registrada (no implica que esta orden la haya aceptado).
                active_terms=service_terms.current(c,reception_now());result['terms_current']=service_terms.metadata(active_terms) if active_terms else None
                # 1.5.262: categoría, zona, observación, nombre descriptivo, quién y cuándo, copia con marcas; las eliminadas quedan en el historial.
                photo_cols="p.id,p.is_main,p.position,p.size,p.created_at,p.category,p.subject,p.note,p.filename,p.original_name,p.annotated!='' annotated,p.annotated_at,COALESCE(u.name,'') author,p.deleted_at,p.delete_reason,COALESCE(x.name,'') deleted_by_name"
                photo_rows=[dict(r) for r in c.execute('SELECT '+photo_cols+' FROM order_photos p LEFT JOIN users u ON u.id=p.created_by LEFT JOIN users x ON x.id=p.deleted_by WHERE p.order_id=? ORDER BY p.is_main DESC,p.position,p.id',(result['id'],))]
                result['photos']=[r for r in photo_rows if not r['deleted_at']];result['photos_deleted']=[r for r in photo_rows if r['deleted_at']] if user['role']=='administrador' else []
                result['reception']=__import__('reception_details').loads(result.get('reception_details'))
                result.update(order_communications(c,row['id'],user))
                import repair_stages  # 1.5.252: las 6 etapas comunes (panel, cliente y hoja A4) y su huella de sincronización
                result['repair_stages']=repair_stages.compute(c,result['id']);result['repair_signature']=repair_stages.signature(c,result['id'])
                # 1.5.267 · Reingreso: cuántas atenciones tiene el mismo equipo y cuál fue la anterior a esta orden (solo lectura; cada orden
                # conserva sus propios pagos, presupuesto, diagnóstico y documentos).
                previous=c.execute("SELECT o.id,COALESCE(o.code,'OP-'||printf('%05d',o.id)) code,o.status status_code,s.label status,o.received_at,o.created_at,o.delivered_at,o.problem FROM orders o JOIN statuses s ON s.code=o.status WHERE o.device_id=? AND o.id<? ORDER BY o.id DESC LIMIT 1",(result['device_id'],result['id'])).fetchone()
                result['device_visits']={'count':c.execute('SELECT COUNT(*) FROM orders WHERE device_id=?',(result['device_id'],)).fetchone()[0],'previous':dict(previous) if previous else None}
                return self.reply(200, {'order':result})
            if path == '/api/devices/identify':
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                import device_lookup
                lookup_query=parse_qs(urlsplit(self.path).query)
                def allow_external():
                    # El límite se confirma antes de consultar al fabricante: la consulta puede tardar segundos y Turso descarta una
                    # transacción que queda inactiva mientras tanto.
                    allowed=not limited(c,'device-external:'+str(user['id']),limit=40,window=3600);c.commit();return allowed
                status,payload=device_lookup.identify(c,lookup_query.get('serial',[''])[0][:200],lookup_query.get('brand',[''])[0][:80],allow_external)
                return self.reply(status,payload)
            if path in ('/api/orders', '/api/clients', '/api/devices'):
                query = parse_qs(urlsplit(self.path).query)
                term = query.get('q', [''])[0][:150]
                if path in ('/api/orders','/api/devices'):
                    # 1.5.267: un teléfono en cualquier formato («099 123 4567», «0991234567») encuentra el número guardado como +593…
                    # (sus cifras significativas siempre están contenidas en el texto original, así que no se pierde ninguna coincidencia).
                    import phones
                    term = phones.as_query(term) or term
                try:
                    page = max(1, int(query.get('page', ['1'])[0]))
                except ValueError:
                    return self.reply(400, {'error':'Página inválida.'})
                if path == '/api/orders':
                    source = 'orders o JOIN devices d ON d.id=o.device_id JOIN clients c ON c.id=d.client_id JOIN statuses s ON s.code=o.status'
                    columns = "o.id,o.code,o.created_at,o.received_at,o.delivered_at,o.problem,o.status status_code,s.label status,COALESCE(NULLIF(d.kind,''),d.category) type,d.brand,d.model,c.name client,o.priority,o.estimated_delivery,COALESCE((SELECT name FROM users WHERE id=o.assigned_to),'Sin asignar') responsible,"+equipment.BUDGET+" budget_cents,"+equipment.PAID+" paid_cents"
                    search = "COALESCE(o.code,'OP-'||printf('%05d',o.id))||' '||COALESCE((SELECT group_concat(a.code,' ') FROM order_code_aliases a WHERE a.order_id=o.id),'')||' '||CAST(o.id AS TEXT)||' '||c.name||' '||COALESCE(c.identification,'')||' '||COALESCE(c.phone,'')||' '||COALESCE(c.trade_name,'')||' '||COALESCE(d.category,'')||' '||COALESCE(d.brand,'')||' '||COALESCE(d.model,'')||' '||COALESCE(d.serial,'')||' '||o.problem||' '||s.label"
                    active = query.get('active', [''])[0] == '1'
                    where = ' AND o.status != \'entregado\'' if active else ''
                    stay_filter = query.get('stay', [''])[0]
                    if stay_filter:
                        if stay_filter!='overdue':return self.reply(400,{'error':'Filtro inválido.'})
                        limit_moment=reception_now()-appointments.timedelta(days=stay.settings(c)['limit'])
                        where += " AND o.status != 'entregado' AND ((COALESCE(o.received_at,'')!='' AND o.received_at<=?) OR (COALESCE(o.received_at,'')='' AND o.created_at<=?))"
                        stay_args=(limit_moment.isoformat(timespec='microseconds'),int(limit_moment.timestamp()))
                    ordering = 'o.id DESC'
                elif path == '/api/clients':
                    source, columns = 'clients c', "c.id,c.name,c.phone,c.phone_secondary,c.email,c.identification,c.document_type,c.trade_name,c.client_type,c.city,c.canton,c.needs_review,c.import_batch_id,c.origin,c.created_at,(SELECT COUNT(*) FROM orders o JOIN devices d ON d.id=o.device_id WHERE d.client_id=c.id) orders,(SELECT COUNT(*) FROM license_units u WHERE u.client_id=c.id AND u.status IN ('entregada','reservada')) licenses"
                    search = "c.name||' '||COALESCE(c.phone,'')||' '||c.phone_secondary||' '||COALESCE(c.email,'')||' '||c.identification||' '||c.trade_name||' '||c.city"
                    # Orden por columnas: nombre, ciudad u órdenes, en ambos sentidos; por defecto, los más recientes.
                    sort=query.get('sort',[''])[0];descending=query.get('dir',[''])[0]=='desc'
                    last_service="(SELECT MAX(COALESCE(o.delivered_at,o.received_at,'')) FROM orders o JOIN devices d ON d.id=o.device_id WHERE d.client_id=c.id)"
                    orderings={'name':'c.name COLLATE NOCASE','city':"COALESCE(NULLIF(c.city,''),c.canton,'') COLLATE NOCASE",'orders':'orders','id':'c.identification','registered':'c.id','last_service':'COALESCE('+last_service+",'')"}
                    if sort and sort not in orderings:return self.reply(400,{'error':'Orden inválido.'})
                    where, ordering = '', (orderings[sort]+(' DESC' if descending else '')+',c.id DESC') if sort else 'c.id DESC'
                    conditions={'review':'c.needs_review=1','complete':'c.needs_review=0','imported':'c.import_batch_id IS NOT NULL','orders':'EXISTS(SELECT 1 FROM devices d JOIN orders o ON o.device_id=d.id WHERE d.client_id=c.id)','no_orders':'NOT EXISTS(SELECT 1 FROM devices d JOIN orders o ON o.device_id=d.id WHERE d.client_id=c.id)','no_id':"c.identification=''"}
                    chosen=query.get('filter',[''])[0]
                    if chosen:
                        if chosen not in conditions:return self.reply(400,{'error':'Filtro inválido.'})
                        where+=' AND '+conditions[chosen]
                    kind=query.get('type',[''])[0]
                    if kind:
                        if kind not in ('natural','empresa'):return self.reply(400,{'error':'Filtro inválido.'})
                        where+=' AND c.client_type=?';client_kind=kind
                    client_city=query.get('city',[''])[0][:80].strip()
                    if client_city:where+=" AND "+client_registry.fold_sql("COALESCE(NULLIF(c.city,''),c.canton,'')")+"=?"
                    # Filtros combinables: actividad (con órdenes, sin órdenes o con licencias) y fecha de registro de la ficha.
                    has={'orders':conditions['orders'],'no_orders':conditions['no_orders'],'licenses':"(EXISTS(SELECT 1 FROM license_units u WHERE u.client_id=c.id AND u.status IN ('entregada','reservada')) OR EXISTS(SELECT 1 FROM license_sales v WHERE v.client_id=c.id AND v.delivery_status!='cancelado'))"}
                    activity=query.get('has',[''])[0]
                    if activity:
                        if activity not in has:return self.reply(400,{'error':'Filtro inválido.'})
                        where+=' AND '+has[activity]
                    registered=[]
                    for name,operator in (('from','>='),('to','<=')):
                        value=query.get(name,[''])[0]
                        if value:
                            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):return self.reply(400,{'error':'Fecha de registro inválida.'})
                            where+=" AND c.created_at!='' AND substr(c.created_at,1,10)"+operator+'?';registered.append(value)
                    if len(registered)==2 and registered[0]>registered[1]:return self.reply(400,{'error':'La fecha Desde no puede ser posterior a Hasta.'})
                else:
                    source = 'devices d JOIN clients c ON c.id=d.client_id'
                    duplicate_sql="(SELECT COUNT(*) FROM devices x WHERE x.id!=d.id AND TRIM(COALESCE(d.serial,''))!='' AND lower(TRIM(COALESCE(x.serial,'')))=lower(TRIM(d.serial)))"
                    columns = "d.id,d.client_id,c.name client,COALESCE(NULLIF(d.kind,''),d.category) type,d.brand,d.model,d.serial,d.color,(SELECT COUNT(*) FROM orders o WHERE o.device_id=d.id) orders,(SELECT o.status FROM orders o WHERE o.device_id=d.id ORDER BY o.id DESC LIMIT 1) last_status,(SELECT o.created_at FROM orders o WHERE o.device_id=d.id ORDER BY o.id DESC LIMIT 1) last_at,"+duplicate_sql+" duplicates"
                    search = "c.name||' '||COALESCE(c.identification,'')||' '||COALESCE(c.phone,'')||' '||COALESCE(c.phone_secondary,'')||' '||COALESCE(d.code,'')||' '||COALESCE(d.brand,'')||' '||COALESCE(d.model,'')||' '||COALESCE(d.serial,'')"
                    where, ordering = '', 'd.id DESC'
                    device_kind=query.get('type',[''])[0]
                    if device_kind:
                        if device_kind not in DEVICE_TYPES:return self.reply(400,{'error':'Tipo de equipo inválido.'})
                        where+=" AND COALESCE(NULLIF(d.kind,''),d.category)=?"
                    if query.get('duplicates',[''])[0]=='1':where+=' AND '+duplicate_sql+'>0'
                    # Equipos Premium 5.0: filtros por fabricante, estado de la última orden y equipos sin serie (solo lectura).
                    last_sql="(SELECT o.status FROM orders o WHERE o.device_id=d.id ORDER BY o.id DESC LIMIT 1)"
                    device_brand=query.get('brand',[''])[0].strip()[:60]
                    if device_brand:where+=" AND lower(TRIM(COALESCE(d.brand,'')))=lower(?)"
                    device_state=query.get('state',[''])[0]
                    if device_state:
                        if device_state=='none':where+=' AND '+last_sql+' IS NULL'
                        elif device_state=='active':where+=' AND EXISTS(SELECT 1 FROM orders o WHERE o.device_id=d.id AND o.status!=\'entregado\')'
                        elif device_state=='delivered':where+=' AND '+last_sql+"='entregado'"
                        elif c.execute('SELECT 1 FROM statuses WHERE code=?',(device_state,)).fetchone():where+=' AND '+last_sql+'=?'
                        else:return self.reply(400,{'error':'Estado inválido.'})
                    if query.get('no_serial',[''])[0]=='1':where+=" AND TRIM(COALESCE(d.serial,''))=''"
                args=[term]
                if path == '/api/clients' and query.get('type',[''])[0]:args.append(query['type'][0])
                if path == '/api/clients' and query.get('city',[''])[0].strip():args.append(client_registry.fold(query['city'][0][:80]))
                if path == '/api/clients':args.extend(value for value in (query.get('from',[''])[0],query.get('to',[''])[0]) if value)
                if path == '/api/devices' and query.get('type',[''])[0]:args.append(query['type'][0])
                if path == '/api/devices' and query.get('brand',[''])[0].strip():args.append(query['brand'][0].strip()[:60])
                if path == '/api/devices' and query.get('state',[''])[0] not in ('','none','active','delivered'):args.append(query['state'][0])
                if path == '/api/orders':
                    if query.get('stay',[''])[0]:args.extend(stay_args)
                    status=query.get('status',[''])[0]
                    if status:
                        if status not in order_workspace.STATUSES:return self.reply(400,{'error':'Estado inválido.'})
                        where+=' AND o.status=?';args.append(status)
                    # Órdenes Premium 6.0: grupo de estados de los indicadores (solo lectura; los estados guardados no cambian).
                    group=query.get('group',[''])[0]
                    if group:
                        if group not in ORDER_GROUPS:return self.reply(400,{'error':'Grupo inválido.'})
                        where+=' AND o.status IN ('+','.join('?' for _ in ORDER_GROUPS[group])+')';args.extend(ORDER_GROUPS[group])
                    for name,expression in [('client','c.name'),('equipment',"COALESCE(d.brand,'')||' '||COALESCE(d.model,'')||' '||COALESCE(d.serial,'')")]:
                        value=query.get(name,[''])[0][:150]
                        if value:where+=' AND instr(lower('+expression+'),lower(?))>0';args.append(value)
                    if query.get('from',[''])[0] and query.get('to',[''])[0] and query['from'][0]>query['to'][0]:return self.reply(400,{'error':'La fecha Desde no puede ser posterior a Hasta.'})
                    from datetime import date
                    for name,operator in [('from','>='),('to','<=')]:
                        value=query.get(name,[''])[0]
                        if value:
                            try:
                                if date.fromisoformat(value).isoformat()!=value:raise ValueError()
                            except ValueError:return self.reply(400,{'error':'Fecha de filtro inválida.'})
                            where+=" AND date(o.created_at,'unixepoch','-5 hours')"+operator+'?';args.append(value)
                condition = f' WHERE instr(lower({search}),lower(?))>0' + where
                if path == '/api/clients':
                    # Búsqueda de clientes sin tildes ni mayúsculas y por varias palabras en cualquier orden (nombre, razón social, nombre comercial,
                    # cédula o RUC, teléfonos, correo y ciudad). Los números también se comparan sin espacios ni guiones.
                    words=([__import__('phones').as_query(term)] if __import__('phones').as_query(term) else [client_registry.fold(word) for word in term.split()][:6]) or ['']
                    folded=client_registry.fold_sql(search+"||' '||COALESCE(c.canton,'')")
                    digits="replace(replace(replace(COALESCE(c.phone,'')||' '||c.phone_secondary||' '||c.identification,' ',''),'-',''),'+','')"
                    condition=' WHERE '+' AND '.join('(instr('+folded+',?)>0 OR instr('+digits+',?)>0)' for _ in words)+where
                    import phones  # 1.5.251: «+593 99…», «0991…» y «991…» encuentran el mismo número
                    args=[value for word in words for value in (word,phones.search_digits(word) or word)]+args[1:]
                total = c.execute('SELECT COUNT(*) FROM '+source+condition, args).fetchone()[0]
                size=50
                if path=='/api/clients':
                    size=query.get('size',['50'])[0]  # por defecto 50 para los buscadores; el directorio pide 15 y permite 10, 25 o 50
                    if size not in ('10','15','25','50'):return self.reply(400,{'error':'Tamaño de página inválido.'})
                    size=int(size);page=min(page,max(1,(total+size-1)//size))
                if path=='/api/orders':
                    # El listado completo permite 10, 20 o 50 órdenes por página (50 por defecto, como siempre).
                    size=query.get('size',['50'])[0]
                    if size not in ('10','20','50'):return self.reply(400,{'error':'Tamaño de página inválido.'})
                    size=int(size);page=min(page,max(1,(total+size-1)//size))
                rows = [dict(r) for r in c.execute('SELECT '+columns+' FROM '+source+condition+' ORDER BY '+ordering+' LIMIT ? OFFSET ?', (*args,size,(page-1)*size))]
                if path == '/api/orders':
                    # Permanencia en taller: calculada en el servidor con las fechas guardadas de ingreso y entrega.
                    stay_config=stay.settings(c);stay_now=reception_now()
                    import order_extensions
                    stay_ext=order_extensions.live_map(c)
                    for item in rows:item['stay']=stay.compute(item,stay_now,stay_config,stay_ext.get(item['id']))
                    # Permanencia 4.0 · panel informativo: último aviso y próximo programado (dos consultas para toda la página).
                    try:
                        import stay_reminders
                        stay_reminders.annotate(c,rows,stay_config,stay_ext)
                    except Exception as error:print('stay-annotate',type(error).__name__,flush=True)
                    # Estado financiero de cada equipo, con la misma fuente que la tarjeta del detalle (equipment.summary).
                    for item in rows:item['finance']=equipment.summary(item.pop('budget_cents'),item.pop('paid_cents'))
                    # Órdenes Premium 6.0: contadores de los indicadores sobre TODAS las órdenes (no dependen del filtro ni de la página).
                    # «Vencidas» es una condición adicional (plazo de permanencia superado en órdenes no entregadas): no cambia el estado técnico.
                    by_status=dict(c.execute('SELECT status,COUNT(*) FROM orders GROUP BY status').fetchall())
                    overdue_moment=reception_now()-appointments.timedelta(days=stay_config['limit'])
                    overdue=c.execute("SELECT COUNT(*) FROM orders o WHERE o.status!='entregado' AND ((COALESCE(o.received_at,'')!='' AND o.received_at<=?) OR (COALESCE(o.received_at,'')='' AND o.created_at<=?))",
                                      (overdue_moment.isoformat(timespec='microseconds'),int(overdue_moment.timestamp()))).fetchone()[0]
                    summary={'total':sum(by_status.values()),'vencidas':overdue,**{key:sum(by_status.get(code,0) for code in codes) for key,codes in ORDER_GROUPS.items()}}
                    return self.reply(200, {'rows':rows,'total':total,'page':page,'pages':max(1,(total+size-1)//size),'size':size,'summary':summary})
                if path == '/api/clients':
                    # Indicadores reales del directorio y, en cada ficha por completar, qué datos obligatorios faltan exactamente.
                    counts=c.execute('SELECT COUNT(*) total,COALESCE(SUM(needs_review),0) review FROM clients').fetchone()
                    for item in rows:
                        if item['needs_review']:
                            full=c.execute('SELECT * FROM clients WHERE id=?',(item['id'],)).fetchone();item['missing']=client_registry.missing(full) if full else []
                    cities=[row[0] for row in c.execute("SELECT DISTINCT COALESCE(NULLIF(city,''),canton,'') place FROM clients WHERE COALESCE(NULLIF(city,''),canton,'')!='' ORDER BY place COLLATE NOCASE LIMIT 200")]
                    return self.reply(200, {'rows':rows,'total':total,'page':page,'pages':max(1,(total+size-1)//size),'size':size,'cities':cities,'stats':{'total':counts['total'],'complete':counts['total']-counts['review'],'review':counts['review']}})
                if path == '/api/devices':
                    # Equipos Premium 5.0: indicadores reales de todo el registro (no dependen del filtro) y fabricantes existentes.
                    # Las series vacías no cuentan como repetidas.
                    stats=c.execute("""SELECT COUNT(*) total,
                        SUM(CASE WHEN EXISTS(SELECT 1 FROM orders o WHERE o.device_id=d.id AND o.status!='entregado') THEN 1 ELSE 0 END) in_service,
                        SUM(CASE WHEN (SELECT o.status FROM orders o WHERE o.device_id=d.id ORDER BY o.id DESC LIMIT 1)='entregado' THEN 1 ELSE 0 END) delivered,
                        SUM(CASE WHEN TRIM(COALESCE(d.serial,''))!='' AND EXISTS(SELECT 1 FROM devices x WHERE x.id!=d.id AND lower(TRIM(COALESCE(x.serial,'')))=lower(TRIM(d.serial))) THEN 1 ELSE 0 END) duplicates,
                        SUM(CASE WHEN TRIM(COALESCE(d.serial,''))='' THEN 1 ELSE 0 END) no_serial FROM devices d""").fetchone()
                    brands=[r[0] for r in c.execute("SELECT MIN(TRIM(brand)) b FROM devices WHERE TRIM(COALESCE(brand,''))!='' GROUP BY lower(TRIM(brand)) ORDER BY lower(TRIM(brand)) LIMIT 200")]
                    return self.reply(200, {'rows':rows,'total':total,'page':page,'pages':max(1,(total+size-1)//size),'size':size,'stats':{k:int(stats[k] or 0) for k in ('total','in_service','delivered','duplicates','no_serial')},'brands':brands})
                return self.reply(200, {'rows':rows,'total':total,'page':page,'pages':max(1,(total+size-1)//size),'size':size})
            if path == '/api/version':
                # Versión que ejecuta realmente este servidor (la del código desplegado), para que las pestañas abiertas detecten cuándo deben recargarse.
                try:
                    latest=versioning.load()['releases'][0];changes=[text for group in ('features','improvements','fixes','security','performance') for text in latest.get('changes',{}).get(group,[])]
                    return self.reply(200,{'version':latest['version'],'date':latest.get('date',''),'summary':latest.get('summary',''),'highlights':[text[:180] for text in changes[:3]],'more':max(0,len(changes)-3)})
                except Exception:
                    return self.reply(503,{'error':'No se pudo leer la versión instalada.'})
            if path == '/api/autocare':
                # Panel ADI AutoCare Pro: solo administración. Solo lectura de los registros técnicos.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede ver ADI AutoCare.'})
                import autocare
                return self.reply(200,autocare.overview(c,reception_now()))
            proof_get=re.fullmatch(r'/api/payments/proofs/([0-9]{1,9})/file',path)
            if proof_get or path=='/api/payments/intelligence':
                # Comprobantes del cliente y ADI Payment Intelligence: solo administración; cada archivo abierto queda auditado.
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                import payment_delivery
                if not proof_get:return self.reply(200,payment_delivery.intelligence(c,reception_now()))
                try:name,mime,content,proof=payment_delivery.proof_file(c,int(proof_get[1]),user)
                except payment_delivery.PaymentError as error:return self.reply(error.status,{'error':str(error)})
                audit(c,user['id'],'payment_proof_viewed',proof['order_id']);c.commit()
                return self.reply(200,content,mime,filename=name)
            if path.startswith('/api/payments/'):
                # Centro de Métodos de Pago: catálogo de tarjetas, factores DATAFAST y simulador (solo lectura, sin datos de clientes).
                import card_finance
                q=parse_qs(urlsplit(self.path).query);data={k:(v[0] or '')[:80] for k,v in q.items()};today=reception_now().date().isoformat()
                try:
                    if path=='/api/payments/cards':return self.reply(200,{**card_finance.options(c,today),'table':card_finance.factor_table(c,today),'can_manage':user['role']=='administrador'})
                    if path=='/api/payments/simulate':return self.reply(200,card_finance.simulate(c,data,today))
                    if path=='/api/payments/compare':return self.reply(200,{'rows':card_finance.compare(c,data,today)})
                    if path=='/api/payments/factors/history':
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración revisa los factores.'})
                        try:months=int(data.get('months',''))
                        except ValueError:months=0
                        return self.reply(200,card_finance.factor_history(c,str(data.get('group','')).upper()[:1],months))
                    if path=='/api/payments/surcharge/history':
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración ve el historial del recargo.'})
                        return self.reply(200,{'rows':card_finance.surcharge_history(c)})
                except card_finance.CardError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                return self.reply(404,{'error':'No encontrado.'})
            if path=='/api/bank-accounts':
                # Catálogo central de cuentas bancarias: administración ve todas; el resto, solo las activas (para depósitos).
                import banking
                return self.reply(200,{'rows':banking.listing(c,active_only=user['role']!='administrador'),'types':banking.TYPES,'can_manage':user['role']=='administrador'})
            if path.startswith('/api/caja/') or path.startswith('/api/bank/') or path.startswith('/api/vouchers') or path.startswith('/api/proformas') or path.startswith('/api/credit-notes') or path=='/api/payments-all':
                # Caja por sesiones, Centro bancario, vouchers, proformas, pagos y anticipos, y notas de crédito (solo lectura en GET).
                import cash_sessions,banking,card_vouchers,proformas,credit_notes
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                admin_only=path.startswith('/api/bank/') or path.startswith('/api/credit-notes') or path=='/api/payments-all'
                if admin_only and user['role']!='administrador':return self.reply(403,{'error':'Solo administración.'})
                q=parse_qs(urlsplit(self.path).query);f={k:(v[0] or '')[:80] for k,v in q.items()};now=reception_now()
                try:
                    if path=='/api/caja/state':return self.reply(200,cash_sessions.state(c,user,now))
                    if path=='/api/caja/history':return self.reply(200,cash_sessions.history(c,user,f))
                    if path=='/api/caja/history.xlsx':return self.reply(200,cash_sessions.history_xlsx(cash_sessions.history(c,user,f)),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename='historial-caja-%s.xlsx'%now.date().isoformat())
                    if path=='/api/caja/history.pdf':
                        import cash_report
                        data=cash_sessions.history(c,user,f);return self.reply(200,cash_report.history_pdf(c,user,f,data,now),'application/pdf',filename='historial-caja-%s.pdf'%now.date().isoformat())
                    if path=='/api/caja/history.csv':return self.reply(200,cash_sessions.history_csv(cash_sessions.history(c,user,f)).encode('utf-8'),'text/csv; charset=utf-8',filename='historial-caja-%s.csv'%now.date().isoformat())
                    if path=='/api/caja/denominations':return self.reply(200,{'rows':cash_sessions.denominations(c,False),'registers':cash_sessions.registers(c,False)})
                    if path=='/api/caja/config':
                        if not cash_sessions.is_admin(user):return self.reply(403,{'error':'Solo administración configura la caja.'})
                        return self.reply(200,cash_sessions.config(c))
                    if path=='/api/caja/status':
                        # Para las ventanas de cobro: si la apertura es obligatoria y no hay caja abierta, se avisa antes de intentar el cobro.
                        return self.reply(200,{'require_open':cash_sessions.settings(c)['require_open'],'open':cash_sessions.current_for(c,user) is not None,'can_open':user['role'] in ('administrador','tecnico'),'message':cash_sessions.CLOSED_MESSAGE})
                    opening_receipt=re.fullmatch(r'/api/caja/sessions/([0-9]{1,9})/opening\.pdf',path)
                    if opening_receipt:
                        from cash_report import thermal as render_opening_receipt
                        sid=int(opening_receipt[1])
                        link=public_base_url().rstrip('/')+'/api/caja/sessions/%s/opening.pdf'%sid
                        pdf=render_opening_receipt(c,user,sid,link,now,opening=True)
                        return self.reply(200,pdf,'application/pdf',filename='APERTURA-CJ-%06d-80MM.pdf'%sid)
                    found_m=re.fullmatch(r'/api/caja/sessions/([0-9]{1,9})/movements\.(xlsx|pdf)',path)
                    if found_m:
                        sid=int(found_m[1]);data=cash_sessions.movements_export(c,user,sid,f,found_m[2],now);name='MOVIMIENTOS-CJ-%06d-%s.%s'%(sid,now.date().isoformat(),found_m[2])
                        return self.reply(200,data,'application/pdf' if found_m[2]=='pdf' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename=name)
                    found_m=re.fullmatch(r'/api/caja/sessions/([0-9]{1,9})/movements/([A-Za-z0-9-]{3,40})',path)
                    if found_m:return self.reply(200,cash_sessions.movement_detail(c,user,int(found_m[1]),found_m[2]))
                    found_x=re.fullmatch(r'/api/caja/sessions/([0-9]{1,9})/report\.xlsx',path)
                    if found_x:
                        sid=int(found_x[1]);closed=c.execute('SELECT 1 FROM cash_session_closings WHERE session_id=?',(sid,)).fetchone()
                        return self.reply(200,cash_sessions.session_xlsx(c,user,sid),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename='%s-CJ-%06d.xlsx'%('CIERRE' if closed else 'CORTE-X',sid))
                    found=re.fullmatch(r'/api/caja/sessions/([0-9]{1,9})(/report\.pdf)?',path)
                    if found:
                        if found[2]:
                            link=public_base_url().rstrip('/')+'/api/caja/sessions/%s/report.pdf'%found[1]  # el QR exige sesión y permisos
                            thermal=f.get('formato')=='termico';pdf=cash_sessions.report_pdf(c,user,int(found[1]),link,thermal,now)
                            closed=c.execute('SELECT 1 FROM cash_session_closings WHERE session_id=?',(int(found[1]),)).fetchone()
                            return self.reply(200,pdf,'application/pdf',filename='%s-CJ-%06d%s.pdf'%('CIERRE' if closed else 'CORTE-X',int(found[1]),'-80MM' if thermal else ''))
                        return self.reply(200,cash_sessions.view(c,user,int(found[1])))
                    found=re.fullmatch(r'/api/(caja/movements|bank/transfers|vouchers)/([0-9]{1,9})/file',path)
                    if found:
                        name,mime,raw=cash_sessions.file_for(c,user,{'caja/movements':'movimiento','bank/transfers':'transferencia','vouchers':'voucher'}[found[1]],int(found[2]))
                        return self.reply(200,raw,mime,filename=name)
                    if path=='/api/bank/overview':return self.reply(200,{'accounts':banking.listing(c),'indicators':banking.indicators(c,f),'types':banking.TYPES,'statuses':banking.TRANSFER_STATUS})
                    if path=='/api/bank/transfers':return self.reply(200,{'rows':banking.transfers(c,f),'statuses':banking.TRANSFER_STATUS})
                    found_s=re.fullmatch(r'/api/bank/statements/([0-9]{1,9})\.xlsx',path)
                    if found_s:
                        import bank_reconciliation as recon
                        try:return self.reply(200,recon.statement_xlsx(c,found_s[1]),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename='extracto-conciliacion-%s.xlsx'%found_s[1])
                        except recon.ReconError as error:return self.reply(error.status,{'error':str(error)})
                    if path=='/api/bank/statements' or re.fullmatch(r'/api/bank/statements/[0-9]{1,9}',path):
                        # Fase 6 · conciliación bancaria por extractos importados (solo administración; sin conexión con bancos).
                        import bank_reconciliation as recon
                        try:return self.reply(200,recon.listing(c) if path=='/api/bank/statements' else recon.detail(c,path.rsplit('/',1)[-1],f))
                        except recon.ReconError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    found=re.fullmatch(r'/api/bank/transfers\.(xlsx|pdf)',path)
                    if found:
                        import inventory_center
                        rows=banking.transfers(c,f);columns=['Código','Fecha','Método','Banco','Cuenta','Cliente','Documento','Referencia','Importe','Estado','Registró']
                        methods={'transferencia':'Transferencia','deposito':'Depósito'}
                        when=lambda v:'%s/%s/%s %s'%(v[8:10],v[5:7],v[:4],v[11:16]) if re.match(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}',v or '') else (v or '')
                        data_rows=[[r['code'],when(r['paid_at']),methods.get(r['method'],r['method']),r['bank'],r['account'],r['client'],r['document'],r['reference'],r['amount_cents']/100,r['status_label'],r['actor']] for r in rows]
                        if found[1]=='xlsx':return self.reply(200,inventory_center.xlsx('Transferencias',columns,data_rows),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename='transferencias-depositos.xlsx')
                        pdf_rows=[[*r[:8],banking.money(round(r[8]*100)),*r[9:]] for r in data_rows]
                        total=banking.money(sum(r['amount_cents'] for r in rows))
                        names={'bank':'Banco','account':'Cuenta','status':'Estado','from':'Desde','to':'Hasta','q':'Búsqueda'}
                        account=c.execute('SELECT * FROM bank_accounts WHERE id=?',(int(f['account']),)).fetchone() if str(f.get('account','')).isdigit() else None
                        shown=lambda k,v:banking.TRANSFER_STATUS.get(v,v) if k=='status' else ('%s/%s/%s'%(v[8:10],v[5:7],v[:4]) if k in ('from','to') and len(v)==10 else banking.label(account,masked=True) if k=='account' and account else v)
                        filters=' · '.join('%s: %s'%(names.get(k,k),shown(k,v)) for k,v in f.items() if v and k in names) or 'Sin filtros'
                        return self.reply(200,inventory_center.report_pdf('Historial de transferencias y depósitos',filters,columns,pdf_rows,[46,72,56,62,72,100,80,60,62,62,80],'Registros: %d · Total: %s'%(len(rows),total),now,'Facturación · Cuentas bancarias'),'application/pdf',filename='transferencias-depositos.pdf')
                    if path=='/api/vouchers/context':return self.reply(200,card_vouchers.context(c,user,f))
                    if path=='/api/vouchers/duplicate':return self.reply(200,card_vouchers.duplicate(c,f))
                    if path=='/api/vouchers':return self.reply(200,{'rows':card_vouchers.listing(c,f,now.date().isoformat()),'statuses':card_vouchers.STATUS,'types':card_vouchers.TYPES,'acquirers':list(card_vouchers.ACQUIRERS)})
                    found=re.fullmatch(r'/api/vouchers/([0-9]{1,9})/events',path)
                    if found:return self.reply(200,{'events':card_vouchers.events(c,int(found[1]))})
                    if path=='/api/proformas':return self.reply(200,proformas.listing(c,f,now))
                    if path=='/api/proformas/orders':return self.reply(200,{'rows':proformas.search_orders(c,f.get('q',''))})
                    found=re.fullmatch(r'/api/proformas/order/([0-9]{1,9})',path)
                    if found:return self.reply(200,proformas.for_order(c,found[1],now))
                    found=re.fullmatch(r'/api/proformas/([0-9]{1,9})/advances/([0-9]{1,9})/receipt\.pdf',path)
                    if found:
                        # Comprobante de anticipo (A5 o ?formato=termico). Solo lectura: no cambia el anticipo ni la proforma.
                        import vouchers
                        info=vouchers.advance(c,int(found[1]),int(found[2]))
                        if not info:return self.reply(404,{'error':'Anticipo no disponible.'})
                        name='ANTICIPO-'+info['advance']['code']
                        if f.get('formato')=='termico':return self.reply(200,vouchers.advance_ticket(info,now),'application/pdf',filename=name+'-80MM.pdf')
                        return self.reply(200,vouchers.advance_pdf(info,now),'application/pdf',filename=name+'.pdf')
                    found=re.fullmatch(r'/api/proformas/([0-9]{1,9})(\.pdf)?',path)
                    if found:
                        if found[2]:
                            row=proformas.get(c,int(found[1]));return self.reply(200,proformas.pdf(c,int(found[1]),now,public_base_url().rstrip('/')+'/#invoicing?proforma=%d'%row['id']),'application/pdf',filename=__import__('document_style').filename('PROFORMA',row['code']))
                        pid=int(found[1]);result=proformas.detail(c,pid,now)
                        if mail_allowed(user):
                            result['mail_history']=__import__('proforma_mail').history(c,pid)
                        return self.reply(200,result)
                    if path=='/api/payments-all':return self.reply(200,{'rows':proformas.all_payments(c,f)})
                    if path=='/api/credit-notes':return self.reply(200,{'rows':credit_notes.listing(c)})
                    found=re.fullmatch(r'/api/credit-notes/invoice/([0-9]{1,9})',path)
                    if found:return self.reply(200,{'items':credit_notes.creditable(c,int(found[1]))})
                    found=re.fullmatch(r'/api/credit-notes/([0-9]{1,9})(/comprobante\.xml)?',path)
                    if found:
                        if found[2]:
                            n=c.execute('SELECT xml_unsigned,access_key FROM credit_notes WHERE id=?',(int(found[1]),)).fetchone()
                            if not n or not n['xml_unsigned']:return self.reply(404,{'error':'XML no disponible.'})
                            return self.reply(200,n['xml_unsigned'].encode(),'application/xml',filename='NOTA-CREDITO-%s.xml'%n['access_key'])
                        return self.reply(200,credit_notes.detail(c,int(found[1])))
                except (cash_sessions.CashError,banking.BankError,card_vouchers.VoucherError,proformas.ProformaError,credit_notes.CreditNoteError) as error:
                    return self.reply(error.status,{'error':str(error),'fields':getattr(error,'fields',{})})
                return self.reply(404,{'error':'No encontrado.'})
            if path.startswith('/api/cash/'):
                import cash,invoicing
                if invoicing.TEST_MODE and user['role']!='administrador':return self.reply(403,{'error':'La caja está en modo de pruebas: por ahora solo administración puede usarla.'})
                q=parse_qs(urlsplit(self.path).query);arg=lambda name:(q.get(name,[''])[0] or '')[:40]
                try:
                    if path=='/api/cash/day':
                        owner=int(arg('user')) if arg('user').isdigit() and user['role']=='administrador' else user['id']
                        return self.reply(200,cash.day_view(c,user,owner,arg('day'),reception_now()))
                    if path=='/api/cash/history':return self.reply(200,cash.history(c,user,arg('user'),arg('status'),arg('from'),arg('to')))
                    found=re.fullmatch(r'/api/cash/closings/([0-9]{1,9})/events',path)
                    if found:
                        row=c.execute('SELECT user_id FROM cash_closings WHERE id=?',(int(found[1]),)).fetchone()
                        if not row or (user['role']!='administrador' and row['user_id']!=user['id']):return self.reply(404,{'error':'No encontrado.'})
                        return self.reply(200,{'events':cash.events(c,int(found[1]))})
                    found=re.fullmatch(r'/api/cash/deposits/([0-9]{1,9})/file',path)
                    if found:
                        name,mime,raw=cash.file_of(c,user,int(found[1]));return self.reply(200,raw,mime,filename=name)
                except cash.CashError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                return self.reply(404,{'error':'No encontrado.'})
            if path.startswith('/api/sales/'):
                # Centro de Ventas: solo administración. Lectura de lo que ya registran proformas, licencias, inventario y facturación.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede ver las ventas.'})
                import sales_center
                q=parse_qs(urlsplit(self.path).query);f={k:(v[0] or '')[:80] for k,v in q.items()}
                try:
                    if path in ('/api/sales/dashboard','/api/sales/history','/api/sales/report'):__import__('proformas').restore_direct_sales(c,reception_now())
                    if path=='/api/sales/dashboard':return self.reply(200,sales_center.dashboard(c,reception_now()))
                    if path=='/api/sales/history':return self.reply(200,{'rows':sales_center.ledger(c,f)[:300],'kinds':sales_center.KINDS,'states':sales_center.STATES,
                                                                       'users':[dict(r) for r in c.execute("SELECT id,name FROM users WHERE role='administrador' OR id IN (SELECT created_by FROM proformas) ORDER BY name")]})
                    if path=='/api/sales/report':return self.reply(200,sales_center.report(c,f,reception_now()))
                    if path=='/api/sales/requests':return self.reply(200,{'rows':sales_center.requests(c,f),'status':sales_center.REQUEST_STATUS,'kinds':sales_center.REQUEST_KINDS})
                    found=re.fullmatch(r'/api/sales/requests/([0-9]{1,9})',path)
                    if found:return self.reply(200,sales_center.request_detail(c,found[1]))
                    # Comprobante de venta (no tributario): resumen para la ventana de impresión y PDF de 80 mm o A4. Solo lee: reimprimir no crea nada.
                    found=re.fullmatch(r'/api/sales/receipt/(directa|cotizacion|licencia|inventario)/([0-9]{1,9})(\.pdf)?',path)
                    if found:
                        import sale_receipt
                        try:
                            if not found[3]:return self.reply(200,sale_receipt.summary(c,found[1],found[2]))
                            link=public_base_url().rstrip('/')+'/api/sales/receipt/%s/%s.pdf'%(found[1],found[2])  # el QR exige sesión de administración
                            fmt=f.get('formato') or 'termico';copy=f.get('copia') or 'cliente'
                            d,pdf=sale_receipt.render(c,found[1],found[2],fmt,copy,link,reception_now())
                            return self.reply(200,pdf,'application/pdf',filename='COMPROBANTE-%s%s.pdf'%(re.sub(r'[^A-Za-z0-9-]','',d['code']),'-80MM' if fmt=='termico' else ''))
                        except sale_receipt.ReceiptError as error:return self.reply(error.status,{'error':str(error)})
                except sales_center.SalesError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                return self.reply(404,{'error':'No encontrado.'})
            found=re.fullmatch(r'/api/orders/([0-9]{1,9})/parts',path)
            if found:
                # Repuestos de la orden (lo usado, lo reservado y lo disponible): solo administración, como el inventario.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona los repuestos del inventario.'})
                import inventory_center as center
                try:return self.reply(200,center.order_parts(c,int(found[1])))
                except center.InventoryError as error:return self.reply(error.status,{'error':str(error)})
            if path.startswith('/api/inventory'):
                # Inventario, proveedores y compras: solo administración. Solo lectura en GET.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede ver el inventario.'})
                import inventory
                q=parse_qs(urlsplit(self.path).query);arg=lambda name:(q.get(name,[''])[0] or '')[:80]
                try:
                    if path=='/api/inventory':return self.reply(200,inventory.overview(c,reception_now(),arg('q')))
                    import inventory_center as center
                    now=reception_now()
                    if path=='/api/inventory/center':return self.reply(200,center.dashboard(c,now))
                    if path=='/api/inventory/taxonomy':return self.reply(200,center.taxonomy(c))
                    if path=='/api/inventory/products':
                        counts={};kpis={'minimo':0};rows=center.products(c,arg('q'),arg('category'),arg('brand'),arg('state'),arg('view'),counts,kpis)
                        if arg('page').isdigit() and (arg('size') or '15').isdigit():   # catálogo: orden y página en el servidor (Inventory Center 6.0: «kpis» con «En el mínimo»)
                            return self.reply(200,dict(center.catalog_page(rows,arg('sort') or 'name',-1 if arg('dir')=='-1' else 1,int(arg('page')),int(arg('size') or 15)),counts=counts,kpis=kpis,views=center.PRODUCT_VIEWS))
                        return self.reply(200,{'rows':rows,'counts':counts,'views':center.PRODUCT_VIEWS})
                    found=re.fullmatch(r'/api/inventory/products/([0-9]{1,9})',path)
                    if found:return self.reply(200,{'product':center.product(c,found[1]),'units':center.units(c,found[1]),'reservations':[r for r in center.reservations(c) if r['item_id']==int(found[1])]})
                    if path=='/api/inventory/units':return self.reply(200,{'rows':center.units(c,arg('item'),arg('q'),arg('status')),'statuses':inventory.UNIT_STATUS})
                    found=re.fullmatch(r'/api/inventory/units/([0-9]{1,9})',path)
                    if found:return self.reply(200,center.unit_detail(c,found[1]))
                    if path=='/api/inventory/serial-check':return self.reply(200,center.serial_check(c,arg('serial')))
                    kardex_filters=lambda:{k:arg(k) for k in ('from','to','category_id','brand_id','item_id','serial','type','user_id','archived')}
                    if path=='/api/inventory/kardex':
                        filters=kardex_filters();filters['document']=arg('document')
                        # Con «page» la pantalla recibe una página calculada sobre TODOS los movimientos filtrados (más recientes primero).
                        data=center.kardex_page(c,filters,int(arg('page')),int(arg('size') or 25)) if arg('page').isdigit() and (arg('size') or '25').isdigit() else center.kardex(c,filters)
                        return self.reply(200,dict(data,types=center.KARDEX_TYPES,reports=center.REPORTS,users=[dict(r) for r in c.execute("SELECT id,name FROM users ORDER BY name")]))
                    found=re.fullmatch(r'/api/inventory/products/([0-9]{1,9})/sheet',path)
                    if found:return self.reply(200,center.product_sheet(c,found[1],now))
                    if path=='/api/inventory/licenses/table':return self.reply(200,center.licenses_table(c,now))
                    if path=='/api/inventory/review':return self.reply(200,center.review(c,now))
                    if path=='/api/inventory/profitability':return self.reply(200,center.profitability(c,arg('from'),arg('to')))
                    if path=='/api/inventory/audit':return self.reply(200,center.audit_log(c,arg('q'),int(arg('page') or 1) if arg('page').isdigit() else 1))
                    if path=='/api/inventory/intelligence':   # ADI Inventory Intelligence 5.0: solo lectura
                        import inventory_intelligence
                        return self.reply(200,inventory_intelligence.analyze(c,now))
                    if path=='/api/inventory/archive':return self.reply(200,center.archive_preview(c))
                    if path=='/api/inventory/reinitialize':return self.reply(200,center.reinit_preview(c,(q.get('ids',[''])[0] or '')[:1200]))
                    if path=='/api/inventory/reinit-batches':return self.reply(200,{'rows':center.reinit_batches(c)})
                    found=re.fullmatch(r'/api/inventory/(kardex|report)\.(xlsx|csv|pdf)',path)
                    if found:
                        # Reportes del Kardex: los mismos filtros de la pantalla; Excel con columnas numéricas, PDF con logo, filtros, totales y páginas.
                        kind=arg('kind') if found[1]=='report' else 'general';filters=kardex_filters();filters['document']=arg('document')
                        title,columns,rows,widths,totals=center.report(c,kind,filters);day=now.date().isoformat();name=re.sub(r'[^a-z0-9]+','-',title.lower()).strip('-')
                        if found[2]=='xlsx':return self.reply(200,center.xlsx(title,columns,rows),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename=name+'-'+day+'.xlsx')
                        if found[2]=='csv':return self.reply(200,center.report_csv(columns,rows).encode('utf-8'),'text/csv; charset=utf-8',filename=name+'-'+day+'.csv')
                        audit(c,user['id'],'inventory_report_pdf');c.commit()
                        return self.reply(200,center.report_pdf(title,center.filters_text(c,filters),columns,rows,widths,totals,now,by=user['name']),'application/pdf',filename=name+'-'+day+'.pdf')
                    if path.startswith('/api/inventory/counts'):
                        # Conteo físico (migración 147): lista, conciliación y exportación. Solo lectura.
                        import inventory_counts
                        inventory_counts.require(c)
                        if path=='/api/inventory/counts':return self.reply(200,{'rows':inventory_counts.listing(c),'statuses':inventory_counts.STATUS})
                        found=re.fullmatch(r'/api/inventory/counts/([0-9]{1,9})(\.csv)?',path)
                        if found and found[2]:
                            rep=inventory_counts.report(c,int(found[1]));return self.reply(200,inventory_counts.report_csv(rep).encode('utf-8'),'text/csv; charset=utf-8',filename='conciliacion-'+rep['count']['code'].lower()+'.csv')
                        if found:return self.reply(200,inventory_counts.report(c,int(found[1])))
                        return self.reply(404,{'error':'No encontrado.'})
                    if path=='/api/inventory/reservations':return self.reply(200,{'rows':center.reservations(c,arg('status') or 'activa')})
                    if path=='/api/inventory/warranties':
                        if arg('view'):   # vista centralizada (5.0): garantías al cliente o de compra, responsable y reclamaciones
                            import inventory_warranties
                            return self.reply(200,inventory_warranties.center(c,now.date(),arg('view'),arg('state'),arg('q')))
                        return self.reply(200,center.warranties(c,now.date(),arg('state'),arg('q')))
                    if path=='/api/inventory/licenses':return self.reply(200,center.licenses_tree(c,now))
                    if path=='/api/inventory/search':return self.reply(200,center.search(c,arg('q')))
                    if path=='/api/inventory/reports':return self.reply(200,center.reports(c))
                    if path=='/api/inventory/stock.xlsx':return self.reply(200,center.stock_xlsx(c),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename='existencias-'+now.date().isoformat()+'.xlsx')
                    if path=='/api/inventory/labels.pdf':
                        units_arg=[u for u in (q.get('units',[''])[0] or '').split(',') if u.isdigit()][:500]
                        return self.reply(200,center.labels_pdf(c,json.dumps(units_arg) if units_arg else None,arg('item'),arg('copies') or '1',arg('size') or '60x40',arg('width') or '',arg('height') or ''),'application/pdf',filename='etiquetas.pdf')
                    if path=='/api/inventory/import/template.csv':return self.reply(200,center.import_template().encode('utf-8'),'text/csv; charset=utf-8',filename='plantilla-inventario.csv')
                    if path=='/api/inventory/export.json':
                        audit(c,user['id'],'inventory_export');c.commit()
                        return self.reply(200,json.dumps(center.export_package(c,now),ensure_ascii=False,default=str).encode('utf-8'),'application/json',filename='inventario-pruebas-'+now.date().isoformat()+'.json')
                    if path=='/api/inventory/suppliers':return self.reply(200,inventory.supplier_center(c))
                    if path=='/api/inventory/purchases':return self.reply(200,{'rows':inventory.purchases(c,arg('status'),arg('q'),arg('supplier')),'statuses':inventory.PURCHASE_STATUS})
                    import purchase_intake
                    found=re.fullmatch(r'/api/inventory/suppliers/([0-9]{1,9})',path)
                    if found:return self.reply(200,purchase_intake.supplier_sheet(c,found[1]))
                    found=re.fullmatch(r'/api/inventory/files/([0-9]{1,9})',path)
                    if found:
                        name,mime,raw=purchase_intake.file_for(c,found[1])
                        return self.reply(200,raw,mime,filename=name)
                    if path=='/api/inventory/serials':return self.reply(200,purchase_intake.serial_panel(c,arg('q'),arg('state'),arg('view')))
                    found=re.fullmatch(r'/api/inventory/items/([0-9]{1,9})/movements',path)
                    if found:return self.reply(200,inventory.movements(c,found[1]))
                    found=re.fullmatch(r'/api/inventory/purchases/([0-9]{1,9})',path)
                    if found:return self.reply(200,inventory.purchase_detail(c,found[1]))
                except inventory.InventoryError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                return self.reply(404,{'error':'No encontrado.'})
            if path.startswith('/api/collections'):
                # ADI 3.0 · fases 4 y 5: cartera, expediente, estados de cuenta, retiros, auditoría y propuestas. Solo administración; solo lectura en GET.
                import collections_center as cc
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                q=parse_qs(urlsplit(self.path).query);arg=lambda name:(q.get(name,[''])[0] or '')[:80];now_cc=reception_now()
                try:
                    if path=='/api/collections':
                        return self.reply(200,cc.portfolio(c,now_cc,{k:arg(k) for k in ('client','order','invoice','due_from','due_to','method','age','commitment','reconciliation','state')}))
                    found=re.fullmatch(r'/api/collections/client/([0-9]{1,9})',path)
                    if found:return self.reply(200,cc.client_file(c,int(found[1]),now_cc))
                    found=re.fullmatch(r'/api/collections/statement/([0-9]{1,9})\.pdf',path)
                    if found:
                        import account_statement as st
                        fmt=arg('format') if arg('format') in st.FORMATS else 'a4';internal=arg('simulation')=='1'
                        pdf=st.render(st.data_for(c,int(found[1]),now_cc,internal),fmt);audit(c,user['id'],'account_statement'+('_internal' if internal else ''),int(found[1]))
                        return self.reply(200,pdf,'application/pdf',filename='ESTADO-DE-CUENTA-%s%s-%s.pdf'%(found[1],'-INTERNO' if internal else '',fmt.upper()))
                    if path=='/api/collections/pickups':return self.reply(200,cc.pickups(c,now_cc))
                    if path=='/api/collections/audit':return self.reply(200,cc.comms_audit(c,now_cc,{k:arg(k) for k in ('from','to','client')}))
                    if path=='/api/collections/proposals':return self.reply(200,cc.proposals(c,now_cc))
                except cc.CollectionsError as error:return self.reply(error.status,{'error':str(error)})
                except __import__('account_statement').StatementError as error:return self.reply(error.status,{'error':str(error)})
                return self.reply(404,{'error':'Recurso no disponible.'})
            if path=='/api/finance/rates':
                # ADI 3.0 · fase 3: Configuración financiera — Tasas legales Ecuador (solo administración, solo lectura en GET).
                import interest_engine as ie
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                return self.reply(200,{'installed':ie.installed(c),'rates':ie.rates(c),'policy':ie.policy(c),'mode':ie.mode(c),'modes':ie.MODES,'kinds':ie.KINDS,
                                       'source':ie.BCE_SOURCE,'note':ie.LEGAL_NOTE,'message':'' if ie.installed(c) else ie.NOT_INSTALLED})
            if path.startswith('/api/invoicing'):
                # Facturación electrónica: solo administración. Solo lectura en GET.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la facturación electrónica.'})
                import invoicing,invoice_documents as docs
                q=parse_qs(urlsplit(self.path).query);arg=lambda name:(q.get(name,[''])[0] or '')[:80]
                try:
                    if path=='/api/invoicing':
                        import inventory
                        try:page=int(arg('page') or 0);per=int(arg('per') or 25)
                        except ValueError:page,per=0,25
                        return self.reply(200,{**invoicing.listing(c,arg('status') if arg('status') in invoicing.STATUS else '',arg('q'),arg('from'),arg('to'),arg('sort'),arg('dir'),page,per,arg('env'),arg('method')),'inventory_alerts':inventory.alert_count(c)})
                    if path=='/api/invoicing/advances':
                        import advance_center
                        return self.reply(200,advance_center.listing(c,{'q':arg('q'),'state':arg('state')}))
                    found=re.fullmatch(r'/api/invoicing/advances/([0-9]{1,9})/refunds',path)
                    if found:
                        import advance_center
                        return self.reply(200,{'refunds':advance_center.refunds_of(c,int(found[1]))})
                    if path=='/api/invoicing/integrity':
                        # Fase 9 · validación de integridad financiera (solo lectura; solo administración, como todo /api/invoicing).
                        import financial_integrity
                        return self.reply(200,financial_integrity.run(c,reception_now()))
                    if path=='/api/invoicing/financial':
                        import financial_dashboard
                        return self.reply(200,financial_dashboard.dashboard(c,reception_now(),arg('period'),arg('from'),arg('to')))
                    found=re.fullmatch(r'/api/invoicing/financial\.(xlsx|pdf)',path)
                    if found:
                        # Panel Financiero Premium 5.0: exportación de lo que muestra el panel (solo lectura; no toca facturas ni secuenciales).
                        import financial_dashboard,inventory_center as center
                        now=reception_now();d=financial_dashboard.dashboard(c,now,arg('period'),arg('from'),arg('to'))
                        title,columns,rows,widths=financial_dashboard.export_table(d);name='panel-financiero-%s-%s'%(d['period']['from'],d['period']['to'])
                        audit(c,user['id'],'financial_panel_'+found[1],len(rows));c.commit()
                        if found[1]=='xlsx':return self.reply(200,center.xlsx(title,columns,rows),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename=name+'.xlsx')
                        filters='Período: %s · %s a %s · Ambiente: %s · Solo lo registrado, sin estimaciones'%(d['period']['label'],d['period']['from'],d['period']['to'],d['environment_label'])
                        fmt=lambda v:('$'+'{:,.2f}'.format(v).replace(',','X').replace('.',',').replace('X','.')) if isinstance(v,(int,float)) else v
                        rows=[[fmt(x) if i==3 else x for i,x in enumerate(r)] for r in rows]
                        return self.reply(200,center.report_pdf('Panel financiero',filters,columns,rows,widths,'%d indicadores · El período y el acumulado se muestran por separado · Los anticipos no se suman a las ventas'%len(rows),now,area='Centro de Facturación'),'application/pdf',filename=name+'.pdf')
                    if path=='/api/invoicing/stats':
                        # Indicadores por período (solo lectura): hoy, mes en curso y el rango elegido. No genera documentos tributarios.
                        return self.reply(200,invoicing.stats(c,reception_now(),arg('from'),arg('to')))
                    if path=='/api/invoicing/dashboard':
                        import inventory
                        return self.reply(200,{**invoicing.dashboard(c,reception_now()),'inventory_alerts':inventory.alert_count(c)})
                    if path=='/api/invoicing/settings':return self.reply(200,{'settings':invoicing.settings(c),'regimes':invoicing.REGIMES})
                    if path=='/api/invoicing/emission-lock':
                        import emission_lock
                        return self.reply(200,emission_lock.status(c))
                    if path=='/api/invoicing/fiscal-status':
                        # Smart Fiscal Status 5.0: lo último comprobado (sin consultar a AZUR).
                        import fiscal_status
                        return self.reply(200,fiscal_status.status(c,reception_now()))
                    if path=='/api/invoicing/azur':
                        import azur_invoicing
                        return self.reply(200,azur_invoicing.readiness(c))
                    found=re.fullmatch(r'/api/invoicing/([0-9]{1,9})/azur/(pdf|xml_autorizado|xml_firmado)',path)
                    if found:
                        import azur_invoicing
                        inv=invoicing.detail(c,int(found[1]))['invoice'];raw=azur_invoicing.file_for(c,int(found[1]),found[2])
                        kind='FACTURA' if found[2]=='pdf' else 'FACTURA-XML'
                        name=__import__('document_style').filename(kind,inv['number'] or found[1])
                        return self.reply(200,raw,'application/pdf' if found[2]=='pdf' else 'application/xml',filename=name if found[2]=='pdf' else name[:-4]+('-autorizado' if found[2]=='xml_autorizado' else '-firmado')+'.xml')
                    if path=='/api/invoicing/direct-setup':
                        # Datos de la cabecera de una factura directa, desde la configuración (nunca fijados en la pantalla).
                        import banking
                        cfg=invoicing.settings(c);seq=c.execute('SELECT last_number FROM invoice_sequences WHERE environment=? AND establishment=? AND emission_point=? AND doc_type=?',(invoicing.TEST_ENVIRONMENT,cfg['establishment'],cfg['emission_point'],'01')).fetchone()
                        return self.reply(200,{'settings':{k:cfg[k] for k in ('establishment','emission_point','missing','test_mode','ruc','legal_name','emission')},'tax_rate_bp':quotes.tax_rate(c),
                                               'next_number':'%s-%s-%09d'%(cfg['establishment'] or '000',cfg['emission_point'] or '000',(seq[0] if seq else 0)+1),'seller':user['name'],'today':reception_now().date().isoformat(),
                                               'accounts':banking.listing(c,active_only=True),'doc_types':{'01':'Factura'},'consumer_final_limit_cents':invoicing.CONSUMER_FINAL_LIMIT_CENTS})
                    if path=='/api/invoicing/eligibility':
                        if arg('kind') not in invoicing.SOURCES or not arg('id').isdigit():return self.reply(400,{'error':'Solicitud inválida.'})
                        return self.reply(200,invoicing.eligibility(c,arg('kind'),int(arg('id'))))
                    if path=='/api/invoicing/policies':return self.reply(200,docs.policies(c))
                    found=re.fullmatch(r'/api/invoicing/policies/([0-9]{1,9})\.pdf',path)
                    if found:
                        policy=docs._policy(c,found[1]);return self.reply(200,docs.policy_pdf(policy),'application/pdf',filename='POLITICAS-%s-%s%s.pdf'%(policy['code'],policy['version'],'-BORRADOR' if policy['status']=='borrador' else ''))
                    if path=='/api/invoicing/report':
                        # Reportes de facturación (solo lectura): indicadores con los filtros de la lista, por ambiente; facturado frente a cobrado.
                        import invoice_reports
                        return self.reply(200,invoice_reports.report(c,invoice_reports.parse(arg,reception_now()),reception_now()))
                    found=re.fullmatch(r'/api/invoicing/report\.(xlsx|csv|pdf)',path)
                    if found:
                        # Exportación con los mismos filtros de la pantalla; queda en la auditoría (quién, formato y cantidad de filas, sin datos de clientes).
                        import invoice_reports,inventory_center as center
                        now=reception_now();f=invoice_reports.parse(arg,now);title,columns,rows,widths,totals=invoice_reports.table(c,f,now);day=now.date().isoformat()
                        name='facturacion-'+('produccion' if f['env']=='2' else 'pruebas')+'-'+day
                        audit(c,user['id'],'invoice_report_'+found[1],len(rows));c.commit()
                        if found[1]=='xlsx':return self.reply(200,center.xlsx(title,columns,rows),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename=name+'.xlsx')
                        if found[1]=='csv':return self.reply(200,center.report_csv(columns,rows).encode('utf-8'),'text/csv; charset=utf-8',filename=name+'.csv')
                        return self.reply(200,center.report_pdf(title,invoice_reports.filters_text(f),columns,rows,widths,totals,now,area='Centro de Facturación'),'application/pdf',filename=name+'.pdf')
                    if path=='/api/invoicing/ticket-calibration.pdf':
                        # Epson Precision Print 4.2: muestra de calibración con datos FICTICIOS (no es una factura ni consume secuenciales).
                        import invoice_ticket
                        fmt=arg('format') if arg('format') in invoice_ticket.FORMATS else '80'
                        return self.reply(200,invoice_ticket.render(invoice_ticket.calibration_data(),fmt,calibration=True),'application/pdf',filename='CALIBRACION-TICKET-%sMM.pdf'%fmt)
                    found=re.fullmatch(r'/api/invoicing/([0-9]{1,9})/print-center',path)
                    if found:
                        # Centro de impresión: formatos compatibles, preferencias del usuario e historial. Solo lectura.
                        import print_center
                        try:return self.reply(200,print_center.center(c,int(found[1]),user['id']))
                        except print_center.PrintError as error:return self.reply(error.status,{'error':str(error)})
                    found=re.fullmatch(r'/api/invoicing/([0-9]{1,9})/ticket\.pdf',path)
                    if found:
                        # Ticket térmico de la factura (80 o 58 mm). Solo representa el comprobante emitido: no emite, no consume secuenciales ni envía nada.
                        import invoice_ticket
                        fmt=arg('format') or '80';copies=arg('copies') or '1'
                        if fmt not in invoice_ticket.FORMATS or not copies.isdigit():return self.reply(400,{'error':'Formato o copias no válidos.'})
                        try:
                            data=invoice_ticket.data_for(c,int(found[1]));pdf=invoice_ticket.render(data,fmt,int(copies))
                        except invoice_ticket.TicketError as error:return self.reply(error.status,{'error':str(error)})
                        return self.reply(200,pdf,'application/pdf',filename=__import__('document_style').filename('TICKET-FACTURA',data['invoice']['number'] or found[1]))
                    found=re.fullmatch(r'/api/invoicing/([0-9]{1,9})/(documents|ride\.pdf|garantias\.pdf|politicas\.pdf)',path)
                    if found:
                        invoice_id=int(found[1]);inv=invoicing.detail(c,invoice_id)['invoice']
                        if found[2]=='documents':
                            linked=docs.invoice_policies(c,invoice_id)
                            return self.reply(200,{'policies':linked,'warranties':docs.warranty_rows(c,invoice_id),'mail':docs.mail_log(c,invoice_id),'settings':docs.settings(c),
                                                   'emitted':bool(inv['access_key']),'authorized':inv['status']=='autorizado' and inv['environment']=='2' and not invoicing.TEST_MODE,'max_tries':docs.MAX_TRIES})
                        if found[2]=='ride.pdf':return self.reply(200,docs.ride_pdf(c,invoice_id),'application/pdf',filename=__import__('document_style').filename('FACTURA',inv['number'] or invoice_id))
                        if found[2]=='garantias.pdf':
                            pdf=docs.warranty_pdf(c,invoice_id)
                            if not pdf:return self.reply(404,{'error':'Esta factura no tiene productos con garantía.'})
                            return self.reply(200,pdf,'application/pdf',filename='GARANTIAS-%s.pdf'%(inv['number'] or invoice_id))
                        linked=[p for p in docs.invoice_policies(c,invoice_id) if not arg('scope') or p['scope']==arg('scope')]
                        if not linked:return self.reply(404,{'error':'Esta factura no tiene políticas asociadas (se asocian al emitirla, si hay una versión vigente).'})
                        return self.reply(200,docs.policy_pdf(linked[0],dict(inv,test=inv['environment']!='2' or inv['status']!='autorizado')),'application/pdf',filename='POLITICAS-%s-%s.pdf'%(linked[0]['code'],linked[0]['version']))
                    found=re.fullmatch(r'/api/invoicing/([0-9]{1,9})(/comprobante\.xml)?',path)
                    if found and found[2]:
                        row=c.execute('SELECT access_key,xml_unsigned FROM invoices WHERE id=?',(int(found[1]),)).fetchone()
                        if not row or not row['xml_unsigned']:return self.reply(404,{'error':'La factura todavía no tiene XML.'})
                        return self.reply(200,row['xml_unsigned'],'application/xml; charset=utf-8',filename=row['access_key']+'.xml')
                    if found:return self.reply(200,invoicing.detail(c,int(found[1])))
                except invoicing.InvoiceError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                except docs.DocumentError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                return self.reply(404,{'error':'No encontrado.'})
            if path == '/api/autocare/history.csv':
                # Exportación del historial técnico con los mismos filtros del panel. Sin contraseñas, claves, tokens ni datos personales.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar ADI AutoCare.'})
                import autocare
                q=parse_qs(urlsplit(self.path).query);f={key:(q.get(key,[''])[0] or '')[:40] for key in ('from','to','service','severity','version','by')}
                rows=autocare.history_rows(c,f['from'],f['to'],f['service'],f['severity'],f['version'],f['by'])
                audit(c,user['id'],'autocare_export')
                return self.reply(200,autocare.history_csv(rows),'text/csv; charset=utf-8',filename='historial-autocare.csv')
            autocare_service=re.fullmatch(r'/api/autocare/service/([a-z_]{2,20})',path)
            if autocare_service:
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar ADI AutoCare.'})
                import autocare
                try:return self.reply(200,autocare.service_detail(c,autocare_service[1],reception_now()))
                except LookupError as error:return self.reply(404,{'error':str(error)})
            if path == '/api/backups':
                # 1.5.312 · Respaldos en Google Drive (ejecutados por el servidor): estado, historial, espacio y próximos respaldos.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona los respaldos.'})
                import gdrive_backup
                return self.reply(200,gdrive_backup.overview(c))
            if path.startswith('/api/system/db-guardian'):
                # Database Guardian Pro 1.0 (solo administración, solo lectura en GET): estado, migraciones verificadas, historial y exportación.
                import db_guardian
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                now_g=reception_now()
                if path=='/api/system/db-guardian':return self.reply(200,{**db_guardian.status(c,now_g),'incidents':db_guardian.history(c)[:40],'states':db_guardian.INCIDENT_STATES,'levels':db_guardian.LEVELS})
                if path=='/api/system/db-guardian/migrations':return self.reply(200,db_guardian.migrations(c))
                if path=='/api/system/db-guardian/export':
                    body=json.dumps(db_guardian.export(c,now_g),ensure_ascii=False,indent=1).encode('utf-8');audit(c,user['id'],'db_guardian_export')
                    return self.reply(200,body,'application/json',filename='DIAGNOSTICO-BD-%s.json'%now_g.strftime('%Y%m%d-%H%M'))
                return self.reply(404,{'error':'Recurso no disponible.'})
            if path == '/api/autocare/action/preview':
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar ADI AutoCare.'})
                import autocare
                action=parse_qs(urlsplit(self.path).query).get('action',[''])[0]
                try:return self.reply(200,autocare.preview_action(c,reception_now(),action))
                except ValueError as error:return self.reply(400,{'error':str(error)})
            if path == '/api/system/release-monitor':
                # ADI Release Monitor 2.0: detalle técnico de la estabilidad (solo administración; solo lectura).
                import release_monitor as release_monitor_
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración consulta el detalle técnico.'})
                if parse_qs(urlsplit(self.path).query).get('lab_probe')==['1']:
                    import adi_lab
                    if limited(c,'release-lab-probe:'+str(user['id']),3,60):
                        return self.reply(429,{'error':'Espera antes de medir de nuevo.'})
                    c.commit()
                    try:return self.reply(200,release_monitor_.laboratory_probe(c,user))
                    except adi_lab.LabError as error:return self.reply(error.status,{'error':str(error)})
                return self.reply(200,release_monitor_.details(c,reception_now()))
            if path in ('/api/system/migrations','/api/system/migrations/engine','/api/system/migrations/report.txt'):
                # Migraciones pendientes de la base central (1.5.317) y ADI Database Guardian 5.0 (v1.23.0): solo administración.
                import db_migrations,migration_engine
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración consulta las migraciones.'})
                now_m=reception_now()
                if path.endswith('/engine'):return self.reply(200,migration_engine.overview(c,now_m))
                if path.endswith('/report.txt'):
                    audit(c,user['id'],'migrations_report');c.commit()
                    return self.reply(200,migration_engine.report(c,now_m).encode('utf-8'),'text/plain; charset=utf-8',filename='informe-database-guardian-%s.txt'%now_m.strftime('%Y%m%d-%H%M'))
                return self.reply(200,db_migrations.status(c,now_m))
            if path == '/api/system':
                try:return self.reply(200, versioning.overview())
                except versioning.RegistryError as error:return self.reply(500,{'error':str(error)})
            if path == '/api/business-hours':
                import business_hours
                config=business_hours.get(c)
                return self.reply(200,{'config':config,'defaults':business_hours.DEFAULTS,'summary':business_hours.public(c,reception_now()),'agenda':adi.schedule_text(appointments.settings(c)['hours']),'can_edit':user['role']=='administrador'})
            extension_get=re.fullmatch(r'/api/orders/([0-9]+)/extension',path)
            if extension_get:
                # 1.5.294 · Prórroga del plazo de retiro: plazo original y vigente, elegibilidad, canales de aviso e historial (solo personal).
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                import order_extensions
                try:info=order_extensions.state(c,int(extension_get[1]),reception_now())
                except order_extensions.ExtensionError as error:return self.reply(error.status,{'error':str(error)})
                return self.reply(200,dict(info,history=order_extensions.history(c,int(extension_get[1])),can_manage=user['role']=='administrador'))
            if path == '/api/stay/reminders':
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                import stay_reminders
                return self.reply(200,{'reminders':stay_reminders.status(c,reception_now()),'settings':stay.settings(c)})
            if path == '/api/reports/summary':
                # Mission Control 5.1: ventas, ingresos confirmados, facturación autorizada, cartera y gastos (solo lectura, solo administración).
                import mission_control
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración consulta el resumen financiero.'})
                return self.reply(200,mission_control.summary(c,reception_now()))
            if path == '/api/reports/finance':
                # Saldos por cobrar y cobros del rango de fechas del tablero. Usa los mismos filtros de fecha que el resto de reportes.
                try:finance_filters=reports.parse_filters(parse_qs(urlsplit(self.path).query),reception_now().date())
                except reports.ReportError as error:return self.reply(400,{'error':str(error)})
                return self.reply(200,equipment.receivables(c,finance_filters['from'],finance_filters['to']))
            if path == '/api/reports/finance-series':
                # Centro de Control Técnico Premium 6.0: ingresos confirmados, gastos operativos y resultado de caja por periodo (solo administración).
                import mission_control
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración consulta el resumen financiero.'})
                try:series_filters=reports.parse_filters(parse_qs(urlsplit(self.path).query),reception_now().date())
                except reports.ReportError as error:return self.reply(400,{'error':str(error)})
                return self.reply(200,mission_control.finance_series(c,reception_now(),series_filters['from'],series_filters['to'],series_filters['period']))
            if path == '/api/reports':
                counts = [dict(r) for r in c.execute("SELECT s.code,s.label,COUNT(o.id) total FROM statuses s LEFT JOIN orders o ON o.status=s.code GROUP BY s.code ORDER BY CASE s.code WHEN 'pendiente' THEN 1 WHEN 'diagnostico' THEN 2 WHEN 'reparacion' THEN 3 WHEN 'presupuesto' THEN 4 WHEN 'esperando_cliente' THEN 5 WHEN 'esperando_repuesto' THEN 6 WHEN 'revision_recurrente' THEN 7 WHEN 'pruebas' THEN 8 WHEN 'espera_entrega' THEN 9 WHEN 'listo' THEN 10 ELSE 11 END")]
                # Centro de Control Técnico: indicadores calculados con las órdenes reales; «group» devuelve las órdenes de un segmento.
                report_query=parse_qs(urlsplit(self.path).query);today=reception_now().date()
                try:
                    report_filters=reports.parse_filters(report_query,today)
                    if report_query.get('group'):return self.reply(200,reports.rows(c,report_filters,today,report_query['group'][0],report_query.get('value',[''])[0]))
                    board=reports.build(c,report_filters,today)
                except reports.ReportError as error:return self.reply(400,{'error':str(error)})
                return self.reply(200, {'board':board,'statuses':counts,'clients':c.execute('SELECT COUNT(*) FROM clients').fetchone()[0],'devices':c.execute('SELECT COUNT(*) FROM devices').fetchone()[0]})
            if path == '/api/account/second-step':
                # Estado del segundo paso de la propia cuenta (cualquier usuario con sesión). Nunca devuelve el secreto ni los códigos.
                return self.reply(200,{'second_step':two_factor.status(c,user['id'])})
            if path == '/api/settings':
                if user['role'] != 'administrador':
                    return self.reply(403, {'error':'Solo administración puede acceder a la configuración.'})
                labels={'login_trusted_device':'Acceso desde un equipo de confianza','trusted_device_added':'Equipo marcado como de confianza','trusted_device_revoked':'Confianza de un equipo revocada','trusted_devices_revoked_by_admin':'Confianza de equipos revocada por administración','trusted_device_revoked_suspicious':'Confianza revocada por actividad sospechosa','second_step_enabled':'Verificación en dos pasos activada','second_step_disabled':'Verificación en dos pasos desactivada','second_step_recovery_renewed':'Códigos de recuperación renovados','login_recovery_code_used':'Acceso con código de recuperación','login':'Inicio de sesión','logout':'Cierre de sesión','sessions_revoked':'Cierre de sesión en todos los dispositivos','other_sessions_revoked':'Cierre de otras sesiones','password_changed':'Cambio de contraseña','password_reset':'Contraseña restablecida','profile_updated':'Perfil actualizado','auth_policy_updated':'Políticas de acceso actualizadas','account_approved':'Cuenta aprobada','account_rejected':'Solicitud rechazada','account_updated':'Cuenta del equipo modificada','clients_exported':'Exportación de clientes','clients_imported':'Importación de clientes'}
                activity=[{'label':labels[r['action']],'at':r['created_at']} for r in c.execute('SELECT action,created_at FROM audit WHERE user_id=? AND action IN ('+','.join('?' for _ in labels)+') ORDER BY id DESC LIMIT 12',(user['id'],*labels))]
                return self.reply(200, {'profile':{k:user[k] for k in ('name','username','email','role')},'me':user['id'],'second_step':two_factor.status(c,user['id']),'trusted_devices':trusted_devices.active(c,user['id']),'active_sessions':c.execute('SELECT COUNT(*) FROM sessions WHERE user_id=? AND expires>?',(user['id'],int(time.time()))).fetchone()[0],'security_activity':activity,'registration_enabled':registration_enabled(),'captcha_mode':captcha_mode(),'mail':mail_pro.status(),'mail_signature':mail_signature(c),'mail_signature_card':mail_signature_card(c) if mail_pro.configured() else None,'accounts':[dict(r) for r in c.execute("SELECT u.id,u.name,u.username,u.email,u.role,u.active,(SELECT MAX(a.created_at) FROM audit a WHERE a.user_id=u.id AND a.action='login') last_login,(SELECT COUNT(*) FROM sessions s WHERE s.user_id=u.id AND s.expires>?) sessions,EXISTS(SELECT 1 FROM user_mfa m WHERE m.user_id=u.id AND m.confirmed_at IS NOT NULL) second_step FROM users u WHERE u.approval='approved' ORDER BY u.id",(int(time.time()),))],'requests':[dict(r) for r in c.execute("SELECT id,name,username,email,phone,identification,job_title,requested_at,approval FROM users WHERE approval IN ('pending','rejected') ORDER BY approval,id DESC")],'smtp_configured':bool(security_mail_ready()),'smtp_route':security_mail_ready(),'openai_configured':bool(os.getenv('OPENAI_API_KEY')),'login_lockout_seconds':auth_policy(c)['lockout_seconds'],'auth_policy':auth_policy(c),'antibot_configured':bool(os.getenv('TURNSTILE_SITE_KEY') and os.getenv('TURNSTILE_SECRET_KEY')),'origin':os.getenv('APP_URL','http://127.0.0.1:8010')})
            if path == '/api/pending':
                # 1.5.287 · Centro de pendientes: solo personal; cada técnico ve lo suyo y lo sin asignar. «since» evita reenviar lo mismo.
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                now=reception_now();notices=notifications.build(c,user,now,mail_allowed(user),None,limit=None)['items'] if user['role']=='administrador' else ()
                result=pending_center.build(c,user,now,notices,resolved_today=True)
                if parse_qs(urlsplit(self.path).query).get('since',[''])[0]==result['rev']:return self.reply(200,{'unchanged':True,'rev':result['rev'],'generated_at':result['generated_at']})
                return self.reply(200,result)
            if path in ('/api/pending/item','/api/pending/activity','/api/pending/activity.csv','/api/pending/resolved'):
                # 1.5.288 · Centro de Control: detalle para «Gestionar pendiente» e historial de actividad (solo lectura; CSV opcional).
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                now=reception_now();query={k:v[0][:120] for k,v in parse_qs(urlsplit(self.path).query).items()}
                if path=='/api/pending/item':
                    notices=notifications.build(c,user,now,mail_allowed(user),None,limit=None)['items'] if user['role']=='administrador' else ()
                    found=pending_center.detail(c,user,now,query.get('key',''),notices)
                    if not found:return self.reply(404,{'error':'Este pendiente ya no está disponible: puede que se haya resuelto en su módulo.','resolved':True})
                    return self.reply(200,found)
                try:
                    # 1.5.289 · Solucionadas: lo que dejó de ser pendiente, con quién y cuándo (historiales de cada módulo).
                    if path=='/api/pending/resolved':return self.reply(200,pending_center.resolved(c,user,now,query))
                    result=pending_center.activity(c,user,now,query,paged=not path.endswith('.csv'))
                except ValueError as error:return self.reply(400,{'error':str(error)})
                if path.endswith('.csv'):
                    audit(c,user['id'],'pending_activity_export');c.commit()
                    return self.reply(200,pending_center.activity_csv(result['rows']).encode('utf-8'),'text/csv; charset=utf-8',filename='actividad-centro-%s-%s.csv'%(result['from'],result['to']))
                return self.reply(200,result)
            if path == '/api/notifications':
                import notification_engine
                query=parse_qs(urlsplit(self.path).query);now=reception_now();concealed=query.get('hidden',[''])[0]=='1';everything=query.get('all',[''])[0]=='1'
                if concealed:result=notifications.build(c,user,now,mail_allowed(user),True)
                else:
                    # Una sola construcción por consulta: sirve para el panel, los contadores y el ciclo de vida de las alertas (incluye las ocultas).
                    full=notifications.build(c,user,now,mail_allowed(user),None,limit=None)
                    try:notification_engine.sync(c,full['items'],user,now,mail_allowed(user));c.commit()
                    except Exception as error:c.rollback();print('notification-engine',type(error).__name__,flush=True)
                    result=notifications.visible(c,user,full,None if everything else 40)
                    if everything:result['resolved']=notification_engine.resolved(c,user,now,mail_allowed(user))
                    result['prefs']=notification_engine.prefs(c,user);result['categories']=notification_engine.CATEGORIES
                # Versión que ejecuta el servidor: permite avisar a una pestaña que quedó abierta con una versión anterior.
                try:result['app_version']=versioning.load()['releases'][0]['version']
                except Exception:pass
                return self.reply(200,result)
            if path.startswith('/api/mail/'):
                if not mail_allowed(user):return self.reply(403,{'error':'No tienes acceso al correo o todavía no está configurado en el servidor.'})
                query=parse_qs(urlsplit(self.path).query);arg=lambda name:query.get(name,[''])[0]
                client=None
                if path=='/api/mail/check':
                    # Consulta ligera para la interfaz: no leídos, cuota y correos nuevos registrados. «now=1» fuerza la sincronización.
                    try:state=notifications.mail_status(c,reception_now(),0 if arg('now')=='1' else 30)
                    except mail_pro.MailError as error:return self.reply(502,{'error':str(error),'kind':error.kind})
                    if not state:return self.reply(502,{'error':'El servidor de correo no informó la bandeja de entrada.'})
                    return self.reply(200,{'unread':state.get('unread',0),'checked':state.get('checked',''),'quota':state.get('quota'),'events':notifications.mail_events(c)[-5:]})
                if path=='/api/mail/campaigns' or path.startswith('/api/mail/campaigns/'):
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede enviar comunicados a clientes.'})
                    import campaigns
                    if path=='/api/mail/campaigns':return self.reply(200,{'campaigns':campaigns.history(c),'templates':{key:{'subject':subject,'body':body} for key,(subject,body) in campaigns.TEMPLATES.items()}})
                    found=re.fullmatch(r'/api/mail/campaigns/(\d+)(/preview)?',path)
                    item=campaigns.detail(c,int(found[1])) if found else None
                    if not item:return self.reply(404,{'error':'Comunicado no encontrado.'})
                    if not found[2]:return self.reply(200,{'campaign':item})
                    # Vista previa con el primer destinatario, en un marco aislado (sin scripts ni recursos externos; logotipo incrustado).
                    import mailing
                    first=item['recipients'][0] if item['recipients'] else {'name':'Cliente','email':'cliente@ejemplo.com'}
                    subject,text,title=campaigns.message_parts(c,item,first['name'],public_base_url().rstrip('/')+'/baja/…')
                    card=mail_signature_card(c);logo='data:image/png;base64,'+base64.b64encode(mail_pro.SIGNATURE_LOGO.read_bytes()).decode() if mail_pro.SIGNATURE_LOGO.exists() else ''
                    page=mailing.html(text,title,mail_pro.signature_html(mail_pro.clean_signature(card,mail_pro.settings()['username']),logo) if card.get('enabled') else '')
                    self.content_policy="default-src 'none'; img-src data:; style-src 'unsafe-inline'; form-action 'none'; frame-ancestors 'self'; base-uri 'none'; sandbox"
                    return self.reply(200,page,'text/html; charset=utf-8')
                if path=='/api/mail/deliveries':
                    # Centro de Entrega y Seguimiento: estados reales por destinatario, con filtros y búsqueda.
                    mail_tracking.sweep(c,reception_now());c.commit()
                    filters={'status':arg('status'),'q':arg('q'),'from':arg('from'),'to':arg('to'),'incidents':arg('filtro')=='incidencias','page':int(arg('page')) if arg('page').isdigit() else 1}
                    return self.reply(200,dict(mail_tracking.listing(c,filters),labels=mail_tracking.LABELS,alerts=mail_tracking.settings(c),provider={'name':'Buzón cPanel (SMTP e IMAP)','delivery_confirmations':False,'webhooks':False,'opens':False}))
                if path.startswith('/api/mail/deliveries/') and path.rsplit('/',1)[-1].isdigit():
                    found=mail_tracking.detail(c,int(path.rsplit('/',1)[-1]))
                    return self.reply(200,{'delivery':found}) if found else self.reply(404,{'error':'Registro de envío no encontrado.'})
                if path=='/api/mail/signature-image':
                    # La firma gráfica cargada, para la vista previa y para ver los correos archivados. Solo personal con acceso al correo.
                    picture=mail_signature_card(c);row=c.execute('SELECT value FROM system_state WHERE key=?',('mail_signature_image:'+mail_pro.settings()['username'],)).fetchone() if picture.get('image') else None
                    if not row:return self.reply(404,{'error':'No hay una firma gráfica cargada.'})
                    stored=json.loads(row['value']);return self.reply(200,base64.b64decode(stored['data']),'image/'+stored['kind'])
                if path=='/api/mail/signature':
                    return self.reply(200,{'card':mail_signature_card(c)})
                if path=='/api/mail/storage':
                    # Independiente de la lectura y el envío: si falla, el resto del correo sigue funcionando.
                    if arg('now')=='1' and limited(c,'mail-storage:'+str(user['id']),limit=30,window=300):return self.reply(429,{'error':'Espera un momento antes de volver a actualizar el almacenamiento.'})
                    storage=notifications.mail_storage(c,reception_now(),0 if arg('now')=='1' else 60)
                    return self.reply(200,{key:storage.get(key) for key in ('state','used','limit','source','checked','stale','detail','cpanel','failed')})
                if path=='/api/mail/labels':
                    import mail_features
                    return self.reply(200,{'labels':mail_features.labels(c),'colors':mail_features.COLORS})
                try:
                    client=mail_pro.open_imap()
                    if path=='/api/mail/overview':
                        return self.reply(200,{'account':mail_pro.settings()['username'],'folders':mail_pro.overview(client),'quota':mail_pro.quota(client),'checked':reception_now().isoformat(timespec='seconds'),'signature':mail_signature(c),'signature_card':mail_signature_card(c),'page_size':mail_pro.PAGE})
                    folder,_=mail_pro.resolve(client,arg('folder') or 'INBOX')
                    if path=='/api/mail/messages':
                        try:page=max(1,int(arg('page') or '1'))
                        except ValueError:return self.reply(400,{'error':'Página inválida.'})
                        import mail_features
                        now_mail=reception_now();account=mail_pro.settings()['username'];pending_view=arg('pendientes')=='1'
                        uids=mail_pro.search(client,folder['id'],arg('q'),arg('flagged')=='1',arg('unread')=='1',pending_view,mail_features.since(now_mail) if pending_view else '',account if pending_view else '')
                        if arg('attach')=='1':
                            # IMAP no busca por adjuntos: se revisa la estructura de los 300 mensajes más recientes del resultado.
                            uids=[row['uid'] for row in mail_pro.summaries(client,uids[:300],previews=False) if row['attachments']]
                        # 1.5.260: pendientes de respuesta (sin automáticos ni propios), por etiqueta y conversaciones. Se revisan los 300 más recientes.
                        threads=None;waiting={}
                        if pending_view or arg('label').isdigit() or arg('threads')=='1':
                            scan=mail_pro.summaries(client,uids[:mail_features.SCAN],previews=False)
                            if pending_view:
                                scan=mail_features.pending(scan,account,now_mail);waiting={r['uid']:r['waiting_days'] for r in scan}
                            if arg('label').isdigit():
                                wanted=mail_features.tagged(c,int(arg('label')));scan=[r for r in scan if r['message_id'] in wanted]
                            if arg('threads')=='1':threads={g['uid']:g['thread'] for g in mail_features.group_threads(scan)}
                            uids=[r['uid'] for r in scan if threads is None or r['uid'] in threads]
                        rows=mail_pro.summaries(client,uids[(page-1)*mail_pro.PAGE:page*mail_pro.PAGE])
                        marks=mail_features.of(c,[r['message_id'] for r in rows])
                        for r in rows:
                            r['labels']=marks.get(r['message_id'],[])
                            if threads is not None:r['thread']=threads.get(r['uid'])
                            if r['uid'] in waiting:r['waiting_days']=waiting[r['uid']]
                        return self.reply(200,{'rows':rows,'total':len(uids),'page':page,'pages':max(1,(len(uids)+mail_pro.PAGE-1)//mail_pro.PAGE),'folder':folder,'uidvalidity':getattr(mail_pro.search,'uidvalidity',0),
                                               'scan_limit':mail_features.SCAN if (pending_view or arg('label').isdigit() or arg('threads')=='1') else None})
                    if not arg('uid').isdigit():return self.reply(400,{'error':'Mensaje no válido.'})
                    if path=='/api/mail/message':
                        message=mail_pro.read_message(client,folder['id'],int(arg('uid')))
                        sender=(message['from'] or [{}])[0].get('address','') if folder['role']!='sent' else (message['to'] or [{}])[0].get('address','')
                        known=c.execute("SELECT id,name FROM clients WHERE email!='' AND lower(email)=lower(?) ORDER BY id LIMIT 1",(sender,)).fetchone() if sender else None
                        message['client']=dict(known) if known else None
                        if message['message_id'] and folder['role']!='sent' and not c.execute('SELECT 1 FROM mail_links WHERE message_id=?',(message['message_id'],)).fetchone():
                            # Vinculación automática de un correo recibido: solo con una referencia inequívoca. 1) Responde a un mensaje que el sistema
                            # envió desde una orden. 2) El asunto nombra una única orden y el remitente es el correo registrado de su cliente. Con dudas no se vincula.
                            parents=re.findall(r'<[^<>\s]+>',message.get('references') or '');target=None
                            if parents:
                                found={r['order_id'] for r in c.execute('SELECT DISTINCT order_id FROM mail_links WHERE message_id IN ('+','.join('?' for _ in parents)+')',parents)}
                                if len(found)==1:target=found.pop()
                            if target is None and sender:
                                named=order_from_text(c,message.get('subject',''))
                                if named and c.execute("SELECT 1 FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.id=? AND cl.email!='' AND lower(cl.email)=lower(?)",(named,sender)).fetchone():target=named
                            if target:
                                stamp=reception_now().isoformat(timespec='seconds')
                                c.execute('INSERT OR IGNORE INTO mail_links(message_id,folder,uid,order_id,subject,correspondent,direction,sent_at,created_by,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)',(message['message_id'],folder['id'],int(arg('uid')),target,str(message.get('subject',''))[:300],sender,'in',message.get('date') or stamp,None,stamp))
                                audit(c,None,'mail_auto_linked',target);c.commit();message['auto_linked']=True
                        message['links']=[dict(r) for r in c.execute('SELECT l.id,o.id order_id,o.code FROM mail_links l JOIN orders o ON o.id=l.order_id WHERE l.message_id=? ORDER BY l.id',(message['message_id'],))] if message['message_id'] else []
                        return self.reply(200,{'message':message})
                    if path=='/api/mail/view':
                        # Lectura del mensaje con su HTML original en un marco aislado: política propia, sin scripts del remitente ni recursos
                        # externos (las imágenes remotas solo si la persona lo pide). No marca el mensaje ni cambia nada en el buzón.
                        nonce=secrets.token_urlsafe(16);original,_=mail_pro.fetch_message(client,folder['id'],int(arg('uid')))
                        self.content_policy=mail_pro.view_policy(nonce,arg('images')=='1')
                        return self.reply(200,mail_pro.message_page(original,nonce,arg('images')=='1'),'text/html; charset=utf-8')
                    if path=='/api/mail/attachment':
                        if not arg('part').isdigit():return self.reply(400,{'error':'Adjunto no válido.'})
                        if arg('inline')=='1':
                            kind,content=mail_pro.inline_image(client,folder['id'],int(arg('uid')),int(arg('part')))
                            return self.reply(200,content,kind)
                        name,content=mail_pro.attachment(client,folder['id'],int(arg('uid')),int(arg('part')))
                        audit(c,user['id'],'mail_attachment_downloaded');c.commit()
                        # Siempre como descarga binaria: el navegador nunca interpreta el adjunto.
                        return self.reply(200,content,'application/octet-stream')
                    return self.reply(404,{'error':'Recurso no disponible.'})
                except mail_pro.MailError as error:
                    return self.reply(400 if error.kind=='configuracion' else 502,{'error':str(error),'kind':error.kind})
                finally:
                    if client is not None:mail_pro.close_imap(client)
            if path == '/api/assistance':
                # Estado del Centro de Atenciones para el inicio: contadores sin solapes y atenciones que requieren respuesta. Solo administración.
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                return self.reply(200,live_support.summary(c))
            archived=re.fullmatch(r'/(?:api/sent-mail|correo)/([0-9]{1,12})',path)
            if archived:
                # Copia exacta de un correo enviado por el sistema. Solo personal con sesión; el contenido archivado no se puede modificar.
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                row=c.execute("SELECT m.*,COALESCE(o.code,'') order_code FROM mail_archive m LEFT JOIN orders o ON o.id=m.order_id WHERE m.id=?",(int(archived[1]),)).fetchone()
                if not row:return self.reply(404,{'error':'Correo no disponible.'})
                import mailing
                if path.startswith('/correo/'):
                    # Página aparte con su propia política: admite los estilos en línea del correo y ningún guion ni recurso externo.
                    self.content_policy="default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
                    return self.reply(200,re.sub(r'cid:[^"\'\s>]+','/static/logo-firma.png',re.sub(r'cid:[^"\'\s>]*firma-grafica[^"\'\s>]*','/api/mail/signature-image',row['body_html'])) or '<pre>'+html.escape(row['body_text'])+'</pre>','text/html; charset=utf-8')
                return self.reply(200,{'mail':{'id':row['id'],'kind_label':mailing.LABELS.get(row['kind'],'Notificación'),'recipient':row['recipient'],'subject':row['subject'],'text':row['body_text'],'attachments':row['attachments'],'status':row['status'],'status_label':mailing.STATUS[row['status']],
                    'adi':row['adi'],'detail':row['detail'],'created_at':row['created_at'],'sent_at':row['sent_at'],'order_code':row['order_code'],'view_url':'/correo/%d'%row['id'] if row['body_html'] else ''}})
            client_licenses=re.fullmatch(r'/api/clients/([0-9]{1,9})/licenses',path)
            if client_licenses:
                # «Mis licencias» de la ficha del cliente: el personal ve sus licencias (sin credenciales); las acciones son de administración.
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                cid=int(client_licenses[1]);now=reception_now()
                import license_control
                self.hide_costs=not license_control.reveal_costs(c,user,parse_qs(urlsplit(self.path).query).get('costos',[''])[0]=='1',audit)
                rows=licenses.units(c,now,client_id=cid)
                for row in rows:row['renewal_history']=licenses.renewals(c,row['id'])
                import license_mail
                payload={'rows':rows,'states':licenses.STATES,'can_manage':user['role']=='administrador','notices_off':license_mail.opted_out(c,cid)}
                return self.reply(200,license_control.strip_costs(payload) if self.hide_costs else payload)
            if path.startswith('/api/licenses'):
                # Licencias Pro: solo administración. Las credenciales nunca salen en estas consultas.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración accede a Licencias Pro.'})
                query=parse_qs(urlsplit(self.path).query);now=reception_now();arg=lambda key:query.get(key,[''])[0]
                # 1.5.291 · El costo de compra (y el margen) solo viaja si un usuario autorizado lo pide con «Mostrar costo»; la consulta queda auditada.
                import license_control
                self.hide_costs=not license_control.reveal_costs(c,user,arg('costos')=='1',audit)
                # Todas las respuestas de este bloque salen por aquí: sin costos ni márgenes salvo que se hayan autorizado (independiente del adaptador).
                send=lambda status,body,*rest,**extra:self.reply(status,license_control.strip_costs(body) if self.hide_costs and isinstance(body,dict) else body,*rest,**extra)
                try:
                    if path=='/api/licenses':
                        return send(200,{'indicators':license_control.indicators(c,now),'costs_visible':not self.hide_costs,'can_view_costs':license_control.costs_allowed(user),'products':licenses.products(c,now),'dashboard':licenses.dashboard(c,now),'expiring':licenses.expiring(c,now,30),'kinds':licenses.KINDS,'lines':licenses.LINES,'models':licenses.MODELS,
                                               'durations':licenses.DURATIONS,'validity':licenses.VALIDITY,'statuses':licenses.STATUSES,'states':licenses.STATES,'fields':licenses.FIELDS,'field_labels':licenses.FIELD_LABELS,
                                               'secret_labels':licenses.SECRET_LABELS,'max_bulk':licenses.MAX_BULK,'activation':licenses.ACTIVATION,'activation_fields':licenses.ACTIVATION_FIELDS,'activation_required':licenses.ACTIVATION_REQUIRED,
                                               'file_types':sorted(licenses.FILE_TYPES),'file_limit':licenses.FILE_LIMIT,'duplicate_reason_min':licenses.DUPLICATE_REASON_MIN,
                                               # Logotipos locales con procedencia documentada (static/brands/README.md): solo de respaldo si el producto no tiene el suyo.
                                               'brand_logos':{f.stem:f.name for f in sorted((ROOT/'static'/'brands').glob('*')) if f.suffix in ('.svg','.png') and re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',f.stem)},'contact':licenses.CONTACT,'link_hours':licenses.LINK_HOURS,'display':licenses.display_settings(c)})
                    if path=='/api/licenses/whatsapp':
                        import license_whatsapp
                        sale,unit=arg('venta'),arg('licencia')
                        if sale.isdigit() and c.execute('SELECT 1 FROM license_sales WHERE id=?',(int(sale),)).fetchone():return send(200,license_whatsapp.options(c,license_whatsapp.SALE,int(sale),now))
                        if unit.isdigit() and c.execute('SELECT 1 FROM license_units WHERE id=? AND client_id IS NOT NULL',(int(unit),)).fetchone():return send(200,license_whatsapp.options(c,license_whatsapp.UNIT,int(unit),now))
                        return self.reply(404,{'error':'Venta o licencia no disponible.'})
                    if path=='/api/licenses/renewal-center':
                        import license_intelligence
                        return send(200,license_intelligence.renewal_center(c,now))
                    if path=='/api/licenses/intelligence':
                        # License Management Pro 5.0 · ADI License Intelligence: resumen ejecutivo de solo lectura con datos reales.
                        import license_intelligence
                        return send(200,license_intelligence.summary(c,now))
                    if path=='/api/licenses/units':
                        # 1.5.291 · Etapa del ciclo de vida, tres estados y filtros por etapa, proveedor, tipo y modalidad. (Se conserva por compatibilidad;
                        # la interfaz usa POST /api/licenses/units/search para no poner el texto buscado, que puede ser una clave, en la URL.)
                        return send(200,license_control.search_units(c,now,{k:arg(k) for k in ('product','client','status','q','state','from','to','field','etapa','proveedor','tipo','modalidad','fabricante')}))
                    stock_route=re.fullmatch(r'/api/licenses/products/([0-9]{1,9})/stock',path)
                    if stock_route:return send(200,licenses.stock_detail(c,int(stock_route[1]),now))
                    if path=='/api/licenses/units/export.csv':
                        # Exportación ordinaria: los mismos filtros (o la selección) y nunca claves, seriales, usuarios ni contraseñas.
                        product=arg('product');rows=licenses.units(c,now,int(product) if product.isdigit() else None,arg('status'),arg('q')[:120],arg('state'),arg('from')[:10],arg('to')[:10],None,arg('field'))
                        rows=license_control.filter_units(license_control.enrich(c,rows,now),{k:arg(k)[:60] for k in ('etapa','proveedor','tipo','modalidad','fabricante')})
                        chosen={int(x) for x in arg('ids').split(',') if x.isdigit()}
                        if chosen:rows=[r for r in rows if r['id'] in chosen]
                        audit(c,user['id'],'licenses_exported');c.commit()
                        return send(200,licenses.export_csv(rows),'text/csv; charset=utf-8',filename='licencias-ordenes-pro.csv')
                    if path=='/api/licenses/deliveries':return send(200,licenses.deliveries(c,now))
                    # 1.5.290 · Licencias Pro Premium 4.0: renovaciones (seguimiento comercial), expediente y reportes. Sin credenciales.
                    import license_control
                    if path=='/api/licenses/renewals':return send(200,license_control.pipeline(c,now))
                    dossier_route=re.fullmatch(r'/api/licenses/units/([0-9]{1,9})/dossier',path)
                    if dossier_route:return send(200,license_control.dossier(c,int(dossier_route[1]),now))
                    report_route=re.fullmatch(r'/api/licenses/reports/([a-z]{1,20})(\.csv)?',path)
                    if report_route:
                        found=license_control.report(c,now,report_route[1],dict({k:arg(k)[:20] for k in ('from','to','product')},**{k:arg(k)[:60] for k in ('cliente','producto','proveedor','estado')},costs_visible=not self.hide_costs))
                        if report_route[2]:
                            audit(c,user['id'],'license_report_exported');c.commit()
                            return send(200,license_control.report_csv(found).encode('utf-8'),'text/csv; charset=utf-8',filename='licencias-'+report_route[1]+'.csv')
                        return send(200,dict(found,reports=license_control.REPORTS))
                    if path=='/api/licenses/duplicates':
                        # Informe de solo lectura: no modifica ningún registro ni incluye credenciales; la consulta queda en la auditoría.
                        report=licenses.duplicate_review(c,now);audit(c,user['id'],'license_duplicate_review');c.commit();return send(200,report)
                    if path=='/api/licenses/order-info':
                        info=licenses.order_info(c,arg('code')[:40]);return send(200,info) if info else self.reply(404,{'error':'No existe una orden con ese número.'})
                    if path=='/api/licenses/history':
                        unit=arg('unit');product=arg('product');return send(200,{'rows':licenses.history(c,300,int(unit) if unit.isdigit() else None,int(product) if product.isdigit() else None),'renewals':licenses.renewals(c,int(unit)) if unit.isdigit() else []})
                    if path=='/api/licenses/notices':
                        import license_mail
                        return send(200,{'settings':license_mail.settings(c),'rows':license_mail.history(c),'mail_ready':mail_pro.configured(),'stages':license_mail.STAGES,
                                               'optout':[dict(r) for r in c.execute('SELECT o.client_id,cl.name,o.created_at FROM license_notice_optout o JOIN clients cl ON cl.id=o.client_id ORDER BY cl.name')]})
                    receipt_route=re.fullmatch(r'/api/licenses/batches/([0-9]{1,9})/receipt',path)
                    if receipt_route:
                        found=c.execute('SELECT name,mime,data FROM license_receipts WHERE batch_id=?',(int(receipt_route[1]),)).fetchone()
                        if not found:return send(404,{'error':'Sin comprobante.'})
                        audit(c,user['id'],'license_receipt_viewed',int(receipt_route[1]))
                        return send(200,bytes(found['data']),found['mime'],filename=found['name'])
                    events_route=re.fullmatch(r'/api/licenses/deliveries/([0-9]{1,9})/events',path)
                    if events_route:return send(200,{'rows':licenses.delivery_events(c,int(events_route[1]))})
                    card_route=re.fullmatch(r'/api/licenses/deliveries/([0-9]{1,9})/card(\.pdf)?',path)
                    if card_route:
                        found=licenses.card(c,int(card_route[1]),private=False,now=now)
                        if card_route[2]:
                            # PDF público: nunca lleva credenciales (card() sin private no las incluye).
                            import license_card_pdf
                            return send(200,license_card_pdf.render(found),'application/pdf',filename='TARJETA-LICENCIAS-'+re.sub(r'[^A-Za-z0-9-]+','-',found['client'] or 'CLIENTE')[:40]+'.pdf')
                        return send(200,found)
                    if path=='/api/licenses/sales':
                        return send(200,{'rows':license_sales.sales(c,arg('q')[:120],arg('payment'),arg('delivery')),'methods':license_sales.METHODS,'payment_labels':license_sales.PAYMENT,'delivery_labels':license_sales.DELIVERY})
                    sale_route=re.fullmatch(r'/api/licenses/sales/([0-9]{1,9})',path)
                    if sale_route:return send(200,license_sales.detail(c,int(sale_route[1]),now))
                    payment_receipt=re.fullmatch(r'/api/licenses/payments/([0-9]{1,9})/receipt',path)
                    if payment_receipt:
                        found=license_sales.receipt_file(c,int(payment_receipt[1]))
                        if not found:return send(404,{'error':'Sin comprobante.'})
                        audit(c,user['id'],'license_payment_receipt_viewed',int(payment_receipt[1]))
                        return send(200,bytes(found['data']),found['mime'],filename=found['name'])
                except licenses.LicenseError as error:return self.reply(error.status,dict(error.extra,error=str(error),fields=error.fields))
                return self.reply(404,{'error':'No encontrado.'})
            if path == '/api/catalog':
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                query=parse_qs(urlsplit(self.path).query)
                category=query.get('category',[''])[0]
                logos={f.stem:f.name for f in sorted((ROOT/'static'/'brands').glob('*')) if f.suffix in ('.svg','.png') and re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',f.stem)}
                names={name.lower() for name,*_ in quotes.INITIAL}|{name.lower() for name,*_ in quotes.ADDITIONS};present={r['name'].lower() for r in c.execute('SELECT name FROM catalog_items')}
                catalog_rows=quotes.catalog(c,query.get('q',[''])[0][:80],query.get('all',[''])[0]!='1',category if category in quotes.CATEGORIES else '')
                if query.get('all',[''])[0]=='1':
                    # 1.5.268: archivado (fuera del catálogo operativo) y referencias que impiden eliminarlo, para filtrar y avisar en la lista.
                    import catalog_cleanup
                    gone,refs=catalog_cleanup.archived_ids(c),catalog_cleanup.reference_counts(c)
                    here={r[0] for r in c.execute("SELECT id FROM catalog_items WHERE COALESCE(archived_at,'')!=''")}
                    for row in catalog_rows:row['archived']=row['id'] in gone;row['archived_here']=row['id'] in here;row['refs']=refs.get(row['id'],0)
                    try:
                        import catalog_smart as catalog_smart_
                        if catalog_smart_.installed(c):
                            profiles={r['item_id']:r for r in c.execute('SELECT item_id,type_code,subcategory_id,model,mode,protected FROM catalog_profiles')}
                            for row in catalog_rows:
                                p_=profiles.get(row['id']);row['type']=(p_['type_code'] if p_ and p_['type_code'] else catalog_smart_.BASE_TO_TYPE.get(row['category'],'producto'));row['subcategory_id']=p_['subcategory_id'] if p_ else None;row['model']=p_['model'] if p_ else '';row['mode']=p_['mode'] if p_ else 'permanente'
                    except Exception as error:print('catalog profiles',type(error).__name__,flush=True)
                    catalog_rows=[r for r in catalog_rows if not r['archived'] or user['role']=='administrador']
                else:
                    import catalog_cleanup
                    gone=catalog_cleanup.archived_ids(c);catalog_rows=[r for r in catalog_rows if r['id'] not in gone]
                return self.reply(200,{'rows':catalog_rows,'categories':quotes.CATEGORIES,'price_modes':quotes.PRICE_MODES,
                    'tax_rate_bp':quotes.tax_rate(c),'link_days':quotes.link_days(c),'can_edit':user['role']=='administrador','brand_logos':logos,'initial_missing':len(names-present),'icons':quotes.catalog_icons.catalog(),
                    'priorities':{key:{'label':label,'color':color} for key,(label,color,_) in quotes.PRIORITIES.items()},'license_stock':licenses.stock(c,reception_now())})
            if path in ('/api/catalog/taxonomy','/api/catalog/smart','/api/catalog/smart/report','/api/catalog/duplicates'):
                import catalog_smart as catalog_smart_
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                now_cat=reception_now();query_cat=parse_qs(urlsplit(self.path).query)
                if path=='/api/catalog/taxonomy':
                    out=catalog_smart_.taxonomy(c,now_cat,query_cat.get('all',[''])[0]=='1' and user['role']=='administrador');c.commit();return self.reply(200,out)
                if path=='/api/catalog/duplicates':
                    return self.reply(200,{'rows':catalog_smart_.duplicates(c,query_cat.get('name',[''])[0][:120],query_cat.get('brand',[''])[0][:80])})
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración consulta Smart Catalog Cleanup.'})
                if not catalog_smart_.installed(c):return self.reply(200,{'installed':False})
                if path=='/api/catalog/smart/report':return self.reply(200,{'rows':catalog_smart_.report(c,now_cat),'settings':catalog_smart_.settings(c),'server_time':now_cat.isoformat(timespec='seconds')})
                catalog_smart_.ensure_types(c,now_cat);c.commit();return self.reply(200,catalog_smart_.overview(c,now_cat))
            catalog_gallery_get=re.fullmatch(r'/api/catalog/([0-9]{1,9})/gallery(?:/([0-9]{1,9}))?',path)
            if catalog_gallery_get:
                import catalog_smart as catalog_smart_
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                if catalog_gallery_get[2]:
                    found=catalog_smart_.gallery_photo(c,int(catalog_gallery_get[1]),int(catalog_gallery_get[2]))
                    return self.reply(200,found[1],found[0]) if found else self.reply(404,{'error':'Imagen no disponible.'})
                return self.reply(200,{'gallery':catalog_smart_.gallery(c,int(catalog_gallery_get[1]))})
            if path=='/api/catalog/removals':
                if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                return self.reply(200,{'rows':__import__('catalog_cleanup').history(c)})
            catalog_extra=re.fullmatch(r'/api/catalog/([0-9]{1,9})/(image|history)',path)
            if catalog_extra:
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                if catalog_extra[2]=='history':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración consulta el historial de precios.'})
                    return self.reply(200,{'rows':quotes.price_history(c,int(catalog_extra[1]))})
                picture=c.execute('SELECT mime,data FROM catalog_images WHERE item_id=?',(int(catalog_extra[1]),)).fetchone()
                if not picture:return self.reply(404,{'error':'Sin imagen.'})
                # Con la versión en la dirección (?v=fecha de la imagen) el navegador la guarda en su caché privada: al reemplazar la
                # imagen cambia la dirección, así que nunca se muestra una anterior. Sin versión, como siempre: sin caché.
                if re.fullmatch(r'[0-9T:+.-]{10,40}',parse_qs(urlsplit(self.path).query).get('v',[''])[0]):self.cache_policy='private, max-age=2592000, immutable'
                return self.reply(200,bytes(picture['data']),picture['mime'])
            quote_identity=re.fullmatch(r'/api/quotes/([0-9]+)/identity',path)
            if quote_identity:
                # Documento de identidad adjuntado por el cliente: solo administración, y cada consulta queda auditada.
                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede consultar este documento.'})
                paper=c.execute('SELECT d.mime,d.data,q.code,q.order_id FROM quote_documents d JOIN quotes q ON q.id=d.quote_id WHERE d.quote_id=?',(int(quote_identity[1]),)).fetchone()
                if not paper:return self.reply(404,{'error':'Este presupuesto no tiene documento adjunto.'})
                audit(c,user['id'],'quote_identity_viewed',paper['order_id']);c.commit()
                return self.reply(200,bytes(paper['data']),paper['mime'],filename=paper['code']+'-IDENTIDAD.'+{'image/png':'png','image/jpeg':'jpg','image/webp':'webp','application/pdf':'pdf'}[paper['mime']])
            if path=='/api/coverage/reasons':
                # 1.5.301 · Catálogo de motivos de cobertura: el personal ve los activos; administración, todos (para configurarlos).
                import part_coverage
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                return self.reply(200,{'reasons':part_coverage.reasons(c,user['role']=='administrador'),'ready':part_coverage.universal(c)})
            coverage_get=re.fullmatch(r'/api/quotes/([0-9]+)/coverage|/api/coverage/([0-9]+)(/pdf|/ticket|/file)?|/api/coverage/(dashboard)(\.csv)?',path)
            if coverage_get:
                # 1.5.296 · Cobertura PC-DOCTOR: el técnico solo recibe estados; costos, proveedor, pagos y margen son de administración.
                import part_coverage
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                try:
                    if coverage_get[1]:return self.reply(200,part_coverage.for_quote(c,user,int(coverage_get[1])))
                    if coverage_get[4]:
                        board=part_coverage.dashboard(c,user,{k:v[0] for k,v in parse_qs(urlsplit(self.path).query).items()},reception_now())
                        if coverage_get[5]:
                            audit(c,user['id'],'coverage_exported');c.commit()
                            return self.reply(200,part_coverage.dashboard_csv(board),'text/csv; charset=utf-8',filename='coberturas-pc-doctor-'+reception_now().strftime('%Y%m%d')+'.csv')
                        return self.reply(200,board)
                    if coverage_get[3]=='/file':   # 1.5.305 · comprobante de un gasto interno (administración o quien lo registró)
                        name,mime,raw=part_coverage.file_for(c,user,int(coverage_get[2]))
                        return self.reply(200,raw,mime,filename=name)
                    if coverage_get[3]:
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración consulta la liquidación interna.'})
                        import coverage_report
                        pdf=coverage_report.render(c,user,int(coverage_get[2]),coverage_get[3]=='/ticket',reception_now())
                        audit(c,user['id'],'coverage_report_viewed',int(coverage_get[2]));c.commit()
                        return self.reply(200,pdf,'application/pdf',filename='COBERTURA-%s-INTERNA%s.pdf'%(coverage_get[2],'-80MM' if coverage_get[3]=='/ticket' else ''))
                    return self.reply(200,{'coverage':part_coverage.detail(c,user,int(coverage_get[2]))})
                except part_coverage.CoverageError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
            quote_get=re.fullmatch(r'/api/(?:orders/([0-9]+)/quote|quotes/([0-9]+)(/pdf)?)',path)
            if quote_get:
                if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                try:
                    if quote_get[1]:
                        quotes.order_code(c,int(quote_get[1]));return self.reply(200,dict(quotes.for_order(c,int(quote_get[1])),summary=quotes.summary(c,int(quote_get[1]),reception_now()),can_manage=user['role']=='administrador'))
                    found=quotes.get(c,int(quote_get[2]))
                    if quote_get[3]:
                        import quote_pdf
                        token=parse_qs(urlsplit(self.path).query).get('t',[''])[0];live=quotes.active_link(c,found,token,reception_now())
                        return self.reply(200,quote_pdf.render(quotes.with_pdf_photos(c,quotes.detail(c,found)),order_document(c,found['order_id']),dict(live,url=smart_links.quote_url(token,c.execute('SELECT code FROM orders WHERE id=?',(found['order_id'],)).fetchone()[0])) if live else None),'application/pdf',filename=found['code']+'-PRESUPUESTO.pdf')
                    return self.reply(200,{'quote':quotes.detail(c,found)})
                except quotes.QuoteError as error:return self.reply(error.status,{'error':str(error)})
            if path == '/api/tracking':
                # Seguimiento de Órdenes: una tarjeta por orden con su último movimiento; solo lectura, para cualquier usuario con sesión.
                import tracking_board
                try:board=tracking_board.build(c,tracking_board.parse(parse_qs(urlsplit(self.path).query)))
                except tracking_board.TrackingError as error:return self.reply(400,{'error':str(error)})
                # Historial Inteligente 6.0: movimientos pendientes de leer de cada fila para este usuario (None sin la migración 154).
                import history_reads
                unread=history_reads.counts(c,user['id'],[row['id'] for row in board['rows']])
                for row in board['rows']:row['unread']=None if unread is None else unread.get(row['id'],0)
                return self.reply(200,dict(board,history_reads=unread is not None,server_time=reception_now().isoformat(timespec='seconds')))
            tracking_history=re.fullmatch(r'/api/tracking/([0-9]+)(/history\.pdf)?',path)
            if tracking_history:
                import tracking_board,history_reads
                oid=int(tracking_history[1])
                order_row=c.execute("SELECT o.id,COALESCE(o.code,'OP-'||printf('%05d',o.id)) code,cl.name client FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.id=?",(oid,)).fetchone()
                if not order_row:return self.reply(404,{'error':'Orden no disponible.'})
                rows=tracking_board.history(c,oid)
                if tracking_history[2]:
                    # Impresión / PDF del historial completo: administración y técnicos (los mismos permisos que el presupuesto y el ticket).
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    import history_report
                    now=reception_now();audit(c,user['id'],'order_history_pdf',oid)
                    return self.reply(200,history_report.pdf(dict(order_row),rows,now,user['name']),'application/pdf',filename='historial-'+order_row['code']+'.pdf')
                return self.reply(200,{'rows':rows,'reads':history_reads.state(c,user['id'],oid),'order':{'code':order_row['code'],'client':order_row['client']},'can_print':user['role'] in ('administrador','tecnico')})
            if path in ('/api/dashboard','/api/activity','/api/maintenance'):
                now=reception_now();today=now.date().isoformat()
                if path=='/api/maintenance':
                    import maintenance_reminders
                    return self.reply(200,{'rows':maintenance.rows(c),'today':today,'profiles':{k:v[0] for k,v in maintenance.PROFILES.items()},'reminders':maintenance_reminders.status(c,now.date())})
                if path=='/api/dashboard':maintenance_reminders_tick(c,now);stay_reminders_tick(c,now);extension_reminders_tick(c,now)
                activity_query=parse_qs(urlsplit(self.path).query) if path=='/api/activity' else {}
                # Historial de una sola orden: la misma fuente que el seguimiento del inicio.
                if activity_query.get('order',[''])[0]:
                    if not activity_query['order'][0].isdigit():return self.reply(400,{'error':'Orden inválida.'})
                    return self.reply(200,{'rows':order_workspace.history(c,int(activity_query['order'][0]))})
                activity=order_workspace.history(c,limit=12 if path!='/api/activity' or activity_query.get('recent',[''])[0]=='1' else 300)
                if path=='/api/activity':return self.reply(200,{'rows':activity})
                counts={r['code']:r['total'] for r in c.execute('SELECT s.code,COUNT(o.id) total FROM statuses s LEFT JOIN orders o ON o.status=s.code GROUP BY s.code')}
                # 1.5.262: entregas vencidas por estado, solo con una fecha estimada registrada (nunca se supone un retraso sin fecha).
                overdue_by_status={r[0]:r[1] for r in c.execute("SELECT status,COUNT(*) FROM orders WHERE estimated_delivery!='' AND estimated_delivery<? AND status NOT IN ('entregado','espera_entrega') GROUP BY status",(today,))}
                source='orders o JOIN devices d ON d.id=o.device_id JOIN clients c ON c.id=d.client_id JOIN statuses s ON s.code=o.status'
                columns='o.id,o.code,o.status status_code,s.label status,o.updated_at,o.estimated_delivery,c.name client,c.phone,d.brand,d.model'
                # Centro de Operaciones 6.0: entregas vencidas para la barra de alertas (misma regla que overdue_by_status; solo lectura).
                overdue_orders=[dict(r) for r in c.execute("SELECT o.id,o.code,o.estimated_delivery,c.name client,s.label status FROM "+source+" WHERE o.estimated_delivery!='' AND o.estimated_delivery<? AND o.status NOT IN ('entregado','espera_entrega') ORDER BY o.estimated_delivery,o.id LIMIT 50",(today,))]
                attention=[dict(r) for r in c.execute("SELECT "+columns+" FROM "+source+" WHERE o.status IN ('esperando_cliente','presupuesto','esperando_repuesto','espera_entrega','listo','revision_recurrente') OR (o.estimated_delivery!='' AND o.estimated_delivery<? AND o.status!='entregado') ORDER BY CASE o.status WHEN 'esperando_cliente' THEN 1 WHEN 'presupuesto' THEN 2 WHEN 'espera_entrega' THEN 3 WHEN 'listo' THEN 4 ELSE 5 END,o.estimated_delivery,o.id LIMIT 8",(today,))]
                deliveries=[dict(r) for r in c.execute("SELECT "+columns+" FROM "+source+" WHERE o.status!='entregado' AND (o.estimated_delivery>=? OR o.status IN ('listo','espera_entrega')) ORDER BY CASE WHEN o.estimated_delivery='' THEN 1 ELSE 0 END,o.estimated_delivery,o.id LIMIT 5",(today,))]
                scheduled=[r for r in maintenance.rows(c) if r['state'] in ('scheduled','appointment')][:5]
                today_start=appointments.stamp(appointments.datetime.combine(now.date(),appointments.time.min,appointments.TZ));tomorrow=appointments.stamp(appointments.datetime.combine(now.date()+appointments.timedelta(days=1),appointments.time.min,appointments.TZ))
                today_appointments=appointments.admin_rows(c,today_start,tomorrow) if user['role'] in ('administrador','tecnico') else []
                pending_chats=c.execute("SELECT count(*) FROM adi_conversations WHERE mode='human'").fetchone()[0] if user['role']=='administrador' else 0
                assistance=None
                if user['role']=='administrador':
                    assistance=live_support.summary(c)
                return self.reply(200,{'counts':counts,'overdue_by_status':overdue_by_status,'overdue_orders':overdue_orders,'attention':attention,'activity':activity,'maintenance':scheduled,'deliveries':deliveries,'today':today,'appointments':today_appointments,'pending_chats':pending_chats,'assistance':assistance,'upcoming_appointments':c.execute("SELECT COUNT(*) FROM appointments WHERE deleted_at IS NULL AND status IN ('solicitada','confirmada','reprogramada') AND starts_at>=?",(appointments.stamp(now),)).fetchone()[0] if user['role'] in ('administrador','tecnico') else 0,'pending_accounts':c.execute("SELECT COUNT(*) FROM users WHERE approval='pending'").fetchone()[0] if user['role']=='administrador' else 0,'pending_appointments':c.execute("SELECT COUNT(*) FROM appointments WHERE deleted_at IS NULL AND status='solicitada' AND starts_at>=?",(appointments.stamp(now),)).fetchone()[0] if user['role'] in ('administrador','tecnico') else 0})
            search_route=path=='/api/search'
            if search_route:
                term=parse_qs(urlsplit(self.path).query).get('q',[''])[0].strip()[:150]
                if len(term)<2:return self.reply(200,{'rows':[]})
                # Vista rápida del buscador: hasta 8 órdenes (el código exacto primero), sin distinguir tildes y tolerando errores de escritura.
                return self.reply(200,order_search.find(c,term))
            maintenance_pdf=re.fullmatch(r'/api/maintenance/([0-9]+)/(card|thermal)\.pdf',path)
            if maintenance_pdf:
                row=next((r for r in maintenance.rows(c) if r['id']==int(maintenance_pdf[1])),None)
                if not row:return self.reply(404,{'error':'Mantenimiento no disponible.'})
                try:return self.reply(200,maintenance.card(row,maintenance_pdf[2]=='thermal'),'application/pdf')
                except ValueError as error:return self.reply(400,{'error':str(error)})
        return self.reply(404, {'error':'Recurso no disponible.'})

    def do_POST(self):
        self.quote_alias()
        self.smart_link_service = ''
        self.smart_link_location = ''
        self.hide_costs=False
        if urlsplit(self.path).path=='/api/public/whatsapp/webhook':
            # Avisos de entrega y lectura de WhatsApp Business: solo cuentan con la firma de Meta (X-Hub-Signature-256).
            # 1.5.275: también actualiza la cola de avisos y registra las bajas («BAJA», «STOP») que escribe el cliente.
            import whatsapp_business
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            if length<=0 or length>200000:return self.reply(400,{'error':'Solicitud inválida.'})
            raw=self.rfile.read(length)
            signature=self.headers.get('X-Hub-Signature-256','')
            with connect() as c:
                changed=whatsapp_business.webhook(c,raw,signature,reception_now());c.commit()
            if changed<0:return self.reply(403,{'error':'No autorizado.'})
            # ADI procesa solo mensajes entrantes, con la firma validada y el interruptor de servidor activo.
            import whatsapp_adi
            if whatsapp_adi.enabled():
                try:
                    with connect() as c:
                        whatsapp_adi.handle(c,raw,signature,reception_now());c.commit()
                except Exception as error:
                    # No guardar el contenido del cliente ni provocar reintentos duplicados de Meta.
                    print('whatsapp-adi-webhook',type(error).__name__,flush=True)
            return self.reply(200,{'ok':True})
        optout_post=re.fullmatch(r'/baja/([A-Za-z0-9_-]{16,64})',urlsplit(self.path).path)
        if optout_post:
            import campaigns
            self.content_policy="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
            with connect() as c:
                if limited(c,'optout:'+digest(optout_post[1]),20,900):return self.reply(429,campaigns.page(None,error='Demasiados intentos. Intenta más tarde.'),'text/html; charset=utf-8')
                found=campaigns.unsubscribe_lookup(c,optout_post[1])
                if not found:return self.reply(404,campaigns.page(None),'text/html; charset=utf-8')
                campaigns.unsubscribe(c,optout_post[1],reception_now());audit(c,None,'mail_optout')
                return self.reply(200,campaigns.page(found,done=True),'text/html; charset=utf-8')
        maintenance_post=re.fullmatch(r'/mantenimiento/([A-Za-z0-9_-]{40,60})',urlsplit(self.path).path)
        if maintenance_post:
            import maintenance_reminders
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            if length<=0 or length>4000:return self.reply(400,{'error':'Solicitud inválida.'})
            form={key:values[0] for key,values in parse_qs(self.rfile.read(length).decode('utf-8','replace'),keep_blank_values=True).items()}
            with connect() as c:
                if limited(c,'maint-post:'+digest(maintenance_post[1]),20,900):return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                found=maintenance_reminders.lookup(c,maintenance_post[1])
                if not found:return self.reply(404,maintenance_reminders.missing_page(),'text/html; charset=utf-8')
                notice=maintenance_reminders.respond(c,found,form.get('action',''),form.get('note',''),reception_now())
                if notice is None:return self.reply(400,maintenance_reminders.page(found,maintenance_post[1],error='Elija una de las opciones.'),'text/html; charset=utf-8')
                return self.reply(200,maintenance_reminders.page(found,maintenance_post[1],notice=notice),'text/html; charset=utf-8')
        license_post=re.fullmatch(r'/licencias/([A-Za-z0-9_-]{30,80})',urlsplit(self.path).path)
        if license_post:
            import license_pages
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            if length<=0 or length>2000:return self.reply(400,{'error':'Solicitud inválida.'})
            form={key:values[0] for key,values in parse_qs(self.rfile.read(length).decode('utf-8','replace'),keep_blank_values=True).items()}
            token=license_post[1];html_type='text/html; charset=utf-8'
            with connect() as c:
                c.execute('BEGIN IMMEDIATE')
                if limited(c,'license-post:'+digest(token),20,900) or limited(c,'license-ip:'+digest(self.client_address[0]),60,300):
                    c.commit();return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                now=reception_now();delivery=licenses.lookup(c,token,now)
                if not delivery:
                    c.commit();return self.reply(404,license_pages.missing_page(),html_type)
                if form.get('step')=='verify':
                    forwarded=(self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
                    card=licenses.verify_code(c,delivery,form.get('code',''),now,(forwarded or self.client_address[0]))
                    c.commit()
                    if not card:return self.reply(400,license_pages.code_page(token,licenses.CODE_MINUTES,'El código no es válido o venció. Solicite uno nuevo si lo necesita.'),html_type)
                    return self.reply(200,public_identity.confirm(license_pages.card_page(token,card)),html_type)
                identification=str(form.get('identification',''))[:20]
                if not identification.strip():
                    client=c.execute('SELECT identification,document_type FROM clients WHERE id=?',(delivery['client_id'],)).fetchone()
                    kind=public_identity.kind(client['identification'],client['document_type']) if client else ''
                    c.commit();return self.reply(400,license_pages.identify_page(token,'Escriba su número de identificación.',kind),html_type)
                pending=licenses.request_code(c,delivery,identification,now)
                c.commit()
                if pending:
                    try:
                        if mail_pro.configured():send_verification_code(pending[0],pending[1],licenses.CODE_MINUTES,'en la página de entrega de licencias de PC-DOCTOR S.A.','Entrega de licencias digitales')
                    except mail_pro.MailError as error:print('license-code',error.kind,flush=True)
                # La misma respuesta coincida o no la identificación: no revela datos del titular.
                return self.reply(200,license_pages.code_page(token,licenses.CODE_MINUTES),html_type)
        proforma_post=re.fullmatch(r'/proforma/([A-Za-z0-9_-]{30,80})',urlsplit(self.path).path)
        if proforma_post:
            import proformas
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            if length<=0 or length>200000:return self.reply(400,{'error':'Solicitud inválida.'})
            form={key:values[0] for key,values in parse_qs(self.rfile.read(length).decode('utf-8','replace'),keep_blank_values=True).items()}
            token=proforma_post[1]
            with connect() as c:
                c.execute('BEGIN IMMEDIATE')
                if limited(c,'proforma-post:'+digest(token),30,900) or limited(c,'proforma-ip:'+digest(self.client_address[0]),60,300):
                    c.commit();return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                now=reception_now();row,link=proformas.lookup(c,token,now)
                if not row:
                    c.commit();return self.reply(404,proformas.missing_page(),'text/html; charset=utf-8')
                if link['usable'] and not proformas.identity_installed(c):
                    c.commit();return self.reply(503,proformas.identity_unavailable(),'text/html; charset=utf-8')
                forwarded=(self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
                page,decision=proformas.handle(c,token,row,link,form,now,{'ip':(forwarded or self.client_address[0])[:60],'agent':(self.headers.get('User-Agent') or '')[:160]})
                if decision:audit(c,None,'proforma_client_'+decision,row['id'])
                c.commit()
            return self.reply(200,page,'text/html; charset=utf-8')
        pay_post=re.fullmatch(r'/presupuesto/([A-Za-z0-9_-]{30,80})/pago',urlsplit(self.path).path)
        if pay_post:
            import payment_page,payment_delivery
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            kind=self.headers.get('Content-Type','') or '';multipart=kind.lower().startswith('multipart/form-data')
            if length<=0 or length>(payment_delivery.BODY_LIMIT if multipart else 4000):return self.reply(413 if multipart else 400,{'error':'El comprobante debe pesar hasta 3 MB.' if multipart else 'Solicitud inválida.'})
            token=pay_post[1]
            with connect() as c:
                if limited(c,'quote-pay:'+digest(token),20,900) or limited(c,'quote-ip:'+digest(self.client_address[0]),60,300):
                    c.commit();return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                c.commit();raw=self.rfile.read(length);upload=None
                try:
                    if multipart:form,upload=payment_delivery.parse_form(kind,raw)
                    else:form={key:values[0] for key,values in parse_qs(raw.decode('utf-8','replace'),keep_blank_values=True).items()}
                except payment_delivery.PaymentError as error:return self.reply(400,{'error':str(error)})
                c.execute('BEGIN IMMEDIATE')
                now=reception_now();quote,link=quotes.lookup(c,token,now)
                if not quote:
                    c.commit();return self.reply(404,quotes.missing_page(),'text/html; charset=utf-8')
                page,proof=payment_page.handle(c,token,quote,link,order_document(c,quote['order_id']),form,upload,now)
                if proof:
                    order_workspace.event(c,quote['order_id'],None,now,'payment','Comprobante de pago recibido del cliente para el presupuesto '+quote['code']+': pendiente de verificación.')
                    audit(c,None,'payment_proof_received',proof)
                c.commit()
            return self.reply(200,page,'text/html; charset=utf-8')
        quote_post_public=re.fullmatch(r'/presupuesto/([A-Za-z0-9_-]{30,80})',urlsplit(self.path).path)
        if quote_post_public:
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            if length<=0 or length>1400000:return self.reply(400,{'error':'Solicitud inválida.'})  # admite el documento de identidad adjunto (hasta 700 KB)
            form={key:values[0] for key,values in parse_qs(self.rfile.read(length).decode('utf-8','replace'),keep_blank_values=True).items()}
            token=quote_post_public[1]
            with connect() as c:
                c.execute('BEGIN IMMEDIATE')
                if limited(c,'quote-post:'+digest(token),30,900) or limited(c,'quote-ip:'+digest(self.client_address[0]),60,300):
                    c.commit();return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                now=reception_now();quote,link=quotes.lookup(c,token,now)
                if not quote:
                    c.commit();return self.reply(404,quotes.missing_page(),'text/html; charset=utf-8')
                document=order_document(c,quote['order_id'])
                forwarded=(self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
                page,status=quotes.handle(c,token,quote,link,document,form,now,{'ip':(forwarded or self.client_address[0])[:60],'agent':(self.headers.get('User-Agent') or '')[:160]})
                if status:
                    # La decisión queda en el historial de la orden. No cambia el estado de la orden ni inicia trabajos.
                    order_workspace.event(c,quote['order_id'],None,now,'follow_up','Presupuesto '+quote['code']+': '+{'aprobado':'aprobado por el cliente','parcial':'aprobado parcialmente por el cliente','rechazado':'rechazado por el cliente','modificacion':'el cliente solicitó una modificación'}[status]+'.')
                    audit(c,None,'quote_client_'+status,quote['order_id'])
                c.commit()
                if status:status_notify(c,quote['order_id'],now)
            return self.reply(200,page,'text/html; charset=utf-8')
        # Solicitud de cancelación de un repuesto desde el enlace de seguimiento: comprueba los últimos cuatro dígitos de la identificación
        # del cliente, con límite de intentos. Queda pendiente de revisión de administración: nunca anula el pedido por sí sola.
        portal_pay=re.fullmatch(r'/s/([A-Za-z0-9_-]{1,64})/cuenta/pago/([0-9]{1,9})',urlsplit(self.path).path)
        if portal_pay:
            import order_tracking,payment_page,payment_delivery
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            kind=self.headers.get('Content-Type','') or ''
            if length<=0 or length>payment_delivery.BODY_LIMIT or not kind.lower().startswith('multipart/form-data'):return self.reply(413 if length>payment_delivery.BODY_LIMIT else 400,{'error':'El comprobante debe pesar hasta 3 MB.'})
            with connect() as c:
                if limited(c,'quote-pay:'+digest(portal_pay[1]),20,900) or limited(c,'portal-ip:'+digest(self.client_address[0]),60,300):
                    c.commit();return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                c.commit();oid,_,_,denied=self.portal_session(c,portal_pay[1])
                if denied:return self.reply(*denied)
                raw=self.rfile.read(length)
                try:form,upload=payment_delivery.parse_form(kind,raw)
                except payment_delivery.PaymentError as error:return self.reply(400,{'error':str(error)})
                c.execute('BEGIN IMMEDIATE');now=reception_now()
                page,proof=payment_page.portal(c,portal_pay[1],oid,int(portal_pay[2]),order_document(c,oid),now,form,upload)
                if not page:
                    c.rollback();return self.reply(404,order_tracking.missing_page(),'text/html; charset=utf-8')
                if proof:
                    order_workspace.event(c,oid,None,now,'payment','Comprobante de pago recibido del cliente desde su seguimiento: pendiente de verificación.')
                    audit(c,None,'payment_proof_received',proof)
                c.commit()
            return self.reply(200,page,'text/html; charset=utf-8')
        if urlsplit(self.path).path in (smart_links.CLEAN_PATH,smart_links.CLEAN_PATH+'/'):return self.clean_tracking_post()
        portal_post=re.fullmatch(r'/s/([A-Za-z0-9_-]{1,64})/cuenta(/salir|/cancelar)?',urlsplit(self.path).path)
        if portal_post:
            # Portal seguro del cliente: verificación con los últimos 4 dígitos (intentos limitados) o cierre del acceso.
            import order_tracking,client_portal
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            if length<0 or length>2000:return self.reply(400,{'error':'Solicitud inválida.'})
            form={key:values[0] for key,values in parse_qs(self.rfile.read(length).decode('utf-8','replace') if length else '',keep_blank_values=True).items()}
            token=portal_post[1];path_cookie='/s/'+token+'/cuenta'
            with connect() as c:
                oid=order_tracking.lookup_id(c,token)
                if not oid:return self.reply(404,order_tracking.missing_page(),'text/html; charset=utf-8')
                cfg=client_portal.settings(c)
                if not cfg['enabled'] or not client_portal.installed(c):return self.reply(503,client_portal.unavailable_page(),'text/html; charset=utf-8')
                code=c.execute("SELECT COALESCE(code,'OP-'||printf('%05d',id)) FROM orders WHERE id=?",(oid,)).fetchone()[0]
                secure='; Secure' if self.secure_cookies() else ''
                if portal_post[2]=='/cancelar':
                    # Solicitud de cancelación del propio cliente: solo con su sesión verificada del portal (enlace + 4 dígitos).
                    import order_cancellations
                    jar=SimpleCookie()
                    try:jar.load(self.headers.get('Cookie',''))
                    except Exception:pass
                    now=reception_now()
                    expiry=client_portal.session_expiry(c,jar[client_portal.COOKIE].value if client_portal.COOKIE in jar else '',oid,token,now)
                    if not expiry:
                        return self.reply(403,client_portal.form_page(token,code,'Tu acceso venció. Confirma de nuevo los últimos cuatro dígitos.','error',document_kind=client_portal.document_kind(c,oid)),'text/html; charset=utf-8')
                    if limited(c,'portal-cancel:'+digest(token),3,3600):c.commit();return self.reply(429,client_portal.form_page(token,code,'Demasiadas solicitudes. Comunícate con PC-DOCTOR S.A.','error',document_kind=client_portal.document_kind(c,oid)),'text/html; charset=utf-8')
                    try:order_cancellations.request(c,oid,{'reason':form.get('reason',''),'detail':form.get('detail','')},None,now,'portal');audit(c,None,'portal_cancel_requested',oid);c.commit()
                    except order_cancellations.CancelError as error:
                        c.rollback();return self.reply(error.status,client_portal.account_page(token,client_portal.data(c,oid,now),cfg,expires_at=expiry).replace('<main class="portal">','<main class="portal"><p class="portal-notice" data-tone="error" role="alert">'+html.escape(str(error))+'</p>',1),'text/html; charset=utf-8')
                    return self.reply(200,client_portal.account_page(token,client_portal.data(c,oid,now),cfg,expires_at=expiry).replace('<main class="portal">','<main class="portal"><p class="portal-notice" role="status">Recibimos su solicitud de cancelación. PC-DOCTOR la revisará y se la confirmará.</p>',1),'text/html; charset=utf-8')
                if portal_post[2]:
                    jar=SimpleCookie()
                    try:jar.load(self.headers.get('Cookie',''))
                    except Exception:pass
                    client_portal.close_session(c,jar[client_portal.COOKIE].value if client_portal.COOKIE in jar else '');c.commit()
                    return self.reply(200,client_portal.form_page(token,code,'Cerraste el acceso. Para volver a consultar, confirma de nuevo tus datos.',document_kind=client_portal.document_kind(c,oid)),'text/html; charset=utf-8',
                                      cookie=self.clean_cookies(portal='',portal_path=path_cookie))
                if limited(c,'portal-try:'+digest(token),6,900) or limited(c,'portal-try-ip:'+digest(self.client_address[0]),20,3600):
                    c.commit();return self.reply(429,client_portal.form_page(token,code,'Demasiados intentos. Espera unos minutos o comunícate con PC-DOCTOR S.A.','error',document_kind=client_portal.document_kind(c,oid)),'text/html; charset=utf-8')
                result=client_portal.verify(c,oid,form.get('last4',''))
                if result!='ok':
                    audit(c,None,'portal_failed',oid);c.commit()
                    text=public_identity.MISMATCH + '.' if result=='no' else 'La orden no tiene una identificación registrada. Comunícate con PC-DOCTOR S.A.'
                    return self.reply(400,client_portal.form_page(token,code,text,'error',document_kind=client_portal.document_kind(c,oid)),'text/html; charset=utf-8')
                now=reception_now();session=client_portal.open_session(c,oid,token,now,self.client_address[0]);audit(c,None,'portal_verified',oid);c.commit()
                cookie='%s=%s; Path=%s; HttpOnly; SameSite=Strict; Max-Age=%d%s'%(client_portal.COOKIE,session,path_cookie,client_portal.MINUTES*60,secure)
                expiry=client_portal.session_expiry(c,session,oid,token,now)
                if not expiry:
                    return self.reply(503,client_portal.unavailable_page(),'text/html; charset=utf-8')
                if form.get('ir')=='seguimiento':
                    # Verificado desde el seguimiento: va directo a la ficha con la batería, con la misma sesión de 15 minutos.
                    self.smart_link_location=smart_links.CLEAN_PATH
                    return self.reply(303,b'','text/plain; charset=utf-8',cookie=[cookie]+self.clean_cookies(token,session))
                return self.reply(200,client_portal.account_page(token,client_portal.data(c,oid,now),cfg,expires_at=expiry,verified=True),'text/html; charset=utf-8',cookie=cookie)
        part_cancel=re.fullmatch(r'/s/([A-Za-z0-9_-]{1,64})/repuestos/([0-9]{1,9})/cancelar',urlsplit(self.path).path)
        if part_cancel:
            import order_tracking,order_part_requests,part_cancellations
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            if length<=0 or length>8000:return self.reply(400,{'error':'Solicitud inválida.'})
            form={key:values[0] for key,values in parse_qs(self.rfile.read(length).decode('utf-8','replace'),keep_blank_values=True).items()}
            token=part_cancel[1]
            with connect() as c:
                if limited(c,'part-cancel:'+digest(token),8,3600) or limited(c,'part-cancel-ip:'+digest(self.client_address[0]),20,3600):
                    return self.reply(429,{'error':'Demasiados intentos. Comuníquese con el taller.'})
                found=order_tracking.lookup(c,token)
                if not found:return self.reply(404,{'error':'Enlace no disponible.'})
                page=lambda text,tone='ok',status=200:self.reply(status,order_tracking.public_page(order_tracking.lookup(c,token),token,text,tone),'text/html; charset=utf-8')
                client=c.execute('SELECT cl.identification FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.id=?',(found['id'],)).fetchone()
                matched=public_identity.matches(form.get('last4'), client['identification'] if client else '')
                public_identity.record(c, 'part_cancel', matched, found['id'])
                if not matched:
                    return page(public_identity.MISMATCH + '.', 'error', 400)
                if form.get('confirm')!='1':return page('Marque la confirmación para enviar la solicitud.','error',400)
                visible=c.execute('SELECT 1 FROM order_part_requests WHERE id=? AND order_id=? AND public_visible=1',(int(part_cancel[2]),found['id'])).fetchone()
                if not visible:return page('Repuesto no disponible.','error',404)
                now=reception_now()
                try:
                    cid,new=part_cancellations.request(c,found['id'],int(part_cancel[2]),{'reason':form.get('reason',''),'request_key':form.get('request_key','')},None,now,origin='cliente')
                    c.execute('UPDATE orders SET updated_at=?,revision=revision+1 WHERE id=?',(now.isoformat(timespec='microseconds'),found['id']));audit(c,None,'order_part_cancel_requested',found['id'])
                except order_part_requests.PartError as error:
                    c.rollback();return page(str(error),'error',error.status)
                c.commit()
                if new:part_notify(c,int(part_cancel[2]),['cancelacion_solicitada','cancelacion_solicitada:%d'%cid],now)
                return page('Recibimos su solicitud de cancelación. Nuestro departamento administrativo la revisará y le informaremos el resultado. El pedido no cambia hasta esa revisión.')
        consent_post=re.fullmatch(r'/consentimiento/([A-Za-z0-9_-]{20,80})',urlsplit(self.path).path)
        if consent_post:
            # ADI Privacy Guard 2.0: formulario público del enlace de consentimiento (un solo uso, sin datos personales).
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            if length<=0 or length>20000:return self.reply(400,{'error':'Solicitud inválida.'})
            form={key:values[0] for key,values in parse_qs(self.rfile.read(length).decode('utf-8','replace'),keep_blank_values=True).items()}
            token=consent_post[1]
            with connect() as c:
                if limited(c,'pconsent-post:'+digest(token),20,900) or limited(c,'pconsent-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                now=reception_now();found=adi_privacy_guard.consent_lookup(c,token,now)
                if not found or found['status']!='active':
                    c.commit();return self.reply(404,adi_privacy_guard.missing_consent_page(),'text/html; charset=utf-8')
                document=order_document(c,found['order_id'])
                forwarded=(self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
                state,message,changed=adi_privacy_guard.consent_submit(c,found,document,form,(forwarded or self.client_address[0])[:60],now)
                if changed:
                    order_workspace.event(c,found['order_id'],None,now,'follow_up','Consentimiento de privacidad registrado por el cliente mediante enlace seguro: '+', '.join(adi_privacy_guard.SCOPE_LABELS[k]+' → '+adi_privacy_guard.STATUS_LABELS[v] for k,v in changed)+'.')
                    audit(c,None,'privacy_consent_client_decision',found['order_id'])
                c.commit()
                items=adi_privacy_guard.consent_items(c,found['order_id'])
                if state=='ok':
                    return self.reply(200,adi_privacy_guard.consent_page('',document,items,notice=message,tone='ok',done=True),'text/html; charset=utf-8')
                if state=='locked':
                    return self.reply(403,adi_privacy_guard.consent_page('',document,[],notice=message,done=True),'text/html; charset=utf-8')
                return self.reply(400,adi_privacy_guard.consent_page(token,document,items,notice=message),'text/html; charset=utf-8')
        authorize_post=re.fullmatch(r'/autorizar/([A-Za-z0-9_-]{20,80})',urlsplit(self.path).path)
        if authorize_post:
            import client_authorization
            try:length=int(self.headers.get('Content-Length','0') or 0)
            except ValueError:length=0
            if length<=0 or length>20000:return self.reply(400,{'error':'Solicitud inválida.'})
            form={key:values[0] for key,values in parse_qs(self.rfile.read(length).decode('utf-8','replace'),keep_blank_values=True).items()}
            token=authorize_post[1]
            with connect() as c:
                if limited(c,'cauth-post:'+digest(token),40,900) or limited(c,'cauth-ip:'+digest(self.client_address[0]),60,300):return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                now=reception_now();found=client_authorization.lookup(c,token,now)
                if not found:return self.reply(404,client_authorization.missing_page(),'text/html; charset=utf-8')
                document=dict(order_document(c,found['order_id']),pending_quotes=quotes.pending_codes(c,found['order_id']));active=service_terms.current(c,now);terms=dict(active) if active else None
                def send_code(recipient,code):
                    # El código queda guardado antes de enviarlo; se envía solo al correo registrado en la orden.
                    c.commit()
                    try:send_verification_code(recipient,code,client_authorization.CODE_MINUTES,'en la página de autorización de tu orden','Autorización de la orden N.º '+document['code'])
                    except Exception:
                        with connect() as log:audit(log,None,'verification_code_failed',found['order_id'])
                        raise
                    with connect() as log:audit(log,None,'verification_code_sent',found['order_id'])
                forwarded=(self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
                page,signed=client_authorization.handle(c,token,found,document,form,now,{'ip':(forwarded or self.client_address[0])[:60],'agent':(self.headers.get('User-Agent') or '')[:160]},send_code,terms)
                if signed:
                    state=client_authorization.summary(c,found['order_id']);decisions=state['evidence']['decisions']
                    order_workspace.event(c,found['order_id'],None,now,'follow_up','Autorización electrónica del cliente registrada: '+('servicio autorizado' if decisions['service']=='authorized' else 'servicio NO autorizado')+'.')
                    # Traduce la firma histórica a alcances granulares de Privacy Guard sin borrar el historial.
                    try:
                        adi_privacy_guard.sync_from_legacy(c,document,decisions,now=now,source='client_link')
                    except Exception as privacy_error:
                        print('privacy-sync',type(privacy_error).__name__,flush=True)
                    c.commit();notice='not_configured'
                    try:
                        if mail_pro.configured():
                            labels=dict((key,title) for key,title,_ in client_authorization.ITEMS);config=mail_pro.settings()
                            body='\n'.join(['PC-DOCTOR S.A. — Autorización del cliente recibida','','Orden: '+document['code'],'Cliente: '+document['client'],'Equipo: '+' '.join(part for part in (document.get('brand') or '',document.get('model') or '') if part),'Estado: '+state['status_label'],'Fecha: '+now.strftime('%d/%m/%Y %H:%M')+' (Ecuador)','']
                                +[labels[key]+': '+('AUTORIZADO' if value=='authorized' else 'NO AUTORIZADO') for key,value in client_authorization.ordered(decisions)]
                                +(['','Observaciones del cliente: '+state['evidence']['comment']] if state['evidence'].get('comment') else [])
                                +['','Condiciones: '+(state['evidence']['terms']['title']+', versión '+state['evidence']['terms']['version'] if state['evidence'].get('terms') else 'sin condiciones publicadas en la fecha de la firma'),'Huella de la evidencia: '+state['evidence_hash'],'','Consultar la autorización (requiere iniciar sesión en Órdenes Pro):',public_base_url().rstrip('/')+'/#orders?id='+str(found['order_id'])])
                            message,recipients=mail_pro.build_message(config,{'to':config['username'],'subject':'PC-DOCTOR S.A. | Autorización del cliente — Orden N.º '+document['code'],'body':body,'from_name':corporate.settings()['name']},'')
                            mail_pro.deliver(config,message,recipients);notice='sent'
                    except Exception as error:
                        print('client-authorization-notice',type(error).__name__,flush=True);notice='failed'
                    c.execute('UPDATE client_authorizations SET notice_result=? WHERE id=?',(notice,found['id']))
                return self.reply(200,page,'text/html; charset=utf-8')
        preference=re.fullmatch(r'/maintenance-preferences/([A-Za-z0-9_-]{40,60})',urlsplit(self.path).path)
        if preference:
            with connect() as c:
                c.execute('BEGIN IMMEDIATE')
                row=c.execute('SELECT id,order_id FROM maintenance WHERE unsubscribe_token=?',(preference[1],)).fetchone()
                if not row:return self.reply(404,{'error':'Enlace no disponible.'})
                now=reception_now()
                c.execute("UPDATE maintenance SET consent='declined',consent_at=?,consent_actor=NULL,updated_at=? WHERE id=?",(now.isoformat(),now.isoformat(),row['id']))
                order_workspace.event(c,row['order_id'],None,now,'maintenance','Cliente retiró el consentimiento mediante enlace seguro.')
                return self.reply(200,'<!doctype html><html lang="es"><meta charset="utf-8"><title>Preferencias actualizadas</title><h1>PC-DOCTOR S.A.</h1><p>Recordatorios desactivados.</p></html>','text/html; charset=utf-8')
        try:
            origin = self.headers.get('Origin')
            expected = os.getenv('APP_URL', 'http://127.0.0.1:8010').rstrip('/')
            # JSON y orígenes explícitos: formularios externos no pueden enviar estos POST.
            if not allowed_request_origin(origin,expected) or self.headers.get_content_type() != 'application/json':
                return self.reply(403, {'error':'Solicitud no autorizada.'})
            path = urlsplit(self.path).path
            workspace_post=bool(re.fullmatch(r'/api/orders/[0-9]+/workspace',path));quote_json=bool(re.fullmatch(r'/api/quotes/[0-9]+',path))
            max_body=6200000 if re.fullmatch(r'/api/orders/[0-9]+/cancellation',path) else 1700000 if re.fullmatch(r'/api/catalog/[0-9]+/gallery',path) else 3700000 if path=='/api/public/pqrs/upload/part' else 65536 if path in ('/api/public/pqrs','/api/public/pqrs/reply') or re.fullmatch(r'/api/pqrs/[0-9]+',path) else 4200000 if re.fullmatch(r'/api/conditions/[0-9a-f]{32}/signed',path) else 2900000 if path=='/api/business-signature' else 3900000 if re.fullmatch(r'/api/orders/[0-9]+/followups',path) else 3700000 if re.fullmatch(r'/api/orders/[0-9]+/uploads',path) else 1600000 if path in ('/api/bank/statements/preview','/api/bank/statements/import') else 1500000 if path in ('/api/inventory/purchases/xml','/api/inventory/purchases/from-xml') else 1700000 if path in ('/api/cash/upload','/api/files/upload') else 65536 if path.startswith('/api/proformas') or path.startswith('/api/caja/') or re.fullmatch(r'/api/orders/[0-9]+/payments',path) or path=='/api/credit-notes' else 9000000 if path in ('/api/clients/import/preview','/api/clients/import/commit','/api/inventory/import/preview','/api/inventory/import/commit') else 200000 if path in ('/api/inventory/register','/api/invoicing/policies') else 1700000 if path=='/api/public/adi/listen' else 6000000 if path in ('/api/mail/send','/api/mail/draft') else 100000 if path in ('/api/conditions','/api/order-draft','/api/conditions/draft','/api/conditions/compare') or re.fullmatch(r'/api/privacy/center/version(?:/[0-9]{1,9})?',path) else 3200000 if path in ('/api/licenses/new','/api/licenses/units','/api/licenses/units/bulk','/api/licenses/check','/api/licenses/products','/api/licenses/products/duplicate','/api/licenses/sales') or re.fullmatch(r'/api/licenses/sales/[0-9]+',path) else 1700000 if re.fullmatch(r'/api/orders/[0-9]+/photos',path) or path in ('/api/profile/photo','/api/mail/signature') or re.fullmatch(r'/api/catalog/[0-9]+/image',path) else (65536 if workspace_post or quote_json or path=='/api/mail/subject' else 16384)
            battery_post=re.fullmatch(r'/api/orders/([0-9]{1,9})/battery(/report)?',path)
            if battery_post:max_body=2_400_000 if not battery_post[2] else 1_350_000
            elif re.fullmatch(r'/api/orders/[0-9]{1,9}/adi-visual',path):max_body=1015000
            if path=='/api/adi/lab/knowledge':max_body=1380000
            elif re.fullmatch(r'/api/orders/[0-9]{1,9}/adi-lab',path):max_body=40960
            length = int(self.headers.get('Content-Length', '0'))
            if length <= 0 or length > max_body:
                return self.reply(400, {'error':'Solicitud inválida.'})
            data = json.loads(self.rfile.read(length))
            appointment_config_post=path=='/api/appointments/config'
            # ADI Privacy Guard: ids numéricos y ttl_hours en bóveda / derechos / incidencias.
            privacy_json=bool(path in ('/api/privacy/incident','/api/privacy/right','/api/privacy/alert') or re.fullmatch(r'/api/privacy/(incident|right|alert)/[0-9]{1,9}',path) or re.fullmatch(r'/api/orders/[0-9]{1,9}/privacy(?:/(authorize|credential|incident|right|link))?',path))
            if not isinstance(data, dict) or any(not isinstance(v,(str,bool)) and not (battery_post and not battery_post[2] and k in ('advanced','report') and isinstance(v,dict)) and not (quote_json and k=='items' and isinstance(v,list)) and not (workspace_post and ((k=='lines' and isinstance(v,list)) or (k=='revision' and type(v) is int))) and not (appointment_config_post and ((k in ('hours','services','staff_hours') and isinstance(v,list)) or (k in ('holiday','new_service') and isinstance(v,dict)))) and not (path=='/api/business-hours' and k in ('hours','closures','request_limits') and isinstance(v,list)) and not (path=='/api/licenses/sales' and ((k=='items' and isinstance(v,list)) or (k=='payment' and isinstance(v,dict)))) and not (path=='/api/licenses/products/adjust' and k=='unit_ids' and isinstance(v,list) and len(v)<=500) and not (path in ('/api/licenses/new','/api/licenses/units/bulk','/api/licenses/check') and k=='rows' and isinstance(v,list) and len(v)<=licenses.MAX_BULK) and not (path=='/api/whatsapp/settings' and ((k=='events' and isinstance(v,dict) and len(v)<=60) or (k=='reminder_days' and isinstance(v,list) and len(v)<=3))) and not (privacy_json and k in ('id','ttl_hours','order_id','client_id','assigned_to') and type(v) is int) for k,v in data.items()):
                return self.reply(400, {'error':'Datos inválidos.'})
            path = urlsplit(self.path).path
            with connect() as c:
                c.execute('BEGIN IMMEDIATE')
                if path == '/api/public/appointments':
                    if limited(c,'appointment-ip:'+digest(self.client_address[0]),12,900):return self.reply(429,{'error':'Demasiadas solicitudes. Intenta más tarde.'})
                    key=str(data.get('request_key','')).strip()
                    if not re.fullmatch(r'[A-Za-z0-9_-]{20,100}',key):return self.reply(400,{'error':'Actualiza el formulario e inténtalo nuevamente.'})
                    # Hora límite del día para solicitar citas en línea (regla aparte del horario presencial y de la disponibilidad de técnicos).
                    import business_hours
                    accepting,notice=business_hours.requests_open(business_hours.get(c),reception_now())
                    if not accepting:return self.reply(409,{'error':notice,'requests_closed':True})
                    previous=c.execute('SELECT id,public_code,starts_at,status FROM appointments WHERE deleted_at IS NULL AND request_key=?',(key,)).fetchone()
                    if previous:return self.reply(200,{'ok':True,'id':previous['id'],'code':previous['public_code'],'starts_at':previous['starts_at'],'status':previous['status'],'duplicate':True})
                    data['request_key']=key
                    status,payload=appointments.create(c,data)
                    if status==201:
                        # Correo al cliente con los datos guardados: solicitud recibida o cita confirmada, según el estado real.
                        payload['mail']=appointment_mail.send(c,payload['id'],appointment_mail.kind_for(payload['status']))
                        # La respuesta pública no dice si el cliente ya existía ni su identificador: eso solo lo ve el personal.
                        for private in ('client_id','client_new','client_review'):payload.pop(private,None)
                        return self.reply(status,payload)
                    return self.reply(status,payload)
                if path=='/api/public/reschedule':
                    # El cliente confirma su nueva fecha y hora desde el enlace privado. La transacción de escritura impide que dos personas
                    # se queden con el mismo horario: la segunda recibe alternativas.
                    if limited(c,'reschedule-post:'+digest(self.client_address[0]),30,900):return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                    status,payload=no_show.confirm(c,str(data.get('token','')),str(data.get('date','')),str(data.get('time','')),reception_now())
                    if status==200:
                        row=c.execute('SELECT id FROM appointments WHERE public_code=?',(payload['code'],)).fetchone()
                        audit(c,None,'appointment_rescheduled_by_client',row['id'])
                        try:payload['mail']=appointment_mail.send(c,row['id'],'rescheduled')
                        except Exception as error:print('reschedule-mail',type(error).__name__,flush=True)
                    return self.reply(status,payload)
                if path=='/api/public/reschedule/renew':
                    # Enlace vencido: el cliente pide uno nuevo con su número de cita y su identificación. Respuesta siempre igual.
                    if limited(c,'reschedule-renew:'+digest(self.client_address[0]),6,3600):return self.reply(429,{'error':'Demasiados intentos. Intenta más tarde.'})
                    now=reception_now();row=no_show.renewable(c,data.get('code',''),data.get('identification',''),now)
                    if row:no_show.deliver(c,row,now,no_show.settings(c),no_show_notify,'renovado')
                    return self.reply(200,{'ok':True,'message':'Si los datos corresponden a una cita pendiente de reagendar y tiene correo registrado, le enviamos un enlace nuevo.'})
                if path == '/api/public/appointments/manage':
                    code=str(data.get('code',''))[:40];token=str(data.get('token',''))
                    row=c.execute('SELECT * FROM appointments WHERE deleted_at IS NULL AND public_code=?',(code,)).fetchone()
                    if not row or not secrets.compare_digest(row['manage_token_hash'],appointments.token_hash(token)):return self.reply(404,{'error':'No encontramos una cita válida con ese enlace.'})
                    if data.get('action')=='cancel':
                        if row['status'] in ('cancelada','completada','no_asistio'):return self.reply(409,{'error':'La cita ya no se puede cancelar desde este enlace.'})
                        now=appointments.stamp(appointments.now());c.execute("UPDATE appointments SET status='cancelada',updated_at=? WHERE id=?",(now,row['id']))
                        c.execute("INSERT INTO appointment_events(appointment_id,event,old_start,old_status,new_status,created_at) VALUES (?,'cancelled',?,?,?,?)",(row['id'],row['starts_at'],row['status'],'cancelada',now))
                        if row['email'] and row['communications_consent']:c.execute("INSERT OR IGNORE INTO appointment_notifications(appointment_id,generation,event,channel,result,created_at) VALUES (?,?,'cancelled','email','pending',?)",(row['id'],row['generation'],now))
                        if row['communications_consent']:appointments.whatsapp_notice(c,row['id'],'cancelled',row['generation'])
                        appointment_mail.send(c,row['id'],'cancelled');return self.reply(200,{'ok':True,'status':'cancelada'})
                    if data.get('action')=='reschedule':
                        if row['status'] in ('cancelada','completada','no_asistio'):return self.reply(409,{'error':'La cita ya está cerrada y no se puede reprogramar desde este enlace.'})
                        try:start=appointments.parse_start(str(data.get('starts_at','')))
                        except ValueError as error:return self.reply(400,{'error':str(error)})
                        result=appointments.reschedule(c,row,start,None)
                        if result.get('ok'):appointment_mail.send(c,row['id'],'rescheduled')
                        return self.reply(200 if result.get('ok') else 409,result)
                    return self.reply(400,{'error':'Acción de cita inválida.'})
                if path in ('/api/public/adi/speech','/api/public/adi/listen'):
                    import adi_voice
                    ip=digest(self.client_address[0]);now=reception_now()
                    if limited(c,'adi-voice:'+ip,60,600):return self.reply(429,{'error':'Demasiadas solicitudes de voz. Espera unos minutos.','fallback':True})
                    if not adi_voice.available(c,now):return self.reply(503,{'error':'La voz natural no está disponible ahora. ADI usa la voz del navegador.','fallback':True})
                    cookies=SimpleCookie()
                    try:cookies.load(self.headers.get('Cookie',''))
                    except Exception:pass
                    token=cookies['pcdoctor_adi'].value if 'pcdoctor_adi' in cookies else ''
                    conv=c.execute('SELECT id FROM adi_conversations WHERE token_hash=?',(digest(token),)).fetchone() if token else None
                    try:
                        if path=='/api/public/adi/speech':
                            voice_lang=adi.language(data.get('locale'))
                            if data.get('kind')=='greeting':text=adi_voice.GREETING_EN if adi.english(voice_lang) else adi_voice.settings(c)['greeting']
                            else:
                                # Solo se pronuncian respuestas de ADI o del asesor guardadas en la conversación de este navegador.
                                mid=str(data.get('message_id',''))
                                row=c.execute("SELECT content FROM adi_messages WHERE id=? AND conversation_id=? AND visibility='public' AND author IN ('adi','operator')",(int(mid),conv['id'])).fetchone() if mid.isdigit() and conv else None
                                if not row:return self.reply(404,{'error':'Mensaje no disponible.'})
                                text=row['content']
                            # Se confirma antes de la llamada a OpenAI: Turso cancela una transacción que queda inactiva mientras se genera el audio.
                            c.commit();audio,seconds=adi_voice.synthesize(c,now,text,lang=voice_lang);return self.reply(200,{'ok':True,'mime':'audio/mpeg','audio':adi_voice.encode(audio),'seconds':round(seconds,1)})
                        try:audio=base64.b64decode(str(data.get('audio','')),validate=True)
                        except ValueError:return self.reply(400,{'error':'Grabación no válida.'})
                        mime=str(data.get('mime','audio/webm'))[:60];duration=int(str(data.get('duration_ms','0')) or 0) if str(data.get('duration_ms','0')).isdigit() else 0
                        if duration<300:return self.reply(200,{'ok':True,'text':''})
                        c.commit();return self.reply(200,{'ok':True,'text':adi_voice.transcribe(c,now,audio,mime,duration,lang=adi.language(data.get('locale')))})
                    except adi_voice.VoiceError as error:
                        print('adi-voice',error.kind,flush=True);return self.reply(error.status,{'error':str(error),'fallback':True})
                if path == '/api/public/adi/order/request':
                    # Consulta de reparación: el código viaja solo al correo registrado. La respuesta no revela si la orden existe.
                    import order_check
                    ip=digest(self.client_address[0]);wanted=str(data.get('order','')).strip()[:40]
                    if not wanted:return self.reply(400,{'error':'Escribe el número de orden que consta en tu comprobante.'})
                    if limited(c,'order-check-ip:'+ip,5,600) or limited(c,'order-check-order:'+digest(wanted.upper()),3,1800):return self.reply(429,{'error':'Demasiadas solicitudes de código. Espera unos minutos e inténtalo de nuevo.'})
                    try:ready=mail_pro.configured()
                    except mail_pro.MailError:ready=False
                    if not ready:return self.reply(503,{'error':'La consulta en línea no está disponible en este momento. Puedes solicitar un asesor.'})
                    token,mail=order_check.start(c,wanted,reception_now())
                    # El envío espera al servidor de correo: el reto se confirma antes para no retener la base.
                    c.commit()
                    if mail:
                        # Se registra el envío o el fallo, nunca el código.
                        try:send_verification_code(mail['email'],mail['code'],order_check.CODE_MINUTES,'en el chat de ADI donde lo solicitaste','Consulta de la orden N.º '+mail['order']);outcome='verification_code_sent'
                        except Exception as error:print('order-check-mail',type(error).__name__,flush=True);outcome='verification_code_failed'
                        audit(c,None,outcome,mail['order_id'])
                    else:time.sleep(1.2)
                    return self.reply(200,{'ok':True,'token':token,'message':order_check.NOTICE,'minutes':order_check.CODE_MINUTES})
                if path == '/api/public/adi/order/verify':
                    import order_check
                    if limited(c,'order-verify-ip:'+digest(self.client_address[0]),15,600):return self.reply(429,{'error':'Demasiados intentos. Espera unos minutos e inténtalo de nuevo.'})
                    found=order_check.verify(c,str(data.get('token','')),str(data.get('code','')).strip(),reception_now())
                    if not found:return self.reply(400,{'error':'El código no es correcto o ya caducó. Revisa el correo o solicita uno nuevo.'})
                    audit(c,None,'order_checked_by_client',found.pop('id'))
                    return self.reply(200,{'ok':True,'order':found})
                if path == '/api/public/adi/name':
                    # ADI revisa cómo está escrito el nombre en la reserva pública de citas. Solo propone: no guarda ni cambia nada.
                    import adi_ai
                    if limited(c,'adi-name:'+digest(self.client_address[0]),10,900):return self.reply(429,{'error':'ADI ya revisó varios nombres desde esta conexión. Puedes continuar con tu reserva e intentarlo más tarde.'})
                    use_ai=adi_ai.enabled(c);c.commit()  # se libera la base antes de consultar a la IA
                    try:return self.reply(200,adi_ai.review_name(data.get('name',''),use_ai))
                    except adi_ai.AdiError as error:return self.reply(error.status,{'error':str(error)})
                if path == '/api/public/adi/message':
                    if limited(c,'adi-ip:'+digest(self.client_address[0]),30,300):return self.reply(429,{'error':'Espera un momento antes de enviar otro mensaje.'})
                    text=str(data.get('message','')).strip()
                    if not text or len(text)>3000:return self.reply(400,{'error':'Escribe un mensaje de hasta 3000 caracteres.'})
                    cookies=SimpleCookie()
                    try:cookies.load(self.headers.get('Cookie',''))
                    except Exception:pass
                    token=cookies['pcdoctor_adi'].value if 'pcdoctor_adi' in cookies else ''
                    conv=c.execute('SELECT * FROM adi_conversations WHERE token_hash=?',(digest(token),)).fetchone() if token else None
                    new_token=''
                    if not conv:
                        new_token=secrets.token_urlsafe(32);now=appointments.stamp(appointments.now())
                        cid=c.execute("INSERT INTO adi_conversations(token_hash,mode,created_at,updated_at) VALUES (?,'adi',?,?)",(digest(new_token),now,now)).lastrowid
                        conv=c.execute('SELECT * FROM adi_conversations WHERE id=?',(cid,)).fetchone()
                    now=appointments.stamp(appointments.now())
                    if conv['mode']=='closed':
                        # Una conversación finalizada se reanuda con ADI cuando el cliente vuelve a escribir; el historial se conserva.
                        # Customer Care 6.0: con una solicitud humana abierta vuelve al personal (y a quien la aceptó), nunca a ADI.
                        import whatsapp_handoff as _wh
                        case=_wh.open_case(c,conv['id']) if _wh.installed(c) else None
                        if case:c.execute("UPDATE adi_conversations SET mode='human',assigned_to=?,updated_at=? WHERE id=?",(case['accepted_by'],now,conv['id']))
                        else:c.execute("UPDATE adi_conversations SET mode='adi',assigned_to=NULL,updated_at=? WHERE id=?",(now,conv['id']))
                        conv=c.execute('SELECT * FROM adi_conversations WHERE id=?',(conv['id'],)).fetchone()
                    mid_client=c.execute("INSERT INTO adi_messages(conversation_id,author,content,created_at) VALUES (?,'client',?,?)",(conv['id'],text,now)).lastrowid
                    import support_sessions as ss
                    try:ss.activity(c,conv['id'],'client',reception_now(),mid_client)  # Live Support 4.0: actividad válida del cliente (reinicia el contador)
                    except Exception as error:print('support-session',type(error).__name__,flush=True)
                    import message_status
                    message_status.record_in(c,mid_client,conv['id'],'web',reception_now())  # recibido (todavía no leído)
                    # Idioma elegido en la interfaz (1.5.276): solo es-EC o en-US, validado aquí; cualquier otro valor responde en español.
                    lang=adi.language(data.get('locale'));en=adi.english(lang)
                    answer=(adi.WAITING_ADVISOR_EN if en else adi.WAITING_ADVISOR) if conv['mode']=='human' and not conv['assigned_to'] else None  # Con un asesor conectado, ADI no interviene.
                    context=None;session={'channel':'web'}
                    # El estado de una orden no se entrega por el chat: exige el código temporal enviado al correo registrado.
                    if conv['mode']=='adi' and re.search(r'\b'+reception.ORDER_CODE_PATTERN,text,re.I):answer=adi.ORDER_CHECK_HINT_EN if en else adi.ORDER_CHECK_HINT
                    if answer is None and conv['mode']=='adi':
                        # El mensaje del cliente queda guardado antes de consultar a la IA, para no retener la base durante la espera.
                        try:ss.processing(c,conv['id'],reception_now())  # ADI procesando: no se cierra (con límite)
                        except Exception as error:print('support-session',type(error).__name__,flush=True)
                        c.commit();answer=adi.reply(c,text,context=context,conversation_id=conv['id'],session=session,lang=lang)
                        # Human Takeover 6.0: si un asesor tomó la conversación mientras ADI preparaba la respuesta, no se publica: queda como sugerencia privada.
                        live_owner=c.execute('SELECT mode,assigned_to FROM adi_conversations WHERE id=?',(conv['id'],)).fetchone()
                        if answer and (live_owner is None or live_owner['mode']!='adi'):
                            c.execute("INSERT INTO adi_messages(conversation_id,author,visibility,content,created_at) VALUES (?,'adi','internal',?,?)",(conv['id'],'Sugerencia privada de ADI (no enviada al cliente): '+answer,now))
                            try:ss.log(c,conv['id'],'adi_silenciada','Respuesta automática cancelada: la conversación está con el personal.',None,reception_now(),'silenced-web:%d'%mid_client)
                            except Exception as error:print('support-session',type(error).__name__,flush=True)
                            answer=None;conv=c.execute('SELECT * FROM adi_conversations WHERE id=?',(conv['id'],)).fetchone()
                    if answer:
                        mid_adi=c.execute("INSERT INTO adi_messages(conversation_id,author,content,created_at) VALUES (?,'adi',?,?)",(conv['id'],answer,now)).lastrowid;c.execute('UPDATE adi_conversations SET updated_at=? WHERE id=?',(now,conv['id']))
                        message_status.record_out(c,mid_adi,conv['id'],'web',reception_now())
                        if conv['mode']=='adi':message_status.inbound_read(c,conv['id'],reception_now(),'ADI')  # ADI procesó el mensaje: leído (no basta con que llegue)
                        try:ss.activity(c,conv['id'],'adi',reception_now())
                        except Exception as error:print('support-session',type(error).__name__,flush=True)
                    response={'ok':True,'conversation_id':conv['id'],'mode':conv['mode'],'state':adi_public_state(conv),'locale':lang,'messages':[dict(r) for r in c.execute("SELECT id,author,content,created_at FROM adi_messages WHERE conversation_id=? AND visibility='public' AND id>(SELECT COALESCE(MAX(id),0)-2 FROM adi_messages WHERE conversation_id=?) ORDER BY id",(conv['id'],conv['id']))]}
                    # Live Read Receipts: las respuestas que viajan en esta misma respuesta ya llegaron al widget: «entregado».
                    outs=[m['id'] for m in response['messages'] if m.get('author')!='client']
                    if outs:message_status.web_delivered(c,conv['id'],max(outs),reception_now())
                    # Acción propuesta por ADI (abrir el formulario de reserva del chat) y accesos rápidos según el tema; nunca escriben nada.
                    if session.get('action'):response['action']=session['action']
                    if session.get('suggestions'):response['suggestions']=session['suggestions']
                    cookie='pcdoctor_adi='+new_token+'; Path=/; Max-Age=2592000; HttpOnly; SameSite=Strict'+('; Secure' if os.getenv('SESSION_SECURE','false').lower()=='true' else '') if new_token else None
                    return self.reply(201,response,cookie=cookie)
                if path == '/api/public/adi/read':
                    # Live Read Receipts: confirmación autenticada (cookie de la conversación) de mensajes vistos en una pestaña activa del widget.
                    if limited(c,'adi-read:'+digest(self.client_address[0]),120,300):return self.reply(429,{'error':'Demasiadas confirmaciones.'})
                    cookies=SimpleCookie()
                    try:cookies.load(self.headers.get('Cookie',''))
                    except Exception:pass
                    token=cookies['pcdoctor_adi'].value if 'pcdoctor_adi' in cookies else '';conv=c.execute('SELECT id FROM adi_conversations WHERE token_hash=?',(digest(token),)).fetchone() if token else None
                    if not conv:return self.reply(404,{'error':'Conversación no disponible.'})
                    try:up_to=int(data.get('up_to') or 0)
                    except (TypeError,ValueError):up_to=0
                    if up_to<=0 or data.get('visible') is not True:return self.reply(400,{'error':'Confirmación no válida.'})
                    import message_status
                    return self.reply(200,{'ok':True,'read':message_status.web_read(c,conv['id'],up_to,reception_now()) or 0})
                if path == '/api/public/adi/human':
                    cookies=SimpleCookie()
                    try:cookies.load(self.headers.get('Cookie',''))
                    except Exception:pass
                    token=cookies['pcdoctor_adi'].value if 'pcdoctor_adi' in cookies else '';conv=c.execute('SELECT id,mode,assigned_to FROM adi_conversations WHERE token_hash=?',(digest(token),)).fetchone() if token else None
                    if not conv:return self.reply(404,{'error':'Inicia una conversación con ADI primero.'})
                    if conv['mode']=='human':return self.reply(200,{'ok':True,'mode':'human','state':adi_public_state(conv)})  # Ya solicitada: no se duplica el registro.
                    now=appointments.stamp(appointments.now());c.execute("UPDATE adi_conversations SET mode='human',assigned_to=NULL,updated_at=? WHERE id=?",(now,conv['id']));c.execute("INSERT INTO adi_messages(conversation_id,author,content,created_at) VALUES (?,'client','El cliente solicita atención humana.',?)",(conv['id'],now))
                    try:
                        import whatsapp_handoff
                        if whatsapp_handoff.installed(c):whatsapp_handoff.request(c,conv['id'],reception_now(),'Solicitud desde el chat web',channel='web')
                    except Exception as error:print('web-handoff',type(error).__name__,flush=True)
                    return self.reply(200,{'ok':True,'mode':'human','state':'waiting'})
                if path=='/api/public/privacy/request':
                    # Privacy Center 2.0 · solicitud de derechos desde /privacidad. Límite por conexión; respuestas genéricas.
                    import privacy_center
                    ip=digest(self.client_address[0])
                    if limited(c,'privacy-request-ip:'+ip,5,3600):return self.reply(429,{'error':'Demasiadas solicitudes. Intenta más tarde.'})
                    try:
                        result=privacy_center.public_request(c,data,reception_now(),self.client_address[0])
                    except privacy_center.CenterError as error:
                        return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    c.commit()
                    return self.reply(201,result)
                if path in ('/api/public/live/join','/api/public/live/leave'):
                    import live_guests
                    try:
                        if path=='/api/public/live/join':
                            if limited(c,'live-join:'+digest(self.client_address[0]),8,1800):return self.reply(429,{'error':'Demasiadas solicitudes. Inténtalo más tarde.'})
                            return self.reply(201,live_guests.join(c,data,reception_now()))
                        return self.reply(200,live_guests.leave(c,data.get('token'),reception_now()))
                    except live_guests.LiveError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                if path=='/api/public/pqrs' or path.startswith('/api/public/pqrs/'):
                    # 1.5.278 · PQRS públicas. Límites por conexión contra el abuso; los errores no revelan si una orden o un caso existen.
                    import pqrs
                    ip=digest(self.client_address[0]);now=reception_now()
                    try:
                        if path=='/api/public/pqrs':
                            if limited(c,'pqrs-ip:'+ip,6,3600):return self.reply(429,{'error':'Demasiadas solicitudes. Intenta más tarde.'})
                            result=pqrs.create(c,data,now,ip)
                            duplicate=bool(result.get('duplicate'));cid=result.pop('id',None)
                            if not duplicate:audit(c,None,'pqrs_created',cid)
                            c.commit()
                            # El correo sale después de guardar el caso: si falla, la PQRS sigue registrada y el fallo queda anotado.
                            if cid:
                                for nid in pqrs.pending_ids(c,cid):pqrs.deliver(c,nid,public_base_url())
                            return self.reply(200 if duplicate else 201,result)
                        if path=='/api/public/pqrs/upload/start':
                            if limited(c,'pqrs-upload:'+ip,15,3600):return self.reply(429,{'error':'Demasiados archivos. Intenta más tarde.'})
                            return self.reply(200,pqrs.upload_start(c,data,now,ip))
                        if path=='/api/public/pqrs/upload/part':return self.reply(200,pqrs.upload_part(c,data))
                        if path=='/api/public/pqrs/upload/finish':return self.reply(200,pqrs.upload_finish(c,data))
                        if path=='/api/public/pqrs/upload/cancel':return self.reply(200,pqrs.upload_cancel(c,data))
                        if path=='/api/public/pqrs/track':
                            if limited(c,'pqrs-track:'+ip,30,900):return self.reply(429,{'error':'Demasiadas consultas. Intenta más tarde.'})
                            return self.reply(200,pqrs.public_view(c,data.get('code'),data.get('token')))
                        if path=='/api/public/pqrs/reply':
                            if limited(c,'pqrs-reply:'+ip,10,3600):return self.reply(429,{'error':'Demasiados mensajes. Intenta más tarde.'})
                            result=pqrs.client_reply(c,data.get('code'),data.get('token'),data.get('message'),now);audit(c,None,'pqrs_client_message')
                            return self.reply(200,result)
                        return self.reply(404,{'error':'No encontrado.'})
                    except pqrs.PqrsError as error:
                        return self.reply(error.status,{'error':str(error),'fields':error.fields})
                if path == '/api/captcha':
                    if captcha_mode()!='local':return self.reply(404,{'error':'Verificación no disponible.'})
                    if limited(c,'captcha-ip:'+digest(self.client_address[0]),limit=40,window=600):
                        return self.reply(429,{'error':'Demasiadas verificaciones. Espera unos minutos e inténtalo de nuevo.'})
                    return self.reply(200,new_captcha(c))
                if path == '/api/login':
                    login, password = str(data.get('login','')).strip(), str(data.get('password',''))
                    # Límites: usuario hasta 50 caracteres, correo hasta 254 y contraseña hasta 256 (las existentes no se truncan ni se rechazan).
                    if not login or not password or len(login)>(LOGIN_EMAIL_MAX if '@' in login else LOGIN_USER_MAX) or len(password)>PASSWORD_LOGIN_MAX or ('@' in login and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',login)):
                        return self.reply(400,{'error':'Completa un usuario o correo válido y tu contraseña.'})
                    account_hash=digest(login.casefold());ip_hash=digest(self.client_address[0]);ip_key='login-ip:'+ip_hash;user_key='login-user:'+account_hash
                    # Campo trampa: las personas no lo ven; un envío automatizado que lo rellena se trata como intento fallido, sin dar pistas.
                    if str(data.get('website','')).strip():
                        limited(c,ip_key,limit=4,window=auth_policy(c)['lockout_seconds']);auth_event(c,account_hash,ip_hash,'failed');audit(c,None,'login_bot_suspected')
                        return self.reply(401, {'error':'No pudimos iniciar sesión. Verifica tus credenciales e inténtalo nuevamente.'})
                    blocked_ip=limit_reached(c,ip_key);blocked_user=limit_reached(c,user_key)
                    if blocked_ip or blocked_user:
                        auth_event(c,account_hash,ip_hash,'limited')
                        audit(c,None,'login_rate_limited')
                        return self.reply(429, {'error':'Por seguridad, el acceso está temporalmente limitado. Inténtalo más tarde o recupera tu contraseña.'})
                    # Espera progresiva tras fallos consecutivos: el intento no se evalúa ni cuenta hasta que termine.
                    waiting=login_wait(c,(user_key,ip_key))
                    if waiting:
                        return self.reply(429,{'error':'Por seguridad, espera %d segundos antes de volver a intentarlo.'%waiting,'retry_after':waiting})
                    # Verificación adicional solo cuando hace falta (fallos recientes): prueba de trabajo de un solo uso que el navegador resuelve sin intervención.
                    if captcha_mode()=='local' and (captcha_always() or login_risky(c,(user_key,ip_key))) and not verify_captcha(c,str(data.get('bot_token',''))):
                        return self.reply(403,{'error':'Comprobando la seguridad del acceso…','challenge':True,'silent':True})
                    if (bot_always() or bot_required(c,ip_key)) and not (c.commit() or verify_bot(str(data.get('bot_token','')),'login')):  # se confirma antes de consultar a Cloudflare
                        return self.reply(403,{'error':'Completa la verificación de seguridad. Si falla, puedes esperar o recuperar tu contraseña.','challenge':True,'sitekey':os.getenv('TURNSTILE_SITE_KEY')})
                    row = c.execute('SELECT * FROM users WHERE (username=? OR email=?) AND active=1', (login,login)).fetchone()
                    valid = password_ok(password, row['password_hash'] if row else DUMMY_HASH)
                    if not row or not valid:
                        lock_window=auth_policy(c)['lockout_seconds']
                        limited(c,user_key,limit=4,window=lock_window);limited(c,ip_key,limit=4,window=lock_window)
                        for key in (user_key,ip_key):
                            c.execute('UPDATE attempts SET expires=? WHERE bucket=? AND count=5',(int(time.time())+lock_window,key))
                        auth_event(c,account_hash,ip_hash,'failed')
                        audit(c, None, 'login_failed')
                        for key in (user_key,ip_key):
                            fails=(c.execute('SELECT count FROM attempts WHERE bucket=?',(key,)).fetchone() or [0])[0]
                            if fails in LOGIN_WAITS:c.execute('INSERT INTO attempts VALUES (?,0,?) ON CONFLICT(bucket) DO UPDATE SET expires=excluded.expires',('wait:'+key,int(time.time())+LOGIN_WAITS[fails]))
                        if limit_reached(c,user_key) or limit_reached(c,ip_key):
                            auth_event(c,account_hash,ip_hash,'limited')
                            audit(c,None,'login_rate_limited')
                            return self.reply(429, {'error':'Por seguridad, el acceso está temporalmente limitado. Inténtalo más tarde o recupera tu contraseña.'})
                        return self.reply(401, {'error':'No pudimos iniciar sesión. Verifica tus credenciales e inténtalo nuevamente.'})
                    if ARGON2 is not None and (not row['password_hash'].startswith('$argon2id$') or ARGON2.check_needs_rehash(row['password_hash'])):
                        c.execute('UPDATE users SET password_hash=? WHERE id=?',(password_hash(password),row['id']))
                    remember = data.get('remember') is True
                    if two_factor.active(c,row['id']):
                        # Equipo de confianza: tras la contraseña correcta, un navegador autorizado (token propio, vigente y del mismo navegador) no repite el código.
                        trusted,why=trusted_devices.check(c,row['id'],self.trust_token(),self.agent())
                        if why=='suspicious':audit(c,row['id'],'trusted_device_revoked_suspicious')
                        if trusted:
                            _, previous = self.session(c)
                            c.execute('DELETE FROM sessions WHERE token_hash=?', (digest(previous),))
                            token, csrf, age = make_session(c, row['id'], remember, self.agent())
                            auth_event(c,account_hash,ip_hash,'success')
                            c.execute('DELETE FROM attempts WHERE bucket=?',(user_key,))
                            audit(c, row['id'], 'login');audit(c,row['id'],'login_trusted_device')
                            return self.reply(200, {'ok':True,'trusted_device':True}, cookie=self.cookie(token, age if remember else None))
                        # Verificación en dos pasos: la contraseña correcta solo reserva un intento breve; la sesión se abre al validar el código.
                        audit(c,row['id'],'login_second_step_required')
                        return self.reply(200,{'ok':True,'second_step':True,'challenge':two_factor.challenge(c,row['id'],remember,digest)})
                    _, previous = self.session(c)
                    c.execute('DELETE FROM sessions WHERE token_hash=?', (digest(previous),))
                    token, csrf, age = make_session(c, row['id'], remember, self.agent())
                    auth_event(c,account_hash,ip_hash,'success')
                    c.execute('DELETE FROM attempts WHERE bucket=?',(user_key,))
                    audit(c, row['id'], 'login')
                    return self.reply(200, {'ok':True}, cookie=self.cookie(token, age if remember else None))
                if path == '/api/login/second-step':
                    # Segundo paso: código de la aplicación de autenticación o código de recuperación. Sin datos que revelen la cuenta.
                    ip_hash=digest(self.client_address[0])
                    if limited(c,'second-step-ip:'+ip_hash,limit=20,window=900):return self.reply(429,{'error':'Por seguridad, el acceso está temporalmente limitado. Inténtalo más tarde.'})
                    state,found=two_factor.answer(c,data.get('challenge',''),data.get('code',''),digest)
                    if state=='expired':
                        audit(c,None,'login_second_step_expired')
                        return self.reply(401,{'error':'La verificación caducó. Vuelve a ingresar tu usuario y contraseña.','restart':True})
                    if state=='bad':
                        audit(c,None,'login_second_step_failed')
                        return self.reply(401,{'error':'El código no es correcto. Revisa tu aplicación de autenticación e inténtalo de nuevo.'})
                    row=c.execute('SELECT id,username,active FROM users WHERE id=?',(found['user_id'],)).fetchone()
                    if not row or not row['active']:return self.reply(401,{'error':'La verificación caducó. Vuelve a ingresar tu usuario y contraseña.','restart':True})
                    _, previous = self.session(c)
                    c.execute('DELETE FROM sessions WHERE token_hash=?', (digest(previous),))
                    remember=bool(found['remember']);token, csrf, age = make_session(c, row['id'], remember, self.agent())
                    auth_event(c,digest(row['username'].casefold()),ip_hash,'success')
                    c.execute('DELETE FROM attempts WHERE bucket=?',('login-user:'+digest(row['username'].casefold()),))
                    audit(c,row['id'],'login');audit(c,row['id'],'login_recovery_code_used' if found['kind']=='recovery' else 'login_second_step_ok')
                    left=two_factor.status(c,row['id'])['recovery_left'];cookies=[self.cookie(token, age if remember else None)]
                    # «Confiar en este equipo durante 30 días»: solo después de validar el código, y nunca con un código de recuperación.
                    if data.get('trust_device') is True and found['kind']!='recovery':
                        cookies.append(trusted_devices.cookie(trusted_devices.create(c,row['id'],self.agent()),self.secure_cookies()));audit(c,row['id'],'trusted_device_added')
                    return self.reply(200,{'ok':True,'recovery_used':found['kind']=='recovery','recovery_left':left,'trusted':len(cookies)>1},cookie=cookies if len(cookies)>1 else cookies[0])
                if path == '/api/register':
                    # El alta pública se retiró: las cuentas se crean en /api/users/create, solo por administración.
                    audit(c,None,'public_registration_blocked')
                    return self.reply(404,{'error':'El registro de cuentas no está disponible.'})
                if path == '/api/forgot':
                    email = str(data.get('email','')).strip()
                    if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):
                        return self.reply(400,{'error':'Introduce un correo electrónico con formato válido.'})
                    if bot_required(c,'reset-ip:'+digest(self.client_address[0])) and not (c.commit() or verify_bot(str(data.get('bot_token','')),'forgot')):
                        return self.reply(403,{'error':'Completa la verificación de seguridad. Puedes esperar e intentarlo más tarde.','challenge':True,'sitekey':os.getenv('TURNSTILE_SITE_KEY')})
                    ip_blocked = limited(c, 'reset-ip:'+digest(self.client_address[0]), 5)
                    mail_blocked = limited(c, 'reset-email:'+digest(email.casefold()), 3)
                    row = c.execute('SELECT id,email FROM users WHERE email=? AND active=1', (email,)).fetchone()
                    if row and not ip_blocked and not mail_blocked:
                        token = secrets.token_urlsafe(32)
                        c.execute('DELETE FROM reset_tokens WHERE user_id=?', (row['id'],))
                        c.execute('INSERT INTO reset_tokens VALUES (?,?,?)', (digest(token),row['id'],int(time.time())+1200))
                        c.commit()
                        dispatch_security_job(lambda:deliver_reset(row['email'],token,row['id']))
                    elif os.getenv('VERCEL'):
                        # Misma espera aproximada cuando no hay nada que enviar: la latencia no revela si la cuenta existe.
                        c.commit();time.sleep(1.3+secrets.randbelow(900)/1000)
                    return self.reply(200, {'ok':True,'message':'Si el correo está asociado a una cuenta, recibirás las instrucciones para restablecer tu contraseña.'})
                if path == '/api/reset':
                    if limited(c, 'reset-use:'+digest(self.client_address[0]), 10):
                        return self.reply(429, {'error':'Demasiados intentos. Intenta más tarde.'})
                    password = str(data.get('password',''))
                    minimum=auth_policy(c)['password_min']
                    if not minimum <= len(password) <= PASSWORD_MAX:
                        return self.reply(400, {'error':f'Usa una contraseña de {minimum} a {PASSWORD_MAX} caracteres.'})
                    if 'repeat' in data and password!=data['repeat']:
                        return self.reply(400,{'error':'Las contraseñas no coinciden.'})
                    common_file=os.getenv('PASSWORD_BLOCKLIST_FILE','')
                    if common_file and password.casefold() in {line.strip().casefold() for line in Path(common_file).read_text().splitlines()}:
                        return self.reply(400,{'error':'Esta contraseña es demasiado común. Elige otra frase de contraseña.'})
                    token = str(data.get('token',''))
                    row = c.execute('SELECT t.user_id,u.email FROM reset_tokens t JOIN users u ON u.id=t.user_id WHERE token_hash=? AND expires>? AND u.active=1', (digest(token),int(time.time()))).fetchone()
                    if not row:
                        return self.reply(400, {'error':'El enlace no es válido o ha caducado.'})
                    c.execute('UPDATE users SET password_hash=? WHERE id=?', (password_hash(password),row['user_id']))
                    c.execute('DELETE FROM reset_tokens WHERE user_id=?', (row['user_id'],))
                    c.execute('DELETE FROM sessions WHERE user_id=?', (row['user_id'],))
                    trusted_devices.revoke_all(c,row['user_id'],'Contraseña restablecida')
                    c.execute('DELETE FROM attempts WHERE bucket IN (?,?)',('login-user:'+digest(row['email'].casefold()),'login-user:'+digest(c.execute('SELECT username FROM users WHERE id=?',(row['user_id'],)).fetchone()[0].casefold())))
                    audit(c, row['user_id'], 'password_reset')
                    if c.execute("SELECT 1 FROM audit WHERE action='account_created' AND entity_id=?",(row['user_id'],)).fetchone() and not c.execute("SELECT 1 FROM audit WHERE action='account_activated' AND entity_id=?",(row['user_id'],)).fetchone():audit(c,None,'account_activated',row['user_id'])
                    c.commit()
                    dispatch_security_job(lambda:deliver_change_notice(row['email'],row['user_id']))
                    return self.reply(200, {'ok':True})
                user, token = self.session(c)
                if not user:
                    return self.reply(401, {'error':'Inicia sesión para continuar.'})
                if not hmac.compare_digest(self.headers.get('X-CSRF-Token',''), user['csrf']):
                    return self.reply(403, {'error':'La sesión de seguridad no es válida. Recarga la página.'})
                if path=='/api/me/language':
                    # Idioma de la interfaz de la propia cuenta (1.5.273): solo valores conocidos; se sincroniza entre equipos.
                    lang=str(data.get('lang',''))
                    if lang not in UI_LANGUAGES:return self.reply(400,{'error':'Idioma no disponible.'})
                    c.execute("INSERT INTO system_state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",('ui_lang:'+str(user['id']),lang));audit(c,user['id'],'ui_language')
                    return self.reply(200,{'ok':True,'lang':lang})
                if path=='/api/auth/policy':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede configurar la seguridad.'})
                    bounds={'lockout_seconds':(900,86400),'session_hours':(1,8),'remember_days':(1,30),'password_min':(6,128)}
                    try:
                        values={key:int(data[key]) for key in bounds}
                        if any(not low<=values[key]<=high for key,(low,high) in bounds.items()):raise ValueError()
                    except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Revisa los límites de seguridad permitidos.'})
                    for key,value in values.items():c.execute('INSERT INTO auth_policy VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,value))
                    audit(c,user['id'],'auth_policy_updated')
                    return self.reply(200,{'ok':True})
                if path.startswith('/api/backups/'):
                    # 1.5.312 · Respaldos en Google Drive: asistente (cliente OAuth), conectar/desconectar, verificar conexión, crear carpeta,
                    # respaldo ahora, verificar integridad y restauración de prueba (aislada). Todo en el servidor; nunca se pide la contraseña de Google.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona los respaldos.'})
                    import gdrive_backup
                    try:
                        if path=='/api/backups/google/app':
                            if str(data.get('action',''))=='clear':gdrive_backup.clear_app_config(c);audit(c,user['id'],'gdrive_app_cleared')
                            else:gdrive_backup.save_app_config(c,data,user['id']);audit(c,user['id'],'gdrive_app_saved')
                            return self.reply(200,{'ok':True,'backups':gdrive_backup.overview(c)})
                        if path=='/api/backups/google/connect':
                            url=gdrive_backup.start_link(c,user['id']);audit(c,user['id'],'gdrive_link_started')
                            return self.reply(200,{'ok':True,'url':url})
                        if path=='/api/backups/google/disconnect':
                            gdrive_backup.unlink(c);audit(c,user['id'],'gdrive_unlinked')
                            return self.reply(200,{'ok':True,'backups':gdrive_backup.overview(c)})
                        if path=='/api/backups/google/check':
                            c.commit();gdrive_backup.check_connection(c);audit(c,user['id'],'gdrive_checked')
                            return self.reply(200,{'ok':True,'backups':gdrive_backup.overview(c)})
                        if path=='/api/backups/google/folder':
                            c.commit();gdrive_backup.create_folder(c);audit(c,user['id'],'gdrive_folder')
                            return self.reply(200,{'ok':True,'backups':gdrive_backup.overview(c)})
                        if path=='/api/backups/run':
                            kind=str(data.get('kind','respaldo'))
                            if kind=='restauracion' and str(data.get('confirm',''))!='RESTAURAR':
                                return self.reply(400,{'error':'Escribe RESTAURAR para confirmar la restauración de prueba (aislada).'})
                            audit(c,user['id'],'backup_requested_'+kind);c.commit()
                            try:run=gdrive_backup.request_run(c,user['id'],kind,str(data.get('file',''))[:120])
                            except gdrive_backup.BackupError as error:return self.reply(error.status,{'error':str(error),'backups':gdrive_backup.overview(c)})
                            return self.reply(200,{'ok':True,'run':run,'backups':gdrive_backup.overview(c)})
                        return self.reply(404,{'error':'No encontrado.'})
                    except gdrive_backup.BackupError as error:
                        return self.reply(error.status,{'error':str(error),'fields':getattr(error,'fields',{}),'backups':gdrive_backup.overview(c)})
                proof_post=re.fullmatch(r'/api/payments/proofs/([0-9]{1,9})',path)
                if proof_post or path=='/api/payments/reminder-days':
                    # Verificación administrativa de comprobantes: confirmar registra el pago una sola vez y lo vincula.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración verifica comprobantes.'})
                    import payment_delivery
                    now=reception_now()
                    try:
                        if not proof_post:
                            payment_delivery.set_reminder_days(c,data.get('days',''),user);audit(c,user['id'],'payment_reminder_days')
                            return self.reply(200,{'ok':True,'days':payment_delivery.reminder_days(c)})
                        proof=payment_delivery.get_proof(c,int(proof_post[1]));result=payment_delivery.review(c,proof['id'],data,user,now)
                    except payment_delivery.PaymentError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    order_workspace.event(c,proof['order_id'],user['id'],now,'payment','Comprobante '+proof['code']+' del presupuesto '+proof['quote_code']+': '+payment_delivery.PROOF_STATUS[result['status']].lower()+'.')
                    audit(c,user['id'],'payment_proof_'+result['status'],proof['order_id'])
                    result['mail']='not_configured'
                    if result['status'] in ('confirmado','rechazado'):
                        # La decisión ya quedó guardada: si el correo falla, no se pierde ni se repite el pago.
                        c.commit();document=order_document(c,proof['order_id']);email=(document.get('email') or '').strip()
                        if mail_pro.configured() and re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+',email):
                            subject,body=payment_delivery.client_notice(c,proof['id'],document['client'])
                            try:send_institutional(c,'quote','Estado de su pago',email,subject,body,proof['order_id'],user['id']);result['mail']='sent'
                            except mail_pro.MailError as error:print('payment-notice',error.kind,flush=True);result['mail']='failed'
                    return self.reply(200,{'ok':True,'result':result,'quote':quotes.detail(c,quotes.get(c,proof['quote_id']))})
                if path in ('/api/payments/factors/confirm','/api/payments/factors/edit'):
                    # Factores DATAFAST: confirmación y corrección administrativas, con quién, cuándo y el documento (registro que no se modifica).
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración confirma o corrige los factores.'})
                    import card_finance
                    try:result=(card_finance.confirm_factors if path.endswith('/confirm') else card_finance.edit_factor)(c,data,user,reception_now())
                    except card_finance.CardError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    audit(c,user['id'],'card_factors_confirmed' if path.endswith('/confirm') else 'card_factor_edited')
                    return self.reply(200,{'ok':True,**result})
                if path=='/api/payments/surcharge':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración configura el recargo comercial.'})
                    import card_finance
                    try:surcharge=card_finance.save_surcharge(c,data,user,reception_now())
                    except card_finance.CardError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    audit(c,user['id'],'card_surcharge_updated')
                    return self.reply(200,{'ok':True,'surcharge':surcharge})
                if path=='/api/bank-accounts':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona las cuentas bancarias.'})
                    import banking
                    now=reception_now();action=str(data.get('action','save'))
                    try:
                        if action=='save':banking.save(c,data,user,now)
                        elif action in ('activate','deactivate'):banking.set_state(c,data.get('id'),action=='activate',user,now)
                        elif action=='verify':banking.set_verified(c,data.get('id'),user,now)
                        elif action=='default':banking.set_default(c,data.get('id'),user,now)
                        else:return self.reply(400,{'error':'Acción inválida.'})
                    except banking.BankError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    audit(c,user['id'],'bank_account_'+action);return self.reply(200,{'ok':True,'rows':banking.listing(c)})
                if path=='/api/files/upload' or path.startswith('/api/caja/') or path.startswith('/api/bank/') or path.startswith('/api/vouchers') or path.startswith('/api/proformas') or path=='/api/credit-notes':
                    # Caja por sesiones, Centro bancario, vouchers, proformas y notas de crédito. Permisos en el servidor; un error deshace todo.
                    import cash,cash_sessions,banking,card_vouchers,proformas,credit_notes,invoicing
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if (path.startswith('/api/bank/') or path=='/api/credit-notes') and user['role']!='administrador':return self.reply(403,{'error':'Solo administración.'})
                    now=reception_now();errors=(cash_sessions.CashError,banking.BankError,card_vouchers.VoucherError,proformas.ProformaError,credit_notes.CreditNoteError,cash.CashError)
                    attach=lambda kind:cash_sessions.store_file(c,user,str(data.get('upload_id','') or ''),str(data.get('file_name','') or ''),kind,now)
                    try:
                        if path=='/api/files/upload':return self.reply(200,{'upload_id':cash.upload_part(c,user,data,now)})
                        if path=='/api/caja/open':
                            sid=cash_sessions.open_session(c,user,data,now);audit(c,user['id'],'cash_session_opened',sid);return self.reply(200,{'ok':True,'session_id':sid})
                        if path=='/api/caja/movement':
                            mid,dup=cash_sessions.add_movement(c,user,data,now,attach('egreso' if data.get('direction')=='egreso' else 'ingreso'));return self.reply(200,{'ok':True,'id':mid,'duplicate':dup})
                        if path=='/api/caja/movement/void':cash_sessions.void_movement(c,user,data,now);return self.reply(200,{'ok':True})
                        if path=='/api/caja/count':
                            count=cash_sessions.save_count(c,user,data,now);return self.reply(200,{'ok':True,'count':count})
                        if path=='/api/caja/close':
                            result=cash_sessions.close(c,user,data,now);audit(c,user['id'],'cash_session_closed',int(data.get('session_id')));return self.reply(200,{'ok':True,**result})
                        if path=='/api/caja/review':cash_sessions.review(c,user,data,now);return self.reply(200,{'ok':True})
                        found_m=re.fullmatch(r'/api/caja/sessions/([0-9]{1,9})/email',path)
                        if found_m:
                            sender=lambda conn,kind,title,to,subject,body,files:send_institutional(conn,kind,title,to,subject,body,None,user['id'],attachments=files,review=False)
                            result=cash_sessions.email_report(c,user,int(found_m[1]),data,now,sender);audit(c,user['id'],'cash_report_email');return self.reply(200,result)
                        if path=='/api/caja/reopen':return self.reply(200,{'ok':True,**cash_sessions.reopen(c,user,data,now)})
                        if path=='/api/caja/adjust':return self.reply(200,{'ok':True,'id':cash_sessions.adjust(c,user,data,now)})
                        if path=='/api/caja/void':cash_sessions.void_session(c,user,data,now);return self.reply(200,{'ok':True})
                        if path=='/api/caja/assign':cash_sessions.assign_incident(c,user,data,now);return self.reply(200,{'ok':True})
                        if path=='/api/caja/registers':return self.reply(200,{'ok':True,'id':cash_sessions.save_register(c,data,user,now)})
                        if path=='/api/caja/denominations':
                            if data.get('action')=='batch':return self.reply(200,{'ok':True,'changed':cash_sessions.set_denominations(c,data,user,now)})
                            cash_sessions.set_denomination(c,data,user,now);return self.reply(200,{'ok':True})
                        if path=='/api/caja/config':return self.reply(200,{'ok':True,'settings':cash_sessions.save_settings(c,data,user,now)})
                        if path in ('/api/bank/statements/preview','/api/bank/statements/import','/api/bank/statements/resolve','/api/bank/statements/reconcile-safe'):
                            import bank_reconciliation as recon
                            try:
                                if path.endswith('/preview'):return self.reply(200,recon.preview(c,user,data))
                                if path.endswith('/import'):result=recon.import_statement(c,user,data,now)
                                elif path.endswith('/resolve'):result=recon.resolve(c,user,data,now)
                                else:result=recon.reconcile_safe(c,user,data,now)
                            except recon.ReconError as error:
                                c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                            audit(c,user['id'],'bank_statement_'+path.rsplit('/',1)[-1].replace('-','_'));c.commit()
                            return self.reply(200,result)
                        if path=='/api/bank/transfers':
                            tid=banking.register_transfer(c,data,user,now,file_id=attach('transferencia'));return self.reply(200,{'ok':True,'id':tid})
                        found=re.fullmatch(r'/api/bank/transfers/([0-9]{1,9})',path)
                        if found:banking.transfer_action(c,found[1],str(data.get('action','')),data.get('note',''),user,now);return self.reply(200,{'ok':True})
                        if path=='/api/vouchers':
                            vid=card_vouchers.register(c,data,user,now,attach('voucher'));return self.reply(200,{'ok':True,'id':vid,'code':card_vouchers.get(c,vid)['code']})
                        found=re.fullmatch(r'/api/vouchers/([0-9]{1,9})',path)
                        if found:
                            action=str(data.get('action',''))
                            if action=='corregir':card_vouchers.correct(c,found[1],data,user,now)
                            else:card_vouchers.move(c,found[1],action,data,user,now)
                            return self.reply(200,{'ok':True})
                        if path=='/api/proformas':
                            pid=proformas.save(c,data,user,now);return self.reply(200,{'ok':True,'id':pid,**proformas.detail(c,pid,now)})
                        found=re.fullmatch(r'/api/proformas/([0-9]{1,9})',path)
                        if found:
                            pid=int(found[1]);action=str(data.get('action',''))
                            if action=='save':proformas.save(c,data,user,now,pid)
                            elif action=='payment_accounts':
                                # Smart Payment Delivery: cuentas que verá el cliente en esta proforma; no cambia anticipos ni importes.
                                import payment_delivery
                                try:payment_delivery.save_terms(c,'proforma',pid,{'accounts':data.get('accounts',''),'main':data.get('main','')},user,now)
                                except payment_delivery.PaymentError as error:
                                    c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                                audit(c,user['id'],'proforma_payment_accounts',pid)
                            elif action=='send':
                                c.commit();c.execute('BEGIN IMMEDIATE')
                                token=proformas.send(c,pid,user,now,str(data.get('recipient','') or ''));link=smart_links.url('proforma', token)
                                result=proformas.detail(c,pid,now);c.commit()
                                customer=result['proforma']
                                instruction=public_identity.instruction(public_identity.kind(customer['client_identification'],customer['client_document_type']))
                                return self.reply(200,{'ok':True,'link':link,'link_token':token,'identity_instruction':instruction,**result})
                            elif action in ('mail_preview','mail_send'):
                                import proforma_mail
                                if not mail_allowed(user):return self.reply(403,{'error':'Mail Pro requiere configuración y permiso de correo.'})
                                token=data.get('link_token')
                                if not isinstance(token,str):return self.reply(400,{'error':'Enlace de proforma inválido.'})
                                row,key,preview=proforma_mail.prepare(c,pid,token,now)
                                if action=='mail_preview':
                                    return self.reply(200,preview)
                                if preview['status']=='sent':
                                    return self.reply(200,{'status':'accepted','message_id':preview['message_id'],'duplicate':True})
                                if preview['status']=='sending':
                                    return self.reply(409,{'error':'El correo sigue en envío o falta confirmar la respuesta SMTP. Consulta Mail Pro antes de generar otro enlace.','kind':'sin_confirmacion'})
                                recipient=proforma_mail.recipient_address(data.get('recipient'))
                                if recipient.casefold()!=preview['recipient'].strip().casefold() and data.get('confirm_recipient') is not True:
                                    return self.reply(400,{'error':'Confirma que este destinatario está autorizado para recibir la proforma.'})
                                body=str(data.get('body','')).strip()
                                if not 1<=len(body)<=4000:return self.reply(400,{'error':'Escribe un mensaje de hasta 4.000 caracteres.'})
                                if limited(c,'mail-send:'+str(user['id']),40,3600):return self.reply(429,{'error':'Alcanzaste el límite de envíos por hora.'})
                                body+='\n\nEnlace privado para consultar y aprobar la proforma:\n\n'+preview['link']+'\n\n'+preview['instruction']
                                pdf=proformas.pdf(c,pid,now,public=True)
                                attached={'name':preview['filename'],'type':'application/pdf','data':base64.b64encode(pdf).decode('ascii')}
                                try:
                                    result=send_institutional(c,proforma_mail.KIND,'Proforma '+row['code'],recipient,preview['subject'],body,row['order_id'],
                                                              user['id'],attachments=[attached],review=False,private=(preview['link'],token),outbox_key=key)
                                except mail_pro.MailError as error:
                                    proformas.event(c,pid,'correo','Mail Pro · '+recipient+' · '+str(error),reception_now(),user)
                                    return self.reply(502,{'error':str(error),'kind':error.kind})
                                proformas.event(c,pid,'correo','Mail Pro · '+recipient+' · Aceptado por el servidor.',reception_now(),user)
                                return self.reply(200,{'status':'accepted','message_id':result['message_id']})
                            elif action in ('whatsapp_preview','whatsapp_send','whatsapp_consent','whatsapp_status'):
                                import proforma_whatsapp
                                token=data.get('link_token')
                                if not isinstance(token,str):return self.reply(400,{'error':'Enlace de proforma inválido.'})
                                if action=='whatsapp_preview':
                                    return self.reply(200,proforma_whatsapp.prepare(c,pid,token,now,public_base_url()))
                                if action=='whatsapp_status':
                                    return self.reply(200,{'delivery':proforma_whatsapp.delivery_status(c,pid,token,now)})
                                if action=='whatsapp_consent':
                                    result=proforma_whatsapp.register_consent(c,pid,token,data,user,now)
                                    audit(c,user['id'],'whatsapp_proforma_consent_'+result['consent']['state'],pid)
                                    return self.reply(200,result)
                                return self.reply(200,{'delivery':proforma_whatsapp.send(c,pid,token,data,user,now,public_base_url())})
                            elif action=='decide':proformas.staff_decide(c,pid,data,user,now)
                            elif action in ('link','unlink'):
                                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración vincula proformas con órdenes.'})
                                if action=='link':proformas.link_order(c,pid,data,user,now)
                                else:proformas.unlink_order(c,pid,data,user,now)
                            elif action=='version':pid=proformas.new_version(c,pid,user,now)
                            elif action=='cancel':proformas.cancel(c,pid,data,user,now)
                            elif action=='convert':
                                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración genera facturas.'})
                                c.commit();c.execute('BEGIN IMMEDIATE');invoice_id=proformas.convert(c,pid,user,now,data.get('units'),str(data.get('accept_overlap',''))=='1');c.commit();return self.reply(200,{'ok':True,'invoice_id':invoice_id,**invoicing.detail(c,invoice_id)})
                            elif action=='advance':
                                proformas.add_advance(c,pid,data,user,now,attach('anticipo'))
                            elif action=='void_advance':proformas.void_advance(c,data.get('advance_id'),data,user,now)
                            elif action=='checkout':
                                if user['role']!='administrador':return self.reply(403,{'error':'Solo administración genera facturas.'})
                                c.commit();c.execute('BEGIN IMMEDIATE')  # exclusiva: dos ventas simultáneas no toman la misma existencia
                                invoice_id=proformas.checkout(c,pid,data,user,now);c.commit()
                                emit_error=''
                                if str(data.get('consumer_final',''))=='1':
                                    # Consumidor final solo hasta el límite legal (lo comprueba el servidor); si no procede, se informa y no se emite.
                                    c.execute('BEGIN IMMEDIATE')
                                    try:invoicing.set_buyer(c,invoice_id,{'consumer_final':'1'},user,now);c.commit()
                                    except invoicing.InvoiceError as error:c.rollback();emit_error=str(error);data=dict(data,emit='')
                                if str(data.get('emit',''))=='1':
                                    # Emisión en el ambiente de PRUEBAS; si falta algún dato, la factura queda en borrador y se informa el motivo.
                                    c.execute('BEGIN IMMEDIATE')
                                    try:invoicing.emit(c,invoice_id,user,now);c.commit()
                                    except invoicing.InvoiceError as error:c.rollback();emit_error=str(error)
                                audit(c,user['id'],'invoice_direct',invoice_id);c.commit()
                                return self.reply(200,{'ok':True,'invoice_id':invoice_id,'emit_error':emit_error,**invoicing.detail(c,invoice_id)})
                            else:return self.reply(400,{'error':'Acción no válida.'})
                            return self.reply(200,{'ok':True,'id':pid,**proformas.detail(c,pid,now)})
                        if path=='/api/credit-notes':
                            invoice_id=str(data.get('invoice_id',''))
                            if not invoice_id.isdigit():return self.reply(400,{'error':'Solicitud inválida.'})
                            nid=credit_notes.create(c,int(invoice_id),data,user,now);audit(c,user['id'],'credit_note_test',nid);return self.reply(200,{'ok':True,'id':nid,**credit_notes.detail(c,nid)})
                    except errors as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':getattr(error,'fields',{}),**getattr(error,'extra',{})})
                    return self.reply(404,{'error':'No encontrado.'})
                if path.startswith('/api/cash/'):
                    # Caja: cada persona cierra la suya; los depósitos se confirman a mano y solo administración concilia.
                    import cash,invoicing
                    if invoicing.TEST_MODE and user['role']!='administrador':return self.reply(403,{'error':'La caja está en modo de pruebas: por ahora solo administración puede usarla.'})
                    now=reception_now()
                    try:
                        if path=='/api/cash/close':
                            c.commit();c.execute('BEGIN IMMEDIATE');closing=cash.close(c,user,data.get('day'),data,now);c.commit();audit(c,user['id'],'cash_closed',closing)
                            return self.reply(200,cash.day_view(c,user,user['id'],data.get('day'),now))
                        if path=='/api/cash/upload':
                            upload_id=cash.upload_part(c,user,data,now);return self.reply(200,{'ok':True,'upload_id':upload_id})
                        if path=='/api/cash/deposits':
                            closing=c.execute('SELECT user_id,day FROM cash_closings WHERE id=?',(str(data.get('closing_id','')),)).fetchone() if str(data.get('closing_id','')).isdigit() else None
                            if not closing:return self.reply(404,{'error':'Cierre no encontrado.'})
                            c.commit();c.execute('BEGIN IMMEDIATE');cash.add_deposit(c,user,int(data['closing_id']),data,now);c.commit();audit(c,user['id'],'cash_deposit_added')
                            return self.reply(200,cash.day_view(c,user,closing['user_id'],closing['day'],now))
                        found=re.fullmatch(r'/api/cash/deposits/([0-9]{1,9})',path)
                        if found:
                            deposit_id=int(found[1]);action=str(data.get('action',''))
                            if action=='confirm':c.commit();c.execute('BEGIN IMMEDIATE');cash.confirm_deposit(c,user,deposit_id,data,now);c.commit()
                            elif action=='reconcile':cash.reconcile(c,user,deposit_id,now)
                            elif action=='void':cash.void(c,user,deposit_id,data.get('reason',''),now)
                            else:return self.reply(400,{'error':'Acción inválida.'})
                            audit(c,user['id'],'cash_deposit_'+action,deposit_id)
                            closing=c.execute('SELECT k.user_id,k.day FROM cash_deposits d JOIN cash_closings k ON k.id=d.closing_id WHERE d.id=?',(deposit_id,)).fetchone()
                            return self.reply(200,cash.day_view(c,user,closing['user_id'],closing['day'],now))
                        return self.reply(404,{'error':'No encontrado.'})
                    except cash.CashError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    except sqlite3.IntegrityError:
                        c.rollback();return self.reply(409,{'error':'El registro ya existe (por ejemplo, el mismo comprobante en la misma cuenta).'})
                if path.startswith('/api/sales/'):
                    # Centro de Ventas: pedidos comerciales y paso de una orden a facturación, cada uno en una transacción exclusiva.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona las ventas.'})
                    import sales_center
                    now=reception_now()
                    try:
                        c.commit();c.execute('BEGIN IMMEDIATE')
                        found=re.fullmatch(r'/api/sales/requests/([0-9]{1,9})',path)
                        if path=='/api/sales/requests':rid=sales_center.save_request(c,data,user,now)
                        elif found:rid=sales_center.request_action(c,found[1],data,user,now)
                        elif path=='/api/sales/from-order':
                            invoice_id=sales_center.from_order(c,data.get('order_code'),user,now);c.commit();audit(c,user['id'],'sales_from_order',invoice_id)
                            return self.reply(200,{'ok':True,'invoice_id':invoice_id})
                        else:c.rollback();return self.reply(404,{'error':'No encontrado.'})
                        c.commit();audit(c,user['id'],'sales_request',rid);return self.reply(200,{'ok':True,'id':rid,**sales_center.request_detail(c,rid)})
                    except sales_center.SalesError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                found=re.fullmatch(r'/api/orders/([0-9]{1,9})/parts',path)
                if found:
                    # Registrar un repuesto usado en la orden: la salida «uso en orden» del inventario (una por producto y orden; consume su reserva
                    # si la hay). Misma transacción exclusiva que el inventario y mismas reglas: nunca existencias negativas ni dos descuentos.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona los repuestos del inventario.'})
                    import inventory,inventory_center as center
                    now=reception_now()
                    try:
                        c.commit();c.execute('BEGIN IMMEDIATE')
                        order=c.execute('SELECT id,code FROM orders WHERE id=?',(int(found[1]),)).fetchone()
                        if not order:c.rollback();return self.reply(404,{'error':'Orden no encontrada.'})
                        body={k:data.get(k) for k in ('item_id','quantity','unit_ids','reservation_id','request_key','note')}
                        result=center.exit_stock(c,dict(body,reason='uso_orden',order_code=order['code']),user,now)
                        c.commit();audit(c,user['id'],'order_part_used',order['id']);c.commit()
                        return self.reply(200,{'ok':True,'movement_id':result['movement_id'],**center.order_parts(c,order['id'])})
                    except inventory.InventoryError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    except sqlite3.IntegrityError:
                        c.rollback();return self.reply(409,{'error':'Esta orden ya registró la salida de ese producto: no se descuenta dos veces.'})
                if path.startswith('/api/inventory'):
                    # Inventario: cada operación en una transacción exclusiva, para que dos salidas simultáneas no dejen existencias negativas.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona el inventario.'})
                    import inventory
                    now=reception_now();action=str(data.get('action',''))
                    try:
                        c.commit();c.execute('BEGIN IMMEDIATE')
                        if path=='/api/inventory/items':
                            if action=='save':result={'id':inventory.save_item(c,data,user,now)}
                            elif action in ('activate','deactivate'):inventory.set_active(c,data.get('id'),action=='activate',user,now);result={}
                            elif action=='move':
                                direction=1 if str(data.get('direction',''))=='in' else -1 if str(data.get('direction',''))=='out' else 0
                                if not direction:c.rollback();return self.reply(400,{'error':'Indica si es entrada o salida.'})
                                reason=str(data.get('reason',''))
                                if reason not in (inventory.MANUAL_IN if direction==1 else inventory.MANUAL_OUT):c.rollback();return self.reply(400,{'error':'Motivo no válido.','fields':{'reason':'Motivo no válido.'}})
                                key=str(data.get('request_key',''))[:64] or None
                                result={'movement':inventory.move(c,data.get('id'),direction,reason,data.get('quantity'),data.get('cost','0') or '0',user,now,note=data.get('note',''),request_key=key)}
                            else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                        elif path=='/api/inventory/suppliers':
                            if action=='save':result={'id':inventory.save_supplier(c,data,user,now)}
                            elif action in ('activate','deactivate'):inventory.set_supplier_active(c,data.get('id'),action=='activate',user,now);result={}
                            else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                        elif path in ('/api/inventory/purchases/xml','/api/inventory/purchases/from-xml'):
                            import purchase_intake
                            try:raw=base64.b64decode(str(data.get('file','')),validate=True)
                            except ValueError:c.rollback();return self.reply(400,{'error':'El archivo no se pudo leer.'})
                            if path.endswith('/xml'):
                                preview=purchase_intake.analyze(c,raw);c.rollback()  # la vista previa no escribe nada
                                return self.reply(200,preview)
                            result={'id':purchase_intake.create_from_xml(c,raw,data,user,now)}
                        elif re.fullmatch(r'/api/inventory/suppliers/([0-9]{1,9})',path):
                            import purchase_intake
                            supplier_ref=path.rsplit('/',1)[1]
                            if action=='attach':result={'file_id':purchase_intake.attach_supplier(c,supplier_ref,data,user,now)}
                            else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                        elif re.fullmatch(r'/api/inventory/files/([0-9]{1,9})',path):
                            import purchase_intake
                            if action!='discard':c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                            purchase_intake.discard_file(c,path.rsplit('/',1)[1],data.get('reason'),user,now);result={}
                        elif path=='/api/inventory/purchases':
                            if action!='save':c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                            result={'id':inventory.save_purchase(c,data,user,now)}
                        elif path in ('/api/inventory/categories','/api/inventory/brands','/api/inventory/families'):
                            import inventory_center as center
                            kind=path.rsplit('/',1)[1]
                            save={'categories':center.save_category,'brands':center.save_brand,'families':center.save_family}[kind]
                            toggle={'categories':center.set_category_active,'brands':center.set_brand_active,'families':center.set_family_active}[kind]
                            if action=='save':result={'id':save(c,data,user,now)}
                            elif action in ('activate','deactivate'):toggle(c,data.get('id'),action=='activate',user,now);result={}
                            else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                        elif path=='/api/inventory/products':
                            import inventory_center as center
                            if action=='save':
                                result={'id':center.save_product(c,data,user,now)}
                                linked=c.execute('SELECT catalog_id FROM inventory_items WHERE id=?',(result['id'],)).fetchone()
                                result['catalog_id']=linked[0] if linked else None
                                # Smart Catalog: lo creado desde Inventario es permanente (si el artículo aún no tiene perfil).
                                try:
                                    import catalog_smart as catalog_smart_
                                    if linked and linked[0] and catalog_smart_.installed(c) and not c.execute('SELECT 1 FROM catalog_profiles WHERE item_id=?',(linked[0],)).fetchone():
                                        catalog_smart_.record_creation(c,linked[0],{'mode':'permanente','model':data.get('model','')},user,now,'inventario')
                                except Exception as error:print('catalog profile inventory',type(error).__name__,flush=True)
                            elif action=='pricing':result={'product':center.save_pricing(c,data.get('id'),data,user,now)}
                            elif action in ('alerts_on','alerts_off'):center.set_alerts(c,data.get('id'),action=='alerts_on',user,now);result={}
                            else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                        elif path=='/api/inventory/reinitialize':
                            import inventory_center as center
                            result=center.reinitialize(c,data,user,now)
                        elif path=='/api/inventory/archive':
                            import inventory_center as center
                            result=center.archive(c,data,user,now)
                        elif path=='/api/inventory/cost-correction':
                            import inventory_center as center
                            result={'product':center.correct_cost(c,data.get('movement_id'),data.get('cost'),data.get('reason'),user,now,data.get('document',''))}
                        elif path=='/api/inventory/register':
                            import inventory_center as center
                            result=center.register(c,data,user,now)
                        elif path=='/api/inventory/exit':
                            import inventory_center as center
                            result=center.exit_stock(c,data,user,now)
                        elif path=='/api/inventory/delivery':
                            import inventory_center as center
                            result={'units':center.register_delivery(c,data.get('unit_ids'),data.get('delivered_at'),user,now)}
                        elif re.fullmatch(r'/api/inventory/units/([0-9]{1,9})',path):
                            import inventory_center as center
                            import purchase_intake
                            unit_ref=path.rsplit('/',1)[1]
                            if action=='serial':result={'id':center.set_serial(c,unit_ref,data.get('serial'),data.get('reason'),user,now)}
                            elif action=='edit':result={'id':purchase_intake.edit_unit(c,unit_ref,data,user,now)}
                            elif action=='discard':result={'movement':purchase_intake.discard_unit(c,unit_ref,data.get('reason'),user,now)}
                            elif action=='reenter':result={'id':purchase_intake.reenter_unit(c,unit_ref,data,user,now)}
                            elif action=='restore':result={'movement':purchase_intake.restore_unit(c,unit_ref,data,user,now)}
                            elif action=='release':result={'id':purchase_intake.release_serial(c,unit_ref,data.get('reason'),user,now)}
                            elif action=='purchase_warranty':
                                import inventory_warranties
                                result=inventory_warranties.set_purchase(c,unit_ref,data,user,now)
                            elif action=='claim':
                                import inventory_warranties
                                result=inventory_warranties.open_claim(c,unit_ref,data,user,now)
                            else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                        elif path=='/api/inventory/reservations':
                            import inventory_center as center
                            if action=='reserve':result={'id':center.reserve(c,data,user,now)}
                            elif action=='release':center.release(c,data.get('id'),user,now);result={}
                            else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                        elif path=='/api/inventory/counts' or re.fullmatch(r'/api/inventory/counts/([0-9]{1,9})',path):
                            # Conteo físico: registrar no cambia existencias; solo «approve» genera movimientos compensatorios auditados.
                            import inventory_counts
                            inventory_counts.require(c)
                            if path=='/api/inventory/counts':result=inventory_counts.create(c,data,user,now)
                            else:
                                count_id=int(path.rsplit('/',1)[1])
                                if action=='record':result=inventory_counts.record(c,count_id,data,user,now)
                                elif action=='submit':result=inventory_counts.submit(c,count_id,user,now)
                                elif action in ('approve','reject','void'):result=inventory_counts.decide(c,count_id,data,user,now)
                                else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                        elif re.fullmatch(r'/api/inventory/warranty-claims/([0-9]{1,9})',path):
                            import inventory_warranties
                            result=inventory_warranties.update_claim(c,path.rsplit('/',1)[1],data,user,now)
                        elif path=='/api/inventory/transfer':
                            import inventory_center as center
                            result={'moved':center.transfer(c,data,user,now)}
                        elif path=='/api/inventory/licenses/classify':
                            import inventory_center as center
                            result={'id':center.classify_license(c,data,user,now)}
                        elif path in ('/api/inventory/import/preview','/api/inventory/import/commit'):
                            import inventory_center as center
                            try:raw=base64.b64decode(str(data.get('file','')),validate=True)
                            except ValueError:c.rollback();return self.reply(400,{'error':'El archivo no se pudo leer.'})
                            if path.endswith('preview'):c.rollback();return self.reply(200,center.import_analyze(c,raw,str(data.get('name',''))[:120]))
                            result=center.import_commit(c,raw,str(data.get('name',''))[:120],str(data.get('sha','')),user,now)
                        elif re.fullmatch(r'/api/inventory/purchases/([0-9]{1,9})',path):
                            purchase_id=path.rsplit('/',1)[1]
                            import purchase_intake
                            result={'id':int(purchase_id)}
                            if action=='receive':inventory.receive(c,purchase_id,user,now)
                            elif action=='void':inventory.void_purchase(c,purchase_id,data.get('reason',''),user,now)
                            elif action=='header':purchase_intake.update_header(c,purchase_id,data,user,now)
                            elif action=='reverse':purchase_intake.reverse_line(c,purchase_id,data.get('line_id'),data.get('quantity'),data.get('unit_ids'),data.get('reason'),user,now)
                            elif action=='cost':purchase_intake.correct_line_cost(c,purchase_id,data.get('line_id'),data.get('cost'),data.get('reason'),user,now)
                            elif action=='add_line':purchase_intake.add_line(c,purchase_id,data,user,now)
                            elif action=='attach':purchase_intake.attach(c,purchase_id,data,user,now)
                            elif action=='reenter':result={'id':purchase_intake.reenter(c,purchase_id,user,now)}
                            else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                        else:c.rollback();return self.reply(404,{'error':'No encontrado.'})
                        c.commit();audit(c,user['id'],'inventory_'+(action or 'save'));return self.reply(200,{'ok':True,**result})
                    except inventory.InventoryError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    except sqlite3.IntegrityError:
                        c.rollback();return self.reply(409,{'error':'El registro ya existe (por ejemplo, el mismo documento ya movió este artículo).'})
                if path.startswith('/api/invoicing'):
                    # Facturación electrónica (solo ambiente de pruebas). Todas las reglas se comprueban aquí, no en el navegador.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la facturación electrónica.'})
                    import invoicing,invoice_documents as docs
                    now=reception_now()
                    if path=='/api/invoicing/advances/refund':
                        # ADI Advance Payments 5.0: devolución autorizada (solo administración, confirmada, atómica e idempotente).
                        import advance_center
                        try:out=advance_center.refund(c,user,data,now)
                        except advance_center.AdvanceError as error:c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                        if not out.get('repeated'):audit(c,user['id'],'advance_refund',out['id'])
                        c.commit();return self.reply(200,out)
                    if path=='/api/invoicing/fiscal-status':
                        # Smart Fiscal Status 5.0: comprobación de SOLO LECTURA con AZUR (GET /secuenciales), como mucho una por minuto.
                        import fiscal_status
                        try:
                            if data.get('action')=='interval':fiscal_status.set_interval(c,data.get('minutes'));audit(c,user['id'],'fiscal_status_interval');c.commit();return self.reply(200,fiscal_status.status(c,now))
                            if data.get('action')=='check':
                                if limited(c,'fiscal-check:'+str(user['id']),limit=30,window=3600):return self.reply(429,{'error':'Demasiadas comprobaciones. Intenta en unos minutos.'})
                                c.commit();result=fiscal_status.check(c,now);c.commit();return self.reply(200,result)
                        except fiscal_status.FiscalStatusError as error:return self.reply(error.status,{'error':str(error)})
                        return self.reply(400,{'error':'Acción no válida.'})
                    try:
                        if path=='/api/invoicing/settings':
                            saved=invoicing.save_settings(c,data,user,now);audit(c,user['id'],'invoicing_settings');return self.reply(200,{'ok':True,'settings':saved})
                        if path=='/api/invoicing/policies':
                            action=str(data.get('action',''));c.commit();c.execute('BEGIN IMMEDIATE')
                            if action=='save':result={'id':docs.save_policy(c,data,user,now)}
                            elif action=='discard':docs.discard_policy(c,data.get('id'));result={}
                            elif action=='publish':result={'id':docs.publish_policy(c,data.get('id'),data,user,now)}
                            elif action=='settings':result={'settings':docs.save_settings(c,data,user,now)}
                            else:c.rollback();return self.reply(400,{'error':'Acción inválida.'})
                            c.commit();audit(c,user['id'],'sales_policy_'+action);return self.reply(200,{'ok':True,**result,**docs.policies(c)})
                        if path=='/api/invoicing/sequence-start':
                            # Último secuencial del sistema anterior (producción): solo administración, con confirmación y antes de la primera emisión real.
                            import invoicing
                            try:result=invoicing.set_production_start(c,user,data,now)
                            except invoicing.InvoiceError as error:return self.reply(error.status,{'error':str(error)})
                            audit(c,user['id'],'invoice_sequence_start %s last=%s'%(result['point'],result['last_number']));c.commit()
                            return self.reply(200,result)
                        if path=='/api/invoicing/emission-lock':
                            # Bloqueo de emisión (1.5.319): cerrar siempre; abrir solo administración, con confirmación escrita y motivo.
                            import emission_lock
                            try:result=emission_lock.set_state(c,user,data,now)
                            except PermissionError as error:return self.reply(403,{'error':str(error)})
                            except ValueError as error:return self.reply(400,{'error':str(error)})
                            audit(c,user['id'],'emission_lock_'+('closed' if result['db_locked'] else 'opened'));c.commit()
                            return self.reply(200,result)
                        found=re.fullmatch(r'/api/invoicing/([0-9]{1,9})/print-log',path)
                        if found or path=='/api/invoicing/print-prefs':
                            # Registra una SOLICITUD de vista, descarga o impresión (no confirma papel) y guarda las preferencias. Nunca emite ni envía.
                            import print_center
                            try:
                                if found:
                                    lid=print_center.log(c,int(found[1]),user['id'],data,now)
                                    if str(data.get('remember',''))=='1':print_center.save_prefs(c,user['id'],data)
                                    c.commit();return self.reply(200,{'ok':True,'logged':bool(lid),'history':print_center.history(c,int(found[1]))})
                                result=print_center.save_prefs(c,user['id'],data);c.commit();return self.reply(200,{'ok':True,'prefs':result})
                            except print_center.PrintError as error:return self.reply(error.status,{'error':str(error)})
                        found=re.fullmatch(r'/api/invoicing/([0-9]{1,9})/send',path)
                        if found:
                            kind=str(data.get('kind',''))
                            if kind not in ('prueba','reenvio','cliente'):return self.reply(400,{'error':'Tipo de envío no válido.'})
                            deliver=lambda kind_,title,to,subject,body,files:send_institutional(c,kind_,title,to,subject,body,None,user['id'],attachments=files,review=False,account='facturacion')
                            sent=docs.send(c,int(found[1]),kind,user,now,deliver,str(data.get('recipient','') or ''))
                            audit(c,user['id'],'invoice_documents_'+kind,int(found[1]));c.commit()
                            return self.reply(200,{'ok':True,'mail':docs.mail_log(c,int(found[1])),'skipped':bool(sent.get('skipped'))})
                        if path=='/api/invoicing/draft':
                            kind=str(data.get('kind',''));sid=str(data.get('id',''))
                            if kind not in invoicing.SOURCES or not sid.isdigit():return self.reply(400,{'error':'Solicitud inválida.'})
                            c.commit();c.execute('BEGIN IMMEDIATE')
                            invoice_id=invoicing.draft(c,kind,int(sid),user,now);c.commit();audit(c,user['id'],'invoice_draft',invoice_id)
                            return self.reply(200,invoicing.detail(c,invoice_id))
                        found=re.fullmatch(r'/api/invoicing/([0-9]{1,9})',path)
                        if found:
                            invoice_id=int(found[1]);action=str(data.get('action',''))
                            if action=='buyer':
                                try:invoicing.set_buyer(c,invoice_id,data,user,now)
                                except invoicing.InvoiceError as error:
                                    c.commit()  # el comprador queda guardado aunque falte algún dato; la emisión lo vuelve a exigir
                                    return self.reply(error.status,{'error':str(error),'fields':error.fields,**invoicing.detail(c,invoice_id)})
                                return self.reply(200,invoicing.detail(c,invoice_id))
                            if action=='emit':
                                if str(data.get('confirm',''))!='1':return self.reply(400,{'error':'Confirma la emisión antes de continuar.'})
                                c.commit();c.execute('BEGIN IMMEDIATE')
                                invoicing.emit(c,invoice_id,user,now);c.commit();audit(c,user['id'],'invoice_emitted_test' if invoicing.active_environment()==invoicing.TEST_ENVIRONMENT else 'invoice_emitted_production',invoice_id)
                                return self.reply(200,invoicing.detail(c,invoice_id))
                            if action in ('azur_send','azur_sync','azur_annul','azur_files'):
                                # AZUR firma y envía al SRI de PRUEBAS; nunca se emite dos veces (clave de idempotencia y secuencial propio).
                                import azur_invoicing
                                c.commit()
                                if action=='azur_send':result=azur_invoicing.send(c,invoice_id,user,now)
                                elif action=='azur_sync':result=azur_invoicing.sync(c,invoice_id,user,now,live=str(data.get('live',''))=='1')
                                elif action=='azur_annul':result=azur_invoicing.annul(c,invoice_id,user,now,data)
                                else:result={'files':azur_invoicing.fetch_files(c,invoice_id,azur_invoicing.az.config(),now,user)};c.commit()
                                audit(c,user['id'],'invoice_'+action,invoice_id);c.commit()
                                if result.get('newly_authorized'):result['mail']=invoice_autosend(c,invoice_id,user,now)
                                return self.reply(200,{'azur':result,**invoicing.detail(c,invoice_id)})
                            if action=='bank':
                                invoicing.set_bank(c,invoice_id,data.get('bank_account_id'),user,now);return self.reply(200,invoicing.detail(c,invoice_id))
                            if action=='discard':
                                released=invoicing.discard(c,invoice_id,user,now,str(data.get('reason','')));audit(c,user['id'],'invoice_discarded',invoice_id)
                                if released:audit(c,user['id'],'proforma_released',released)
                                c.commit();return self.reply(200,{**invoicing.detail(c,invoice_id),'released_proforma':released})
                            if action=='retire_test':
                                released=invoicing.retire_test(c,invoice_id,user,now,str(data.get('reason','')));audit(c,user['id'],'invoice_test_retired',invoice_id)
                                if released:audit(c,user['id'],'proforma_released',released)
                                c.commit();return self.reply(200,{**invoicing.detail(c,invoice_id),'released_proforma':released})
                            return self.reply(400,{'error':'Acción inválida.'})
                        return self.reply(404,{'error':'No encontrado.'})
                    except invoicing.InvoiceError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    except docs.DocumentError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                if path in ('/api/autocare/diagnose','/api/autocare/settings','/api/autocare/review','/api/autocare/diagnose/start','/api/autocare/diagnose/step','/api/autocare/incident','/api/autocare/check','/api/autocare/action'):
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar ADI AutoCare.'})
                    import autocare,stability
                    now=reception_now()
                    if path=='/api/autocare/diagnose/start':
                        # Diagnóstico con progreso real: el panel ejecuta cada comprobación en el servidor, una a una, y la última registra la ejecución.
                        if stability._running(c,now):return self.reply(409,{'error':'Ya hay un diagnóstico en curso.'})
                        if limited(c,'autocare-diagnose:'+str(user['id']),limit=6,window=3600):return self.reply(429,{'error':'Ya ejecutaste varios diagnósticos en la última hora. Espera unos minutos.'})
                        codes=[x.strip()[:20] for x in str(data.get('codes') or '').split(',')[:40] if x.strip()] or None
                        try:started=stability.start_manual(c,now,user['name'],str(data.get('kind') or 'completo')[:20],codes)
                        except ValueError as error:return self.reply(400,{'error':str(error)})
                        audit(c,user['id'],'autocare_diagnose');return self.reply(200,started)
                    if path=='/api/autocare/diagnose/step':
                        try:out=stability.step_manual(c,now,str(data.get('id','')),str(data.get('code','')))
                        except ValueError as error:return self.reply(409,{'error':str(error)})
                        return self.reply(200,out)
                    if path=='/api/autocare/check':
                        # Reintento de un solo servicio. Cierra su incidencia únicamente si la comprobación sale correcta.
                        if limited(c,'autocare-check:'+str(user['id']),limit=30,window=3600):return self.reply(429,{'error':'Demasiados reintentos en la última hora. Espera unos minutos.'})
                        try:result=stability.recheck(c,now,str(data.get('code',''))[:20],user['name'])
                        except ValueError as error:return self.reply(409,{'error':str(error)})
                        audit(c,user['id'],'autocare_check');return self.reply(200,{'result':result,'overview':autocare.overview(c,reception_now())})
                    if path=='/api/autocare/action':
                        # Recuperación segura: solo acciones de la lista cerrada, con confirmación expresa y verificación posterior.
                        if str(data.get('confirm',''))!='1':return self.reply(400,{'error':'Confirma la acción antes de ejecutarla.'})
                        if limited(c,'autocare-action:'+str(user['id']),limit=10,window=3600):return self.reply(429,{'error':'Demasiadas acciones en la última hora. Espera unos minutos.'})
                        try:out=autocare.run_action(c,now,str(data.get('action',''))[:30],user)
                        except ValueError as error:return self.reply(409,{'error':str(error)})
                        audit(c,user['id'],'autocare_action_'+out['action']);return self.reply(200,dict(out,overview=autocare.overview(c,reception_now())))
                    if path=='/api/autocare/incident':
                        try:item=autocare.update_incident(c,str(data.get('code','')),str(data.get('status','')),data.get('note',''),user['name'],now)
                        except LookupError as error:return self.reply(404,{'error':str(error)})
                        except ValueError as error:return self.reply(400,{'error':str(error),'fields':{'note':str(error)}})
                        audit(c,user['id'],'autocare_incident_'+item['status']);return self.reply(200,{'ok':True,'incident':item})
                    if path.endswith('diagnose'):
                        if limited(c,'autocare-diagnose:'+str(user['id']),limit=6,window=3600):return self.reply(429,{'error':'Ya ejecutaste varios diagnósticos en la última hora. Espera unos minutos.'})
                        if stability._running(c,now):return self.reply(409,{'error':'Ya hay un diagnóstico en curso.'})
                        entry=stability.run(c,now,'manual',user['name']);audit(c,user['id'],'autocare_diagnose')
                        return self.reply(200,dict(autocare.overview(c,reception_now()),ran={'passed':entry['passed'],'total':entry['total']}))
                    if path.endswith('review'):
                        autocare.mark_reviewed(c,now);audit(c,user['id'],'autocare_reviewed')
                        return self.reply(200,autocare.overview(c,now))
                    try:raw=json.loads(str(data.get('settings') or '{}'))
                    except ValueError:raw=None
                    if not isinstance(raw,dict):return self.reply(400,{'error':'Configuración no válida.'})
                    try:clean=autocare.save_settings(c,raw)
                    except ValueError as error:return self.reply(400,{'error':str(error)})
                    audit(c,user['id'],'autocare_settings')
                    return self.reply(200,{'ok':True,'settings':clean})
                if path=='/api/system/check':
                    # Solo consulta y compara; no descarga, instala ni modifica archivos.
                    try:
                        outcome=versioning.check()
                        # Se recuerda la versión posterior detectada para mostrarla en el centro de notificaciones hasta que se instale.
                        if outcome['update_available']:c.execute("INSERT INTO system_state VALUES ('available_update',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps({k:outcome['latest'][k] for k in ('version','date','summary')},ensure_ascii=False),))
                        else:c.execute("DELETE FROM system_state WHERE key='available_update'")
                        return self.reply(200,outcome)
                    except versioning.RegistryError as error:return self.reply(503,{'error':str(error)})
                if path.startswith('/api/mail/'):
                    if path=='/api/mail/test':
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede probar la conexión.'})
                        if data.get('kind')=='cpanel':
                            import cpanel
                            ok,steps,problem,kind=cpanel.diagnose(mail_pro.settings()['username'])
                            return self.reply(200,{'ok':ok,'steps':steps,'error':problem,'kind':kind})
                        try:steps=mail_pro.test_smtp() if data.get('kind')=='smtp' else mail_pro.test_imap()
                        except mail_pro.MailError as error:return self.reply(200,{'ok':False,'kind':error.kind,'error':str(error),'steps':getattr(error,'steps',[])})
                        return self.reply(200,{'ok':True,'steps':steps})
                    if not mail_allowed(user):return self.reply(403,{'error':'No tienes acceso al correo o todavía no está configurado en el servidor.'})
                    if path=='/api/mail/campaigns' or path.startswith('/api/mail/campaigns/'):
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede enviar comunicados a clientes.'})
                        import campaigns
                        now=reception_now()
                        if path=='/api/mail/campaigns':
                            try:ids=json.loads(str(data.get('client_ids') or '[]'))
                            except ValueError:ids=None
                            if not isinstance(ids,list):return self.reply(400,{'error':'Selección de clientes no válida.'})
                            status,body=campaigns.create(c,user,dict(data,client_ids=ids),now)
                            if status==201:audit(c,user['id'],'mail_campaign_draft',body['campaign']['id'])
                            return self.reply(status,body)
                        found=re.fullmatch(r'/api/mail/campaigns/(\d+)/(confirm|process|cancel)',path)
                        if not found:return self.reply(404,{'error':'Operación no disponible.'})
                        campaign=int(found[1])
                        if found[2]=='confirm':
                            # Envío masivo: exige la confirmación expresa con el número de destinatarios.
                            item=campaigns.summary(c,campaign)
                            if not item:return self.reply(404,{'error':'Comunicado no encontrado.'})
                            if data.get('confirm') is not True or str(data.get('count',''))!=str(item['total']):return self.reply(400,{'error':'Confirma el envío indicando el número de destinatarios.'})
                            status,body=campaigns.confirm(c,campaign,user,now)
                            if status==200:audit(c,user['id'],'mail_campaign_confirmed',campaign)
                            return self.reply(status,body)
                        if found[2]=='cancel':
                            status,body=campaigns.cancel(c,campaign,now);audit(c,user['id'],'mail_campaign_cancelled',campaign)
                            return self.reply(status,body)
                        sender=lambda conn,subject,text,title,email,actor,private:send_institutional(conn,'campaign',title,email,subject,text,None,actor,review=False,private=private)['archive_id']
                        return self.reply(200,{'campaign':campaigns.process(c,campaign,now,user['id'],sender)})
                    if path in ('/api/mail/deliveries/resend','/api/mail/deliveries/resolve'):
                        found=c.execute('SELECT * FROM mail_deliveries WHERE id=?',(str(data.get('id','')),)).fetchone() if str(data.get('id','')).isdigit() else None
                        if not found:return self.reply(404,{'error':'Registro de envío no encontrado.'})
                        if path.endswith('resolve'):
                            if found['status'] not in mail_tracking.INCIDENTS:return self.reply(400,{'error':'Este envío no tiene una incidencia pendiente.'})
                            c.execute("UPDATE mail_deliveries SET resolved_at=?,resolved_by=? WHERE id=? AND resolved_at=''",(reception_now().isoformat(timespec='seconds'),user['id'],found['id']));audit(c,user['id'],'mail_delivery_reviewed')
                            return self.reply(200,{'ok':True})
                        check=mail_tracking.resend_check(c,found)
                        if not check['allowed']:return self.reply(409,{'error':check['reason']})
                        try:address=mail_pro.clean_addresses(data.get('recipient',''))
                        except mail_pro.MailError as error:return self.reply(400,{'error':str(error),'fields':{'recipient':str(error)}})
                        if len(address)!=1:return self.reply(400,{'error':'Indica una sola dirección de correo.','fields':{'recipient':'Indica una sola dirección de correo.'}})
                        address=address[0]
                        if data.get('confirm') is not True:return self.reply(400,{'error':'Confirma el reenvío.'})
                        blocked=mail_tracking.blocked(c,address)
                        if blocked:return self.reply(409,{'error':blocked+' Usa otra dirección.','fields':{'recipient':'Esta dirección fue rechazada definitivamente.'}})
                        if limited(c,'mail-send:'+str(user['id']),limit=40,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de envíos por hora. Inténtalo más tarde.'})
                        # Un solo reenvío a la vez por envío: un doble clic no manda dos correos.
                        slot='mail-resend:'+str(found['id'])
                        if not claim_slot(c,slot,90):return self.reply(409,{'error':'Este envío ya se está reenviando. Espera unos segundos.'})
                        try:status,body=resend_delivery(c,found,address,user)
                        finally:release_slot(slot)
                        return self.reply(status,body)
                    if path=='/api/mail/delivery-settings':
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede cambiar las alertas.'})
                        try:raw=json.loads(str(data.get('alerts') or '{}'))
                        except ValueError:raw=None
                        if not isinstance(raw,dict):return self.reply(400,{'error':'Alertas no válidas.'})
                        clean=mail_tracking.save_settings(c,raw);audit(c,user['id'],'mail_delivery_alerts')
                        return self.reply(200,{'ok':True,'alerts':clean})
                    if path=='/api/mail/prefs':
                        # Preferencias de avisos del propio usuario: solo interruptores y volumen, con valores validados.
                        try:raw=json.loads(str(data.get('prefs') or '{}'))
                        except ValueError:raw=None
                        if not isinstance(raw,dict):return self.reply(400,{'error':'Preferencias no válidas.'})
                        clean={key:raw.get(key) is True for key in ('received','sent','error','mute','popups','desktop')}
                        try:clean['volume']=max(0.0,min(1.0,float(raw.get('volume',0.6))))
                        except (TypeError,ValueError):clean['volume']=0.6
                        c.execute("INSERT INTO system_state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",('mail_prefs:'+str(user['id']),json.dumps(clean)))
                        return self.reply(200,{'ok':True,'prefs':clean})
                    if path=='/api/mail/signature':
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede cambiar la firma.'})
                        if 'image' in data or data.get('remove_image') is True:
                            # Firma gráfica original: se guarda tal cual la sube administración (PNG o JPG) y se usa sin modificarla.
                            account=mail_pro.settings()['username'];card_key='mail_signature_card:'+account;image_key='mail_signature_image:'+account
                            row=c.execute('SELECT value FROM system_state WHERE key=?',(card_key,)).fetchone()
                            try:raw=json.loads(row['value']) if row else {}
                            except ValueError:raw={}
                            raw=dict(mail_pro.clean_signature(raw,account))
                            if data.get('remove_image') is True:
                                c.execute('DELETE FROM system_state WHERE key=?',(image_key,));raw['use_image']=False;audit(c,user['id'],'mail_signature_image_removed')
                            else:
                                try:content=base64.b64decode(str(data.get('image','')),validate=True)
                                except Exception:return self.reply(400,{'error':'La imagen no se pudo leer.'})
                                picture,problem=mail_pro.check_signature_image(content)
                                if not picture:return self.reply(400,{'error':problem})
                                c.execute("INSERT INTO system_state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(image_key,json.dumps(picture)));raw['use_image']=True;audit(c,user['id'],'mail_signature_image_updated')
                            c.execute("INSERT INTO system_state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(card_key,json.dumps(raw)))
                            return self.reply(200,{'ok':True,'card':mail_signature_card(c)})
                        if data.get('restore') is True or 'card' in data:
                            key='mail_signature_card:'+mail_pro.settings()['username']
                            if data.get('restore') is True:c.execute('DELETE FROM system_state WHERE key=?',(key,))
                            else:
                                try:raw=json.loads(str(data.get('card')))
                                except ValueError:return self.reply(400,{'error':'Firma no válida.'})
                                if not isinstance(raw,dict):return self.reply(400,{'error':'Firma no válida.'})
                                card=mail_pro.clean_signature(raw,mail_pro.settings()['username'])
                                if not card['name']:return self.reply(400,{'error':'Indica el nombre que aparece en la firma.','fields':{'name':'Completa este campo.'}})
                                c.execute("INSERT INTO system_state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,json.dumps(card)))
                            audit(c,user['id'],'mail_signature_updated')
                            return self.reply(200,{'ok':True,'card':mail_signature_card(c)})
                        text=str(data.get('signature','')).strip()
                        if len(text)>2000:return self.reply(400,{'error':'La firma admite hasta 2000 caracteres.'})
                        c.execute("INSERT INTO system_state VALUES ('mail_signature',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(text,))
                        audit(c,user['id'],'mail_signature_updated')
                        return self.reply(200,{'ok':True})
                    # Las operaciones de correo esperan a un servidor externo (IMAP/SMTP): se libera antes la base para no bloquear otros guardados.
                    c.commit()
                    client=None
                    if path in ('/api/mail/labels','/api/mail/label','/api/mail/subject'):
                        import mail_features
                        try:
                            if path=='/api/mail/labels':
                                lid=mail_features.save_label(c,data,user,reception_now());audit(c,user['id'],'mail_label_'+('deleted' if lid is None else 'updated' if str(data.get('action'))=='update' else 'created'))
                                return self.reply(200,{'ok':True,'id':lid,'labels':mail_features.labels(c)})
                            if path=='/api/mail/label':
                                return self.reply(200,{'ok':True,'labels':mail_features.tag(c,data,user,reception_now())})
                            if limited(c,'adi-write:'+str(user['id']),limit=60,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de consultas a ADI por hora. Intenta más tarde.'})
                            return self.reply(200,mail_features.suggest_subject(c,str(data.get('body',''))[:20000],str(data.get('order_code',''))))
                        except mail_features.FeatureError as error:return self.reply(error.status,{'error':str(error)})
                    try:
                        if path=='/api/mail/summary':
                            # Resumen con ADI de un mensaje o una conversación (hasta 8 mensajes). Se lee sin marcar como leído; nada se guarda.
                            import mail_features
                            uids=[int(v) for v in str(data.get('uids','')).split(',') if v.strip().isdigit()][:mail_features.SUMMARY_MESSAGES]
                            if not uids:return self.reply(400,{'error':'Elige un mensaje o una conversación.'})
                            if limited(c,'adi-write:'+str(user['id']),limit=60,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de consultas a ADI por hora. Intenta más tarde.'})
                            client=mail_pro.open_imap();folder,_=mail_pro.resolve(client,str(data.get('folder','')))
                            messages=sorted((mail_pro.read_message(client,folder['id'],uid,mark_seen=False) for uid in uids),key=lambda m:m.get('date') or '')
                            try:result=mail_features.summarize(c,messages,mail_pro.settings()['username'])
                            except mail_features.FeatureError as error:return self.reply(error.status,{'error':str(error)})
                            audit(c,user['id'],'mail_summary');return self.reply(200,result)
                        if path=='/api/mail/batch':
                            # Acciones sobre mensajes seleccionados: indicadores y movimientos reales en el servidor IMAP.
                            uids=[int(v) for v in str(data.get('uids','')).split(',') if v.strip().isdigit()]
                            if not uids or len(uids)>200:return self.reply(400,{'error':'Selecciona entre 1 y 200 mensajes.'})
                            action=str(data.get('action',''))
                            if action=='purge' and data.get('confirm') is not True:return self.reply(400,{'error':'Confirma la eliminación definitiva.'})
                            client=mail_pro.open_imap()
                            done=mail_pro.batch(client,str(data.get('folder','')),uids,action,str(data.get('target','')),str(data.get('uidvalidity','')) if str(data.get('uidvalidity','')).isdigit() else None)
                            audit(c,user['id'],'mail_'+action if action in ('archive','trash','restore','move','purge') else 'mail_flags')
                            return self.reply(200,{'ok':True,'done':done})
                        if path in ('/api/mail/flag','/api/mail/link'):
                            if not str(data.get('uid','')).isdigit():return self.reply(400,{'error':'Mensaje no válido.'})
                            client=mail_pro.open_imap();folder,_=mail_pro.resolve(client,str(data.get('folder','')));uid=int(data['uid'])
                            if path=='/api/mail/flag':
                                mail_pro.set_flag(client,folder['id'],uid,str(data.get('action','')))
                                return self.reply(200,{'ok':True})
                            if data.get('remove'):
                                c.execute('DELETE FROM mail_links WHERE id=?',(str(data.get('remove')),));audit(c,user['id'],'mail_unlinked')
                                return self.reply(200,{'ok':True})
                            order=c.execute('SELECT id,code FROM orders WHERE code=?',(str(data.get('order_code','')).strip().upper(),)).fetchone()
                            if not order:return self.reply(404,{'error':'No existe una orden con ese número.','fields':{'order_code':'Revisa el número de orden.'}})
                            row=mail_pro.summaries(client,[uid]) if mail_pro.search(client,folder['id']) is not None else []
                            if not row or not row[0]['message_id']:return self.reply(404,{'error':'El mensaje ya no está disponible.'})
                            outgoing=folder['role'] in ('sent','drafts');who=(row[0]['to'] if outgoing else row[0]['from']) or [{}]
                            c.execute('INSERT OR IGNORE INTO mail_links(message_id,folder,uid,order_id,subject,correspondent,direction,sent_at,created_by,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)',(row[0]['message_id'],folder['id'],uid,order['id'],row[0]['subject'],who[0].get('address',''),'out' if outgoing else 'in',row[0]['date'],user['id'],reception_now().isoformat(timespec='seconds')))
                            audit(c,user['id'],'mail_linked',order['id'])
                            return self.reply(200,{'ok':True,'order_id':order['id'],'code':order['code']})
                        if path in ('/api/mail/send','/api/mail/draft'):
                            draft=path.endswith('draft');key=str(data.get('request_key','')).strip()
                            if not re.fullmatch(r'[A-Za-z0-9_-]{16,80}',key):return self.reply(400,{'error':'Recarga el redactor e inténtalo de nuevo.'})
                            try:files=json.loads(str(data.get('attachments') or '[]'))
                            except ValueError:files=None
                            if not isinstance(files,list) or len(files)>10 or any(not isinstance(item,dict) for item in files):return self.reply(400,{'error':'Adjuntos no válidos.'})
                            config=mail_pro.settings()
                            message,recipients=mail_pro.build_message(config,{**{k:data.get(k,'') for k in ('to','cc','bcc','subject','body','in_reply_to','references')},'rich':data.get('rich') is True,'from_name':corporate.settings()['name'],'attachments':files,'draft':draft,'signature_pref':data.get('signature_pref')},(mail_signature_send(c) if data.get('signature') is True and not draft and mail_signature_card(c)['enabled'] else '') if 'signature' in data else mail_signature(c))
                            order=None;code=str(data.get('order_code','')).strip().upper()
                            if code:
                                order=c.execute('SELECT id,code FROM orders WHERE code=?',(code,)).fetchone()
                                if not order:return self.reply(404,{'error':'No existe una orden con ese número.','fields':{'order_code':'No existe una orden con ese número.'}})
                                # La vinculación se valida aquí, no en el navegador: orden en curso y de un cliente que recibe el mensaje.
                                owner=c.execute('SELECT o.status,lower(cl.email) email FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.id=?',(order['id'],)).fetchone()
                                problem='La orden '+order['code']+' ya fue entregada: no se vincula a mensajes nuevos. Deja el campo Orden vacío.' if owner['status']=='entregado' else 'La orden '+order['code']+' no pertenece a ningún destinatario de este mensaje.' if not owner['email'] or owner['email'] not in {a.lower() for a in recipients} else ''
                                if problem and not draft:return self.reply(400,{'error':problem,'fields':{'order_code':problem}})
                            now=reception_now().isoformat(timespec='seconds')
                            if draft:
                                client=mail_pro.open_imap();folders=mail_pro.list_folders(client);target=mail_pro.by_role(folders,'drafts')
                                if not target or not mail_pro.store(client,target,message,'(\\Draft \\Seen)'):
                                    print('mail-draft no guardado',flush=True);return self.reply(502,{'error':'No se pudo guardar el borrador en el servidor de correo.'})
                                # El borrador que se estaba editando se reemplaza por la versión nueva: no quedan duplicados.
                                old=str(data.get('draft_uid',''))
                                if old.isdigit() and str(data.get('draft_folder',''))==target:mail_pro.remove_draft(client,target,int(old))
                                audit(c,user['id'],'mail_draft_saved')
                                return self.reply(201,{'ok':True,'draft':True})
                            previous=c.execute('SELECT status,updated_at FROM mail_outbox WHERE request_key=?',(key,)).fetchone()
                            if previous and previous['status']=='sent':return self.reply(200,{'ok':True,'duplicate':True})
                            if previous and previous['status']=='sending':return self.reply(409,{'error':'Este mensaje ya se está enviando.' if previous['updated_at']>(reception_now()-appointments.timedelta(minutes=mail_tracking.STALE_MINUTES)).isoformat(timespec='seconds') else 'No consta si este mensaje salió: el servidor de correo no devolvió confirmación. Revisa la carpeta Enviados; para volver a enviarlo, redáctalo de nuevo.'})
                            if limited(c,'mail-send:'+str(user['id']),limit=40,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de envíos por hora. Inténtalo más tarde.'})
                            c.execute("INSERT INTO mail_outbox(request_key,user_id,status,message_id,created_at,updated_at) VALUES (?,?,'sending',?,?,?) ON CONFLICT(request_key) DO UPDATE SET status='sending',updated_at=excluded.updated_at",(key,user['id'],message['Message-ID'],now,now))
                            tracked=mail_tracking.start(c,recipients,kind='manual',subject=str(message['Subject']),now=reception_now(),outbox_key=key,order_id=order['id'] if order else None,actor_id=user['id'])
                            c.commit()
                            # Con varios destinatarios, cada uno tiene su estado: si el servidor rechaza a uno, los demás siguen.
                            try:result=mail_pro.deliver(config,message,recipients,partial=True) if len(recipients)>1 else mail_pro.deliver(config,message,recipients)
                            except mail_pro.MailError as error:
                                # «Sin confirmación»: pudo haber salido. La cola de salida no lo da por fallido (evita un reenvío duplicado por la misma clave).
                                outcome='sending' if error.kind=='sin_confirmacion' else 'failed'
                                try:mail_tracking.settle(c,lambda db:(db.execute("UPDATE mail_outbox SET status=?,updated_at=? WHERE request_key=?",(outcome,now,key)),mail_tracking.failed(db,tracked,error,reception_now())))
                                except sqlite3.Error as failure:note_runtime_error('POST',path,failure,user)
                                return self.reply(400 if error.kind in ('configuracion','destinatario') else 502,{'error':'No se envió el mensaje. '+str(error) if error.kind!='sin_confirmacion' else str(error),'kind':error.kind,'fields':{'to':str(error)} if error.kind=='destinatario' else None})
                            # Aceptado por el servidor SMTP: recién ahora se considera enviado.
                            try:mail_tracking.settle(c,lambda db:(db.execute("UPDATE mail_outbox SET status='sent',updated_at=? WHERE request_key=?",(now,key)),mail_tracking.accepted(db,tracked,str(message['Message-ID'] or ''),reception_now(),result)))
                            except sqlite3.Error as failure:note_runtime_error('POST',path,failure,user)
                            refused=sorted((result or {}).get('refused') or {})
                            if order:c.execute('INSERT OR IGNORE INTO mail_links(message_id,folder,uid,order_id,subject,correspondent,direction,sent_at,created_by,created_at) VALUES (?,?,0,?,?,?,?,?,?,?)',(message['Message-ID'],'',order['id'],str(message['Subject']),recipients[0],'out',now,user['id'],now))
                            audit(c,user['id'],'mail_sent',order['id'] if order else None)
                            try:
                                # Contactos frecuentes: se recuerdan los últimos destinatarios de este usuario (nombre del cliente si existe).
                                saved=c.execute('SELECT value FROM system_state WHERE key=?',('mail_recent:'+str(user['id']),)).fetchone();recent=json.loads(saved['value']) if saved else []
                                for address in recipients:
                                    known=c.execute("SELECT id,name,trade_name FROM clients WHERE email!='' AND lower(email)=lower(?) ORDER BY id LIMIT 1",(address,)).fetchone()
                                    recent=[item for item in recent if item.get('email','').lower()!=address.lower()]
                                    recent.insert(0,{'id':known['id'] if known else None,'name':known['name'] if known else address,'email':address,'trade_name':(known['trade_name'] or '') if known else ''})
                                c.execute("INSERT INTO system_state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",('mail_recent:'+str(user['id']),json.dumps(recent[:12])))
                            except Exception:pass
                            c.commit()
                            saved=False
                            try:
                                client=mail_pro.open_imap();folders=mail_pro.list_folders(client);sent=mail_pro.by_role(folders,'sent')
                                saved=bool(sent and mail_pro.store(client,sent,message,'(\\Seen)'))
                                old=str(data.get('draft_uid',''));drafts=mail_pro.by_role(folders,'drafts')
                                if old.isdigit() and drafts and str(data.get('draft_folder',''))==drafts:mail_pro.remove_draft(client,drafts,int(old))  # Borrador ya enviado.
                                source=str(data.get('reply_folder',''));uid=str(data.get('reply_uid',''))
                                if source and uid.isdigit() and any(f['id']==source for f in folders):
                                    client.select(mail_pro.quoted(source),readonly=False);client.uid('STORE',uid,'+FLAGS','(\\Answered)')
                            except Exception:saved=False
                            return self.reply(201,{'ok':True,'saved_in_sent':saved,'linked':order['code'] if order else '','refused':refused,'tracking':{'confirmations':bool((result or {}).get('dsn'))}})
                        return self.reply(404,{'error':'El servidor no reconoce esta operación de correo. Si la aplicación se actualizó hace poco, recarga la página; si continúa, hay que reiniciar el servicio.'})
                    except mail_pro.MailError as error:
                        return self.reply(400 if error.kind=='configuracion' else 502,{'error':str(error),'kind':error.kind})
                    finally:
                        if client is not None:mail_pro.close_imap(client)
                if path=='/api/pending/rules':
                    # 1.5.289 · Reglas de vencimiento y urgencia por tipo de tarea (solo administración; auditado).
                    import pending_actions
                    try:result=pending_actions.save_rules(c,user,data,audit)
                    except pending_actions.ActionError as error:c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    return self.reply(200,result)
                if path=='/api/pending/action':
                    # 1.5.288 · Acciones propias del centro (nota, recordatorio, alertas, responsable). Lo demás usa el endpoint de su módulo.
                    import pending_actions
                    now=reception_now();notices=notifications.build(c,user,now,mail_allowed(user),None,limit=None)['items'] if user['role']=='administrador' else ()
                    try:result=pending_actions.run(c,user,now,data,notices,audit)
                    except pending_actions.ActionError as error:c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    return self.reply(200,result)
                if path=='/api/notifications/prefs':
                    import notification_engine
                    saved=notification_engine.save_prefs(c,user,data.get('prefs'))
                    if saved is None:return self.reply(400,{'error':'Preferencias no válidas.'})
                    return self.reply(200,{'ok':True,'prefs':saved})
                if path=='/api/notifications/hide':
                    keys=[key for key in str(data.get('keys','')).split(',') if key][:60]
                    if not keys:return self.reply(400,{'error':'Indica el aviso.'})
                    notifications.hide(c,user,keys,reception_now(),data.get('restore') is True)
                    return self.reply(200,notifications.build(c,user,reception_now(),mail_allowed(user)))
                if path=='/api/notifications/read':
                    keys=None if data.get('all') is True else [key for key in str(data.get('keys','')).split(',') if key][:60]
                    notifications.mark(c,user,keys,reception_now())
                    return self.reply(200,notifications.build(c,user,reception_now(),mail_allowed(user)))
                if path=='/api/users/approval':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede revisar solicitudes.'})
                    action=str(data.get('action',''));role=str(data.get('role','tecnico'));target=str(data.get('id',''))
                    row=c.execute("SELECT id,approval FROM users WHERE id=? AND approval IN ('pending','rejected')",(target,)).fetchone() if target.isdigit() else None
                    if not row or action not in ('approve','reject') or role not in ('administrador','tecnico') or (action=='reject' and row['approval']!='pending'):return self.reply(400,{'error':'Solicitud no disponible.'})
                    if action=='approve':
                        c.execute("UPDATE users SET active=1,approval='approved',role=?,reviewed_by=?,reviewed_at=? WHERE id=?",(role,user['id'],int(time.time()),row['id']));appointments.ensure_staff_hours(c,row['id'])
                    else:c.execute("UPDATE users SET active=0,approval='rejected',reviewed_by=?,reviewed_at=? WHERE id=?",(user['id'],int(time.time()),row['id']))
                    audit(c,user['id'],'account_approved' if action=='approve' else 'account_rejected',row['id'])
                    return self.reply(200,{'ok':True})
                if path=='/api/sessions/revoke-others':
                    removed=c.execute('DELETE FROM sessions WHERE user_id=? AND token_hash!=?',(user['id'],digest(token))).rowcount
                    audit(c,user['id'],'other_sessions_revoked')
                    return self.reply(200,{'ok':True,'closed':max(0,removed)})
                if path=='/api/account/second-step':
                    # Verificación en dos pasos de la propia cuenta. Activar, desactivar y renovar códigos exigen la contraseña actual.
                    action=str(data.get('action',''))
                    if action not in ('start','regenerate','confirm','disable','recovery'):return self.reply(400,{'error':'Operación no disponible.'})
                    if limited(c,'second-step-setup:'+str(user['id']),limit=12,window=900):return self.reply(429,{'error':'Demasiados intentos. Inténtalo más tarde.'})
                    account=c.execute('SELECT id,username,email,password_hash FROM users WHERE id=?',(user['id'],)).fetchone()
                    # Regenerar y confirmar exigen el comprobante de la configuración en curso (emitido tras la contraseña); lo demás, la contraseña.
                    if action in ('regenerate','confirm') and not two_factor.setup_ok(c,user['id'],data.get('setup','')):return self.reply(409,{'error':'La configuración caducó. Vuelve a empezar e ingresa tu contraseña.','restart':True})
                    if action not in ('regenerate','confirm') and not password_ok(str(data.get('password','')),account['password_hash']):return self.reply(400,{'error':'Revisa los campos señalados.','fields':{'password':'La contraseña actual no es correcta.'}})
                    if action in ('start','regenerate'):
                        # Clave nueva (la pendiente anterior deja de servir) y su QR. Nunca sustituye una verificación ya activa.
                        try:made=two_factor.begin(c,account)
                        except two_factor.KeyError_ as error:print('second-step clave',type(error).__name__,flush=True);return self.reply(503,{'error':'La verificación en dos pasos no está disponible: falta la configuración de seguridad del servidor. Avisa a administración.'})
                        if not made:return self.reply(409,{'error':'La verificación en dos pasos ya está activa en tu cuenta.'})
                        try:qr=two_factor.qr_svg(made['uri'])
                        except Exception as error:
                            print('second-step qr',type(error).__name__,flush=True)
                            return self.reply(500,{'error':'No se pudo generar el código QR. Pulsa «Generar nuevo código QR» para reintentar.','retry':True})
                        audit(c,user['id'],'second_step_setup_started' if action=='start' else 'second_step_setup_regenerated')
                        return self.reply(200,{'ok':True,'secret':made['secret'],'qr':qr,'setup':two_factor.setup_token(c,user['id']),'issuer':two_factor.ISSUER,'account':account['email'] or account['username']})
                    if action=='confirm':
                        codes=two_factor.confirm(c,account,data.get('code',''))
                        if not codes:
                            audit(c,user['id'],'second_step_confirm_failed')
                            return self.reply(400,{'error':'Revisa los campos señalados.','fields':{'code':'El código no es correcto o ya caducó. Comprueba la hora de tu teléfono e inténtalo con el código actual.'}})
                        two_factor.setup_close(c,user['id'])
                        # Las demás sesiones abiertas se cierran: a partir de ahora todas pasan por el segundo paso.
                        c.execute('DELETE FROM sessions WHERE user_id=? AND token_hash!=?',(user['id'],digest(token)));audit(c,user['id'],'second_step_enabled')
                        return self.reply(200,{'ok':True,'recovery':codes,'second_step':two_factor.status(c,user['id'])})
                    if not two_factor.active(c,user['id']):return self.reply(409,{'error':'La verificación en dos pasos no está activa en tu cuenta.'})
                    if not two_factor.check(c,user['id'],data.get('code','')):
                        audit(c,user['id'],'second_step_check_failed')
                        return self.reply(400,{'error':'Revisa los campos señalados.','fields':{'code':'El código no es correcto o ya se usó.'}})
                    if action=='disable':
                        two_factor.remove(c,user['id']);trusted_devices.revoke_all(c,user['id'],'Verificación en dos pasos desactivada');audit(c,user['id'],'second_step_disabled')
                        return self.reply(200,{'ok':True,'second_step':two_factor.status(c,user['id'])})
                    codes=two_factor.renew_recovery(c,user['id']);audit(c,user['id'],'second_step_recovery_renewed')
                    return self.reply(200,{'ok':True,'recovery':codes,'second_step':two_factor.status(c,user['id'])})
                if path=='/api/account/password':
                    if limited(c,'password-change:'+str(user['id']),limit=6,window=900):return self.reply(429,{'error':'Demasiados intentos. Inténtalo más tarde.'})
                    current=str(data.get('current',''));password=str(data.get('password',''));minimum=auth_policy(c)['password_min']
                    stored=c.execute('SELECT password_hash,email FROM users WHERE id=?',(user['id'],)).fetchone()
                    if not password_ok(current,stored['password_hash']):return self.reply(400,{'error':'Revisa los campos señalados.','fields':{'current':'La contraseña actual no es correcta.'}})
                    if not minimum<=len(password)<=PASSWORD_MAX:return self.reply(400,{'error':'Revisa los campos señalados.','fields':{'password':f'Usa una contraseña de {minimum} a {PASSWORD_MAX} caracteres.'}})
                    if password!=str(data.get('repeat','')):return self.reply(400,{'error':'Revisa los campos señalados.','fields':{'repeat':'Las contraseñas no coinciden.'}})
                    if password==current:return self.reply(400,{'error':'Revisa los campos señalados.','fields':{'password':'Elige una contraseña distinta de la actual.'}})
                    common_file=os.getenv('PASSWORD_BLOCKLIST_FILE','')
                    if common_file and password.casefold() in {line.strip().casefold() for line in Path(common_file).read_text().splitlines()}:return self.reply(400,{'error':'Revisa los campos señalados.','fields':{'password':'Esta contraseña es demasiado común.'}})
                    c.execute('UPDATE users SET password_hash=? WHERE id=?',(password_hash(password),user['id']))
                    # La sesión actual se conserva; las demás quedan invalidadas en el servidor.
                    c.execute('DELETE FROM sessions WHERE user_id=? AND token_hash!=?',(user['id'],digest(token)));c.execute('DELETE FROM reset_tokens WHERE user_id=?',(user['id'],))
                    trusted_devices.revoke_all(c,user['id'],'Contraseña cambiada')
                    c.execute("DELETE FROM attempts WHERE bucket=?",('password-change:'+str(user['id']),))
                    audit(c,user['id'],'password_changed');c.commit()
                    dispatch_security_job(lambda:deliver_change_notice(stored['email'],user['id']))
                    return self.reply(200,{'ok':True})
                if path=='/api/users/create':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede crear cuentas.'})
                    if limited(c,'user-create:'+str(user['id']),limit=20,window=3600):return self.reply(429,{'error':'Demasiadas cuentas creadas en poco tiempo. Inténtalo más tarde.'})
                    name=re.sub(r'\s+',' ',str(data.get('name',''))).strip();email=str(data.get('email','')).strip();username=str(data.get('username','')).strip();role=str(data.get('role','tecnico'));errors={}
                    if not 3<=len(name)<=150:errors['name']='Escribe los nombres y apellidos.'
                    if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):errors['email']='Introduce un correo electrónico válido.'
                    if username and not re.fullmatch(r'[a-zA-Z0-9_.-]{3,50}',username):errors['username']='Usa de 3 a 50 letras, números, punto, guion o guion bajo.'
                    if role not in ('administrador','tecnico'):errors['role']='Elige un rol válido.'
                    if not errors and c.execute('SELECT 1 FROM users WHERE lower(email)=lower(?)',(email,)).fetchone():errors['email']='Ya existe una cuenta con ese correo.'
                    if not errors and username and c.execute('SELECT 1 FROM users WHERE lower(username)=lower(?)',(username,)).fetchone():errors['username']='Ese nombre de usuario ya está en uso.'
                    if errors:return self.reply(400,{'error':'Revisa los campos señalados.','fields':errors})
                    if not username:
                        # Usuario derivado del correo; si ya existe se le añade un número.
                        stem=(re.sub(r'[^a-zA-Z0-9_.-]','',email.split('@')[0])[:44] or 'usuario').ljust(3,'0');username=stem;number=1
                        while c.execute('SELECT 1 FROM users WHERE lower(username)=lower(?)',(username,)).fetchone():number+=1;username=stem+str(number)
                    # Contraseña inicial aleatoria que nadie conoce: la persona elige la suya desde el enlace de invitación.
                    now_ts=int(time.time())
                    uid=c.execute("INSERT INTO users(username,email,name,password_hash,role,active,created_at,approval,requested_at,reviewed_by,reviewed_at) VALUES (?,?,?,?,?,1,?,'approved',?,?,?)",(username,email,name,password_hash(secrets.token_urlsafe(48)),role,now_ts,now_ts,user['id'],now_ts)).lastrowid
                    appointments.ensure_staff_hours(c,uid);audit(c,user['id'],'account_created',uid)
                    try:result,link=deliver_access(c,uid,email,name,True)
                    except RuntimeError:result,link='unavailable',''
                    with connect() as log:audit(log,user['id'],'account_invitation_'+result,uid)
                    return self.reply(201,{'ok':True,'id':uid,'username':username,'mail':result,'link':link,'hours':INVITE_HOURS})
                if path=='/api/users/access':
                    # Restablecer el acceso de una cuenta: enlace temporal nuevo; la contraseña anterior deja de servir cuando la persona elige otra.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede restablecer accesos.'})
                    if limited(c,'user-access:'+str(user['id']),limit=20,window=3600):return self.reply(429,{'error':'Demasiados enlaces generados. Inténtalo más tarde.'})
                    target=str(data.get('id',''));row=c.execute("SELECT id,email,name,active FROM users WHERE id=? AND approval='approved'",(target,)).fetchone() if target.isdigit() else None
                    if not row or not row['active']:return self.reply(400,{'error':'La cuenta no está disponible o está desactivada.'})
                    if row['id']==user['id']:return self.reply(400,{'error':'Para tu propia cuenta usa «Cambiar contraseña».'})
                    audit(c,user['id'],'account_access_reset',row['id'])
                    try:result,link=deliver_access(c,row['id'],row['email'],row['name'],False)
                    except RuntimeError:result,link='unavailable',''
                    return self.reply(200,{'ok':True,'mail':result,'link':link,'hours':INVITE_HOURS})
                if path=='/api/users/manage':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede gestionar cuentas.'})
                    target=str(data.get('id',''));action=str(data.get('action',''));role=str(data.get('role',''))
                    row=c.execute("SELECT id,role,active FROM users WHERE id=? AND approval='approved'",(target,)).fetchone() if target.isdigit() else None
                    if not row or action not in ('activate','deactivate','role','second_step_reset','revoke_devices') or (action=='role' and role not in ('administrador','tecnico')):return self.reply(400,{'error':'Operación no disponible.'})
                    if row['id']==user['id']:return self.reply(400,{'error':'No puedes cambiar tu propia cuenta desde aquí.'})
                    if action=='revoke_devices':
                        # Administración retira la confianza de todos los equipos de esa cuenta: volverán a pedir el código de dos pasos.
                        count=trusted_devices.revoke_all(c,row['id'],'Revocado por administración');audit(c,user['id'],'trusted_devices_revoked_by_admin',row['id'])
                        return self.reply(200,{'ok':True,'revoked':count})
                    if action=='second_step_reset':
                        # Teléfono perdido: administración retira el segundo paso de esa cuenta y cierra sus sesiones; la persona vuelve a activarlo.
                        if not two_factor.active(c,row['id']):return self.reply(409,{'error':'Esa cuenta no tiene activa la verificación en dos pasos.'})
                        two_factor.remove(c,row['id']);c.execute('DELETE FROM sessions WHERE user_id=?',(row['id'],));trusted_devices.revoke_all(c,row['id'],'Segundo paso retirado por administración');audit(c,user['id'],'second_step_reset_by_admin',row['id'])
                        return self.reply(200,{'ok':True})
                    admins=c.execute("SELECT COUNT(*) FROM users WHERE role='administrador' AND active=1 AND approval='approved'").fetchone()[0]
                    if row['role']=='administrador' and row['active'] and admins<=1 and (action=='deactivate' or (action=='role' and role!='administrador')):return self.reply(400,{'error':'Debe quedar al menos un administrador activo.'})
                    if action=='role':c.execute('UPDATE users SET role=? WHERE id=?',(role,row['id']))
                    else:c.execute('UPDATE users SET active=? WHERE id=?',(1 if action=='activate' else 0,row['id']))
                    # Un cambio de rol o una desactivación cierra las sesiones abiertas de esa cuenta.
                    if action!='activate':c.execute('DELETE FROM sessions WHERE user_id=?',(row['id'],));trusted_devices.revoke_all(c,row['id'],'Cuenta desactivada o rol cambiado por administración')
                    audit(c,user['id'],'account_updated',row['id'])
                    return self.reply(200,{'ok':True})
                if path=='/api/sessions/revoke':
                    # «Cerrar sesión en todos los dispositivos»: todas las sesiones y todos los equipos de confianza; se vuelve a pedir usuario, contraseña y código.
                    c.execute('DELETE FROM sessions WHERE user_id=?',(user['id'],));trusted_devices.revoke_all(c,user['id'],'Cierre de sesión en todos los dispositivos');audit(c,user['id'],'sessions_revoked')
                    return self.reply(200,{'ok':True,'message':'Se cerraron las sesiones en todos los dispositivos.'},cookie=[self.cookie('',0),trusted_devices.cookie('',self.secure_cookies(),clear=True)])
                if path=='/api/trusted-devices/revoke':
                    device=str(data.get('id',''))
                    if not device.isdigit() or not trusted_devices.revoke(c,user['id'],int(device)):return self.reply(404,{'error':'Ese dispositivo ya no es de confianza.'})
                    audit(c,user['id'],'trusted_device_revoked');return self.reply(200,{'ok':True})
                if path=='/api/client-log':
                    # Registro de diagnóstico del navegador: tipo y mensaje del fallo, nunca el texto que escribe el usuario.
                    # Además del registro del servidor (que caduca pronto) se guarda en la base durante 14 días para poder investigarlo después.
                    if not limited(c,'client-log:'+str(user['id']),limit=240,window=3600):
                        kind=re.sub(r'[^\w .:@/()·+#=,-]','?',str(data.get('kind',''))[:40]);message=re.sub(r'[\r\n]+',' ',str(data.get('message',''))[:300]);place=str(data.get('where',''))[:60]
                        print('client-log','user=%d'%user['id'],kind,'|',message,'|',place,flush=True)
                        try:
                            now=reception_now()
                            c.execute('INSERT INTO client_diagnostics(user_id,kind,message,place,created_at) VALUES (?,?,?,?,?)',(user['id'],kind,message,place,now.isoformat(timespec='seconds')))
                            c.execute('DELETE FROM client_diagnostics WHERE created_at<?',((now-appointments.timedelta(days=14)).isoformat(timespec='seconds'),))
                        except Exception as error:print('client-diagnostics',type(error).__name__,flush=True)
                    return self.reply(200,{'ok':True})
                if path=='/api/order-draft':
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if data.get('action')=='discard':
                        gone=order_drafts.discard(c,user,reception_now())
                        if gone:audit(c,user['id'],'order_draft_discarded')
                        return self.reply(200,{'ok':True,'discarded':gone})
                    if limited(c,'order-draft:'+str(user['id']),limit=240,window=3600):return self.reply(429,{'error':'Demasiados guardados seguidos. Espera un momento.'})
                    status,payload=order_drafts.save(c,user,data.get('data'),data.get('revision',''),data.get('force') is True,reception_now())
                    return self.reply(status,payload)
                if path=='/api/holidays':
                    # Ajustes de feriados: solo administración. Nunca se cancela una cita; los conflictos se devuelven para resolverlos a mano.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede configurar los feriados.'})
                    import holidays
                    action=str(data.get('action','save'))
                    # «check»: qué citas quedarían fuera de la atención con este ajuste, sin guardarlo (para pedir confirmación antes).
                    if action=='check':return self.reply(200,{'ok':True,'affected':holidays.affected(c,data,appointments.now().date())})
                    # Dos administradores a la vez: si la configuración cambió desde que se cargó la pantalla, no se pisa; se pide revisar.
                    if action in ('save','remove') and 'version' in data and str(data.get('version',''))!=holidays.state_key(c,data.get('day','')):
                        return self.reply(409,{'error':'Otra persona cambió esta configuración mientras la editabas. La lista se actualizó: revísala y guarda de nuevo.','stale':True})
                    try:
                        if action=='save':day=holidays.save(c,data);audit(c,user['id'],'holiday_saved')
                        elif action=='remove':removed=holidays.remove(c,data.get('day',''));day=str(data.get('day',''));audit(c,user['id'],'holiday_config_removed' if removed=='config' else 'holiday_removed')
                        elif action=='restore':holidays.restore(c,data.get('day',''));day=str(data.get('day',''));audit(c,user['id'],'holiday_restored')
                        else:return self.reply(400,{'error':'Acción no válida.'})
                    except ValueError as error:return self.reply(400,{'error':str(error)})
                    today=appointments.now().date()
                    return self.reply(200,{'ok':True,'day':day,'conflicts':[item for item in holidays.conflicts(c,today) if item['starts_at'][:10]==day]})
                if path=='/api/appointments/new':
                    # Cita registrada por el personal: mismas validaciones y disponibilidad que la reserva en línea.
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    status,payload=appointments.create(c,dict(data,privacy_consent=True,communications_consent=data.get('communications_consent') is True),user)
                    if status==201:
                        payload.pop('manage_token',None);audit(c,user['id'],'appointment_created',payload['id'])
                        payload['mail']=appointment_mail.send(c,payload['id'],appointment_mail.kind_for(payload['status']))
                        if str(data.get('maintenance_id','')).isdigit():payload['maintenance_linked']=maintenance.link_appointment(c,int(data['maintenance_id']),payload['id'],user,reception_now())
                    return self.reply(status,payload)
                appointment_route=re.fullmatch(r'/api/appointments/([0-9]+)',path)
                if path=='/api/appointments/no-show':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede configurar la agenda.'})
                    try:saved=no_show.save_settings(c,data,reception_now())
                    except ValueError as error:return self.reply(400,{'error':str(error)})
                    audit(c,user['id'],'no_show_settings_saved');return self.reply(200,{'ok':True,'settings':saved})
                if path=='/api/appointments/config':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede configurar la agenda.'})
                    status,payload=appointments.update_settings(c,data)
                    # Todo o nada: si algún dato es inválido no queda guardada una parte de la configuración.
                    if status!=200:c.rollback()
                    if status==200:audit(c,user['id'],'appointment_settings_updated')
                    return self.reply(status,payload)
                if appointment_route:
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    row=c.execute('SELECT * FROM appointments WHERE deleted_at IS NULL AND id=?',(int(appointment_route[1]),)).fetchone()
                    if not row:return self.reply(404,{'error':'Cita no disponible.'})
                    action=data.get('action');now=appointments.stamp(appointments.now())
                    if action in ('send_reschedule','rectify'):
                        # Enlace de reagendamiento manual (cita «No asistió») o rectificación tras reactivar una cita marcada por error.
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración envía estos avisos.'})
                        if action=='send_reschedule':
                            if row['status']!='no_asistio':return self.reply(409,{'error':'Solo las citas «No asistió» reciben un enlace de reagendamiento.'})
                            cfg=no_show.settings(c);state=no_show.deliver(c,row,reception_now(),cfg,no_show_notify,'manual')
                            audit(c,user['id'],'no_show_link_sent',row['id']);return self.reply(200,{'ok':state=='enviado','state':state,'link':no_show.latest(c,row['id'])})
                        sent=c.execute("SELECT 1 FROM appointment_reschedule_links WHERE appointment_id=? AND mail_status='enviado'",(row['id'],)).fetchone()
                        if row['status']=='no_asistio' or not sent:return self.reply(409,{'error':'La rectificación solo corresponde si la cita se reactivó después de haber enviado un aviso de inasistencia.'})
                        if not (row['email'] or '').strip():return self.reply(409,{'error':'El cliente no tiene correo registrado.'})
                        state,detail=no_show_notify(c,row,'',rectify=True)
                        c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,created_at,detail) VALUES (?,?,'note',?,?)",(row['id'],user['id'],appointments.stamp(appointments.now()),'Rectificación enviada al cliente: '+('aceptada por el servidor de correo.' if state=='enviado' else 'no se pudo enviar ('+detail+').')))
                        audit(c,user['id'],'no_show_rectified',row['id']);return self.reply(200,{'ok':state=='enviado','state':state})
                    if action in ('wa_preview','wa_send','wa_status'):
                        # WhatsApp Business directo (Meta): vista previa, envío confirmado por administración y estado real.
                        import appointment_whatsapp
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración envía mensajes de WhatsApp desde la cita.'})
                        try:
                            if action=='wa_preview':
                                c.commit();return self.reply(200,appointment_whatsapp.prepare(c,row['id'],reception_now(),public_base_url()))
                            if action=='wa_status':return self.reply(200,{'history':appointment_whatsapp.communications(c,dict(row),'whatsapp')})
                            if limited(c,'appointment-wa:'+str(user['id']),limit=40,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de envíos por hora.'})
                            c.commit()  # la consulta a Meta no retiene la base
                            result=appointment_whatsapp.send(c,row['id'],data,user,reception_now(),public_base_url())
                            if not result.get('duplicate'):audit(c,user['id'],'appointment_whatsapp_'+result['status'],row['id'])
                            return self.reply(200,{'ok':True,'delivery':result})
                        except appointment_whatsapp.AppointmentWhatsAppError as error:
                            return self.reply(error.status,{'error':str(error)})
                    if action=='resend_mail':
                        # Reintento expreso del último aviso que corresponde al estado actual de la cita.
                        kind=appointment_mail.kind_for(row['status'])
                        if not kind:return self.reply(409,{'error':'Esta cita no tiene un aviso pendiente para su estado actual.'})
                        if limited(c,'appointment-mail:'+str(user['id']),limit=30,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de reenvíos por hora.'})
                        return self.reply(200,{'ok':True,'mail':appointment_mail.send(c,row['id'],kind,force=True)})
                    if action=='edit':
                        status,payload=appointments.edit(c,row,data,user)
                    elif action=='delete':
                        # Eliminar es una decisión de administración; la cita se conserva en la base con su auditoría.
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede eliminar citas.'})
                        payload=appointments.remove(c,row,user,data.get('reason'));status=200
                    elif action=='reschedule':
                        try:start=appointments.parse_start(str(data.get('starts_at','')))
                        except ValueError as error:return self.reply(400,{'error':str(error)})
                        result=appointments.reschedule(c,row,start,user);status=200 if result.get('ok') else 409;payload=result
                        if status==200 and row['status']=='no_asistio':no_show.revoke(c,row['id'],reception_now())
                        if status==200:payload['mail']=appointment_mail.send(c,row['id'],'rescheduled')
                    elif action=='reactivar':
                        # Reactivar una cita cerrada por error: solo administración; sin avisos al cliente; el historial se conserva.
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede reactivar una cita.'})
                        status,payload=appointments.reactivate(c,row,user)
                        if status==200:no_show.revoke(c,row['id'],reception_now())
                        if status==200:maintenance.appointment_changed(c,row['id'],payload['status'],reception_now());audit(c,user['id'],'appointment_reactivated',row['id'])
                    elif action in ('confirmada','presente','completada','no_asistio','cancelada'):
                        if action not in appointments.STATUSES:return self.reply(400,{'error':'Estado de cita inválido.'})
                        if row['status'] in ('cancelada','completada','no_asistio') and action not in ('confirmada',):return self.reply(409,{'error':'La cita ya está cerrada.'})
                        if action==row['status']:return self.reply(200,{'ok':True})
                        # Al confirmar una solicitud se comprueba otra vez que el espacio siga libre en el servidor.
                        if action=='confirmada' and row['status'] in ('solicitada','cancelada','no_asistio') and not appointments.technicians(c,appointments.datetime.fromisoformat(row['starts_at']),row['duration_minutes'],exclude=row['id']):return self.reply(409,{'error':'Ese espacio ya no está disponible. Reprograma la cita.'})
                        if action=='confirmada' and not appointments.authorization(c,row['id']):
                            # Confirmar exige la autorización del cliente: el personal la registra con su aceptación expresa y los 4 dígitos.
                            problems,terms=appointments.authorization_errors(c,data,row['identification'],row['document_type'])
                            if problems:return self.reply(409,{'error':'Para confirmar la cita registre la autorización del cliente: aceptación de las condiciones y últimos 4 dígitos de su cédula.','fields':problems,'needs_authorization':True})
                            appointments.authorize(c,row['id'],terms,data.get('id_last4'),'personal',user);audit(c,user['id'],'appointment_authorized',row['id'])
                        c.execute('UPDATE appointments SET status=?,updated_at=? WHERE id=?',(action,now,row['id']))
                        # El cliente recibe el aviso solo cuando la cita queda efectivamente confirmada o cancelada.
                        if action=='confirmada' and row['status']=='solicitada':appointments.queue_notice(c,row,'confirmation')
                        if action=='cancelada':appointments.queue_notice(c,row,'cancelled')
                        maintenance.appointment_changed(c,row['id'],action,reception_now())
                        if action=='confirmada' and row['status']=='solicitada':payload_mail=appointment_mail.send(c,row['id'],'confirmation')
                        elif action=='cancelada':payload_mail=appointment_mail.send(c,row['id'],'cancelled')
                        # 1.5.288: la cancelación puede llevar su motivo (queda en el historial de la cita, no se envía al cliente).
                        reason=re.sub(r'\s+',' ',str(data.get('reason','') or '')).strip()[:300] if action=='cancelada' else ''
                        c.execute('INSERT INTO appointment_events(appointment_id,actor_id,event,old_start,new_start,old_status,new_status,created_at,detail) VALUES (?,?,?,?,?,?,?,?,?)',(row['id'],user['id'],'status',row['starts_at'],row['starts_at'],row['status'],action,now,('Motivo: '+reason) if reason else ''));status=200;payload={'ok':True}
                    else:return self.reply(400,{'error':'Acción de cita inválida.'})
                    if status==200:audit(c,user['id'],'appointment_'+str(action),row['id'])
                    return self.reply(status,payload)
                adi_manage=re.fullmatch(r'/api/adi/conversations/([0-9]+)',path)
                if adi_manage:
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                    row=c.execute('SELECT id FROM adi_admin_conversations WHERE id=? AND user_id=?',(int(adi_manage[1]),user['id'])).fetchone()
                    if not row:return self.reply(404,{'error':'Conversación no disponible.'})
                    import adi_exec
                    if data.get('action') in ('favorite','archive'):
                        if not adi_exec.installed(c):return self.reply(409,{'error':'Falta aplicar la migración 125 (Sistema → Migraciones).'})
                        if not isinstance(data.get('value'),bool):return self.reply(400,{'error':'Datos inválidos.'})
                        col='favorite' if data['action']=='favorite' else 'archived'
                        c.execute('INSERT INTO adi_admin_flags(conversation_id,'+col+',updated_at) VALUES (?,?,?) ON CONFLICT(conversation_id) DO UPDATE SET '+col+'=excluded.'+col+',updated_at=excluded.updated_at',(row['id'],int(data['value']),reception_now().isoformat(timespec='seconds')))
                        audit(c,user['id'],'adi_conversation_'+col,row['id']);return self.reply(200,{'ok':True,col:data['value']})
                    if data.get('action')=='delete':
                        if adi_exec.installed(c):
                            ids=[r[0] for r in c.execute('SELECT id FROM adi_admin_messages WHERE conversation_id=?',(row['id'],))]
                            for part in range(0,len(ids),400):
                                chunk=ids[part:part+400];marks=','.join('?'*len(chunk))
                                c.execute('DELETE FROM adi_admin_meta WHERE message_id IN ('+marks+')',chunk);c.execute('DELETE FROM adi_admin_feedback WHERE message_id IN ('+marks+')',chunk)
                            c.execute('DELETE FROM adi_admin_flags WHERE conversation_id=?',(row['id'],))
                        c.execute('DELETE FROM adi_admin_messages WHERE conversation_id=?',(row['id'],));c.execute('DELETE FROM adi_admin_conversations WHERE id=?',(row['id'],))
                        audit(c,user['id'],'adi_conversation_deleted')
                        return self.reply(200,{'ok':True})
                    title=re.sub(r'\s+',' ',str(data.get('title',''))).strip()
                    if data.get('action')!='rename' or not title or len(title)>80:return self.reply(400,{'error':'Escribe un nombre de hasta 80 caracteres.'})
                    c.execute('UPDATE adi_admin_conversations SET title=? WHERE id=?',(title,row['id']))
                    return self.reply(200,{'ok':True,'title':title})
                if path in ('/api/adi/voice','/api/adi/voice/sample','/api/adi/speech'):
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la voz de ADI.'})
                    import adi_voice
                    now=reception_now()
                    if path=='/api/adi/voice':
                        errors,saved=adi_voice.save_settings(c,data)
                        if errors:return self.reply(400,{'error':next(iter(errors.values())),'fields':errors})
                        audit(c,user['id'],'adi_voice_settings');return self.reply(200,{'ok':True,**adi_voice.admin_status(c,now)})
                    try:
                        trial=None
                        if path=='/api/adi/voice/sample':
                            # Muestra de una voz con los ajustes elegidos (aunque aún no se hayan guardado); cuenta en el consumo del día.
                            trial=dict(adi_voice.settings(c))
                            for key in ('voice','style'):
                                if data.get(key) in (adi_voice.VOICES if key=='voice' else adi_voice.STYLES):trial[key]=data[key]
                            try:trial['speed']=min(1.25,max(0.8,float(str(data.get('speed',trial['speed'])).replace(',','.'))))
                            except ValueError:pass
                            text=re.sub(r'\s+',' ',str(data.get('greeting','')))[:300] if data.get('text')=='greeting' and len(str(data.get('greeting','')).strip())>=10 else adi_voice.SAMPLE
                            if adi_voice.usage(c,now)>=adi_voice.settings(c)['daily_minutes']*60:return self.reply(429,{'error':'Se alcanzó el tope diario de voz. Súbelo o espera a mañana.'})
                        else:
                            if not adi_voice.available(c,now):return self.reply(503,{'error':'La voz natural no está disponible ahora.','fallback':True})
                            text=str(data.get('text','')).strip()
                            if not text or len(text)>2500:return self.reply(400,{'error':'Texto no válido.'})
                        import adi_ai, adi_exec
                        text=adi_ai.redact(adi_privacy_guard.minimize_text(adi_exec.redact(text)))
                        audit(c,user['id'],'adi_admin_remote_speech')
                        c.commit()
                        audio,seconds=adi_voice.synthesize(c,now,text,trial)
                        return self.reply(200,{'ok':True,'mime':'audio/mpeg','audio':adi_voice.encode(audio),'seconds':round(seconds,1)})
                    except adi_voice.VoiceError as error:
                        print('adi-voice',error.kind,flush=True);return self.reply(error.status,{'error':str(error),'fallback':True})
                visual_order=re.fullmatch(r'/api/orders/([0-9]{1,9})/adi-visual',path)
                if visual_order or path=='/api/adi/lab/semantic':
                    import adi_ai, adi_lab, adi_multimodal
                    try:
                        adi_lab.require_staff(user)
                        if visual_order:
                            adi_lab.require_storage(c)
                            adi_lab.order_context(c,int(visual_order[1]))
                            inputs=(adi_multimodal.visual_input(data),)
                            run=adi_multimodal.analyze
                        else:
                            inputs=adi_multimodal.semantic_input(c,data,user)
                            run=adi_multimodal.semantic
                        if not adi_ai.enabled(c):
                            return self.reply(503,{'error':'La IA de ADI está desactivada.'})
                        operation='visual' if visual_order else 'semantic'
                        if limited(c,'adi-'+operation+':'+str(user['id']),5,60):
                            return self.reply(429,{'error':'Demasiadas solicitudes. Espera un minuto.'})
                        audit(c,user['id'],'adi_lab_'+operation,int(visual_order[1]) if visual_order else None)
                        c.commit()
                        return self.reply(200,{'analysis' if visual_order else 'rows':run(*inputs)})
                    except (adi_lab.LabError,adi_ai.AdiError) as error:
                        return self.reply(error.status,{'error':str(error)})
                lab_order=re.fullmatch(r'/api/orders/([0-9]{1,9})/adi-lab',path)
                lab_knowledge=re.fullmatch(r'/api/adi/lab/knowledge(?:/([0-9]{1,9}))?',path)
                if lab_order or lab_knowledge:
                    import adi_lab
                    try:
                        adi_lab.require_staff(user)
                        if limited(c,'adi-lab:'+str(user['id']),30,60):
                            return self.reply(429,{'error':'Demasiadas solicitudes de laboratorio. Espera un minuto.'})
                        now_lab=reception_now()
                        if lab_order:
                            oid=int(lab_order[1])
                            if data.get('action')=='firmware':
                                adi_lab.order_context(c,oid)
                                return self.reply(200,adi_lab.firmware_readiness(data,user))
                            if data.get('action')=='diagnosis_submit':
                                did,created=adi_lab.submit_diagnosis(c,oid,data,user,now_lab)
                                if created:audit(c,user['id'],'adi_lab_diagnosis_submitted',did)
                                return self.reply(201 if created else 200,{'id':did,'created':created})
                            if data.get('action')=='diagnosis_review':
                                raw=str(data.get('diagnosis_id',''))
                                if not re.fullmatch(r'[0-9]{1,9}',raw):
                                    raise adi_lab.LabError('Propuesta no válida.')
                                did=int(raw)
                                adi_lab.review_diagnosis(c,oid,did,data,user,now_lab)
                                audit(c,user['id'],'adi_lab_diagnosis_reviewed',did)
                                return self.reply(200,{'id':did,'status':data['decision']})
                            if data.get('action')!='measure':
                                raise adi_lab.LabError('Acción de laboratorio no válida.')
                            mid,created=adi_lab.measure(c,oid,data,user,now_lab)
                            if created:audit(c,user['id'],'adi_lab_measurement',mid)
                            return self.reply(201 if created else 200,{'id':mid,'created':created})
                        if lab_knowledge[1]:
                            did=int(lab_knowledge[1])
                            adi_lab.review(c,did,data,user,now_lab)
                            audit(c,user['id'],'adi_lab_knowledge_reviewed',did)
                            return self.reply(200,{'id':did})
                        did=adi_lab.submit(c,data,user,now_lab)
                        audit(c,user['id'],'adi_lab_knowledge_submitted',did)
                        return self.reply(201,{'id':did})
                    except adi_lab.LabError as error:
                        return self.reply(error.status,{'error':str(error)})
                if path.startswith('/api/adi/realtime'):
                    # ADI Voice Premium 9.0 (solo administración). La clave de OpenAI nunca sale del servidor: el navegador recibe una
                    # credencial temporal de 60 s. Activar el servicio de pago exige confirmar el costo estimado.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la voz de ADI.'})
                    import adi_realtime
                    now=reception_now()
                    try:
                        if path=='/api/adi/realtime':
                            current=adi_realtime.settings(c)
                            if data.get('enabled') is True and not current['enabled'] and data.get('cost_ack') is not True:
                                return self.reply(400,{'error':'Confirma que revisaste el costo estimado antes de activar la voz en tiempo real.','fields':{'cost_ack':'Requerido'}})
                            errors,saved=adi_realtime.save_settings(c,data)
                            if errors:return self.reply(400,{'error':next(iter(errors.values())),'fields':errors})
                            audit(c,user['id'],'adi_realtime_settings','activada' if saved['enabled'] else 'desactivada')
                            return self.reply(200,{'ok':True,**adi_realtime.status(c,now,user['id'])})
                        if path=='/api/adi/realtime/prefs':
                            return self.reply(200,{'ok':True,'prefs':adi_realtime.save_user(c,user['id'],data)})
                        if path=='/api/adi/realtime/sample':
                            # Muestra de la voz elegida con la síntesis de OpenAI (cuenta en el tope diario de voz); no abre sesión en tiempo real.
                            import adi_voice
                            if data.get('voice') not in adi_realtime.VOICES:return self.reply(400,{'error':'Elige una de las voces disponibles.'})
                            if adi_voice.usage(c,now)>=adi_voice.settings(c)['daily_minutes']*60:return self.reply(429,{'error':'Se alcanzó el tope diario de voz. Súbelo o espera a mañana.'})
                            trial=dict(adi_voice.settings(c),voice=data['voice'],style='calido')
                            try:trial['speed']=min(1.2,max(0.8,float(str(data.get('speed','1')).replace(',','.'))))
                            except ValueError:pass
                            audio,seconds=adi_voice.synthesize(c,now,adi_realtime.SAMPLE,trial)
                            return self.reply(200,{'ok':True,'mime':'audio/mpeg','audio':adi_voice.encode(audio),'seconds':round(seconds,1)})
                        if path=='/api/adi/realtime/session':
                            started=adi_realtime.create(c,now,user,str(data.get('mode','conversacion')),data.get('voice'))
                            audit(c,user['id'],'adi_realtime_session',started['mode'])
                            return self.reply(200,started)
                        sess=adi_realtime.session_owner(c,data.get('session_id'))
                        if not sess or sess.get('user')!=user['id']:return self.reply(404,{'error':'Sesión de voz no disponible.'})
                        if path=='/api/adi/realtime/tool':
                            name=str(data.get('name',''))[:60]
                            result=adi_realtime.run_tool(c,now,user,name,str(data.get('arguments','{}'))[:2000])
                            return self.reply(200,{'output':json.dumps(result,ensure_ascii=False,default=str)[:4000]})
                        if path=='/api/adi/realtime/usage':
                            try:usage=json.loads(str(data.get('usage','{}'))[:4000])
                            except ValueError:return self.reply(400,{'error':'Datos inválidos.'})
                            out=adi_realtime.record(c,now,data['session_id'],usage) or {}
                            if data.get('closed') is True:
                                try:secs=int(float(str(data.get('seconds','0'))))
                                except ValueError:secs=0
                                adi_realtime.close(c,now,data['session_id'],secs)
                            cfg=adi_realtime.settings(c)
                            return self.reply(200,{'ok':True,'month_usd':adi_realtime.month_usage(c,now)['usd'],'limit_reached':adi_realtime.month_usage(c,now)['usd']>=cfg['monthly_usd']})
                        return self.reply(404,{'error':'No encontrado.'})
                    except adi_realtime.RealtimeError as error:
                        return self.reply(error.status,{'error':str(error)})
                    except __import__('adi_voice').VoiceError as error:
                        return self.reply(error.status,{'error':str(error)})
                if path == '/api/adi/assistant/prefs':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                    import adi_prefs
                    saved=adi_prefs.reset(c,user['id']) if data.get('reset') is True else adi_prefs.save(c,user['id'],data)
                    return self.reply(200,{'ok':True,'prefs':saved})
                if path == '/api/adi/admin':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                    import adi_exec
                    # Nunca se guardan ni se envían a la IA contraseñas, claves o tokens que el usuario escriba por error.
                    prompt=adi_exec.redact(str(data.get('message','')).strip())
                    if not prompt or len(prompt)>2000:return self.reply(400,{'error':'Escribe una consulta de hasta 2000 caracteres.'})
                    regenerate=data.get('regenerate') is True
                    chosen=str(data.get('conversation_id',''))
                    conversation=c.execute('SELECT id,title FROM adi_admin_conversations WHERE id=? AND user_id=?',(chosen,user['id'])).fetchone() if chosen.isdigit() else None
                    if chosen and not conversation:return self.reply(404,{'error':'Conversación no disponible.'})
                    if regenerate and not conversation:return self.reply(400,{'error':'No hay una respuesta que regenerar.'})
                    # Contexto de la conversación (solo la de este usuario) para que ADI entienda «¿y la segunda?». Al regenerar se omite la última respuesta.
                    past=c.execute('SELECT m.id,m.role,m.content FROM adi_admin_messages m WHERE m.conversation_id=? ORDER BY m.id DESC LIMIT 11',(conversation['id'],)).fetchall() if conversation else []
                    if regenerate:
                        if len(past)<2 or past[0]['role']!='adi' or past[1]['role']!='user':return self.reply(400,{'error':'No hay una respuesta que regenerar.'})
                        prompt=past[1]['content'];past=past[2:]
                    history=[{'role':'user' if r['role']=='user' else 'assistant','content':str(r['content'])[:1500]} for r in reversed(past[:10])]
                    c.commit()  # la consulta a la IA puede tardar: no se deja abierta la transacción de la sesión
                    import adi_modes
                    mode=adi_modes.normalize(data.get('mode'))
                    import adi_cards
                    # ADI 8.0: «abre la segunda» se resuelve con las órdenes que la persona tiene en pantalla (ids validados; solo lectura).
                    now_q=reception_now();result=(None if regenerate else adi_cards.resolve(c,prompt,data.get('shown',''))) or adi.admin_reply(c,prompt,now_q,history,user,mode=mode);answer=result['answer']
                    meta=adi_exec.meta(result.get('tools') or [],now_q)
                    if not meta['steps']:meta['steps']=['Revisando registros'];meta['sources']=['Órdenes y agenda (respuesta por datos)']
                    if result.get('summary_sources'):meta['steps']=['Calculando el resumen gerencial'];meta['sources']=result['summary_sources']
                    if result.get('source')=='contexto':meta['steps']=['Usando la lista mostrada'];meta['sources']=['Órdenes mostradas en esta conversación']
                    if result.get('source')=='documentacion':
                        meta['steps']=['Consultando documentación técnica'];meta['sources']=result['sources']
                    c.execute('INSERT INTO adi_actions(user_id,action,created_at,details) VALUES (?,?,?,?)',(user['id'],'admin_regenerate' if regenerate else 'admin_query',appointments.stamp(appointments.now()),prompt[:500]))
                    stamp=reception_now().isoformat(timespec='seconds')
                    if not conversation:
                        title=re.sub(r'\s+',' ',prompt)[:60]
                        conversation={'id':c.execute('INSERT INTO adi_admin_conversations(user_id,title,created_at,updated_at) VALUES (?,?,?,?)',(user['id'],title,stamp,stamp)).lastrowid,'title':title}
                    user_mid=None
                    if not regenerate:user_mid=c.execute("INSERT INTO adi_admin_messages(conversation_id,role,content,created_at) VALUES (?,'user',?,?)",(conversation['id'],prompt,stamp)).lastrowid
                    mid=c.execute("INSERT INTO adi_admin_messages(conversation_id,role,content,links,created_at) VALUES (?,'adi',?,?,?)",(conversation['id'],answer,json.dumps(result.get('links',[]),ensure_ascii=False),stamp)).lastrowid
                    if adi_exec.installed(c):c.execute('INSERT INTO adi_admin_meta(message_id,steps,sources,consulted_at,origin) VALUES (?,?,?,?,?)',(mid,json.dumps(meta['steps'],ensure_ascii=False),json.dumps(meta['sources'],ensure_ascii=False),meta['consulted_at'],result.get('source','datos')))
                    c.execute('UPDATE adi_admin_conversations SET updated_at=? WHERE id=?',(stamp,conversation['id']))
                    # ADI 8.0: cada orden de las tarjetas con sus datos reales (cliente, equipo, entrega, atraso, responsable, saldo y prioridad).
                    cards=[adi_cards.enrich(c,card,reception_now().date()) for card in (result.get('cards') or [])]
                    return self.reply(200,{'answer':answer,'links':result.get('links',[]),'source':result.get('source','datos'),'live':adi.snapshot(c,reception_now()),'ai_enabled':bool(os.getenv('OPENAI_API_KEY')),
                                           'conversation':{'id':conversation['id'],'title':conversation['title']},'created_at':stamp,'message_id':mid,'user_message_id':user_mid,'prompt':prompt,
                                           'steps':meta['steps'],'sources':meta['sources'],'consulted_at':meta['consulted_at'],'service':adi_exec.service(c,reception_now()),
                                           'mode':mode,'cards':cards,'navigate':result.get('navigate',''),'draft':bool(result.get('draft'))})
                if path == '/api/portal/settings':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración configura el portal del cliente.'})
                    import client_portal
                    try:saved=client_portal.save_settings(c,data)
                    except ValueError as error:return self.reply(400,{'error':str(error)})
                    audit(c,user['id'],'portal_settings');return self.reply(200,{'settings':saved,'labels':client_portal.LABELS,'installed':client_portal.installed(c)})
                if path == '/api/adi/admin/feedback':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede usar la asistente administrativa.'})
                    import adi_exec
                    if not adi_exec.installed(c):return self.reply(409,{'error':'Falta aplicar la migración 125 (Sistema → Migraciones).'})
                    mid=str(data.get('message_id',''));rating=str(data.get('rating',''))
                    if not mid.isdigit() or rating not in ('1','-1','0'):return self.reply(400,{'error':'Datos inválidos.'})
                    own=c.execute("SELECT m.id FROM adi_admin_messages m JOIN adi_admin_conversations v ON v.id=m.conversation_id WHERE m.id=? AND m.role='adi' AND v.user_id=?",(int(mid),user['id'])).fetchone()
                    if not own:return self.reply(404,{'error':'Respuesta no disponible.'})
                    if rating=='0':c.execute('DELETE FROM adi_admin_feedback WHERE message_id=?',(own['id'],))
                    else:c.execute('INSERT INTO adi_admin_feedback(message_id,user_id,rating,created_at) VALUES (?,?,?,?) ON CONFLICT(message_id) DO UPDATE SET rating=excluded.rating,created_at=excluded.created_at',(own['id'],user['id'],int(rating),reception_now().isoformat(timespec='seconds')))
                    return self.reply(200,{'ok':True,'rating':int(rating)})
                if path=='/api/adi/live/settings':
                    # ADI Live Support — Configuración (solo administración). Activar exige la palabra ACTIVAR y cierra en silencio lo antiguo.
                    import support_sessions
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración configura el centro de atención.'})
                    action=str(data.get('action',''));now_ls=reception_now()
                    try:
                        if action=='save':support_sessions.save_settings(c,data,user,now_ls);audit(c,user['id'],'live_support_settings')
                        elif action=='activate':result=support_sessions.activate(c,user,now_ls,data.get('confirm'));audit(c,user['id'],'live_support_activated');c.commit();return self.reply(200,result)
                        elif action=='deactivate':support_sessions.deactivate(c,user,now_ls);audit(c,user['id'],'live_support_deactivated')
                        elif action=='reconcile':
                            # Customer Care 6.0: primero simulación; aplicar exige la palabra RECONCILIAR. Nunca borra ni cierra solicitudes humanas.
                            apply=data.get('apply') is True
                            if apply and str(data.get('confirm','')).strip().upper()!='RECONCILIAR':return self.reply(400,{'error':'Escribe RECONCILIAR para confirmar.'})
                            result=support_sessions.reconcile(c,now_ls,user,apply)
                            if apply:audit(c,user['id'],'live_support_reconciled',result['to_staff']+result['to_close'])
                            c.commit();return self.reply(200,result)
                        elif action=='recover_missed':
                            import whatsapp_adi
                            if str(data.get('confirm','')).strip().upper()!='PASAR':return self.reply(400,{'error':'Escribe PASAR para confirmar.'})
                            try:result=whatsapp_adi.recover_missed(c,now_ls)
                            except ValueError as error:return self.reply(409,{'error':str(error)})
                            audit(c,user['id'],'whatsapp_missed_recovered',result['recovered']);c.commit();return self.reply(200,result)
                        else:return self.reply(400,{'error':'Acción no válida.'})
                    except support_sessions.SupportError as error:return self.reply(error.status,{'error':str(error)})
                    c.commit();return self.reply(200,{'installed':support_sessions.installed(c),'settings':support_sessions.settings(c),'simulation':support_sessions.simulate_activation(c,now_ls)})
                live_action=re.fullmatch(r'/api/adi/live/([0-9]+)',path)
                if live_action:
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    conv=c.execute('SELECT * FROM adi_conversations WHERE id=?',(int(live_action[1]),)).fetchone()
                    if not conv:return self.reply(404,{'error':'Conversación no disponible.'})
                    status,payload=live_support.act(c,conv,user,data,appointments.stamp(appointments.now()),reception_now())
                    if status==200:audit(c,user['id'],'adi_conversation_'+str(data.get('action')),conv['id'])
                    return self.reply(status,payload)
                if path == '/api/logout':
                    c.execute('DELETE FROM sessions WHERE token_hash=?', (digest(token),))
                    audit(c, user['id'], 'logout_idle' if data.get('reason')=='idle' else 'logout')
                    return self.reply(200, {'ok':True}, cookie=self.cookie('',0))
                if path == '/api/session/activity':
                    # Lo llama el navegador solo tras actividad real (teclado, clics, navegación) o al pulsar «Continuar sesión».
                    c.execute('UPDATE sessions SET last_activity=? WHERE token_hash=?',(int(time.time()),digest(token)))
                    no_show_tick(c,reception_now())
                    try:
                        import whatsapp_business
                        whatsapp_business.tick(c,reception_now());c.commit()
                    except Exception as error:print('whatsapp-tick',type(error).__name__,flush=True)
                    return self.reply(200,{'ok':True,'idle_seconds':IDLE_SECONDS,'warning_seconds':IDLE_WARNING})
                if path=='/api/maintenance/reminders':
                    import maintenance_reminders
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede gestionar los recordatorios.'})
                    now=reception_now()
                    if data.get('enabled') in (True,False):
                        c.execute("INSERT INTO system_state(key,value) VALUES ('maintenance_reminders',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",('on' if data['enabled'] else 'off',))
                        audit(c,user['id'],'maintenance_reminders_'+('on' if data['enabled'] else 'off'))
                    elif data.get('action')=='run':
                        if not maintenance_reminders.enabled(c):return self.reply(409,{'error':'Activa primero los recordatorios automáticos.'})
                        try:ready=mail_pro.configured()
                        except mail_pro.MailError:ready=False
                        if not ready:return self.reply(409,{'error':'El correo del sistema no está configurado.'})
                        if limited(c,'maint-run:'+str(user['id']),limit=12,window=3600):return self.reply(429,{'error':'Espera antes de volver a enviar.'})
                        summary=maintenance_reminders.run(c,now,maintenance_deliver);audit(c,user['id'],'maintenance_reminders_run')
                        return self.reply(200,{'ok':True,'summary':summary,'reminders':maintenance_reminders.status(c,now.date())})
                    elif data.get('action')=='handled' and str(data.get('id','')).isdigit():
                        c.execute("UPDATE maintenance_responses SET handled_at=?,handled_by=? WHERE id=? AND handled_at=''",(now.isoformat(timespec='seconds'),user['id'],int(data['id'])))
                    else:return self.reply(400,{'error':'Acción no disponible.'})
                    return self.reply(200,{'ok':True,'reminders':maintenance_reminders.status(c,now.date())})
                maintenance_route=re.fullmatch(r'/api/maintenance/([0-9]+)',path)
                if maintenance_route:
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede modificar la agenda.'})
                    status,payload=maintenance.update(c,int(maintenance_route[1]),data,user,reception_now())
                    if status==200:audit(c,user['id'],'maintenance_updated',int(maintenance_route[1]))
                    return self.reply(status,payload)
                consent_route=re.fullmatch(r'/api/clients/([0-9]{1,9})/whatsapp/consent',path)
                if consent_route:
                    import whatsapp_business
                    try:
                        cid=int(consent_route[1])
                        result=whatsapp_business.client_consent(c,cid,user,data,reception_now())
                        audit(c,user['id'],'whatsapp_client_consent_'+result['consent']['state'],cid)
                        return self.reply(200,result)
                    except whatsapp_business.WhatsAppError as error:return self.reply(error.status,{'error':str(error)})
                if path in ('/api/clients/import/preview','/api/clients/import/commit'):
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede importar clientes.'})
                    try:
                        raw=base64.b64decode(str(data.get('content','')),validate=True);filename=str(data.get('filename',''))[:200]
                        if path.endswith('preview'):
                            return self.reply(200,client_import.summary(client_import.analyze(c,raw,filename)))
                        merge=[value for value in str(data.get('merge','')).split(',') if value.strip().isdigit()]
                        result=client_import.commit(c,raw,filename,str(data.get('sha256','')),merge,user['id'],reception_now().isoformat(timespec='seconds'),make_backup)
                    except (client_import.ImportError_,ValueError) as error:
                        c.rollback()
                        return self.reply(400,{'error':str(error) if isinstance(error,client_import.ImportError_) else 'El archivo no se pudo leer.'})
                    audit(c,user['id'],'clients_imported',result['batch'])
                    return self.reply(201,result)
                if path == '/api/client-registry':
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    status,payload=client_registry.save(c,data,user)
                    if status in (200,201):audit(c,user['id'],'client_registry_saved',payload['id'])
                    return self.reply(status,payload)
                photo_route=re.fullmatch(r'/api/orders/([0-9]+)/photos',path)
                if photo_route:
                    oid=int(photo_route[1])
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                    action=str(data.get('action','add'))
                    import reception_details
                    def jpeg(field):
                        try:content=base64.b64decode(str(data.get(field,'')),validate=True)
                        except Exception:return None
                        # Solo JPEG real (cabecera y cierre), del tamaño que produce la reducción en el navegador.
                        return content if content[:3]==b'\xff\xd8\xff' and content[-2:]==b'\xff\xd9' and 200<=len(content)<=600000 else None
                    meta=lambda:(str(data.get('category','recepcion')) if str(data.get('category','recepcion')) in reception_details.PHOTO_CATEGORIES else 'recepcion',
                                 re.sub(r'\s+',' ',str(data.get('subject',''))).strip()[:40],re.sub(r'\s+',' ',str(data.get('note',''))).strip()[:300])
                    if action in ('delete','main','meta','annotate'):
                        if not str(data.get('photo_id','')).isdigit():return self.reply(400,{'error':'Foto no válida.'})
                        target=c.execute("SELECT id,is_main FROM order_photos WHERE id=? AND order_id=? AND deleted_at=''",(int(data['photo_id']),oid)).fetchone()
                        if not target:return self.reply(404,{'error':'Foto no disponible.'})
                        now_photo=reception_now().isoformat(timespec='seconds')
                        if action=='delete':
                            # 1.5.262: la evidencia nunca se borra: queda en el historial con quién, cuándo y por qué (solo administración).
                            if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede eliminar evidencia de una orden.'})
                            reason=re.sub(r'\s+',' ',str(data.get('reason',''))).strip()
                            if len(reason)<5:return self.reply(400,{'error':'Indica el motivo de la eliminación (al menos 5 caracteres).','fields':{'reason':'Motivo obligatorio.'}})
                            c.execute('UPDATE order_photos SET deleted_at=?,deleted_by=?,delete_reason=?,is_main=0 WHERE id=?',(now_photo,user['id'],reason[:300],target['id']))
                            if target['is_main']:c.execute("UPDATE order_photos SET is_main=1 WHERE id=(SELECT id FROM order_photos WHERE order_id=? AND deleted_at='' ORDER BY position,id LIMIT 1)",(oid,))
                            audit(c,user['id'],'order_photo_deleted',oid)
                        elif action=='meta':
                            category,subject,note=meta();c.execute('UPDATE order_photos SET category=?,subject=?,note=? WHERE id=?',(category,subject,note,target['id']));audit(c,user['id'],'order_photo_meta',oid)
                            # 1.5.265: cambiar el nombre del archivo (seguro, único en la orden y sin datos del cliente). El original guardado no cambia.
                            if str(data.get('filename','')).strip():
                                try:new_name=reception_details.photo_name(c,oid,category,subject,str(data.get('filename')),exclude=target['id'])
                                except reception_details.NameError_ as error:return self.reply(400,{'error':str(error),'fields':{'filename':str(error)}})
                                old=c.execute('SELECT filename FROM order_photos WHERE id=?',(target['id'],)).fetchone()[0]
                                if new_name!=old:c.execute('UPDATE order_photos SET filename=? WHERE id=?',(new_name,target['id']));audit(c,user['id'],'order_photo_renamed',oid)
                                return self.reply(200,{'ok':True,'filename':new_name})
                        elif action=='annotate':
                            # Las marcas se guardan en una COPIA: el original no cambia y sigue siendo la evidencia.
                            marked=jpeg('data')
                            if not marked:return self.reply(400,{'error':'La copia con marcas no se pudo leer.'})
                            c.execute('UPDATE order_photos SET annotated=?,annotated_by=?,annotated_at=? WHERE id=?',(base64.b64encode(marked).decode('ascii'),user['id'],now_photo,target['id']));audit(c,user['id'],'order_photo_marked',oid)
                        else:
                            c.execute("UPDATE order_photos SET is_main=(id=?) WHERE order_id=? AND deleted_at=''",(target['id'],oid));audit(c,user['id'],'order_photo_main',oid)
                        return self.reply(200,{'ok':True})
                    if c.execute("SELECT COUNT(*) FROM order_photos WHERE order_id=? AND deleted_at=''",(oid,)).fetchone()[0]>=ORDER_PHOTO_LIMIT:return self.reply(409,{'error':'La orden ya tiene el máximo de '+str(ORDER_PHOTO_LIMIT)+' fotos.'})
                    content=jpeg('data')
                    if not content:return self.reply(400,{'error':'Formato de foto no admitido o tamaño excesivo.'})
                    marked=jpeg('annotated') if data.get('annotated') else None
                    try:position=max(0,min(99,int(str(data.get('position','0')))))
                    except ValueError:position=0
                    main=data.get('main') is True
                    category,subject,note=meta()
                    # 1.5.265: nombre descriptivo sugerido o el que escribió el usuario (seguro, único y sin datos del cliente); el nombre original
                    # del archivo se guarda solo como metadato.
                    try:filename=reception_details.photo_name(c,oid,category,subject,str(data.get('filename','') or ''))
                    except reception_details.NameError_ as error:return self.reply(400,{'error':str(error),'fields':{'filename':str(error)}})
                    if main:c.execute('UPDATE order_photos SET is_main=0 WHERE order_id=?',(oid,))
                    stamp_photo=reception_now().isoformat(timespec='seconds')
                    pid=c.execute('INSERT INTO order_photos(order_id,position,is_main,mime,size,data,created_by,created_at,category,subject,note,filename,annotated,annotated_by,annotated_at,original_name) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                                  (oid,position,1 if main else 0,'image/jpeg',len(content),base64.b64encode(content).decode('ascii'),user['id'],stamp_photo,category,subject,note,filename,
                                   base64.b64encode(marked).decode('ascii') if marked else '',user['id'] if marked else None,stamp_photo if marked else '',reception_details.original_name(data.get('original_name','')))).lastrowid
                    audit(c,user['id'],'order_photo_added',oid)
                    return self.reply(201,{'ok':True,'id':pid,'filename':filename})
                if path=='/api/part-notices/settings':
                    import part_notices,order_part_requests
                    if data.get('auto') not in (True,False):return self.reply(400,{'error':'Valor inválido.'})
                    try:part_notices.set_enabled(c,data['auto'],user)
                    except order_part_requests.PartError as error:return self.reply(error.status,{'error':str(error)})
                    audit(c,user['id'],'part_notices_auto_'+('on' if data['auto'] else 'off'));c.commit()
                    return self.reply(200,{'ok':True,'auto':data['auto']})
                parts_post=re.fullmatch(r'/api/orders/([0-9]+)/part-requests(?:/([0-9]+))?',path)
                if parts_post:
                    import order_part_requests,part_cancellations,part_notices
                    oid=int(parts_post[1]);now=reception_now();action=str(data.get('action',''))
                    try:
                        if not parts_post[2]:result={'id':order_part_requests.create(c,oid,data,user,now)}
                        elif action=='notices_retry':
                            # Reintento controlado de los avisos fallidos de este repuesto (el mismo texto; hasta 3 intentos).
                            if user['role']!='administrador':return self.reply(403,{'error':'Solo administración reintenta los avisos.'})
                            order_part_requests._request(c,oid,int(parts_post[2]));c.commit()
                            sent=part_notices.retry_failed(c,now,part_notice_mail,int(parts_post[2]));c.commit()
                            return self.reply(200,{'ok':True,'sent':len(sent)})
                        else:
                            rid=int(parts_post[2])
                            def cancel_request(c,oid,rid,data,user,now):
                                cid,new=part_cancellations.request(c,oid,rid,data,user,now)
                                return {'cancellation_id':cid,'notify':['cancelacion_solicitada','cancelacion_solicitada:%d'%cid] if new else None}
                            def cancel_decide(c,oid,rid,data,user,now):
                                out=part_cancellations.decide(c,oid,rid,data,user,now)
                                return {**out,'notify':['cancelacion_'+out['status'],'cancelacion_%s:%d'%(out['status'],out['cancellation_id'])]}
                            def cancel_direct(c,oid,rid,data,user,now):
                                out=part_cancellations.direct(c,oid,rid,data,user,now)
                                return {**out,'notify':None if out.get('duplicate') else ['cancelacion_aprobada','cancelacion_aprobada:%d'%out['cancellation_id']]}
                            def refund(c,oid,rid,data,user,now):
                                out=part_cancellations.refund(c,oid,rid,data,user,now)
                                return {**out,'notify':['reembolso','reembolso:%d'%out['refund_id']] if out.get('refund_id') else None}
                            handler={'update':order_part_requests.update,'advance':order_part_requests.advance,'situation':order_part_requests.set_situation,
                                     'cancel_request':cancel_request,'cancel_review':lambda *a:{'cancellation_id':part_cancellations.review(*a)},'cancel_decide':cancel_decide,
                                     'cancel_direct':cancel_direct,'refund':refund}.get(action)
                            if not handler:return self.reply(400,{'error':'Acción inválida.'})
                            result=handler(c,oid,rid,data,user,now)
                        # 1.5.257: eventos reales del repuesto que cambian el estado de la orden (pedido, recepción, instalación).
                        import repair_status
                        if not parts_post[2]:repair_status.auto(c,oid,'part_requested',now,user['id'])
                        elif action=='advance' and str(data.get('stage',''))=='recibido':repair_status.auto(c,oid,'part_received',now,user['id'])
                        elif action=='advance' and str(data.get('stage',''))=='instalacion':repair_status.auto(c,oid,'part_installing',now,user['id'])
                        elif action in ('cancel_direct','cancel_decide'):repair_status.auto(c,oid,'part_received',now,user['id'],'Pedido de repuesto cancelado: no quedan repuestos en espera.')
                        c.execute('UPDATE orders SET updated_at=?,revision=revision+1 WHERE id=?',(now.isoformat(timespec='microseconds'),oid))
                        audit(c,user['id'],'order_part_'+(action or 'create'),oid)
                    except order_part_requests.PartError as error:c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    c.commit();notice=result.pop('notify',None)
                    if notice:part_notify(c,int(parts_post[2]),notice,now)
                    status_notify(c,oid,now)
                    return self.reply(200,{'ok':True,**result})
                evidence_post=re.fullmatch(r'/api/orders/([0-9]+)/(uploads|followups/draft|followups/files/([0-9]+))',path)
                if evidence_post or path=='/api/followups/settings':
                    import order_evidence,order_followups
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    now=reception_now()
                    try:
                        if path=='/api/followups/settings':
                            result={'max_files':order_evidence.set_max_files(c,data.get('max_files'),user)};audit(c,user['id'],'followup_settings')
                        else:
                            oid=int(evidence_post[1]);order_followups._order(c,oid);action=str(data.get('action',''))
                            if evidence_post[2]=='uploads':
                                handler={'start':lambda:order_evidence.start(c,oid,data,user,now),'part':lambda:order_evidence.put_part(c,oid,data,user),
                                         'finish':lambda:order_evidence.finish(c,oid,data,user),'cancel':lambda:order_evidence.cancel(c,oid,data,user)}.get(action)
                                if not handler:return self.reply(400,{'error':'Acción inválida.'})
                                result=handler()
                            elif evidence_post[2]=='followups/draft':
                                if action=='discard':order_evidence.draft_discard(c,oid,user);result={'discarded':True}
                                else:result=order_evidence.draft_save(c,oid,data,user,now)
                            else:
                                result=order_evidence.change(c,oid,int(evidence_post[3]),data,user,now);audit(c,user['id'],'order_evidence_change',oid)
                    except (order_evidence.EvidenceError,order_followups.FollowupError) as error:c.commit();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    c.commit();return self.reply(200,{'ok':True,**result})
                # 1.5.257: mensaje de seguimiento según el estado real (ADI con datos depurados o la explicación del estado). No se envía nada.
                adi_post=re.fullmatch(r'/api/orders/([0-9]+)/adi',path)
                if adi_post:
                    # 1.5.265: acciones del panel de ADI. Ninguna cambia la orden: revisar un texto, preparar un recordatorio o un informe y
                    # descartar una recomendación informativa (solo para este usuario). Lo preparado se revisa y se envía por los flujos de siempre.
                    import adi_order
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    oid=int(adi_post[1]);action=str(data.get('action',''));now_adi=reception_now().replace(tzinfo=None)
                    if limited(c,'adi-order:'+str(user['id']),limit=600,window=3600):return self.reply(429,{'error':'Demasiadas solicitudes a ADI. Intenta en unos minutos.'})
                    ctx=adi_order.context(c,oid)
                    if not ctx:return self.reply(404,{'error':'Orden no disponible.'})
                    try:
                        if action=='check':
                            channel=str(data.get('channel','whatsapp'));return self.reply(200,adi_order.check_message(ctx,str(data.get('text',''))[:6000],channel if channel in ('whatsapp','correo') else 'whatsapp'))
                        if action=='dismiss':
                            adi_order.dismiss(c,oid,user,str(data.get('key',''))[:60],str(data.get('fingerprint',''))[:64],now_adi);audit(c,user['id'],'adi_recommendation_dismissed',oid)
                            return self.reply(200,adi_order.panel(c,oid,user,now_adi))
                        if action=='restore':
                            c.execute('DELETE FROM adi_dismissals WHERE order_id=? AND user_id=?',(oid,user['id']));audit(c,user['id'],'adi_recommendations_restored',oid)
                            return self.reply(200,adi_order.panel(c,oid,user,now_adi))
                        if action=='payment_message':
                            result=adi_order.payment_message(c,oid,ctx,now_adi);audit(c,user['id'],'adi_payment_message_prepared',oid);return self.reply(200,result)
                        if action=='report':
                            import order_battery
                            battery=adi_order.battery_explanation(order_battery.current_assessment(c,oid,trend=True))
                            audit(c,user['id'],'adi_report_prepared',oid)
                            result={'report':adi_order.report(ctx,adi_order.recommendations(ctx,now_adi),battery)}
                            if battery:result['battery_customer']=battery['customer']
                            return self.reply(200,result)
                    except adi_order.AdiOrderError as error:return self.reply(error.status,{'error':str(error)})
                    return self.reply(400,{'error':'Acción no válida.'})
                found_cc=re.fullmatch(r'/api/collections/client/([0-9]{1,9})',path)
                if found_cc:
                    import collections_center as cc
                    if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                    try:cc.act(c,int(found_cc[1]),user,data,reception_now(),audit);c.commit()
                    except cc.CollectionsError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    return self.reply(200,cc.client_file(c,int(found_cc[1]),reception_now()))
                if path=='/api/finance/rates':
                    import interest_engine as ie
                    if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                    action=str(data.get('action',''));now_r=reception_now()
                    try:
                        if action=='add':rid=ie.add_rate(c,data,user,now_r);audit(c,user['id'],'financial_rate_added',rid)
                        elif action in ('validate','annul'):
                            rid=int(data.get('id') or 0);ie.set_rate_status(c,rid,'validada' if action=='validate' else 'anulada',data.get('note'),user);audit(c,user['id'],'financial_rate_'+action,rid)
                        elif action=='policy':ie.save_policy(c,data);audit(c,user['id'],'interest_policy_saved')
                        elif action=='mode':ie.set_mode(c,str(data.get('mode','')))
                        else:return self.reply(400,{'error':'Acción no válida.'})
                    except ie.InterestError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    c.commit();return self.reply(200,{'installed':ie.installed(c),'rates':ie.rates(c),'policy':ie.policy(c),'mode':ie.mode(c),'modes':ie.MODES,'kinds':ie.KINDS,
                                                      'source':ie.BCE_SOURCE,'note':ie.LEGAL_NOTE,'message':''})
                interest_match=re.fullmatch(r'/api/orders/([0-9]+)/interest-sim',path)
                if interest_match:
                    # Simulador de intereses: estimado sin efectos (no se guarda, no cambia saldos y no se comunica al cliente).
                    import interest_engine as ie
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración simula intereses.'})
                    oid=int(interest_match[1])
                    if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                    try:result=ie.for_order(c,oid,reception_now().date(),data)
                    except ie.InterestError as error:return self.reply(error.status,{'error':str(error)})
                    audit(c,user['id'],'interest_simulated',oid);return self.reply(200,result)
                commitments_match=re.fullmatch(r'/api/orders/([0-9]+)/commitments',path)
                if commitments_match:
                    # ADI 3.0 · fase 2: compromisos de pago. Registra lo que aceptó el cliente; no registra pagos ni cambia saldos.
                    import payment_commitments
                    oid=int(commitments_match[1])
                    if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                    if limited(c,'commitments:'+str(user['id']),limit=120,window=3600):return self.reply(429,{'error':'Demasiadas solicitudes. Intenta en unos minutos.'})
                    now_pc=reception_now()
                    try:
                        c.commit();c.execute('BEGIN IMMEDIATE')
                        payment_commitments.act(c,oid,user,data,now_pc,audit);c.commit()
                    except payment_commitments.CommitmentError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    return self.reply(200,payment_commitments.for_order(c,oid,now_pc.date()))
                adi_comms_match=re.fullmatch(r'/api/orders/([0-9]+)/adi-comms',path)
                if adi_comms_match:
                    # ADI 3.0 · fase 1: análisis integral, mensajes por motivo, control previo y retrasos. No envía nada ni cambia la orden.
                    import adi_comms
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    oid=int(adi_comms_match[1]);action=str(data.get('action',''));now_c=reception_now()
                    if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                    purpose,channel=str(data.get('purpose','') or '')[:40],str(data.get('channel','') or '')[:20]
                    text,fp=str(data.get('text','') or '')[:4000],str(data.get('fingerprint','') or '')[:64]
                    try:
                        if action=='analysis':
                            if limited(c,'adi-comms-read:'+str(user['id']),limit=600,window=3600):return self.reply(429,{'error':'Demasiadas consultas. Intenta en unos minutos.'})
                            return self.reply(200,adi_comms.analysis(c,oid,now_c))
                        if action=='precheck':
                            if limited(c,'status-verify:'+str(user['id']),limit=600,window=3600):return self.reply(429,{'error':'Demasiadas comprobaciones. Intenta en unos minutos.'})
                            return self.reply(200,adi_comms.precheck(c,oid,purpose,channel,text,fp,now_c))
                        if action=='record':
                            check=adi_comms.precheck(c,oid,purpose,channel,text,fp,now_c)
                            if not check['ok']:return self.reply(409,{'error':'El control previo al envío no se superó. Revisa los puntos marcados.','check':check})
                            adi_comms.record(c,oid,purpose,user['id'],audit);return self.reply(200,{'ok':True})
                        if action=='delay':
                            return self.reply(200,adi_comms.register_delay(c,oid,user,now_c,audit))
                        if action=='compose':
                            if limited(c,'adi-write:'+str(user['id']),limit=60,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de mensajes por hora. Intenta más tarde.'})
                            result=adi_comms.compose(c,oid,purpose,channel,str(data.get('note','') or ''),str(data.get('ai','1'))!='0',str(data.get('tone','') or 'profesional')[:20],now_c)
                            audit(c,user['id'],'adi_purpose_composed',oid);return self.reply(200,result)
                    except adi_comms.CommsError as error:return self.reply(error.status,{'error':str(error)})
                    return self.reply(400,{'error':'Acción no válida.'})
                status_message=re.fullmatch(r'/api/orders/([0-9]+)/status-message',path)
                if status_message:
                    import status_messages
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if data.get('action')=='verify':
                        # 1.5.267: comprobación del saldo antes de enviar (solo lectura; no consume el límite de redacción).
                        if limited(c,'status-verify:'+str(user['id']),limit=600,window=3600):return self.reply(429,{'error':'Demasiadas comprobaciones. Intenta en unos minutos.'})
                        if not c.execute('SELECT 1 FROM orders WHERE id=?',(int(status_message[1]),)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                        return self.reply(200,status_messages.verify(c,int(status_message[1]),str(data.get('fingerprint','') or '')[:64],str(data.get('text','') or '')[:4000]))
                    if limited(c,'adi-write:'+str(user['id']),limit=60,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de mensajes por hora. Intenta más tarde.'})
                    flag=lambda key:None if data.get(key) is None else data.get(key) is True or str(data.get(key))=='1'
                    options={'payment':flag('include_payment'),'progress':flag('include_progress'),'date':flag('include_date'),'tone':str(data.get('tone','') or '')[:20]}
                    try:result=status_messages.compose(c,int(status_message[1]),str(data.get('channel','')),str(data.get('note','') or ''),str(data.get('ai','1'))!='0',options)
                    except status_messages.MessageError as error:return self.reply(error.status,{'error':str(error)})
                    audit(c,user['id'],'status_message_composed',int(status_message[1]))
                    return self.reply(200,result)
                if path=='/api/live-guests':
                    import live_guests
                    try:
                        result=live_guests.act(c,user,data,reception_now());number=str(data.get('id') or '')
                        audit(c,user['id'],'live_guest_'+str(data.get('action',''))[:20],int(number) if number.isdigit() else None);return self.reply(200,result)
                    except live_guests.LiveError as error:c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                if path=='/api/pqrs/settings' or re.fullmatch(r'/api/pqrs/[0-9]+',path):
                    import pqrs
                    now=reception_now()
                    try:
                        if path=='/api/pqrs/settings':
                            result=pqrs.save_settings(c,data,user,now);audit(c,user['id'],'pqrs_settings');return self.reply(200,result)
                        cid=int(path.rsplit('/',1)[1])
                        ids=pqrs.act(c,user,cid,data,now);audit(c,user['id'],'pqrs_'+str(data.get('action',''))[:20],cid);c.commit()
                        for nid in ids:pqrs.deliver(c,nid,public_base_url())
                        return self.reply(200,pqrs.detail(c,user,cid))
                    except pqrs.PqrsError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                cancel_post=re.fullmatch(r'/api/orders/([0-9]+)/cancellation',path)
                if cancel_post:
                    # Cancelación: solicitar (personal, con verificación de identidad), confirmar, reabrir y cerrar (solo administración), evidencia.
                    import order_cancellations
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    oid=int(cancel_post[1]);action=str(data.get('action',''));now=reception_now();file=None
                    if data.get('file_data'):
                        try:file=(str(data.get('file_name','evidencia'))[:120],str(data.get('file_mime','')),base64.b64decode(str(data['file_data']),validate=True))
                        except (ValueError,TypeError):return self.reply(400,{'error':'La evidencia no es válida.'})
                    try:
                        if action=='request':cid=order_cancellations.request(c,oid,data,user,now,'personal',file);audit(c,user['id'],'order_cancel_requested',oid)
                        elif action=='attach':
                            row=order_cancellations.current(c,oid)
                            if not row or not file:return self.reply(400,{'error':'Adjunta un archivo a una cancelación vigente.'})
                            order_cancellations.attach(c,row['id'],file,user,now);audit(c,user['id'],'order_cancel_evidence',oid)
                        elif action=='confirm':
                            order_cancellations.confirm(c,oid,data,user,now);audit(c,user['id'],'order_cancel_confirmed',oid);c.commit()
                            order_cancellations.notify(c,oid,now)
                        elif action=='reopen':order_cancellations.reopen(c,oid,data,user,now);audit(c,user['id'],'order_cancel_reopened',oid)
                        elif action=='close':order_cancellations.close(c,oid,data,user,now);audit(c,user['id'],'order_cancel_closed',oid)
                        else:return self.reply(400,{'error':'Acción no válida.'})
                    except order_cancellations.CancelError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    c.commit();return self.reply(200,order_cancellations.detail(c,oid,user))
                if path.startswith('/api/whatsapp/') or re.fullmatch(r'/api/orders/[0-9]+/whatsapp/(consent|send)',path):
                    import whatsapp_business
                    now=reception_now()
                    try:
                        if path=='/api/whatsapp/center':
                            # WhatsApp Business Center 4.1: una sola entrada para citas, órdenes y proformas. El motor elige la plantilla.
                            import whatsapp_center
                            module=str(data.get('module',''));ref=str(data.get('id',''));action=str(data.get('action',''));token=data.get('token') or None
                            if not re.fullmatch(r'[0-9]{1,9}',ref):return self.reply(400,{'error':'Origen del mensaje no válido.'})
                            try:
                                if action=='preview':
                                    c.commit();return self.reply(200,whatsapp_center.prepare(c,module,ref,now,public_base_url(),user,token))
                                if action=='status':return self.reply(200,{'history':whatsapp_center.status(c,module,ref,now,user,token)})
                                if action!='send':return self.reply(400,{'error':'Acción no válida.'})
                                if limited(c,'whatsapp-center:%d'%user['id'],limit=40,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de envíos por hora.'})
                                result=whatsapp_center.send(c,module,ref,data,user,now,public_base_url())
                                if not result.get('duplicate'):audit(c,user['id'],'whatsapp_center_'+module+'_'+result['status'],int(ref))
                                c.commit();return self.reply(200,{'ok':True,'delivery':result})
                            except whatsapp_center.CenterError as error:
                                c.rollback();return self.reply(error.status,{'error':str(error)})
                        if path=='/api/whatsapp/settings':
                            result=whatsapp_business.save_settings(c,data,user);audit(c,user['id'],'whatsapp_settings');c.commit()
                            return self.reply(200,{'settings':result})
                        if path=='/api/whatsapp/event-template':
                            # Plantilla propia de un aviso (p. ej., confirmación de cancelación). Crear exige CREAR. Solo administración.
                            action=str(data.get('action',''))
                            if action not in ('create','status'):return self.reply(400,{'error':'Acción no válida.'})
                            if action=='create' and str(data.get('confirm','')).strip().upper()!='CREAR':return self.reply(400,{'error':'Escribe CREAR para confirmar.'})
                            if limited(c,'whatsapp-event-template:%d'%user['id'],10,300):return self.reply(429,{'error':'Espera unos minutos antes de volver a intentarlo.'})
                            result=whatsapp_business.event_template(c,user,now,str(data.get('event','')),action);audit(c,user['id'],'whatsapp_event_template_'+action);c.commit()
                            return self.reply(200,result)
                        if path=='/api/whatsapp/otp-template':
                            # Plantilla de autenticación para los códigos (crear exige escribir CREAR). Solo administración; queda en la auditoría.
                            action=str(data.get('action',''))
                            if action not in ('create','status'):return self.reply(400,{'error':'Acción no válida.'})
                            if action=='create' and str(data.get('confirm','')).strip().upper()!='CREAR':return self.reply(400,{'error':'Escribe CREAR para confirmar.'})
                            if limited(c,'whatsapp-otp-template:%d'%user['id'],10,300):return self.reply(429,{'error':'Espera unos minutos antes de volver a intentarlo.'})
                            result=whatsapp_business.otp_template(c,user,now,action);audit(c,user['id'],'whatsapp_otp_template_'+action);c.commit()
                            return self.reply(200,result)
                        if path=='/api/whatsapp/check':
                            if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                            if limited(c,'whatsapp-check:%d'%user['id'],6,300):return self.reply(429,{'error':'Espera unos minutos antes de volver a comprobar.'})
                            result=whatsapp_business.check(c,now,os.getenv('APP_URL','http://127.0.0.1:8010'));audit(c,user['id'],'whatsapp_check');c.commit()
                            return self.reply(200,{'check':result})
                        if path=='/api/whatsapp/test':
                            row=whatsapp_business.send_test(c,data,user,now);audit(c,user['id'],'whatsapp_test',row['id']);c.commit()
                            return self.reply(200,{'item':whatsapp_business.item(c,row)})
                        if path=='/api/whatsapp/process':
                            if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                            rows=whatsapp_business.tick(c,now,force=True);c.commit()
                            return self.reply(200,{'processed':len(rows)})
                        dismiss_match=re.fullmatch(r'/api/whatsapp/outbox/([0-9]+)/dismiss',path)
                        if dismiss_match:
                            row=whatsapp_business.dismiss_interrupted(c,int(dismiss_match[1]),user,now,str(data.get('reason','')));audit(c,user['id'],'whatsapp_dismiss_interrupted',row['id']);c.commit()
                            return self.reply(200,{'item':whatsapp_business.item(c,row)})
                        retry_match=re.fullmatch(r'/api/whatsapp/outbox/([0-9]+)/retry',path)
                        if retry_match:
                            row=whatsapp_business.retry(c,int(retry_match[1]),user,now);audit(c,user['id'],'whatsapp_retry',row['id']);c.commit()
                            return self.reply(200,{'item':whatsapp_business.item(c,row)})
                        order_match=re.fullmatch(r'/api/orders/([0-9]+)/whatsapp/(consent|send)',path)
                        if order_match:
                            oid=int(order_match[1])
                            if order_match[2]=='consent':
                                state=whatsapp_business.consent_for_order(c,oid,data,user,now);audit(c,user['id'],'whatsapp_consent_'+state['state'],oid);c.commit()
                            else:
                                row=whatsapp_business.send_manual(c,oid,str(data.get('event','')),user,now);audit(c,user['id'],'whatsapp_manual',oid);c.commit()
                            return self.reply(200,whatsapp_business.for_order(c,oid,user))
                    except whatsapp_business.WhatsAppError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':getattr(error,'fields',{})})
                    return self.reply(404,{'error':'Recurso no disponible.'})
                identity_post=re.fullmatch(r'/api/orders/([0-9]+)/identity/(contacts|revoke|contacts/([0-9]+)/revoke)',path)
                if identity_post:
                    # Contactos autorizados y revocación del acceso verificado por WhatsApp: solo administración, con auditoría. ADI nunca cambia teléfonos.
                    import whatsapp_identity
                    oid=int(identity_post[1]);now=reception_now()
                    try:
                        if identity_post[2]=='contacts':
                            cid=whatsapp_identity.add_contact(c,oid,data,user,now);audit(c,user['id'],'identity_contact_added',oid)
                        elif identity_post[2]=='revoke':
                            n=whatsapp_identity.revoke_sessions(c,oid,user,now);audit(c,user['id'],'identity_sessions_revoked',oid)
                        else:
                            whatsapp_identity.revoke_contact(c,oid,int(identity_post[3]),data,user,now);audit(c,user['id'],'identity_contact_revoked',oid)
                        c.commit()
                    except whatsapp_identity.IdentityError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    return self.reply(200,whatsapp_identity.overview(c,oid,user,now))
                if path=='/api/system/db-guardian':
                    # Acciones de Database Guardian. Comprobar y diagnosticar son de solo lectura (con reintentos seguros); la reparación
                    # controlada solo libera un bloqueo caducado o aplica migraciones ADITIVAS con respaldo verificado y la palabra APLICAR.
                    import db_guardian,db_migrations
                    if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                    if limited(c,'db-guardian:'+str(user['id']),limit=60,window=3600):return self.reply(429,{'error':'Demasiadas comprobaciones. Intenta en unos minutos.'})
                    action=str(data.get('action',''));now_g=reception_now();c.commit()
                    if action in ('check','diagnose','verify_migrations'):
                        result=db_guardian.check(c,now_g);audit(c,user['id'],'db_guardian_'+action);c.commit()
                        return self.reply(200,{**result,'incidents':db_guardian.history(c)[:40],'states':db_guardian.INCIDENT_STATES,'levels':db_guardian.LEVELS,
                                               **({'migration_items':db_guardian.migrations(c)['items']} if action!='check' else {})})
                    if action=='integrity':
                        result=db_guardian.integrity(c);audit(c,user['id'],'db_guardian_integrity');c.commit();return self.reply(200,result)
                    if action=='release_lock':
                        info=db_guardian.lock_info(c)
                        if not info:return self.reply(409,{'error':'No hay ningún bloqueo de migración.'})
                        if not info['expired']:return self.reply(409,{'error':'El bloqueo está vigente (aplicación en curso desde %s): no se libera.'%info['at']})
                        db_guardian.acquire(c,'reparación controlada',now_g) and db_guardian.release(c);audit(c,user['id'],'db_guardian_release_lock');c.commit()
                        return self.reply(200,db_guardian.status(c,now_g))
                    return self.reply(400,{'error':'Acción no válida.'})
                if path in ('/api/system/migrations/run','/api/system/migrations/approve','/api/system/migrations/mode','/api/system/migrations/retry'):
                    # ADI Database Guardian 5.0: ejecutar ahora, aprobar una migración supervisada, cambiar el modo o habilitar un nuevo intento.
                    import migration_engine
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración.'})
                    now_m=reception_now()
                    try:
                        if path.endswith('/run'):result=migration_engine.run_now(c,user,data,now_m)
                        elif path.endswith('/approve'):result=migration_engine.approve(c,user,data,now_m)
                        elif path.endswith('/mode'):result=migration_engine.set_mode(c,user,data,now_m)
                        else:result=migration_engine.reset_failures(c,user,str(data.get('name','')),now_m)
                    except migration_engine.EngineError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error)})
                    audit(c,user['id'],'migration_engine_'+path.rsplit('/',1)[-1]);c.commit()
                    return self.reply(200,{'result':result,'engine':migration_engine.overview(c,now_m)})
                if path=='/api/system/migrations/apply':
                    # Solo migraciones aditivas (crear tablas o índices nuevos), con respaldo verificado reciente y confirmación escrita.
                    import db_migrations
                    try:result=db_migrations.apply(c,user,reception_now(),data.get('confirm',''))
                    except db_migrations.MigrationError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'migrations':db_migrations.status(c,reception_now())})
                    audit(c,user['id'],'migrations_applied');c.commit()
                    print('migrations-applied',','.join(result['applied']),'lost:',','.join(result['lost']) or '-',flush=True)
                    return self.reply(200,result)
                if path=='/api/status-notices/settings':
                    import repair_status
                    try:repair_status.set_enabled(c,bool(data.get('auto')),user)
                    except repair_status.StatusError as error:return self.reply(error.status,{'error':str(error)})
                    audit(c,user['id'],'status_notices_'+('enabled' if data.get('auto') else 'disabled'))
                    return self.reply(200,{'ok':True,'auto':bool(data.get('auto'))})
                followup_post=re.fullmatch(r'/api/orders/([0-9]+)/(followups|messages)',path)
                if followup_post:
                    import order_followups
                    oid=int(followup_post[1]);now=reception_now()
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    try:
                        if followup_post[2]=='followups':
                            c.commit();c.execute('BEGIN IMMEDIATE');fid=order_followups.create(c,oid,data,user,now);audit(c,user['id'],'order_followup',oid);c.commit()
                            status_notify(c,oid,now)
                            return self.reply(201,{'ok':True,'id':fid})
                        action=str(data.get('action',''))
                        if action=='compose':
                            # selection: auto (último seguimiento comunicable), ids (los elegidos) o manual (sin seguimientos).
                            link=order_tracking_active(c,oid);ids=lambda key:[int(x) for x in str(data.get(key,'') or '').split(',') if x.isdigit()][:20]
                            selection=str(data.get('selection','') or ('ids' if str(data.get('followup_id','')).isdigit() else 'auto'))
                            chosen=None if selection=='auto' else [] if selection=='manual' else ids('followup_ids') or ids('followup_id')
                            cost={'1':True,'0':False}.get(str(data.get('cost','')))
                            return self.reply(200,order_followups.compose(c,oid,str(data.get('template','')),chosen,ids('history_ids') if selection=='ids' else [],cost,
                                                                          str(data.get('order_recommendations',''))=='1',link['url'] if link['active'] else ''))
                        if action=='prepare':
                            # Abrir WhatsApp a mano o copiar el texto: queda «preparado», nunca «enviado».
                            # Se registra el número al que se abrió la conversación (el del cliente si no se eligió otro).
                            manual=data.get('channel')=='whatsapp_manual';number=order_followups.ecuador_number(str(data.get('recipient','') or order_followups._order(c,oid)['phone'] or '')) if manual else ''
                            if manual and not number:return self.reply(400,{'error':'El número no es un celular válido para WhatsApp.','fields':{'recipient':'Número no válido.'}})
                            row,dup=order_followups.record(c,oid,dict(data,channel='whatsapp_manual' if manual else 'copia'),user,now,'preparado',recipient=number);order_followups.draft_discard(c,oid,user);c.commit()
                            return self.reply(200,{'ok':True,'message':row,'duplicate':dup})
                        if action=='whatsapp':
                            row,dup=order_followups.send_whatsapp(c,oid,data,user,now)
                            if row['status']!='error':order_followups.draft_discard(c,oid,user)
                            c.commit();audit(c,user['id'],'order_whatsapp',oid)
                            return self.reply(200 if row['status']!='error' else 502,{'ok':row['status']!='error','message':row,'duplicate':dup,'error':row['error']})
                        if action=='email':
                            return self.reply(*order_followup_mail(c,oid,data,user,now))
                        if action=='draft':
                            draft=order_followups.draft_save(c,oid,data,user,now);c.commit()
                            return self.reply(200,{'ok':True,'draft':draft})
                        if action=='draft_discard':
                            order_followups.draft_discard(c,oid,user);audit(c,user['id'],'order_message_draft_discard',oid);c.commit()
                            return self.reply(200,{'ok':True})
                        return self.reply(400,{'error':'Acción inválida.'})
                    except order_followups.FollowupError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                extension_post=re.fullmatch(r'/api/orders/([0-9]+)/extension',path)
                if extension_post or path=='/api/extensions/settings':
                    # 1.5.294 · Prórrogas: otorgar (o reemplazar), revocar, reintentar un aviso por correo y configurar recordatorios. Solo administración.
                    import order_extensions
                    now=reception_now();action=str(data.get('action',''))
                    try:
                        if path=='/api/extensions/settings':
                            if user['role']!='administrador':return self.reply(403,{'error':'Solo administración configura las prórrogas.'})
                            saved=order_extensions.save_settings(c,data);audit(c,user['id'],'order_extension_settings');return self.reply(200,{'ok':True,'settings':saved})
                        oid=int(extension_post[1])
                        if not order_extensions.ready(c):return self.reply(503,{'error':'Esta función necesita una actualización de la base de datos que todavía no se aplicó.'})
                        if action=='grant':
                            ext=order_extensions.grant(c,oid,data,user,now)
                            if ext.get('duplicate'):return self.reply(200,{'ok':True,'duplicate':True,'extension':ext})
                            notify=data.get('notify_client') is not False and order_extensions.settings(c)['notify_client']
                            ids=order_extensions.queue_notices(c,ext,now,notify)
                            audit(c,user['id'],'order_extension_granted',oid);c.commit()
                            # El correo sale después de confirmar la prórroga: si falla, la prórroga queda y el aviso se puede reintentar.
                            results=[order_extensions.send_mail(c,nid,now,extension_deliver) for nid in ids]
                            return self.reply(200,{'ok':True,'extension':ext,'mail':results})
                        if action=='revoke':
                            out=order_extensions.revoke(c,oid,data,user,now);audit(c,user['id'],'order_extension_revoked',oid);return self.reply(200,out)
                        if action=='retry':
                            out=order_extensions.retry(c,oid,data,user,now,extension_deliver);audit(c,user['id'],'order_extension_notice_retry',oid);return self.reply(200,out)
                        return self.reply(400,{'error':'Acción no válida.'})
                    except order_extensions.ExtensionError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                follow_route=re.fullmatch(r'/api/orders/([0-9]+)/follow-up',path)
                if follow_route:
                    oid=int(follow_route[1]);comment=str(data.get('comment','')).strip()
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                    if not comment or len(comment)>2000:return self.reply(400,{'error':'Indica un comentario de hasta 2000 caracteres.'})
                    now=reception_now();order_workspace.event(c,oid,user['id'],now,'follow_up',comment)
                    c.execute('UPDATE orders SET updated_at=?,revision=revision+1 WHERE id=?',(now.isoformat(timespec='microseconds'),oid))
                    audit(c,user['id'],'order_follow_up',oid)
                    return self.reply(201,{'ok':True})
                if path.startswith('/api/licenses/'):
                    # Licencias Pro: todo lo hace administración y queda en el historial (usuario, fecha y hora) y en la auditoría.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona las licencias.'})
                    now=reception_now()
                    import license_mail
                    try:
                        licenses.expire(c,now)
                        if path=='/api/licenses/new':
                            made=licenses.register_new(c,data,user,now);audit(c,user['id'],'license_registered',made['unit_id']);return self.reply(201,dict(made,ok=True))
                        if path=='/api/licenses/warranty-policy':
                            import license_warranty
                            result=license_warranty.publish(c,data,user,now)
                            if not result.get('duplicate'):audit(c,user['id'],'license_warranty_policy_published',result['id'])
                            return self.reply(200,{'ok':True,'policy':result})
                        if path=='/api/licenses/products':
                            item=licenses.save_product(c,data,user,now);audit(c,user['id'],'license_product_saved',item);return self.reply(200,{'ok':True,'id':item})
                        if path=='/api/licenses/products/duplicate':
                            item=licenses.duplicate_product(c,int(data.get('item_id') or 0),str(data.get('name','')),user,now);audit(c,user['id'],'license_product_duplicated',item);return self.reply(201,{'ok':True,'id':item})
                        if path=='/api/licenses/products/toggle':
                            licenses.toggle_product(c,int(data.get('item_id') or 0),data.get('active') is True,user,now);audit(c,user['id'],'license_product_toggled',int(data.get('item_id') or 0));return self.reply(200,{'ok':True})
                        if path=='/api/licenses/units/search':
                            import license_control
                            found=license_control.search_units(c,now,{k:str(data.get(k) or '') for k in ('product','client','status','q','state','from','to','field','etapa','proveedor','tipo','modalidad','fabricante')})
                            # Mismo control de costos que la consulta GET: ocultos salvo petición expresa autorizada (con auditoría).
                            shown=license_control.reveal_costs(c,user,parse_qs(urlsplit(self.path).query).get('costos',[''])[0]=='1',audit)
                            return self.reply(200,found if shown else license_control.strip_costs(found))
                        if path=='/api/licenses/units':
                            unit=licenses.register(c,data,user,now);audit(c,user['id'],'license_registered',unit);return self.reply(201,{'ok':True,'id':unit})
                        if path=='/api/licenses/units/bulk':
                            made=licenses.register_many(c,data,user,now);audit(c,user['id'],'license_bulk_registered',len(made));return self.reply(201,{'ok':True,'count':len(made)})
                        if path=='/api/licenses/check':
                            # Comprobación de duplicados mientras se escribe: solo huellas en el servidor; la respuesta no contiene credenciales.
                            pid=str(data.get('product_id') or '');product=licenses._product(c,int(pid)) if pid.isdigit() else {'id':0,'shared_seats':int(str(data.get('shared_seats') or '0')) if str(data.get('shared_seats') or '0').isdigit() else 0}
                            rows=data.get('rows') if isinstance(data.get('rows'),list) else []
                            entries=[{k:str(row.get(k) or '').strip() for k in ('key','username','password','license_code')}|({'file_sha256':row['file_sha256']} if re.fullmatch(r'[0-9a-f]{64}',str(row.get('file_sha256') or '')) else {}) for row in rows if isinstance(row,dict)]
                            exclude=int(data['unit_id']) if str(data.get('unit_id') or '').isdigit() else None
                            return self.reply(200,licenses.check_duplicates(c,product,entries,now.date(),exclude))
                        if path=='/api/licenses/products/adjust':
                            result=licenses.adjust_stock(c,data,user,now);audit(c,user['id'],'license_stock_adjusted',int(data.get('item_id') or 0));return self.reply(200,dict(result,ok=True))
                        if path=='/api/licenses/settings':
                            saved=licenses.save_display(c,data,user,now);audit(c,user['id'],'license_settings_saved');return self.reply(200,{'ok':True,'display':saved})
                        if path=='/api/licenses/alert-days':
                            import license_control
                            saved=license_control.save_alert_days(c,data,user,now);audit(c,user['id'],'license_alert_days_saved');return self.reply(200,{'ok':True,'alert_days':saved})
                        if path=='/api/licenses/whatsapp':
                            # License Management Pro 5.0: aviso de WhatsApp de una venta o licencia, con vista previa ya revisada y confirmación.
                            import license_whatsapp,whatsapp_business
                            kind,ref=(license_whatsapp.SALE,str(data.get('venta') or '')) if data.get('venta') else (license_whatsapp.UNIT,str(data.get('licencia') or ''))
                            if not ref.isdigit():return self.reply(400,{'error':'Indica la venta o la licencia.'})
                            try:row=license_whatsapp.send(c,user,now,kind,int(ref),str(data.get('event') or ''),data.get('confirm'))
                            except whatsapp_business.WhatsAppError as error:return self.reply(error.status,{'error':str(error)})
                            audit(c,user['id'],'license_whatsapp_'+row['status'],int(ref));c.commit();return self.reply(200,{'ok':True,'item':row})
                        if path=='/api/licenses/optout':
                            cid=str(data.get('client_id',''))
                            if not cid.isdigit() or not c.execute('SELECT 1 FROM clients WHERE id=?',(int(cid),)).fetchone():return self.reply(404,{'error':'Cliente no disponible.'})
                            license_mail.set_optout(c,int(cid),data.get('off') is True,user,now);audit(c,user['id'],'license_notices_optout' if data.get('off') is True else 'license_notices_optin',int(cid));return self.reply(200,{'ok':True})
                        if path=='/api/licenses/notices':
                            try:saved=license_mail.save_settings(c,data,now)
                            except license_mail.NoticeError as error:return self.reply(400,{'error':str(error),'fields':error.fields})
                            audit(c,user['id'],'license_notices_saved');return self.reply(200,{'ok':True,'settings':saved})
                        if path=='/api/licenses/notices/test':
                            email=str(data.get('email','')).strip()
                            if not re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+',email):return self.reply(400,{'error':'Indica un correo válido para la prueba.','fields':{'email':'Correo no válido.'}})
                            if not mail_pro.configured():return self.reply(409,{'error':'El correo del sistema no está configurado.'})
                            config=license_mail.settings(c);sample={'client':'Cliente de prueba','product':'ESET NOD32 Antivirus (ejemplo)','expires_at':(now.date()+appointments.timedelta(days=7)).isoformat(),
                                    'activated_at':now.date().isoformat(),'model':'suscripcion','term':'Anual','email':email,'logo':None,'days':7}
                            result=send_license_mail(c,'license_test',sample,user['id'],None,config['subject'],config['intro'])
                            audit(c,user['id'],'license_notice_test');return self.reply(200,{'ok':result['status']=='enviado','result':result})
                        notice_route=re.fullmatch(r'/api/licenses/notices/([0-9]{1,9})/resend',path)
                        if notice_route:
                            row=c.execute('SELECT * FROM license_notices WHERE id=?',(int(notice_route[1]),)).fetchone()
                            if not row:return self.reply(404,{'error':'Aviso no disponible.'})
                            if not mail_pro.configured():return self.reply(409,{'error':'El correo del sistema no está configurado.'})
                            data_=license_mail.context(c,row['unit_id'],row['days'])
                            if not data_['email'] or license_mail.opted_out(c,data_['client_id']):return self.reply(409,{'error':'El cliente no tiene correo válido o pidió no recibir avisos.'})
                            config=license_mail.settings(c);result=send_license_mail(c,'license_renewal',data_,user['id'],None,config['subject'],config['intro'])
                            c.execute('INSERT INTO license_notices(unit_id,client_id,expires_at,days,recipient,status,attempts,last_error,archive_id,manual,created_at,sent_at) VALUES (?,?,?,?,?,?,1,?,?,1,?,?)',
                                      (row['unit_id'],row['client_id'],data_['expires_at'],row['days'],data_['email'],result['status'],result.get('error',''),result.get('archive_id'),licenses.stamp(now),licenses.stamp(now) if result['status']=='enviado' else ''))
                            audit(c,user['id'],'license_notice_resent',row['unit_id']);return self.reply(200,{'ok':result['status']=='enviado','result':result})
                        if path=='/api/licenses/sales':
                            # Venta independiente de las órdenes técnicas; con «Entregar ahora» se entrega en la misma operación (todo o nada).
                            known=licenses.claim(c,data,user,'sale',now)
                            if known:return self.reply(200,{'ok':True,'duplicate':True,'sale':known,'code':license_sales.sale_row(c,known)['code']})
                            sale=license_sales.create(c,data,user,now);licenses.settle(c,data,user,'sale',sale);audit(c,user['id'],'license_sale_created',sale)
                            if data.get('deliver') is True:
                                delivery,token=license_sales.deliver(c,sale,data,user,now);audit(c,user['id'],'license_sale_delivered',sale)
                                return self.reply(201,dict(license_delivery_reply(c,delivery,token,user,data.get('send_mail') is True,sale),sale=sale,code=license_sales.sale_row(c,sale)['code']))
                            c.commit();return self.reply(201,{'ok':True,'sale':sale,'code':license_sales.sale_row(c,sale)['code']})
                        sale_post=re.fullmatch(r'/api/licenses/sales/([0-9]{1,9})',path)
                        if sale_post:
                            sale=int(sale_post[1]);action=str(data.get('action',''));payment=int(data['payment_id']) if str(data.get('payment_id') or '').isdigit() else 0
                            if action=='pay':
                                if licenses.claim(c,data,user,'pay:%d'%sale,now):return self.reply(200,{'ok':True,'duplicate':True,'detail':license_sales.detail(c,sale,now)})
                                licenses.settle(c,data,user,'pay:%d'%sale,license_sales.add_payment(c,sale,data,user,now))
                            elif action=='confirm_payment':license_sales.confirm_payment(c,sale,payment,user,now)
                            elif action=='void_payment':license_sales.void_payment(c,sale,payment,data.get('reason',''),user,now)
                            elif action=='cancel':license_sales.cancel(c,sale,data.get('reason',''),user,now)
                            elif action=='deliver':
                                delivery,token=license_sales.deliver(c,sale,data,user,now);audit(c,user['id'],'license_sale_delivered',sale)
                                return self.reply(200,license_delivery_reply(c,delivery,token,user,data.get('send_mail') is True,sale))
                            elif action=='link':
                                row=license_sales.sale_row(c,sale)
                                if not row['delivery_id']:return self.reply(409,{'error':'La venta aún no se entrega.'})
                                token=licenses.renew_link(c,row['delivery_id'],user,now);audit(c,user['id'],'license_delivery_link_renewed',row['delivery_id'])
                                return self.reply(200,license_delivery_reply(c,row['delivery_id'],token,user,data.get('send_mail') is True,sale))
                            else:return self.reply(400,{'error':'Acción no válida.'})
                            audit(c,user['id'],'license_sale_'+action,sale);return self.reply(200,{'ok':True,'detail':license_sales.detail(c,sale,now)})
                        if path=='/api/licenses/deliver':
                            if licenses.claim(c,data,user,'deliver',now):
                                raise licenses.LicenseError('Esta entrega ya se registró. Ábrela en «Entregas» para generar un enlace nuevo.',409)
                            delivery,token=licenses.deliver(c,data,user,now);licenses.settle(c,data,user,'deliver',delivery);audit(c,user['id'],'license_delivered',delivery)
                            return self.reply(200,license_delivery_reply(c,delivery,token,user,data.get('send_mail') is True))
                        unit_route=re.fullmatch(r'/api/licenses/units/([0-9]{1,9})',path)
                        if unit_route:
                            unit=int(unit_route[1]);action=str(data.get('action',''))
                            if action=='edit':licenses.edit(c,unit,data,user,now)
                            elif action=='void':licenses.void(c,unit,data.get('reason',''),user,now)
                            elif action=='release':licenses.release(c,unit,user,now)
                            elif action=='retire_activation':licenses.retire_activation(c,unit,data.get('reason',''),user,now)
                            elif action=='activate':
                                expires=licenses.confirm_activation(c,unit,data.get('activated_at',''),user,now);audit(c,user['id'],'license_activate',unit);return self.reply(200,{'ok':True,'expires_at':expires})
                            elif action=='renew':
                                result=licenses.renew(c,unit,data,user,now);license_mail.cancel_for(c,unit);audit(c,user['id'],'license_renew',unit);return self.reply(200,dict(result,ok=True))
                            elif action=='reveal':
                                if limited(c,'license-reveal:'+str(user['id']),20,3600):
                                    c.commit();return self.reply(429,{'error':'Alcanzaste el límite de consultas de credenciales por hora.'})
                                values=licenses.admin_reveal(c,unit,user,now,data.get('reason'));audit(c,user['id'],'license_credentials_viewed',unit);return self.reply(200,{'ok':True,'credentials':values})
                            elif action=='file':
                                if limited(c,'license-reveal:'+str(user['id']),20,3600):
                                    c.commit();return self.reply(429,{'error':'Alcanzaste el límite de consultas de credenciales por hora.'})
                                found=licenses.admin_file(c,unit,user,now,data.get('reason'));audit(c,user['id'],'license_file_downloaded',unit);return self.reply(200,dict(found,ok=True))
                            elif action=='send_info':
                                if not mail_pro.configured():return self.reply(409,{'error':'El correo del sistema no está configurado.'})
                                data_=license_mail.context(c,unit)
                                if not data_ or not re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+',data_['email'] or ''):return self.reply(409,{'error':'El cliente no tiene un correo válido registrado.'})
                                result=send_license_mail(c,'license_info',data_,user['id'])
                                licenses.event(c,'informacion_enviada',now,'Información de la licencia enviada al cliente por correo (sin credenciales): %s.'%result['label'],unit,data_['product_id'],client=data_['client_id'],user=user)
                                audit(c,user['id'],'license_info_sent',unit);return self.reply(200,{'ok':result['status']=='enviado','result':result})
                            elif action in ('warranty_open','warranty_decide'):
                                import license_warranty
                                result={'warranty_open':license_warranty.open_case,'warranty_decide':license_warranty.decide}[action](c,unit,data,user,now)
                                if not result.get('duplicate'):audit(c,user['id'],'license_'+action,unit)
                                return self.reply(200,result)
                            elif action in ('followup','device_add','device_remove','incident_open','incident_resolve','replace'):
                                # 1.5.290 · Seguimiento comercial de la renovación y equipos registrados; 1.5.291 · incidencias y reemplazo atómico.
                                import license_control
                                result={'followup':license_control.record_followup,'device_add':license_control.add_device,'device_remove':license_control.remove_device,
                                        'incident_open':license_control.open_incident,'incident_resolve':license_control.resolve_incident,'replace':license_control.replace_unit}[action](c,unit,data,user,now)
                                if not result.get('duplicate'):audit(c,user['id'],'license_'+action,unit)
                                return self.reply(200,result)
                            else:return self.reply(400,{'error':'Acción no válida.'})
                            audit(c,user['id'],'license_'+action,unit);return self.reply(200,{'ok':True})
                        private_pdf=re.fullmatch(r'/api/licenses/deliveries/([0-9]{1,9})/private-pdf',path)
                        if private_pdf:
                            # Documento privado con credenciales: solo administración, con confirmación expresa; cada licencia registra la consulta.
                            if data.get('confirm') is not True:return self.reply(400,{'error':'Confirma que estás autorizado a generar el documento con credenciales.'})
                            reason=licenses.vault_reason(data.get('reason'))
                            if limited(c,'license-reveal:'+str(user['id']),20,3600):
                                c.commit();return self.reply(429,{'error':'Alcanzaste el límite de consultas de credenciales por hora.'})
                            delivery=int(private_pdf[1]);found=licenses.card(c,delivery,private=True,now=now)
                            if not found['items']:return self.reply(409,{'error':'Esta entrega no tiene licencias vigentes con credenciales.'})
                            for item in found['items']:licenses.event(c,'credenciales_consultadas',now,'Documento privado con credenciales generado por administración. Motivo: '+reason,item['unit_id'],item['product_id'],delivery=delivery,user=user)
                            audit(c,user['id'],'license_private_document',delivery);import license_card_pdf
                            return self.reply(200,{'ok':True,'name':'TARJETA-LICENCIAS-PRIVADA-'+re.sub(r'[^A-Za-z0-9-]+','-',found['client'] or 'CLIENTE')[:40]+'.pdf','pdf':base64.b64encode(license_card_pdf.render(found,private=True)).decode()})
                        delivery_route=re.fullmatch(r'/api/licenses/deliveries/([0-9]{1,9})',path)
                        if delivery_route and data.get('action')=='renew':
                            delivery=int(delivery_route[1]);token=licenses.renew_link(c,delivery,user,now);audit(c,user['id'],'license_delivery_link_renewed',delivery)
                            return self.reply(200,license_delivery_reply(c,delivery,token,user,data.get('send_mail') is True))
                    except licenses.LicenseError as error:
                        # Todo o nada: si algo falla, no queda ningún cambio a medias (producto sin licencia, lote sin unidades, reservas parciales…).
                        c.rollback();return self.reply(error.status,dict(error.extra,error=str(error),fields=error.fields))
                    return self.reply(404,{'error':'No encontrado.'})
                catalog_image=re.fullmatch(r'/api/catalog/([0-9]{1,9})/image',path)
                if path=='/api/catalog/seed' or catalog_image:
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede modificar el catálogo.'})
                    try:
                        if catalog_image:
                            if data.get('action')=='delete':
                                c.execute('DELETE FROM catalog_images WHERE item_id=?',(int(catalog_image[1]),));audit(c,user['id'],'catalog_image_removed',int(catalog_image[1]));return self.reply(200,{'ok':True,'image':''})
                            try:content=base64.b64decode(str(data.get('data','')),validate=True)
                            except Exception:return self.reply(400,{'error':'La imagen no se pudo leer.'})
                            stamp=quotes.save_image(c,int(catalog_image[1]),content,user,reception_now());audit(c,user['id'],'catalog_image_saved',int(catalog_image[1]))
                            return self.reply(200,{'ok':True,'image':stamp})
                        # Catálogo inicial entregado por la administración: se registra una sola vez; lo que ya existe no se duplica ni se modifica.
                        result=quotes.seed_initial(c,user,reception_now());extra=quotes.seed_additions(c,user,reception_now());thermal=quotes.seed_thermal(c,user,reception_now());more=quotes.seed_batch(c,quotes.FORMAT_BACKUP,user,reception_now());thermal={key:thermal[key]+more[key] for key in ('created','existing','total')};extra={**extra,'created':extra['created']+thermal['created'],'existing':extra['existing']+thermal['existing'],'total':extra['total']+thermal['total']};audit(c,user['id'],'catalog_seeded')
                        return self.reply(200,{'ok':True,'created':result['created']+extra['created'],'updated':extra['updated'],'existing':result['existing']+extra['existing'],'total':result['total']+extra['total']})
                    except quotes.QuoteError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                catalog_gallery_post=re.fullmatch(r'/api/catalog/([0-9]{1,9})/gallery',path)
                if path=='/api/catalog/smart' or catalog_gallery_post:
                    # Smart Catalog & Inventory Pro 3.0: configuración, clasificaciones, conservación, restauración, revisión y galería.
                    import catalog_smart as catalog_smart_
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede modificar el catálogo.'})
                    if not catalog_smart_.installed(c):return self.reply(409,{'error':'Falta aplicar la migración 128 (Smart Catalog) desde Sistema.'})
                    now_cat=reception_now()
                    try:
                        if catalog_gallery_post:
                            item_id=int(catalog_gallery_post[1])
                            if data.get('action')=='delete':
                                catalog_smart_.remove_gallery(c,item_id,int(str(data.get('photo_id','0')) or 0) if str(data.get('photo_id','')).isdigit() else 0,user,now_cat);audit(c,user['id'],'catalog_gallery_removed',item_id)
                                return self.reply(200,{'ok':True,'gallery':catalog_smart_.gallery(c,item_id)})
                            try:raw=base64.b64decode(str(data.get('data','')),validate=True)
                            except Exception:return self.reply(400,{'error':'La imagen no se pudo leer.'})
                            w,h=str(data.get('width','0')),str(data.get('height','0'))
                            catalog_smart_.add_gallery(c,item_id,str(data.get('mime','')),raw,int(w) if w.isdigit() else 0,int(h) if h.isdigit() else 0,user,now_cat);audit(c,user['id'],'catalog_gallery_added',item_id)
                            return self.reply(200,{'ok':True,'gallery':catalog_smart_.gallery(c,item_id)})
                        action=str(data.get('action',''))
                        if action=='settings':
                            cfg=catalog_smart_.update_settings(c,data,user,now_cat);audit(c,user['id'],'smart_catalog_settings_'+cfg['mode']);return self.reply(200,{'ok':True,'settings':cfg})
                        if action=='type':
                            code=catalog_smart_.save_type(c,data,user,now_cat);audit(c,user['id'],'catalog_type_saved');return self.reply(200,{'ok':True,'code':code,'taxonomy':catalog_smart_.taxonomy(c,now_cat,True)})
                        if action=='subcategory':
                            sid=catalog_smart_.save_subcategory(c,data,user,now_cat);audit(c,user['id'],'catalog_subcategory_saved');return self.reply(200,{'ok':True,'id':sid,'taxonomy':catalog_smart_.taxonomy(c,now_cat,True)})
                        if action in ('permanente','temporal','proteger','desproteger','restaurar'):
                            item_id=int(str(data.get('item_id','0'))) if str(data.get('item_id','')).isdigit() else 0
                            if action=='restaurar':catalog_smart_.restore(c,item_id,user,now_cat)
                            else:catalog_smart_.set_mode(c,item_id,data,user,now_cat)
                            audit(c,user['id'],'smart_catalog_'+action,item_id);return self.reply(200,{'ok':True,'overview':catalog_smart_.overview(c,now_cat)})
                        if action=='run':
                            if limited(c,'smart-catalog-run:'+str(user['id']),limit=10,window=3600):return self.reply(429,{'error':'Demasiadas revisiones en la última hora.'})
                            result=catalog_smart_.run(c,now_cat,user,'manual');audit(c,user['id'],'smart_catalog_run_'+result['mode']);return self.reply(200,{'ok':True,'result':result,'overview':catalog_smart_.overview(c,now_cat)})
                        return self.reply(400,{'error':'Acción no válida.'})
                    except catalog_smart_.SmartCatalogError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                if path=='/api/catalog/cleanup':
                    # 1.5.268 · Limpieza segura: revisión individual de cada producto; solo se elimina lo inactivo y sin referencias.
                    import catalog_cleanup
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede eliminar o archivar productos del catálogo.'})
                    try:
                        if data.get('action')=='review':return self.reply(200,catalog_cleanup.review(c,data.get('ids')))
                        if limited(c,'catalog-cleanup:'+str(user['id']),limit=60,window=3600):return self.reply(429,{'error':'Demasiadas operaciones. Intenta más tarde.'})
                        c.commit();c.execute('BEGIN IMMEDIATE')
                        result=catalog_cleanup.apply(c,data,user,reception_now(),audit);c.commit()
                        return self.reply(200,result)
                    except catalog_cleanup.CleanupError as error:return self.reply(error.status,{'error':str(error)})
                if path in ('/api/catalog','/api/catalog/tax'):
                    # Catálogo de servicios y productos: solo administración. Cambiar un precio no altera los presupuestos ya emitidos.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede modificar el catálogo.'})
                    try:
                        if path.endswith('/tax'):
                            if 'link_days' in data:
                                days=quotes.set_link_days(c,data.get('link_days',''));audit(c,user['id'],'quote_link_days_updated');return self.reply(200,{'ok':True,'link_days':days})
                            rate=quotes.set_tax_rate(c,data.get('tax',''));audit(c,user['id'],'quote_tax_updated');return self.reply(200,{'ok':True,'tax_rate_bp':rate})
                        import catalog_smart as catalog_smart_
                        now_cat=reception_now();creating=not str(data.get('id') or '').isdigit()
                        try:
                            type_code,base_cat,sub_id=catalog_smart_.resolve_type(c,data,now_cat) if catalog_smart_.installed(c) else ('',None,None)
                            if base_cat:data=dict(data,category=base_cat)
                            if creating and data.get('check_duplicates') is True:
                                found=catalog_smart_.duplicates(c,data.get('name',''),data.get('brand',''))
                                if any(f['exact'] for f in found):return self.reply(409,{'error':'Ya existe un artículo con ese nombre en el catálogo.','duplicates':found})
                        except catalog_smart_.SmartCatalogError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                        item=quotes.save_catalog_item(c,data,user,now_cat);audit(c,user['id'],'catalog_item_saved',item)
                        if catalog_smart_.installed(c):
                            if creating:catalog_smart_.record_creation(c,item,data,user,now_cat,str(data.get('origin') or 'catalogo'),type_code,sub_id)
                            elif type_code or 'model' in data:catalog_smart_.update_profile(c,item,data,user,now_cat,type_code if type_code else None,sub_id)
                        # 1.5.268: activar un producto archivado desde el catálogo lo devuelve al catálogo operativo.
                        c.execute("UPDATE catalog_items SET archived_at='',archived_by=NULL WHERE id=? AND available=1 AND COALESCE(archived_at,'')!=''",(item,))
                        return self.reply(200,{'ok':True,'id':item})
                    except quotes.QuoteError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                if path=='/api/coverage/reasons':
                    import part_coverage
                    try:
                        code=part_coverage.save_reason(c,user,data,reception_now());audit(c,user['id'],'coverage_reason_saved')
                        return self.reply(200,{'ok':True,'code':code,'reasons':part_coverage.reasons(c,True)})
                    except part_coverage.CoverageError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                coverage_post=re.fullmatch(r'/api/quotes/([0-9]+)/coverage|/api/coverage/([0-9]+)',path)
                if coverage_post:
                    # 1.5.296 · Cobertura PC-DOCTOR. Autorizar no mueve dinero; pagar crea el egreso de caja en esta misma transacción.
                    import part_coverage
                    import cash_sessions
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    now=reception_now();action=str(data.get('action',''))
                    try:
                        if coverage_post[1]:
                            cid=part_coverage.request(c,user,int(coverage_post[1]),data,now);audit(c,user['id'],'coverage_requested',cid)
                            return self.reply(201,{'ok':True,'id':cid,'coverage':part_coverage.detail(c,user,cid)})
                        cid=int(coverage_post[2]);extra={}
                        if action=='authorize':part_coverage.authorize(c,user,cid,data,now)
                        elif action=='update':part_coverage.update(c,user,cid,data,now)
                        elif action in ('reject','cancel'):part_coverage.close(c,user,cid,data,now,'rechazada' if action=='reject' else 'cancelada')
                        elif action=='purchase':part_coverage.purchase(c,user,cid,data,now)
                        elif action=='receive':extra['inventory_movement_id']=part_coverage.receive(c,user,cid,data,now)
                        elif action=='pay':
                            if not part_coverage.can_pay(c,user):return self.reply(403,{'error':'Registran pagos al proveedor administración o quien tiene la caja abierta.'})
                            upload=str(data.get('upload_id','') or '')
                            same=c.execute('SELECT 1 FROM part_coverage_payments WHERE request_key=?',(str(data.get('request_key','')),)).fetchone()
                            file_id=cash_sessions.store_file(c,user,upload,str(data.get('file_name','') or ''),'egreso',now) if upload and not same else None
                            extra=part_coverage.pay(c,user,cid,data,now,file_id)
                        elif action=='reverse':extra=part_coverage.reverse(c,user,data.get('payment_id'),data,now,cid)
                        else:return self.reply(400,{'error':'Acción inválida.'})
                        audit(c,user['id'],'coverage_'+action,cid)
                        return self.reply(200,{'ok':True,**extra,'coverage':part_coverage.detail(c,user,cid)})
                    except (part_coverage.CoverageError,cash_sessions.CashError) as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                quote_route=re.fullmatch(r'/api/(?:orders/([0-9]+)/quote|quotes/([0-9]+))',path)
                if quote_route:
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    now=reception_now()
                    try:
                        if quote_route[1]:
                            # «independent»: presupuesto nuevo en su propia serie; no reemplaza a los demás de la orden (solo administración).
                            independent=str(data.get('independent',''))=='1'
                            if independent and user['role']!='administrador':return self.reply(403,{'error':'Solo administración crea presupuestos independientes.'})
                            created=quotes.create(c,int(quote_route[1]),user,now,independent=independent);audit(c,user['id'],'quote_created',int(quote_route[1]))
                            return self.reply(201,{'ok':True,'id':created})
                        found=quotes.get(c,int(quote_route[2]));action=str(data.get('action',''))
                        if action=='save':
                            quotes.save(c,found,data,user,now);audit(c,user['id'],'quote_saved',found['order_id'])
                            return self.reply(200,{'ok':True,'quote':quotes.detail(c,quotes.get(c,found['id']))})
                        if action=='delete_draft':
                            # Elimina (lógicamente) un borrador que nunca se envió. El servidor comprueba su estado real; no afecta a otras versiones.
                            quotes.delete_draft(c,found,user,now);audit(c,user['id'],'quote_draft_deleted',found['order_id'])
                            return self.reply(200,{'ok':True,'deleted':found['code']})
                        if action=='execution':
                            # Avance de una partida aprobada: lo marca el personal técnico o administración; queda en el historial del presupuesto.
                            if not str(data.get('item','')).isdigit():return self.reply(400,{'error':'Partida no válida.'})
                            quotes.set_execution(c,found,int(data['item']),str(data.get('value','')),user,now);audit(c,user['id'],'quote_item_execution',found['order_id'])
                            return self.reply(200,{'ok':True,'items':quotes.approved_lines(c,quotes.get(c,found['id']))})
                        # Enviar, decidir en nombre del cliente, cancelar y versionar son acciones de administración, siempre registradas.
                        if action=='bank':
                            import banking,invoicing
                            # Modo de pruebas de Facturación Electrónica: los presupuestos reales no se modifican.
                            if invoicing.TEST_MODE:return self.reply(409,{'error':'La cuenta bancaria en los presupuestos se activará junto con la facturación electrónica.'})
                            value=str(data.get('bank_account_id','') or '')
                            try:account=banking.get(c,value,active=True) if value else None
                            except banking.BankError as error:return self.reply(error.status,{'error':str(error)})
                            c.execute('UPDATE quotes SET bank_account_id=?,updated_at=? WHERE id=?',(account['id'] if account else None,now.isoformat(timespec='seconds'),found['id']))
                            quotes.event(c,found['id'],'cuenta_bancaria',('Cuenta para depósito o transferencia: '+banking.label(account)) if account else 'Sin cuenta bancaria indicada.',now,user)
                            return self.reply(200,{'ok':True,'quote':quotes.detail(c,quotes.get(c,found['id']))})
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede enviar, decidir o cancelar presupuestos.'})
                        if action in ('payment_terms','payment_exception','payment_uploads'):
                            # Smart Payment Delivery: condiciones, excepción auditada y recepción de comprobantes. Nunca acredita dinero.
                            import payment_delivery
                            try:
                                if action=='payment_terms':payment_delivery.save_terms(c,'presupuesto',found['id'],data,user,now)
                                elif action=='payment_exception':payment_delivery.authorize_exception(c,found,data.get('reason',''),user,now)
                                else:payment_delivery.set_uploads(c,found,str(data.get('closed',''))=='1',user,now)
                            except payment_delivery.PaymentError as error:
                                c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                            audit(c,user['id'],'quote_'+action,found['order_id'])
                            return self.reply(200,{'ok':True,'quote':quotes.detail(c,quotes.get(c,found['id']))})
                        if action in ('version','pending_version'):
                            # «pending_version»: continuación con solo las partidas que el cliente dejó pendientes; lo ya autorizado se conserva.
                            created=quotes.create(c,found['order_id'],user,now,pending_only=action=='pending_version',base=found);audit(c,user['id'],'quote_created',found['order_id'])
                            return self.reply(201,{'ok':True,'id':created})
                        if action=='remove_identity':
                            # Eliminación del documento a pedido del cliente o al terminar su finalidad; el presupuesto y su evidencia se conservan.
                            removed=c.execute('DELETE FROM quote_documents WHERE quote_id=?',(found['id'],)).rowcount
                            if not removed:return self.reply(404,{'error':'Este presupuesto no tiene documento adjunto.'})
                            quotes.event(c,found['id'],'identidad','Documento de identidad eliminado del sistema.',now,user);audit(c,user['id'],'quote_identity_removed',found['order_id'])
                            return self.reply(200,{'ok':True,'quote':quotes.detail(c,quotes.get(c,found['id']))})
                        if action=='cancel':
                            quotes.cancel(c,found,user,now,str(data.get('reason','')).strip());audit(c,user['id'],'quote_cancelled',found['order_id'])
                            return self.reply(200,{'ok':True,'quote':quotes.detail(c,quotes.get(c,found['id']))})
                        if action=='decide':
                            approved={int(v) for v in str(data.get('approved','')).split(',') if v.isdigit()};rejected={int(v) for v in str(data.get('rejected','')).split(',') if v.isdigit()}
                            note=str(data.get('note','')).strip()
                            if len(note)<5:return self.reply(400,{'error':'Indica cómo comunicó el cliente su decisión (por ejemplo: «aprobó por teléfono»).','fields':{'note':'Nota obligatoria.'}})
                            status=quotes.decide(c,found,{**{i:'aprobado' for i in approved},**{i:'rechazado' for i in rejected-approved}},now,user,note='Registrado por el personal: '+note[:300])
                            order_workspace.event(c,found['order_id'],user['id'],now,'follow_up','Presupuesto '+found['code']+': decisión registrada por el personal ('+quotes.STATUS[status].lower()+').')
                            audit(c,user['id'],'quote_staff_'+status,found['order_id'])
                            status_notify(c,found['order_id'],now)
                            return self.reply(200,{'ok':True,'quote':quotes.detail(c,quotes.get(c,found['id']))})
                        if action=='notify_decision':
                            # Reenvía al cliente la confirmación de lo autorizado (con el comprobante). Solo presupuestos decididos; nunca reabre la decisión.
                            if found['status'] not in quotes.DECIDED:return self.reply(409,{'error':'Este presupuesto todavía no tiene una decisión que confirmar.'})
                            document=order_document(c,found['order_id']);email=(document.get('email') or '').strip()
                            if not re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+',email):return self.reply(409,{'error':'El cliente no tiene un correo electrónico válido registrado. Complétalo en su ficha.'})
                            if not mail_pro.configured():return self.reply(409,{'error':'El correo del sistema no está configurado.'})
                            slot='quote-notify:'+str(found['id'])
                            if not claim_slot(c,slot,90):return self.reply(409,{'error':'La confirmación ya se está enviando. Espera unos segundos.'})
                            try:
                                detail=quotes.detail(c,quotes.get(c,found['id']));c.commit();result='sent'
                                lines=[item for item in detail['items'] if item['status']=='aprobado']
                                by_staff=str(found['decided_by']).startswith('personal')
                                body='\n'.join(['Estimado/a '+document['client']+':','','Le confirmamos lo autorizado en el presupuesto N.º '+found['code']+' de su orden de servicio '+document['code']+'.','']
                                    +['- '+item['description'].split(' — ')[0]+' · cantidad '+str(item['quantity']) for item in lines]
                                    +['','Total autorizado: '+quotes.usd(detail['totals']['approved'])+' (impuestos incluidos).','Fecha de la decisión: '+appointments.datetime.fromisoformat(found['decided_at']).strftime('%d/%m/%Y %H:%M')+' (Ecuador).',
                                      'Forma de registro: '+('decisión comunicada al taller y registrada por nuestro personal.' if by_staff else 'aprobación desde su enlace privado con firma electrónica.'),'',
                                      'Adjuntamos el comprobante. Solo se ejecutarán los servicios y productos autorizados. Si algo no coincide, responda a este correo.','','Atentamente,','','Departamento de Servicio Técnico','PC-DOCTOR S.A.'])
                                import quote_pdf
                                attached=quote_pdf.render(quotes.with_pdf_photos(c,detail),order_document(c,found['order_id']),None)
                                try:send_institutional(c,'quote','Confirmación de autorización',email,'PC-DOCTOR S.A. | Autorización del presupuesto N.º '+found['code'],body,found['order_id'],user['id'],attachments=[{'name':found['code']+'-AUTORIZACION.pdf','type':'application/pdf','data':base64.b64encode(attached).decode()}])
                                except mail_pro.MailError as error:print('quote-notify',error.kind,flush=True);result='failed'
                                with connect() as log:
                                    quotes.event(log,found['id'],'correo','Confirmación de la autorización '+('enviada al cliente ('+email+').' if result=='sent' else 'no se pudo enviar.'),reception_now(),user)
                                    audit(log,user['id'],'quote_decision_notified',found['order_id'])
                            finally:release_slot(slot)
                            return self.reply(200 if result=='sent' else 502,{'ok':result=='sent','recipient':email,'error':'' if result=='sent' else 'El servidor de correo no aceptó el mensaje. Inténtalo más tarde.'})
                        if action=='send':
                            document=order_document(c,found['order_id']);email=(document.get('email') or '').strip()
                            if not re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+',email):return self.reply(409,{'error':'El cliente no tiene un correo electrónico válido registrado. Complétalo en su ficha.'})
                            if len(re.sub(r'\D','',str(document.get('identification') or '')))<6:return self.reply(409,{'error':'El cliente no tiene una identificación registrada con la que comprobar su identidad.'})
                            # Un solo envío a la vez por presupuesto: un doble clic o un reintento simultáneo no genera dos enlaces ni dos correos.
                            slot='quote-sending:'+str(found['id'])
                            if not claim_slot(c,slot,90):return self.reply(409,{'error':'Este presupuesto ya se está enviando. Espera unos segundos y revisa su estado.','sending':True})
                            try:
                                token=quotes.send(c,quotes.get(c,found['id']),email,user,now);link=smart_links.quote_url(token,c.execute('SELECT code FROM orders WHERE id=?',(found['order_id'],)).fetchone()[0])
                                order_workspace.event(c,found['order_id'],user['id'],now,'follow_up','Presupuesto '+found['code']+' enviado al cliente para su aprobación.')
                                __import__('repair_status').auto(c,found['order_id'],'quote_sent',now,user['id'])  # 1.5.257: espera la aprobación
                                audit(c,user['id'],'quote_sent',found['order_id'])
                                # El presupuesto queda enviado y su enlace creado antes de intentar el correo: si el envío falla, el enlace se puede compartir por otro medio.
                                c.commit();result='not_configured'
                                try:
                                    if mail_pro.configured():
                                        detail=quotes.detail(c,quotes.get(c,found['id']));payment_parts=__import__('payment_delivery').mail_parts(c,quotes.get(c,found['id']),smart_links.quote_url(token,c.execute('SELECT code FROM orders WHERE id=?',(found['order_id'],)).fetchone()[0],'pago'))
                                        body='\n'.join(['Estimado/a '+document['client']+':','','Le enviamos el presupuesto N.º '+found['code']+' correspondiente a su orden de servicio '+document['code']+'.','',
                                            'Total cotizado: '+quotes.usd(detail['totals']['quoted'])+' (impuestos incluidos).']+(['Válido hasta el '+appointments.date.fromisoformat(detail['valid_until']).strftime('%d/%m/%Y')+'.'] if detail['valid_until'] else [])+['',
                                            *[x for part in payment_parts for x in (part,'')],'Para revisar el detalle y aprobar o rechazar cada servicio, ingrese al siguiente enlace privado:','','[Aprobar presupuesto]('+link+')' if payment_parts else link,'',
                                            public_identity.instruction(public_identity.kind(document.get('identification'), document.get('document_type'))).rstrip('.') + '. El enlace es personal: no lo reenvíes.','',
                                            'No se ejecutará ningún trabajo sin su autorización.','','Atentamente,','','Departamento de Servicio Técnico','PC-DOCTOR S.A.'])
                                        import quote_pdf
                                        number=re.sub(r'\D','',str(document.get('identification') or ''));live=quotes.active_link(c,detail,token,now)
                                        attached=quote_pdf.render(quotes.with_pdf_photos(c,detail),dict(document,identification=number[:2]+'*'*max(0,len(number)-2) if number else ''),dict(live,url=link) if live else None)
                                        send_institutional(c,'quote','Presupuesto de servicio',email,'PC-DOCTOR S.A. | Presupuesto N.º '+found['code'],body,found['order_id'],user['id'],attachments=[{'name':found['code']+'-PRESUPUESTO.pdf','type':'application/pdf','data':base64.b64encode(attached).decode()}],private=(link,));result='sent'
                                except mail_pro.MailError as error:
                                    print('quote-mail',error.kind,flush=True);result='failed'
                                except Exception as error:
                                    # Cualquier otro fallo antes de entregar el correo: el presupuesto ya está guardado y enviado; se puede reintentar.
                                    note_runtime_error('POST',path,error,user);result='failed'
                                try:
                                    with connect() as log:
                                        quotes.event(log,found['id'],'correo','Correo al cliente: '+{'sent':'aceptado por el servidor de correo','failed':'no se pudo enviar','not_configured':'el correo del sistema no está configurado'}[result]+'.',reception_now(),user)
                                except sqlite3.Error as error:note_runtime_error('POST',path,error,user)
                            finally:release_slot(slot)
                            return self.reply(200,{'ok':True,'mail':result,'recipient':email,'link':link,'quote':quotes.detail(c,quotes.get(c,found['id']))})
                        return self.reply(400,{'error':'Acción inválida.'})
                    except quotes.QuoteError as error:return self.reply(error.status,{'error':str(error),'fields':error.fields})
                payment_route=re.fullmatch(r'/api/orders/([0-9]+)/payments(/void|/assign|/receipt-mail)?',path)
                if payment_route and payment_route[2]=='/receipt-mail':
                    # Envía al correo registrado del cliente el recibo de un pago de esta orden. El destinatario lo decide el servidor.
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    import payment_pdf
                    oid=int(payment_route[1]);pid=str(data.get('payment_id',''));found=equipment.receipt(c,oid,int(pid)) if pid.isdigit() else None
                    if not found:return self.reply(404,{'error':'Recibo no disponible.'})
                    if found['payment']['voided_at']:return self.reply(409,{'error':'Este movimiento está anulado: su recibo no se envía al cliente.'})
                    email=found['order']['email'].strip()
                    if not re.fullmatch(r'[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+',email):return self.reply(409,{'error':'El cliente no tiene un correo electrónico válido registrado. Puedes imprimir el recibo.'})
                    if not mail_pro.configured():return self.reply(503,{'error':'El correo del sistema no está configurado en el servidor.'})
                    if limited(c,'payment-receipt-mail:'+str(user['id']),limit=30,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de envíos por hora.'})
                    pay=found['payment'];refund=pay['kind']=='devolucion';code=payment_pdf.number(pay);account=found['account']
                    body=('Estimado/a '+found['order']['client']+':\n\n'+('Le confirmamos la devolución de ' if refund else 'Le confirmamos que recibimos su pago de ')+equipment.usd(pay['amount_cents'])+' ('+equipment.METHODS[pay['method']].lower()+'), correspondiente a la orden '+found['order']['code']+'.\n\n'
                          +('Saldo a favor: '+equipment.usd(account['credit_cents']) if account['credit_cents'] else 'Saldo pendiente '+account['scope']+': '+equipment.usd(account['balance_cents']))+'.\n\nAdjuntamos el '+('comprobante de devolución' if refund else 'recibo')+' N.º '+code+'. Este documento no es una factura.\n\nGracias por confiar en PC-DOCTOR S.A.')
                    attached=payment_pdf.render(found['order'],pay,account,equipment.METHODS,reception_now())
                    try:send_institutional(c,'payment_receipt','Comprobante de devolución' if refund else 'Recibo de pago',email,'PC-DOCTOR S.A. | '+('Comprobante de devolución' if refund else 'Recibo de pago')+' N.º '+code,body,oid,user['id'],attachments=[{'name':code+'-'+found['order']['code']+'.pdf','type':'application/pdf','data':base64.b64encode(attached).decode()}],review=False)
                    except mail_pro.MailError as error:
                        audit(c,user['id'],'payment_receipt_mail_failed',oid);return self.reply(502,{'error':'El recibo no se envió: '+str(error)})
                    audit(c,user['id'],'payment_receipt_mail_sent',oid);order_workspace.event(c,oid,user['id'],reception_now(),'payment','Recibo '+code+' enviado al correo del cliente.')
                    return self.reply(200,{'ok':True,'recipient':email,'message':'Recibo enviado a '+email+'. El servidor de correo aceptó el mensaje.'})
                refund_route=re.fullmatch(r'/api/orders/([0-9]{1,9})/refund-requests(?:/([0-9]{1,9}))?',path)
                if refund_route:
                    # Payment & Balance 4.0: solicitud de devolución (personal) y aprobación o rechazo (administración). Nunca modifica el pago original.
                    import refund_requests
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if not refund_requests.installed(c):return self.reply(409,{'error':'Las solicitudes de devolución requieren la migración 146 (Sistema → Migraciones).'})
                    oid=int(refund_route[1])
                    try:
                        if refund_route[2]:
                            result=refund_requests.decide(c,oid,int(refund_route[2]),data,user,reception_now());status=200
                            text='Devolución %s %s.'%(result['code'],result['status'])+(' Motivo: '+str(data.get('reason','')).strip()[:200] if result['status']=='rechazada' else '')
                            audit(c,user['id'],'refund_request_'+('approved' if result['status']=='aprobada' else 'rejected'),oid)
                        else:
                            result=refund_requests.request(c,oid,data,user,reception_now());status=200 if result.get('duplicate') else 201
                            text='Solicitud de devolución %s por %s.'%(result['code'],equipment.usd(result['amount_cents']))
                            if not result.get('duplicate'):audit(c,user['id'],'refund_requested',oid)
                    except refund_requests.RefundError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    if not result.get('duplicate'):order_workspace.event(c,oid,user['id'],reception_now(),'payment',text)
                    c.commit();result['finance']=equipment.finance(c,oid);result['refund_requests']=refund_requests.listing(c,oid)
                    return self.reply(status,result)
                if payment_route:
                    # Movimientos financieros: pagos (de un equipo o generales de la orden) los registra el personal; devoluciones y
                    # anulaciones (con motivo) son de administración. Nunca se borran ni cambian el estado técnico del equipo.
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    oid=int(payment_route[1]);log=lambda action,text:(audit(c,user['id'],action,oid),order_workspace.event(c,oid,user['id'],reception_now(),'payment',text))
                    if payment_route[2]=='/void':
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede anular un pago.'})
                        status,payload=equipment.void_payment(c,oid,data,user,reception_now())
                        if status==200:log('order_payment_voided',('Devolución anulada' if payload['kind']=='devolucion' else 'Pago general anulado' if payload['scope']=='general' else 'Pago anulado')+'. Motivo: '+str(data.get('reason','')).strip())
                    elif payment_route[2]=='/assign':
                        status,payload=equipment.assign_payment(c,oid,data,user,reception_now())
                        if status==201:log('order_payment_assigned','Pago general asignado a este equipo: '+equipment.usd(payload['amount_cents'])+'.')
                    else:
                        status,payload=equipment.add_payment(c,oid,data,user,reception_now())
                        if status==201:log('order_refund_recorded' if payload['kind']=='devolucion' else 'order_payment_recorded',('Devolución registrada' if payload['kind']=='devolucion' else 'Pago registrado')+(' (general de la orden)' if payload['scope']=='general' else '')+': '+equipment.usd(payload['amount_cents'])+' ('+('pago mixto '+payload['operation_id'] if payload.get('operation_id') else equipment.PAY_METHODS.get(str(data.get('method')),str(data.get('method'))).lower())+').')
                    if status<300:payload['finance']=equipment.finance(c,oid)
                    return self.reply(status,payload)
                device_route=re.fullmatch(r'/api/orders/([0-9]{1,9})/customer-device',path)
                if device_route:
                    import customer_device
                    if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                    oid=int(device_route[1])
                    if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                    try:saved=customer_device.save(c,oid,data)
                    except ValueError as error:return self.reply(400,{'error':str(error)})
                    audit(c,user['id'],'customer_device_updated',oid)
                    return self.reply(200,{'data':saved})
                if battery_post:
                    import order_battery
                    if user['role']!='administrador':
                        return self.reply(403,{'error':'Solo administración puede editar el diagnóstico del equipo.'})
                    oid=int(battery_post[1])
                    try:
                        if battery_post[2]:
                            return self.reply(200,order_battery.preview_report(c,oid,data))
                        record=order_battery.save(c,oid,data,user,reception_now())
                    except order_battery.BatteryError as error:
                        c.rollback();return self.reply(error.status,{'error':str(error)})
                    if str(record['id'])!=data.get('revision'):
                        audit(c,user['id'],'order_battery_updated',oid)
                    return self.reply(200,{'battery':record})
                workspace_route=re.fullmatch(r'/api/orders/([0-9]+)/workspace',path)
                if workspace_route:
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede editar órdenes.'})
                    status,payload=order_workspace.save(c,int(workspace_route[1]),data,user,reception_now())
                    if status==200:audit(c,user['id'],'order_workspace_updated',int(workspace_route[1]))
                    if status==200 and payload.get('status_changed'):status_notify(c,int(workspace_route[1]),reception_now())
                    return self.reply(status,payload)
                if path == '/api/authorization-profiles':
                    # Configuración por categoría: rige para lo que se registre en adelante; no reescribe autorizaciones ya registradas.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede cambiar esta configuración.'})
                    groups,errors=device_authorizations.save(c,data,user,reception_now())
                    if errors:return self.reply(400,{'error':next(iter(errors.values())) if len(errors)==1 else 'Revisa la configuración.','fields':errors})
                    audit(c,user['id'],'authorization_profiles_changed')
                    return self.reply(200,{'groups':groups,'changes':device_authorizations.changes(c)})
                correction=re.fullmatch(r'/api/orders/([0-9]+)/receipt-correction',path)
                if correction:
                    # Versión corregida del comprobante: solo cambia la presentación de las autorizaciones según el tipo de equipo.
                    # El original se conserva (se sigue generando igual, con la misma huella) y las decisiones registradas no cambian.
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    oid=int(correction[1]);reason=' '.join(str(data.get('reason','')).split())[:300]
                    if len(reason)<10:return self.reply(400,{'error':'Indica el motivo de la corrección.','fields':{'reason':'Mínimo 10 caracteres.'}})
                    order=order_document(c,oid)
                    if not order:return self.reply(404,{'error':'Orden no disponible.'})
                    if not order['receipt_correctable']:return self.reply(409,{'error':'El comprobante de esta orden ya muestra solo las autorizaciones que aplican a su tipo de equipo.'})
                    from receipt_pdf import render_receipt
                    now=reception_now();original=hashlib.sha256(render_receipt(order)).hexdigest()
                    entry={'revision':2,'reason':reason,'original_sha256':original,'created_at':now.isoformat(timespec='seconds'),'actor':user['name']}
                    corrected=hashlib.sha256(render_receipt(dict(order,receipt_layout='dinamico',receipt_corrections=[entry]))).hexdigest()
                    c.execute('INSERT INTO receipt_corrections(order_id,revision,reason,original_sha256,corrected_sha256,actor_id,created_at) VALUES (?,?,?,?,?,?,?)',(oid,2,reason,original,corrected,user['id'],entry['created_at']))
                    label=order['authorization_profile']['type_label']
                    order_workspace.event(c,oid,user['id'],now,'follow_up','Comprobante corregido (revisión 2): muestra solo las autorizaciones que aplican a '+label.lower()+'. Motivo: '+reason+' El comprobante original se conserva (SHA-256 '+original[:16]+'…) y las decisiones registradas no cambian.')
                    audit(c,user['id'],'receipt_corrected',oid)
                    return self.reply(201,{'ok':True,'revision':2,'original_sha256':original,'corrected_sha256':corrected})
                if path == '/api/conditions':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede publicar condiciones.'})
                    # Sin número de versión se asigna el siguiente de la serie; la aprobación expresa sigue siendo obligatoria.
                    tid,errors=service_terms.publish_next(c,data,user,reception_now())
                    if errors:return self.reply(400,{'error':next(iter(errors.values())) if len(errors)==1 else 'Revisa los datos de publicación.','fields':errors})
                    audit(c,user['id'],'service_terms_published')
                    return self.reply(201,{'ok':True,'id':tid,'version':c.execute('SELECT version FROM service_terms WHERE id=?',(tid,)).fetchone()[0]})
                if path=='/api/business-signature':
                    import business_signature
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona la firma empresarial.'})
                    try:
                        if data.get('action')=='upload':
                            result=business_signature.upload(c,data.get('filename',''),data.get('content',''),user,reception_now(),audit)
                            return self.reply(201,dict(result,overview=business_signature.overview(c)))
                        if data.get('action')=='settings':
                            business_signature.update(c,data,user,audit)
                            return self.reply(200,business_signature.overview(c))
                    except business_signature.SignatureError as error:return self.reply(error.status,{'error':str(error)})
                    return self.reply(400,{'error':'Operación no válida.'})
                signed_post=re.fullmatch(r'/api/conditions/([0-9a-f]{32})/signed',path)
                if signed_post:
                    # 1.5.271: cargar (administración) o volver a verificar el original firmado de una versión publicada. Nada se firma aquí.
                    import conditions_signed
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración gestiona los originales firmados.'})
                    try:
                        if data.get('action')=='verify':
                            rid=str(data.get('id',''))
                            if not rid.isdigit():return self.reply(400,{'error':'Original no válido.'})
                            return self.reply(200,conditions_signed.reverify(c,int(rid)))
                        result=conditions_signed.upload(c,signed_post[1],data.get('filename',''),data.get('content',''),user,reception_now())
                        if not result['duplicate']:audit(c,user['id'],'conditions_signed_uploaded',result['id'])
                        return self.reply(201,result)
                    except conditions_signed.SignedError as error:return self.reply(error.status,{'error':str(error)})
                if path in ('/api/conditions/draft','/api/conditions/draft/discard','/api/conditions/compare'):
                    # Borrador de trabajo y comparación con la versión vigente. Guardar un borrador nunca publica nada.
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    now=reception_now();active=service_terms.current(c,now)
                    if path.endswith('/compare'):
                        return self.reply(200,{'diff':service_terms.compare(active['full_text'] if active else '',str(data.get('full_text',''))),'compact_changed':bool(active) and str(data.get('compact_text','')).strip().replace('\r\n','\n')!=active['compact_text'],'current':active['version'] if active else ''})
                    if path.endswith('/discard'):
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede descartar el borrador.'})
                        c.execute('DELETE FROM service_terms_draft');audit(c,user['id'],'service_terms_draft_discarded')
                        return self.reply(200,{'ok':True})
                    errors=service_terms.save_draft(c,data,user,now)
                    if errors:return self.reply(400,{'error':next(iter(errors.values())),'fields':errors})
                    audit(c,user['id'],'service_terms_draft_saved')
                    return self.reply(200,{'ok':True})
                if path in ('/api/clients', '/api/devices', '/api/order-status', '/api/settings'):
                    if user['role'] != 'administrador':
                        return self.reply(403, {'error':'Solo administración puede realizar esta operación.'})
                    if path == '/api/settings':
                        name, email = str(data.get('name','')).strip(), str(data.get('email','')).strip()
                        if not name or len(name)>150 or len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):
                            return self.reply(400, {'error':'Completa un nombre y correo válidos.'})
                        if c.execute('SELECT 1 FROM users WHERE email=? AND id!=?', (email,user['id'])).fetchone():
                            return self.reply(400, {'error':'Ese correo no está disponible.'})
                        c.execute('UPDATE users SET name=?,email=? WHERE id=?', (name,email,user['id']))
                        audit(c,user['id'],'profile_updated',user['id'])
                    elif path == '/api/order-status':
                        status = str(data.get('status',''))
                        oid = str(data.get('id',''))
                        if not c.execute('SELECT 1 FROM statuses WHERE code=?',(status,)).fetchone() or not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():
                            return self.reply(400, {'error':'Orden o estado inválido.'})
                        comment=str(data.get('comment','')).strip()
                        if len(comment)>2000:return self.reply(400,{'error':'El comentario admite hasta 2000 caracteres.'})
                        import order_cancellations
                        locked_by_cancel=order_cancellations.blocks_status_change(c,int(oid))
                        if locked_by_cancel:return self.reply(409,{'error':locked_by_cancel})
                        now=reception_now()
                        old=c.execute('SELECT status FROM orders WHERE id=?',(oid,)).fetchone()[0]
                        # 1.5.289: quien envía el estado que estaba viendo («from_status») no pisa un cambio hecho por otra persona mientras tanto.
                        if data.get('from_status') not in (None,'') and str(data.get('from_status'))!=old:return self.reply(409,{'error':'Otra persona cambió el estado de esta orden. Se recargaron los datos: revisa y vuelve a intentarlo.','current':old})
                        # Revertir una entrega reabre el contador de permanencia: solo administración, y queda auditado.
                        reverted=old=='entregado' and status!='entregado'
                        if reverted and user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede revertir una entrega registrada.'})
                        # 1.5.257: sin cambio ni comentario no se registra nada (evita duplicados); transiciones incompatibles piden motivo.
                        import repair_status
                        if old==status and not comment:return self.reply(200,{'ok':True,'unchanged':True})
                        problem=repair_status.check(c,int(oid),old,status,comment)
                        if problem:return self.reply(400,{'error':problem,'fields':{'comment':problem}})
                        reason=comment
                        # Falla recurrente: misma orden, motivo obligatorio y técnico responsable (el indicado o el asignado). Queda registrada aparte.
                        if status==order_workspace.RECURRENT and old!=status:
                            technician=str(data.get('technician',''))
                            technician=int(technician) if technician.isdigit() and c.execute('SELECT 1 FROM users WHERE id=? AND active=1',(technician,)).fetchone() else c.execute('SELECT assigned_to FROM orders WHERE id=?',(oid,)).fetchone()[0]
                            note,problem=order_workspace.recurrence(c,int(oid),old,comment,technician,user,now)
                            if problem:return self.reply(400,{'error':problem,'fields':{'comment':problem}})
                            if technician:c.execute('UPDATE orders SET assigned_to=? WHERE id=?',(technician,oid))
                            comment=note
                        if status=='entregado' and old!='entregado':
                            blocked=equipment.delivery_block(c,int(oid))
                            if blocked:
                                reason=re.sub(r'\s+',' ',str(data.get('balance_reason','') or '')).strip()
                                if user['role']!='administrador' or str(data.get('authorize_balance',''))!='1' or len(reason)<10:
                                    return self.reply(409,{'error':blocked+(' Administración puede autorizar la entrega con saldo indicando el motivo.' if user['role']=='administrador' else ''),'balance':True,'can_authorize':user['role']=='administrador'})
                                order_workspace.event(c,int(oid),user['id'],now,'payment','Entrega con saldo pendiente autorizada por administración ('+equipment.usd(equipment.money(c,int(oid))['balance_cents'])+'). Motivo: '+reason[:300])
                                audit(c,user['id'],'delivery_balance_authorized',int(oid))
                        c.execute('UPDATE orders SET status=?,updated_at=?,revision=revision+1 WHERE id=?', (status,now.isoformat(timespec='microseconds'),oid))
                        planned=maintenance.transition(c,int(oid),old,status,now)
                        # La entrega crea también la cita futura del mantenimiento (pendiente de confirmación), sin pasos manuales.
                        if planned:
                            booked=appointments.create_for_maintenance(c,planned['id'],user)
                            if booked:planned['appointment']=booked;order_workspace.event(c,int(oid),user['id'],now,'maintenance','Cita de mantenimiento preventivo generada automáticamente ('+booked['public_code']+').')
                        # Sin cambio real ni comentario no hay nada que auditar; con cambio, el registro nombra la transición.
                        if old!=status or comment:order_workspace.event(c,int(oid),user['id'],now,'status' if old!=status else 'follow_up',comment or order_workspace.transition_comment(old,status))
                        if old!=status:repair_status.log(c,int(oid),old,status,user['id'],reason,'manual','',now,str(data.get('notify','1'))!='0')  # 1.5.259: el personal puede no avisar
                        audit(c,user['id'],'order_status_updated',int(oid))
                        if reverted:audit(c,user['id'],'delivery_reverted',int(oid))
                        if old!=status:status_notify(c,int(oid),now)
                        # La previsión de mantenimiento creada por la entrega viaja en la respuesta para avisar al instante.
                        if planned:return self.reply(200,{'ok':True,'maintenance':planned})
                    else:
                        table = 'clients' if path == '/api/clients' else 'devices'
                        keys = ('name','phone','email') if table == 'clients' else ('client_id','type','brand','model','serial')
                        values = [str(data.get(k,'')).strip() for k in keys]
                        if any(len(v)>(254 if keys[i]=='email' else 30 if keys[i]=='phone' else 150) for i,v in enumerate(values)):
                            return self.reply(400, {'error':'Los campos admiten hasta 150 caracteres.'})
                        if table == 'clients':
                            if values[1]:
                                import phones  # 1.5.251: cualquier país, guardado en E.164
                                normalized,problem=phones.normalize(values[1])
                                if problem:return self.reply(400,{'error':'Revisa el teléfono.','fields':{'phone':problem}})
                                values[1]=normalized
                            if not values[0] or (values[2] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',values[2])):
                                return self.reply(400, {'error':'Indica un nombre y un correo válido si corresponde.'})
                        elif values[1] not in DEVICE_TYPES or not c.execute('SELECT 1 FROM clients WHERE id=?',(values[0],)).fetchone():
                            return self.reply(400, {'error':'Selecciona un cliente y tipo de equipo válidos.'})
                        if table == 'devices':
                            if values[4] and not re.fullmatch(r'[A-Za-z0-9-]+',values[4]):return self.reply(400,{'error':'La serie admite letras, números y guiones.','fields':{'serial':'Utiliza letras, números y guiones.'}})
                            category = values[1]
                            keys = (*keys, 'category', 'kind')
                            values[1] = legacy_type(category)
                            values.extend((stored_category(category), category))
                            remember_brand(c,values[2],category)
                        entity_id = str(data.get('id',''))
                        if entity_id:
                            if not c.execute('SELECT 1 FROM '+table+' WHERE id=?',(entity_id,)).fetchone():
                                return self.reply(404, {'error':'Registro no disponible.'})
                            c.execute('UPDATE '+table+' SET '+','.join(k+'=?' for k in keys)+' WHERE id=?',(*values,entity_id))
                        else:
                            entity_id = c.execute('INSERT INTO '+table+'('+','.join(keys)+') VALUES ('+','.join('?' for _ in keys)+')',values).lastrowid
                        audit(c,user['id'],table+'_saved',int(entity_id))
                    return self.reply(200, {'ok':True})
                if path in ('/api/adi/write','/api/adi/settings'):
                    import adi_ai
                    if path=='/api/adi/settings':
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede cambiar esta configuración.'})
                        if 'writing' not in data and any(key in data for key in adi_ai.CORRECTION_DEFAULTS):
                            # Corrección Inteligente: interruptores y espera antes de revisar.
                            problem=adi_ai.save_correction(c,data)
                            if problem:return self.reply(400,{'error':problem})
                            audit(c,user['id'],'adi_correction_updated')
                            return self.reply(200,{'ok':True,'writing':adi_ai.status(c)})
                        if data.get('writing') not in (True,False):return self.reply(400,{'error':'Valor inválido.'})
                        c.execute("INSERT INTO system_state(key,value) VALUES ('adi_writing',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",('on' if data['writing'] else 'off',))
                        c.execute("DELETE FROM system_state WHERE key='autocare_adi_pause'")
                        audit(c,user['id'],'adi_writing_'+('enabled' if data['writing'] else 'disabled'))
                        return self.reply(200,{'ok':True,'writing':adi_ai.status(c)})
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if not adi_ai.enabled(c):return self.reply(403,{'error':'La redacción con ADI está desactivada en Configuración.'})
                    if not adi_ai.provider():return self.reply(503,{'error':'ADI todavía no tiene un proveedor de IA configurado en el servidor.','kind':'configuracion'})
                    # La corrección automática es siempre ortográfica, con su propio límite de uso; las mejoras pedidas a mano tienen el suyo.
                    auto=data.get('auto') is True
                    if limited(c,('adi-auto:' if auto else 'adi-write:')+str(user['id']),limit=240 if auto else 60,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de mejoras por hora. Intenta más tarde.','kind':'limite'})
                    mode='ortografia' if auto else str(data.get('mode',''));field=str(data.get('field',''))[:40]
                    rules=adi_ai.correction(c)
                    if auto and not rules['auto_spelling']:return self.reply(403,{'error':'La revisión ortográfica automática está desactivada en Configuración.','kind':'desactivado'})
                    if not auto and mode!='ortografia' and not rules['professional']:return self.reply(403,{'error':'Las mejoras de redacción con ADI están desactivadas en Configuración.','kind':'desactivado'})
                    if auto and len(str(data.get('text','')))>1500:return self.reply(400,{'error':'Texto demasiado largo para la corrección automática.'})
                    # La llamada a la IA puede tardar varios segundos: se cierra antes la transacción para no bloquear otros guardados
                    # (ni otra petición de ADI del mismo usuario) mientras se espera la respuesta.
                    c.commit()
                    # Con una orden, la IA recibe sus datos técnicos depurados; nombre, contacto, número de orden, notas internas y precios no viajan: los agrega el servidor.
                    import order_followups
                    context=None;text=str(data.get('text','') or '');order_ref=str(data.get('order_id','') or '');letter=text.lstrip().lower().startswith('estimad')
                    if mode=='mensaje' and not rules['professional']:return self.reply(403,{'error':'Las mejoras de redacción con ADI están desactivadas en Configuración.','kind':'desactivado'})
                    try:
                        if not auto and mode=='informe' and order_ref.isdigit():
                            # Informe técnico (1.5.255): contexto técnico completo de la orden, depurado (sin cliente, contacto, serie ni precios).
                            import adi_reports
                            context=adi_reports.order_context(c,int(order_ref))
                            if not context:return self.reply(404,{'error':'Orden no disponible.'})
                        elif not auto and mode in ('mensaje',)+adi_ai.GUARDED_MODES and order_ref.isdigit():
                            ids=lambda key:[int(x) for x in str(data.get(key,'') or '').split(',') if x.isdigit()][:20]
                            selection=str(data.get('selection','') or 'auto')
                            context=order_followups.ai_request(c,int(order_ref),None if selection=='auto' else [] if selection=='manual' else ids('followup_ids'),ids('history_ids') if selection=='ids' else [],str(data.get('order_recommendations',''))=='1',str(data.get('findings',''))=='1')
                    except order_followups.FollowupError as error:
                        return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    if mode=='mensaje' or context:text=adi_ai.redact(order_followups.ai_previous(text) if letter else text,context['names'] if context else ())
                    ai_template=str(data.get('template','') or 'novedad');cost_choice={'1':True,'0':False}.get(str(data.get('cost','')))
                    c.commit()
                    try:
                        if mode=='mensaje':
                            done=adi_ai.professional_message(text,context['data'] if context else None)
                            link=order_tracking_active(c,int(order_ref)) if context else {'active':False}
                            wrapped=order_followups.ai_wrap(c,int(order_ref) if context else None,ai_template,done['body'],cost_choice,link['url'] if link['active'] else '')
                            result=dict(done,suggestion=wrapped['body'],missing=[],changed=True,warnings=done['warnings']+wrapped['warnings'])
                        else:
                            result=adi_ai.improve(text,mode,field,context['data'] if context else None,str(data.get('report','') or '')[:20])
                            if mode=='informe' and context and context.get('header'):result=dict(result,suggestion=__import__('adi_reports').with_header(result['suggestion'],context['header']))
                            if letter and context and mode!='informe':
                                link=order_tracking_active(c,int(order_ref))
                                wrapped=order_followups.ai_wrap(c,int(order_ref),ai_template,result['suggestion'],cost_choice,link['url'] if link['active'] else '')
                                result=dict(result,suggestion=wrapped['body'],warnings=result['warnings']+wrapped['warnings'])
                    except order_followups.FollowupError as error:
                        return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    except adi_ai.AdiError as error:
                        print('adi-write',error.kind,flush=True)
                        return self.reply(error.status,{'error':str(error),'kind':error.kind})
                    # Registro de uso: quién, qué tipo de mejora y consumo. No se guarda el texto.
                    c.execute('INSERT INTO adi_actions(user_id,action,created_at,details) VALUES (?,?,?,?)',(user['id'],'writing_improve',reception_now().isoformat(timespec='seconds'),json.dumps({'mode':mode,'auto':auto,'field':field,'model':result['model'],'tokens_in':result['tokens_in'],'tokens_out':result['tokens_out'],'missing':len(result['missing'])})))
                    answer={'suggestion':result['suggestion'],'missing':result['missing'],'changed':result['changed'],'simple':result['changed'] and adi_ai.is_simple(str(data.get('text','')).strip(),result['suggestion'])}
                    if result.get('report'):answer.update(report=result['report'],report_label=result.get('report_label',''))
                    if result.get('warnings'):answer['warnings']=result['warnings']
                    return self.reply(200,answer)
                receipt_route=re.fullmatch(r'/api/orders/([0-9]+)/receipt-mail',path)
                if receipt_route or path=='/api/receipt-mail/settings':
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if not receipt_route and data.get('action')=='test':
                        # Correo de prueba: va al propio buzón del sistema o, con «target: me», al correo de la cuenta del administrador
                        # que lo pide (para comprobar la entrega real en otro proveedor). Nunca a un cliente ni a una dirección escrita a mano.
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede enviar la prueba.'})
                        if limited(c,'receipt-mail-test:'+str(user['id']),limit=6,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de pruebas por hora.'})
                        mine=data.get('target')=='me'
                        try:
                            if not mail_pro.configured():return self.reply(200,{'result':'not_configured','message':'El correo del sistema no está configurado en el servidor.'})
                            config=mail_pro.settings();recipient=user['email'] if mine else config['username'];card=mail_signature_send(c) if mine else {}
                            body=('Este es un correo de prueba de Órdenes Pro, enviado desde Configuración → Notificaciones automáticas por correo a tu cuenta de administración.\n\nSi lo recibes en la bandeja de entrada, con el logotipo, la firma y las tildes correctas (áéíóú ñ ¿? ¡!), el envío de correos a clientes está operativo. Si llegó a «Spam» o «Promociones», conviene revisar la configuración del dominio (SPF, DKIM y DMARC).\n\nNo es necesario responder.' if mine
                                  else 'Este es un correo de prueba enviado desde Configuración → Notificaciones automáticas por correo.\n\nSi lo recibes en el buzón del sistema, el envío de comprobantes está operativo.')
                            message,recipients=mail_pro.build_message(config,{'to':recipient,'subject':('Prueba de envío real' if mine else 'Prueba de notificaciones automáticas')+' | Órdenes Pro','body':body,'from_name':corporate.settings()['name'],'attachments':[],'layout':{'title':'Prueba de envío' if mine else 'Prueba de notificaciones'}},card if card.get('enabled') else '')
                            c.commit();mail_pro.deliver(config,message,recipients)  # el límite queda confirmado antes de esperar al servidor de correo
                        except mail_pro.MailError as error:
                            audit(c,user['id'],'receipt_mail_test_failed');return self.reply(200,{'result':'failed','message':'La prueba no se envió: '+str(error)})
                        audit(c,user['id'],'receipt_mail_test_sent');return self.reply(200,{'result':'sent','recipient':recipient,'message':'Prueba enviada a '+recipient+'. El servidor de correo aceptó el mensaje; revisa también la carpeta de correo no deseado.'})
                    if not receipt_route:
                        if user['role']!='administrador' or data.get('auto') not in (True,False):return self.reply(403 if user['role']!='administrador' else 400,{'error':'No se pudo cambiar la configuración.'})
                        c.execute("INSERT INTO system_state(key,value) VALUES ('receipt_mail_auto',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",('on' if data['auto'] else 'off',))
                        audit(c,user['id'],'receipt_mail_auto_'+('on' if data['auto'] else 'off'));return self.reply(200,{'ok':True,'auto':data['auto']})
                    mode=str(data.get('mode',''))
                    if mode not in ('auto','manual'):return self.reply(400,{'error':'Modo de envío inválido.'})
                    if mode=='manual' and limited(c,'receipt-mail:'+str(user['id']),limit=30,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de reenvíos por hora.'})
                    c.commit()  # El envío espera al servidor de correo: no se retiene la base mientras tanto.
                    status,payload=send_receipt_mail(c,int(receipt_route[1]),user,mode)
                    if status==200:payload['receipt_mail']=receipt_mail_status(c,int(receipt_route[1]))
                    return self.reply(status,payload)
                if path=='/api/reports/capacity':
                    # Centro de Control Técnico Premium 6.0: capacidad máxima del taller (solo administración; 0 o vacío la elimina).
                    if user['role']!='administrador':return self.reply(403,{'error':'Acceso no permitido.'})
                    try:saved=reports.set_capacity(c,data.get('capacity'))
                    except reports.ReportError as error:return self.reply(400,{'error':str(error)})
                    audit(c,user['id'],'workshop_capacity',saved);c.commit()
                    return self.reply(200,{'capacity':saved})
                read_route=re.fullmatch(r'/api/tracking/([0-9]+)/read',path)
                if read_route:
                    # Historial Inteligente 6.0: al cargar el panel se marca leído hasta el último movimiento mostrado (por usuario y orden).
                    import history_reads
                    try:return self.reply(200,{'reads':history_reads.mark(c,user['id'],int(read_route[1]),data.get('last_event_id'),reception_now())})
                    except history_reads.ReadError as error:return self.reply(error.status,{'error':str(error)})
                tracking_route=re.fullmatch(r'/api/orders/([0-9]+)/tracking',path)
                if tracking_route:
                    import order_tracking
                    oid=int(tracking_route[1]);action=str(data.get('action',''))
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if action in ('whatsapp_preview','whatsapp_send','whatsapp_consent','whatsapp_status'):
                        # Smart Link Center · WhatsApp Business: vista previa, consentimiento, envío e estado del enlace de seguimiento.
                        import smart_link_whatsapp
                        now=reception_now()
                        if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                        try:
                            if action=='whatsapp_preview':
                                return self.reply(200,smart_link_whatsapp.prepare(c,oid,now,public_base_url()))
                            if action=='whatsapp_status':
                                return self.reply(200,{'delivery':smart_link_whatsapp.delivery_status(c,oid)})
                            if action=='whatsapp_consent':
                                result=smart_link_whatsapp.register_consent(c,oid,data,user,now)
                                audit(c,user['id'],'whatsapp_seguimiento_consent_'+result['consent']['state'],oid)
                                return self.reply(200,result)
                            delivery=smart_link_whatsapp.send(c,oid,data,user,now,public_base_url())
                            audit(c,user['id'],'whatsapp_seguimiento_send_'+(delivery or {}).get('status','error'),oid)
                            return self.reply(200,{'delivery':delivery})
                        except smart_link_whatsapp.SmartLinkWhatsAppError as error:
                            return self.reply(error.status,{'error':str(error)})
                    if action not in ('create','revoke'):return self.reply(400,{'error':'Acción inválida.'})
                    if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():return self.reply(404,{'error':'Orden no disponible.'})
                    if action=='create':order_tracking.create(c,oid,user['id'],reception_now());audit(c,user['id'],'order_tracking_link_created',oid)
                    else:order_tracking.revoke(c,oid,user['id'],reception_now());audit(c,user['id'],'order_tracking_link_revoked',oid)
                    return self.reply(200,{'ok':True,'tracking':order_tracking.active(c,oid)})
                print_match=re.fullmatch(r'/api/orders/([0-9]+)/thermal-print',path)
                if print_match:
                    oid=int(print_match[1]);key=str(data.get('request_key',''))
                    if not re.fullmatch(r'[A-Za-z0-9-]{16,80}',key):return self.reply(400,{'error':'Identificador de impresión inválido.'})
                    previous=c.execute('SELECT * FROM thermal_print_jobs WHERE request_key=?',(key,)).fetchone()
                    if previous:
                        if previous['actor_id']!=user['id'] or previous['order_id']!=oid:return self.reply(409,{'error':'Solicitud de impresión no disponible.'})
                        if previous['state']=='submitted':return self.reply(200,{'ok':True,'duplicate':True,'message':'Este trabajo ya fue enviado a la cola.'})
                        return self.reply(409,{'error':'Comprueba la cola antes de volver a imprimir; este envío está pendiente o no pudo confirmarse.'})
                    config=thermal_printing.capability()
                    if not config.get('available'):return self.reply(503,{'error':'La cola Epson local no está disponible en este servidor. Descarga el PDF para imprimirlo desde el taller.'})
                    row=c.execute('SELECT o.*,COALESCE(NULLIF(d.kind,\'\'),d.category) type,d.brand,d.model,d.serial,c.name client,c.identification,c.document_type,c.phone,s.label status_label FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients c ON c.id=d.client_id JOIN statuses s ON s.code=o.status WHERE o.id=?',(oid,)).fetchone()
                    if not row:return self.reply(404,{'error':'Orden no disponible.'})
                    order=dict(row)
                    if row['reception_snapshot']:order.update(json.loads(row['reception_snapshot']))
                    service_terms.attach(c,order);technical_access.attach(c,order);device_authorizations.attach(c,order,row['type'])
                    from thermal_pdf import render_thermal
                    import order_tracking
                    copy=str(data.get('copy') or 'cliente')
                    if copy not in ('cliente','taller','ambas'):return self.reply(400,{'error':'Copia inválida.'})
                    order['tracking_url']=order_tracking.active(c,oid).get('qr_url','')
                    # Cada copia es un ticket de una página: «ambas» envía dos trabajos con corte propio.
                    pdfs=[render_thermal(order,one) for one in (('cliente','taller') if copy=='ambas' else (copy,))]
                    c.execute("INSERT INTO thermal_print_jobs(request_key,order_id,actor_id,state,created_at) VALUES (?,?,?,'pending',?)",(key,oid,user['id'],reception_now().isoformat()))
                    c.commit() # Reserva persistente antes de enviar: no reimprimir automáticamente si se pierde la respuesta.
                    try:
                        with tempfile.TemporaryDirectory(prefix='pcdoctor-ticket-') as folder:
                            references=[]
                            for number,pdf in enumerate(pdfs):
                                path_pdf=Path(folder)/('TICKET-'+re.sub(r'[^A-Za-z0-9-]','',str(order.get('code') or oid))+('-%d'%(number+1) if number else '')+'.pdf');path_pdf.write_bytes(pdf)
                                references.append(str(thermal_printing.send(path_pdf,config['queue'],thermal_printing.inspect_pdf(path_pdf)) or ''))
                            reference=', '.join(filter(None,references)) or None
                        c.execute("UPDATE thermal_print_jobs SET state='submitted',spool_reference=? WHERE request_key=?",(reference,key))
                        audit(c,user['id'],'thermal_print_submitted',oid);c.commit()
                    except (OSError,ValueError,subprocess.SubprocessError):
                        c.execute("UPDATE thermal_print_jobs SET state='uncertain' WHERE request_key=?",(key,));audit(c,user['id'],'thermal_print_unconfirmed',oid);c.commit()
                        return self.reply(503,{'error':'No se pudo confirmar el envío a la Epson. Comprueba conexión y cola antes de volver a imprimir.'})
                    return self.reply(200,{'ok':True,'message':('Dos copias enviadas' if len(pdfs)==2 else 'Trabajo enviado')+' a la cola Epson. Verifica la salida física.'})
                if path=='/api/profile/photo':
                    # Cada persona gestiona únicamente su propia foto.
                    if data.get('action')=='delete':
                        c.execute('DELETE FROM user_photos WHERE user_id=?',(user['id'],));audit(c,user['id'],'profile_photo_removed')
                        return self.reply(200,{'ok':True,'photo':''})
                    try:content=base64.b64decode(str(data.get('data','')),validate=True)
                    except Exception:return self.reply(400,{'error':'La imagen no se pudo leer.'})
                    kind=image_kind(content)
                    if not kind:return self.reply(400,{'error':'Usa una imagen PNG, JPG o WebP.'})
                    if not 200<=len(content)<=PROFILE_PHOTO_LIMIT:return self.reply(400,{'error':'La imagen es demasiado grande. El máximo es 300 KB.'})
                    stamp=reception_now().isoformat(timespec='seconds')
                    c.execute('INSERT INTO user_photos(user_id,mime,size,data,updated_at) VALUES (?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET mime=excluded.mime,size=excluded.size,data=excluded.data,updated_at=excluded.updated_at',(user['id'],kind,len(content),base64.b64encode(content).decode(),stamp))
                    audit(c,user['id'],'profile_photo_updated')
                    return self.reply(200,{'ok':True,'photo':stamp})
                if path=='/api/business-hours':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede cambiar los horarios.'})
                    import business_hours
                    values,problem=business_hours.validate(data)
                    if problem:return self.reply(400,{'error':problem})
                    # Cambiar el horario no modifica ninguna cita existente: solo la información que se muestra y la que usa ADI.
                    business_hours.save(c,values);audit(c,user['id'],'business_hours_updated')
                    return self.reply(200,{'ok':True,'config':values,'summary':business_hours.public(c,reception_now())})
                if path=='/api/stay/settings':
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede cambiar el plazo de permanencia.'})
                    values,problem=stay.validate(data,stay.settings(c))
                    if problem:return self.reply(400,{'error':problem})
                    stay.save(c,values);audit(c,user['id'],'stay_settings_updated')
                    return self.reply(200,{'ok':True,'settings':values})
                if path=='/api/stay/reminders':
                    # Avisos de permanencia por correo: activarlos o enviarlos es una decisión de administración.
                    if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede gestionar los avisos de permanencia.'})
                    import stay_reminders
                    now=reception_now()
                    if data.get('enabled') in (True,False):
                        values=dict(stay.settings(c),mail=data['enabled']);stay.save(c,values);audit(c,user['id'],'stay_reminders_'+('on' if data['enabled'] else 'off'))
                    elif data.get('action')=='run':
                        if not stay.settings(c)['mail']:return self.reply(409,{'error':'Activa primero los avisos de permanencia.'})
                        try:ready=mail_pro.configured()
                        except mail_pro.MailError:ready=False
                        if not ready:return self.reply(409,{'error':'El correo del sistema no está configurado.'})
                        if limited(c,'stay-run:'+str(user['id']),limit=12,window=3600):return self.reply(429,{'error':'Espera antes de volver a enviar.'})
                        summary=stay_reminders.run(c,now,stay_deliver);audit(c,user['id'],'stay_reminders_run')
                        return self.reply(200,{'ok':True,'summary':summary,'reminders':stay_reminders.status(c,now)})
                    elif data.get('action')=='retry':
                        # Permanencia 4.0 · reintento manual de un aviso fallido: uno a la vez, nunca repite uno enviado.
                        try:oid,stage=int(str(data.get('order_id',''))),int(str(data.get('stage','')))
                        except ValueError:return self.reply(400,{'error':'Aviso no válido.'})
                        try:ready=mail_pro.configured()
                        except mail_pro.MailError:ready=False
                        if not ready:return self.reply(409,{'error':'El correo del sistema no está configurado.'})
                        if limited(c,'stay-retry:'+str(user['id']),limit=20,window=3600):return self.reply(429,{'error':'Espera antes de volver a reintentar.'})
                        out=stay_reminders.retry(c,oid,stage,now,stay_deliver)
                        if not out['ok']:return self.reply(out['status'],{'error':out['error']})
                        audit(c,user['id'],'stay_reminder_retry',oid)
                        return self.reply(200,{'ok':True,'result':out['result'],'reminders':stay_reminders.for_order(c,oid)})
                    else:return self.reply(400,{'error':'Acción no disponible.'})
                    return self.reply(200,{'ok':True,'reminders':stay_reminders.status(c,now)})
                client_route=re.fullmatch(r'/api/orders/([0-9]+)/client-authorization',path)
                if client_route or path=='/api/client-authorization/settings':
                    if not client_route:
                        if user['role']!='administrador':return self.reply(403,{'error':'Solo administración puede cambiar este ajuste.'})
                        if data.get('auto') not in (True,False):return self.reply(400,{'error':'Valor inválido.'})
                        c.execute("INSERT INTO system_state(key,value) VALUES ('client_authorization_auto',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",('on' if data['auto'] else 'off',))
                        audit(c,user['id'],'client_authorization_auto_'+('on' if data['auto'] else 'off'))
                        return self.reply(200,{'ok':True,'auto':data['auto']})
                    if user['role'] not in ('administrador','tecnico'):return self.reply(403,{'error':'Acceso no permitido.'})
                    if data.get('action')!='send':return self.reply(400,{'error':'Acción inválida.'})
                    if limited(c,'cauth-send:'+str(user['id']),limit=30,window=3600):return self.reply(429,{'error':'Alcanzaste el límite de envíos por hora.'})
                    status,payload=send_client_authorization(c,int(client_route[1]),user)
                    if status==200:audit(c,user['id'],'client_authorization_sent',int(client_route[1]))
                    return self.reply(status,payload)
                # ADI Privacy Guard 1.0 · mutaciones (autorizaciones, bóveda, derechos, incidencias).
                privacy_post=re.fullmatch(r'/api/orders/([0-9]{1,9})/privacy(?:/(authorize|credential|incident|right|link))?',path)
                center_post=re.fullmatch(r'/api/privacy/center/(version|mode|preference)(?:/([0-9]{1,9})(/publish)?)?',path)
                if center_post:
                    import privacy_center
                    now=reception_now()
                    try:
                        kind,vid=center_post[1],center_post[2]
                        if kind=='preference' and not vid:
                            result={'ok':True,'preferences':privacy_center.record_preference(c,data,user,now)}
                        elif kind=='mode' and not vid:
                            result={'ok':True,'automation':privacy_center.set_mode(c,data,user,now)}
                        elif kind=='version' and not vid:
                            result={'ok':True,'version':privacy_center.create_draft(c,data,user,now)}
                        elif kind=='version' and center_post[3]:
                            result={'ok':True,'version':privacy_center.publish(c,int(vid),data,user,now)}
                        elif kind=='version':
                            result={'ok':True,'version':privacy_center.update_draft(c,int(vid),data,user,now)}
                        else:
                            return self.reply(404,{'error':'No encontrado.'})
                    except privacy_center.CenterError as error:
                        return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    audit(c,user['id'],'privacy_center_'+kind);c.commit()
                    return self.reply(200,result)
                privacy_admin=re.fullmatch(r'/api/privacy/(incident|right|alert)/([0-9]{1,9})',path)
                if privacy_post or privacy_admin or path in ('/api/privacy/incident','/api/privacy/right','/api/privacy/alert'):
                    if user['role'] not in ('administrador','tecnico'):
                        return self.reply(403,{'error':'Acceso no permitido.'})
                    now=reception_now()
                    forwarded=(self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
                    ip=forwarded or self.client_address[0]
                    try:
                        if privacy_admin and privacy_admin[1]=='alert':
                            row=adi_privacy_guard.update_alert(c,int(privacy_admin[2]),data,user,now)
                            audit(c,user['id'],'privacy_alert_updated',int(privacy_admin[2]));c.commit()
                            return self.reply(200,{'ok':True,'alert':row})
                        if privacy_admin:
                            kind, rid = privacy_admin[1], int(privacy_admin[2])
                            if kind=='incident':
                                row=adi_privacy_guard.update_incident(c,rid,data,user,now)
                            else:
                                if user['role']!='administrador':
                                    return self.reply(403,{'error':'Solo administración gestiona solicitudes de derechos.'})
                                row=adi_privacy_guard.update_rights_request(c,rid,data,user,now)
                            audit(c,user['id'],'privacy_'+kind+'_updated',rid);c.commit()
                            key='request' if kind=='right' else kind
                            return self.reply(200,{'ok':True,key:row})
                        if path=='/api/privacy/alert':
                            row=adi_privacy_guard.create_alert(c,data,user,now)
                            audit(c,user['id'],'privacy_alert_created',row['id']);c.commit()
                            return self.reply(200,{'ok':True,'alert':row})
                        if path=='/api/privacy/incident':
                            row=adi_privacy_guard.create_incident(c,data,user,now)
                            audit(c,user['id'],'privacy_incident_created');c.commit()
                            return self.reply(200,{'ok':True,'incident':row})
                        if path=='/api/privacy/right':
                            if user['role']!='administrador':
                                return self.reply(403,{'error':'Solo administración gestiona solicitudes de derechos.'})
                            row=adi_privacy_guard.create_rights_request(c,data,user,now)
                            audit(c,user['id'],'privacy_right_created');c.commit()
                            return self.reply(200,{'ok':True,'request':row})
                        oid=int(privacy_post[1])
                        order_row=c.execute('SELECT o.*,d.client_id,COALESCE(NULLIF(d.kind,\'\'),d.category) type FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.id=?',(oid,)).fetchone()
                        if not order_row:return self.reply(404,{'error':'Orden no disponible.'})
                        order=dict(order_row)
                        device_authorizations.attach(c,order,order.get('type') or '')
                        action=privacy_post[2] or str(data.get('action') or '')
                        if action in ('authorize','') and (privacy_post[2]=='authorize' or data.get('scope_key')):
                            summary=adi_privacy_guard.set_authorization(
                                c,order,str(data.get('scope_key') or ''),str(data.get('status') or ''),
                                user=user,purpose=str(data.get('purpose') or ''),notes=str(data.get('notes') or ''),
                                now=now,source='staff',ip=ip,
                            )
                            audit(c,user['id'],'privacy_authorization',oid);c.commit()
                            return self.reply(200,{'ok':True,'privacy_guard':summary})
                        if action=='credential' or privacy_post[2]=='credential':
                            sub=str(data.get('op') or data.get('subaction') or 'store')
                            if sub=='store':
                                # temporary_code: valor de acceso temporal; no se registra en logs ni auditoría.
                                meta=adi_privacy_guard.store_credential(
                                    c,order,str(data.get('label') or ''),str(data.get('temporary_code') or ''),
                                    user,now,ttl_hours=data.get('ttl_hours') or 72,
                                )
                                audit(c,user['id'],'privacy_credential_stored',oid);c.commit()
                                return self.reply(200,{'ok':True,'credential':meta})
                            if sub=='reveal':
                                meta=adi_privacy_guard.reveal_credential(c,int(data.get('id') or 0),user,now)
                                audit(c,user['id'],'privacy_credential_viewed',oid);c.commit()
                                return self.reply(200,{'ok':True,'credential':meta})
                            if sub=='delete':
                                meta=adi_privacy_guard.delete_credential(c,int(data.get('id') or 0),user,now)
                                audit(c,user['id'],'privacy_credential_deleted',oid);c.commit()
                                return self.reply(200,meta)
                            return self.reply(400,{'error':'Operación de credencial no válida.'})
                        if action=='incident' or privacy_post[2]=='incident':
                            payload=dict(data);payload['order_id']=oid;payload.setdefault('client_id',order.get('client_id'))
                            row=adi_privacy_guard.create_incident(c,payload,user,now)
                            audit(c,user['id'],'privacy_incident_created',oid);c.commit()
                            return self.reply(200,{'ok':True,'incident':row})
                        if action=='right' or privacy_post[2]=='right':
                            if user['role']!='administrador':
                                return self.reply(403,{'error':'Solo administración gestiona solicitudes de derechos.'})
                            payload=dict(data);payload['order_id']=oid;payload.setdefault('client_id',order.get('client_id'))
                            row=adi_privacy_guard.create_rights_request(c,payload,user,now)
                            audit(c,user['id'],'privacy_right_created',oid);c.commit()
                            return self.reply(200,{'ok':True,'request':row})
                        if action=='link' or privacy_post[2]=='link':
                            # 2.0: enlace seguro de consentimiento. El token solo viaja en esta respuesta; no se envía nada.
                            op=str(data.get('op') or 'create')
                            if op=='create':
                                document=order_document(c,oid)
                                token,meta=adi_privacy_guard.create_consent_link(c,document,user,now,int(data.get('ttl_hours') or adi_privacy_guard.CONSENT_TTL_HOURS))
                                audit(c,user['id'],'privacy_consent_link_created',oid);c.commit()
                                return self.reply(200,{'ok':True,'link':meta,'url':smart_links.url('consentimiento-privacidad',token)})
                            if op=='revoke':
                                meta=adi_privacy_guard.revoke_consent_link(c,int(data.get('id') or 0),oid,user,now)
                                audit(c,user['id'],'privacy_consent_link_revoked',oid);c.commit()
                                return self.reply(200,{'ok':True,'link':meta})
                            return self.reply(400,{'error':'Operación de enlace no válida.'})
                        return self.reply(400,{'error':'Acción de privacidad no válida.'})
                    except adi_privacy_guard.PrivacyError as error:
                        return self.reply(error.status,{'error':str(error),'fields':error.fields})
                    except (TypeError,ValueError):
                        return self.reply(400,{'error':'Datos de privacidad inválidos.'})
                consent_match=re.fullmatch(r'/api/orders/([0-9]+)/authorizations',path)
                if consent_match:
                    oid=int(consent_match[1]);order=c.execute('SELECT o.*,cl.name client,COALESCE(NULLIF(d.kind,\'\'),d.category) type FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.id=?',(oid,)).fetchone()
                    if not order:return self.reply(404,{'error':'Orden no disponible.'})
                    key=str(data.get('request_key',''))
                    if not re.fullmatch(r'[A-Za-z0-9-]{16,80}',key):return self.reply(400,{'error':'Identificador de solicitud inválido.'})
                    if c.execute('SELECT 1 FROM order_access_consents WHERE order_id=? AND request_key=?',(oid,key)).fetchone():return self.reply(200,{'ok':True})
                    revision=c.execute('SELECT COALESCE(MAX(id),0) FROM order_access_consents WHERE order_id=?',(oid,)).fetchone()[0]
                    if str(data.get('access_revision',''))!=str(revision):return self.reply(409,{'error':'La autorización cambió. Abre nuevamente el formulario.'})
                    # Excepción de datos: la decide el técnico en el mismo formulario; sin el dato se conserva la registrada.
                    current=device_authorizations.exception(c,oid);flag=data.get('data_exception') if data.get('data_exception') in (True,False) else bool(current and current['enabled'])
                    profile=device_authorizations.profile(device_authorizations.load(c),order['type'],flag)
                    access,errors=technical_access.validate(data,profile['sections'])
                    if errors:return self.reply(400,{'error':'Revisa la autorización.','fields':errors})
                    if access['decision'] is None and access['destructive']=='not_requested' and flag==bool(current and current['enabled']):
                        return self.reply(400,{'error':'No hay autorizaciones aplicables a este equipo para registrar. Si guarda información del cliente, marca la excepción.'})
                    now=reception_now()
                    if data.get('complete_terms') is True and not order['terms_acceptance_id']:
                        terms=service_terms.current(c,now)
                        if not terms or data.get('terms_document_id')!=terms['id'] or data.get('terms_accept') is not True:return self.reply(409,{'error':'Revisa y acepta las condiciones vigentes.'})
                        c.execute('UPDATE orders SET terms_document_id=?,terms_acceptance_id=?,terms_accepted_at=?,terms_mechanism=?,terms_acceptor=?,terms_actor_id=? WHERE id=?',(terms['id'],secrets.token_hex(16),now.isoformat(timespec='microseconds'),service_terms.MECHANISM,order['client'],user['id'],oid))
                        audit(c,user['id'],'service_terms_accepted_later',oid)
                    technical_access.record(c,oid,user,now,order['client'],access,key)
                    audit(c,user['id'],'technical_access_recorded',oid)
                    if device_authorizations.set_exception(c,oid,flag,data.get('data_exception_note',''),user,now):
                        order_workspace.event(c,oid,user['id'],now,'follow_up',('Se registró que el equipo guarda información del cliente: se piden sus autorizaciones de datos.'+((' '+' '.join(str(data.get('data_exception_note','')).split())[:300]) if data.get('data_exception_note') else '')) if flag else 'Se retiró la excepción de datos del equipo; las decisiones registradas se conservan.')
                        audit(c,user['id'],'data_exception_'+('on' if flag else 'off'),oid)
                    # La decisión queda guardada antes de intentar el aviso: un fallo del correo no la afecta.
                    c.commit();notice=None
                    try:notice=send_authorization_mail(c,oid,user)
                    except Exception as error:print('authorization-mail',type(error).__name__,flush=True)
                    return self.reply(201,{'ok':True,'authorization_mail':notice})
                if path == '/api/orders':
                    client_id=str(data.get('client_id',''))
                    selected=c.execute('SELECT * FROM clients WHERE id=?',(client_id,)).fetchone() if client_id.isdigit() else None
                    if not selected:return self.reply(400,{'error':'Selecciona un cliente registrado.','fields':{'client_id':'Busca y selecciona un cliente válido.'}})
                    if selected['needs_review']:return self.reply(409,{'error':'La ficha de este cliente está incompleta. Complétala antes de crear la orden.','fields':{'client_id':'Completa la ficha del cliente para continuar.'},'incomplete_client':selected['id']})
                    appointment_id=str(data.get('appointment_id',''));linked_appointment=None
                    if appointment_id:
                        if not appointment_id.isdigit():return self.reply(400,{'error':'La cita vinculada no es válida.'})
                        linked_appointment=c.execute('SELECT * FROM appointments WHERE deleted_at IS NULL AND id=?',(int(appointment_id),)).fetchone()
                        if not linked_appointment:return self.reply(404,{'error':'La cita vinculada ya no está disponible.'})
                        if linked_appointment['converted_order_id']:return self.reply(409,{'error':'Esta cita ya fue convertida en una orden.'})
                        if linked_appointment['client_id']!=selected['id']:return self.reply(409,{'error':'La cita no corresponde al cliente seleccionado.'})
                    personal=client_registry.profile(selected)
                    incoming=dict(data)
                    # Varios equipos en una orden: el ingreso nuevo se une a la orden principal del mismo cliente.
                    group_main=None;group_ref=str(data.get('group_order_id',''))
                    if group_ref:
                        group_main=equipment.root(c,int(group_ref)) if group_ref.isdigit() else None
                        if not group_main:return self.reply(404,{'error':'La orden a la que quieres agregar el equipo ya no está disponible.'})
                        if c.execute('SELECT client_id FROM devices WHERE id=?',(group_main['device_id'],)).fetchone()['client_id']!=selected['id']:
                            return self.reply(409,{'error':'La orden seleccionada pertenece a otro cliente.','fields':{'client_id':'El equipo debe ser del mismo cliente de la orden.'}})
                    # Equipo existente: se conserva su identidad e historial; sus características salen del registro, no del formulario.
                    existing_device=None;linked_device='';device_ref=str(data.get('device_id',''))
                    if device_ref:
                        existing_device=c.execute("SELECT d.*,COALESCE(NULLIF(d.kind,''),d.category) kind_code FROM devices d WHERE d.id=? AND d.client_id=?",(int(device_ref),selected['id'])).fetchone() if device_ref.isdigit() else None
                        if not existing_device:return self.reply(404,{'error':'El equipo seleccionado no pertenece a este cliente.'})
                    if existing_device:
                        busy=c.execute("SELECT COALESCE(code,'OP-'||printf('%05d',id)) code FROM orders WHERE device_id=? AND status!='entregado' ORDER BY id DESC LIMIT 1",(existing_device['id'],)).fetchone()
                        if busy:return self.reply(409,{'error':'El equipo '+(existing_device['code'] or '')+' ya tiene un ingreso abierto ('+busy['code']+'). Entrégalo antes de registrar otro ingreso.'})
                        incoming.update({'type':existing_device['kind_code'],'brand':existing_device['brand'] or '','model':existing_device['model'] or '','serial':existing_device['serial'] or '','color':existing_device['color'] or ''})
                    incoming.update({k:personal.get(k,'') for k in client_registry.PERSONAL})
                    incoming['client']=personal['name']
                    fields, errors = validate_order(incoming)
                    # 1.5.262: inspección por zonas, cargador y accesorios. Los textos de siempre se componen para el comprobante y la hoja A4.
                    import reception_details
                    reception_extra,detail_errors=reception_details.parse(data.get('reception_details'),fields.get('type'))
                    errors.update(detail_errors)
                    if reception_extra:
                        fields['accessories']=(reception_details.accessories_text(reception_extra) or fields['accessories'])[:2000]
                        fields['physical_condition']=reception_details.merge_condition(fields['physical_condition'],reception_extra)
                        if fields['physical_condition']:errors.pop('physical_condition',None) if 'physical_condition' not in detail_errors else None
                    if errors.get('identification') and fields.get('identification')==(selected['identification'] or ''):errors.pop('identification')  # 1.5.286: su documento registrado no se vuelve a rechazar
                    client_errors={k:v for k,v in errors.items() if k in client_registry.PERSONAL or k=='client'}
                    if client_errors:return self.reply(400,{'error':'Completa la ficha del cliente antes de recibir el equipo.','fields':{'client_id':'La ficha del cliente necesita identificación, contacto y ubicación válidos.'},'client_fields':client_errors})
                    if errors:
                        return self.reply(400, {'error':'Revisa los campos señalados.','fields':errors})
                    request_key = str(data.get('request_key','')) or None
                    if request_key:
                        previous = c.execute('SELECT id,code,created_by FROM orders WHERE request_key=?',(request_key,)).fetchone()
                        if previous:
                            if previous['created_by'] != user['id']:
                                return self.reply(409, {'error':'Identificador de envío no disponible. Reabre el formulario.'})
                            return self.reply(200, {'ok':True,'id':previous['id'],'code':previous['code']})
                    received=reception_now()
                    terms=service_terms.current(c,received)
                    # Sin condiciones publicadas la orden se registra sin aceptación (no se inventa ninguna). Solo bloquea si la instalación lo exige expresamente.
                    if not terms and terms_required():
                        return self.reply(503,{'error':'Publica las condiciones aprobadas y vigentes antes de registrar recepciones.','fields':{'terms_accept':'Esta instalación exige condiciones publicadas y todavía no hay ninguna vigente.'}})
                    if terms:
                        if str(data.get('terms_document_id',''))!=terms['id']:
                            return self.reply(409,{'error':'Las condiciones vigentes han cambiado. Revísalas y registra nuevamente la aceptación.','fields':{'terms_accept':'La versión debe revisarse nuevamente.'}})
                        if data.get('terms_accept') is not True:
                            return self.reply(400,{'error':'Registra la aceptación de las condiciones.','fields':{'terms_accept':'El cliente debe revisar y aceptar las condiciones antes de guardar.'}})
                    # Solo se piden las autorizaciones que aplican al tipo de equipo (y, si el técnico lo marca, las de un equipo que guarda datos).
                    profile=device_authorizations.profile(device_authorizations.load(c),fields['type'],data.get('data_exception') is True)
                    access,access_errors=technical_access.validate(data,profile['sections'])
                    if access_errors:return self.reply(400,{'error':'Registra la decisión de acceso del cliente.','fields':access_errors})
                    client_id=selected['id']
                    tracking,tracking_errors=order_workspace.validate(c,dict(data,problem=fields['problem'],status='pendiente',assigned_to=str(data.get('assigned_to') or user['id']),internal_notes=data.get('additional_notes',''),findings=data.get('initial_diagnosis','')))
                    if tracking_errors:return self.reply(400,{'error':'Revisa los datos de recepción.','fields':tracking_errors})
                    import device_lookup
                    # Sin duplicados: si este cliente ya tiene registrado exactamente el mismo equipo (misma serie, tipo, marca, modelo y color), se reutiliza.
                    same=c.execute("SELECT id FROM devices WHERE client_id=? AND COALESCE(NULLIF(kind,''),category)=? AND COALESCE(brand,'')=? AND COALESCE(model,'')=? AND COALESCE(color,'')=? AND COALESCE(serial,'')!='' AND upper(replace(serial,' ',''))=? ORDER BY id LIMIT 1",
                        (client_id,fields['type'],fields['brand'],fields['model'],fields['color'],device_lookup.normalize(fields['serial']))).fetchone() if fields['serial'] and not existing_device else None
                    if existing_device:same=existing_device
                    elif same:
                        # 1.5.267: el mismo equipo (misma serie y características) se reutiliza sin duplicar su registro, pero con un ingreso
                        # abierto no admite otro (la misma regla que «Seleccionar equipo existente»). Con otras características no se fusiona:
                        # queda como equipo aparte, señalado como «Serie repetida» para revisarlo con el cliente.
                        busy=c.execute("SELECT COALESCE(o.code,'OP-'||printf('%05d',o.id)) code,d.code device FROM orders o JOIN devices d ON d.id=o.device_id WHERE o.device_id=? AND o.status!='entregado' ORDER BY o.id DESC LIMIT 1",(same['id'],)).fetchone()
                        if busy:return self.reply(409,{'error':'El equipo '+(busy['device'] or '')+' ya tiene un ingreso abierto ('+busy['code']+'). Entrégalo antes de registrar otro ingreso.'})
                        linked_device=c.execute('SELECT code FROM devices WHERE id=?',(same['id'],)).fetchone()[0] or ''
                    elif data.get('new_unit')=='1':
                        # «Agregar equipo similar» registra una unidad física distinta: nunca se fusiona con otra; una serie ya registrada se rechaza.
                        clash=c.execute("SELECT code FROM devices WHERE client_id=? AND COALESCE(serial,'')!='' AND upper(replace(serial,' ',''))=? LIMIT 1",(client_id,device_lookup.normalize(fields['serial']))).fetchone() if fields['serial'] else None
                        if clash:return self.reply(409,{'error':'Ese número de serie ya pertenece al equipo '+(clash['code'] or 'registrado')+' de este cliente. Usa «Seleccionar equipo existente» o corrige la serie.','fields':{'serial':'Serie ya registrada en otro equipo del cliente.'}})
                        same=None
                    identified=bool(fields['brand'] or fields['model'])
                    # La identificación queda vinculada al equipo con quién la confirmó y cuándo; las órdenes anteriores no se tocan.
                    device_id = same['id'] if same else c.execute('INSERT INTO devices(client_id,type,category,kind,brand,model,serial,color,identity_source,identity_confirmed_by,identity_confirmed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                        (client_id,legacy_type(fields['type']),stored_category(fields['type']),fields['type'],fields['brand'],fields['model'],fields['serial'],fields['color'],(device_lookup.source(data.get('identity_source')) or 'manual') if identified else '',user['id'] if identified else None,received.isoformat(timespec='seconds') if identified else '')).lastrowid
                    remember_brand(c,fields['brand'],fields['type'])
                    unit_number=1
                    if group_main:
                        # El equipo adicional no consume un número de orden: lleva el de la orden principal con su sufijo (-E02, -E03…).
                        unit_number,code=equipment.next_unit(c,group_main);number_date=sequence=None
                        if not code:return self.reply(409,{'error':'La orden alcanzó el máximo de equipos permitido.'})
                    else:
                        # PCD-AAAAMMDD-0001: fecha de recepción en hora de Ecuador y consecutivo GLOBAL del contador permanente order_serial, dentro de
                        # esta misma transacción de escritura (BEGIN IMMEDIATE): dos registros simultáneos no obtienen el mismo número, un intento que falla
                        # no deja salto (todo se deshace) y el número no se reinicia al cambiar de día. Los índices únicos de code impiden duplicados.
                        number_date=received.strftime('%Y%m%d')
                        c.execute('UPDATE order_serial SET value=value+1 WHERE id=1')
                        sequence = c.execute('SELECT value FROM order_serial WHERE id=1').fetchone()[0]
                        code = order_code(number_date,sequence)
                    oid = c.execute("INSERT INTO orders(device_id,status,problem,created_by,created_at,accessories,physical_condition,technician_notes,code,request_key,received_at,number_date,daily_sequence,group_id,unit_no) VALUES (?,'pendiente',?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (device_id,fields['problem'],user['id'],int(received.timestamp()),fields['accessories'],fields['physical_condition'],fields['technician_notes'],code,request_key,received.isoformat(timespec='microseconds'),number_date,sequence,group_main['id'] if group_main else None,unit_number)).lastrowid
                    if group_main:audit(c,user['id'],'order_unit_added',oid)
                    c.execute('UPDATE orders SET qr_url=? WHERE id=?',(order_url(code),oid))
                    import order_tracking
                    order_tracking.create(c,oid,user['id'],received)
                    if reception_extra:c.execute('UPDATE orders SET reception_details=? WHERE id=?',(reception_details.dumps(reception_extra),oid))
                    import repair_status  # 1.5.257: la orden nace «En espera de diagnóstico» y la auditoría lo registra
                    repair_status.log(c,oid,'','pendiente',user['id'],'','orden_registrada','',received)
                    c.execute('UPDATE orders SET reception_snapshot=? WHERE id=?',(json.dumps(fields,ensure_ascii=False),oid))
                    if terms:
                        c.execute('UPDATE orders SET terms_document_id=?,terms_acceptance_id=?,terms_accepted_at=?,terms_mechanism=?,terms_acceptor=?,terms_actor_id=? WHERE id=?',
                                  (terms['id'],secrets.token_hex(16),received.isoformat(timespec='microseconds'),service_terms.MECHANISM,fields['client'],user['id'],oid))
                        audit(c,user['id'],'service_terms_accepted',oid)
                    technical_access.record(c,oid,user,received,fields['client'],access,request_key or secrets.token_hex(16))
                    audit(c,user['id'],'technical_access_recorded',oid)
                    if profile['exception']:device_authorizations.set_exception(c,oid,True,data.get('data_exception_note',''),user,received)
                    c.execute('UPDATE orders SET assigned_to=?,priority=?,estimated_delivery=?,findings=?,internal_notes=?,updated_at=? WHERE id=?',(tracking['assigned_to'],tracking['priority'],tracking['estimated_delivery'],tracking['findings'],tracking['internal_notes'],received.isoformat(timespec='microseconds'),oid))
                    order_workspace.event(c,oid,user['id'],received,'created','Recepción registrada.')
                    if linked_appointment:
                        c.execute('UPDATE appointments SET converted_order_id=?,status=CASE WHEN status IN (\'confirmada\',\'reprogramada\',\'presente\') THEN \'completada\' ELSE status END,updated_at=? WHERE id=? AND converted_order_id IS NULL',(oid,received.isoformat(timespec='microseconds'),linked_appointment['id']))
                        # Si otra persona convirtió la cita mientras tanto, se deshace todo: no queda una orden a medias ni un número consumido.
                        if c.execute('SELECT changes()').fetchone()[0]!=1:c.rollback();return self.reply(409,{'error':'La cita ya fue convertida en otra orden.'})
                        c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,new_status,created_at,detail) VALUES (?,?,'converted','completada',?,?)",(linked_appointment['id'],user['id'],received.isoformat(timespec='microseconds'),'Orden '+code))
                    audit(c, user['id'], 'order_created', oid)
                    # La orden queda guardada antes de intentar el correo: si el envío falla, la orden permanece y se puede reenviar.
                    c.commit();receipt=None
                    try:receipt=send_receipt_mail(c,oid,user,'auto')[1]
                    except Exception as error:print('receipt-mail auto',type(error).__name__,flush=True)
                    notice=None
                    try:c.commit();notice=send_authorization_mail(c,oid,user)
                    except Exception as error:print('authorization-mail',type(error).__name__,flush=True)
                    client_link=None
                    try:
                        if client_authorization_auto(c):client_link=send_client_authorization(c,oid,user)[1];client_link.pop('url',None)
                    except Exception as error:print('client-authorization auto',type(error).__name__,flush=True)
                    return self.reply(201, {'ok':True,'id':oid,'code':code,'receipt_mail':receipt,'authorization_mail':notice,'client_authorization':client_link,**({'linked_device':linked_device} if linked_device else {})})
            return self.reply(404, {'error':'Recurso no disponible.'})
        except (ValueError, json.JSONDecodeError):
            self.reply(400, {'error':'Solicitud inválida.'})
        except Exception as error:
            failed=urlsplit(self.path).path
            note_runtime_error('POST',failed,error,locals().get('user'),503 if isinstance(error,sqlite3.OperationalError) else 500)
            if isinstance(error,sqlite3.OperationalError):
                # Base de datos momentáneamente inaccesible: lo hecho en esta petición se descartó (sin confirmar) y se puede repetir.
                what='No se pudo guardar el presupuesto' if re.fullmatch(r'/api/(?:quotes/[0-9]+|orders/[0-9]+/quote)',failed) else 'No se pudo completar la operación'
                self.reply(503, {'error':what+' por un problema temporal de base de datos. Intente nuevamente.'})
            else:self.reply(500, {'error':'No se pudo completar la operación.'})


def main():
    load_env()
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['serve','create-admin','create-technician','migrate'])
    args = parser.parse_args()
    migrate()
    if args.command.startswith('create-'):
        role = 'administrador' if args.command == 'create-admin' else 'tecnico'
        name = input('Nombre: ').strip()
        username = input('Usuario: ').strip()
        email = input('Correo: ').strip()
        password = getpass.getpass('Contraseña (mínimo 6 caracteres): ')
        repeat = getpass.getpass('Repetir contraseña: ')
        if not name or not re.fullmatch(r'[a-zA-Z0-9_.-]{3,50}', username) or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not 6<=len(password)<=256 or password != repeat:
            raise SystemExit('Datos inválidos o contraseñas diferentes; no se creó la cuenta.')
        with connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if role == 'administrador' and c.execute("SELECT 1 FROM users WHERE role='administrador'").fetchone():
                raise SystemExit('Ya existe un administrador. No se modificó ninguna cuenta.')
            uid = c.execute('INSERT INTO users(username,email,name,password_hash,role,created_at) VALUES (?,?,?,?,?,?)',(username,email,name,password_hash(password),role,int(time.time()))).lastrowid
            appointments.ensure_staff_hours(c,uid)
            audit(c,uid,'account_created',uid)
        print('Cuenta creada. No hay registro público.')
    elif args.command == 'serve':
        port = int(os.getenv('PORT','8010'))
        host = os.getenv('BIND_HOST', '127.0.0.1')
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            raise SystemExit('BIND_HOST debe ser una dirección IPv4 local.')
        if address.version != 4 or address.is_unspecified or not (address.is_loopback or address.is_private) or address.is_multicast or address.is_link_local:
            raise SystemExit('Esta evaluación solo admite una IPv4 privada o de loopback explícita.')
        origin = os.getenv('APP_URL', f'http://{host}:{port}').rstrip('/')
        parsed = urlsplit(origin)
        if parsed.scheme not in ('http','https') or parsed.hostname != host or parsed.port != port or parsed.path or parsed.query or parsed.fragment or parsed.username:
            raise SystemExit(f'APP_URL debe corresponder a la dirección de acceso, por ejemplo http://{host}:{port}')
        os.environ['APP_URL'] = origin
        try:
            server = ThreadingHTTPServer((host,port), Handler)
        except OSError as error:
            raise SystemExit(f'No se pudo iniciar el servidor local: {error}. Ejecuta este comando en tu terminal de Omarchy.')
        print(f'ÓRDENES PRO: {origin}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print('\nServidor detenido.')
        finally:
            server.server_close()


if __name__ == '__main__':
    main()
