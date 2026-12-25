"""ADI Voice Premium 9.0: conversación de voz en tiempo real con OpenAI Realtime (WebRTC), solo para administración.

- La clave de OpenAI vive solo en el servidor. El navegador recibe una credencial temporal (60 s para abrir la llamada) creada con
  POST /v1/realtime/client_secrets; con ella negocia el audio directamente con OpenAI por WebRTC.
- Desactivada por defecto: administración la activa en Configuración después de ver el costo estimado. Sin activación no se crea
  ninguna sesión ni se gasta nada.
- Tope mensual de gasto (USD): el consumo se calcula con los tokens que informa OpenAI al terminar cada respuesta y la tabla de
  precios publicada. Al alcanzar el tope no se abren sesiones nuevas.
- Solo lectura: la voz consulta datos con las mismas herramientas autorizadas de ADI (permisos del usuario). No modifica registros,
  no envía mensajes y no graba ni guarda audio.
"""
import json
import re
import secrets
import time
import urllib.error
import urllib.request

import adi_ai

CLIENT_SECRETS_URL = 'https://api.openai.com/v1/realtime/client_secrets'
CALLS_URL = 'https://api.openai.com/v1/realtime/calls'
TIMEOUT = 12
SECRET_SECONDS = 60
MODELS = {'gpt-realtime-2.1-mini': 'GPT Realtime 2.1 mini · económica', 'gpt-realtime-2.1': 'GPT Realtime 2.1 · máxima calidad'}
# USD por millón de tokens (página oficial de precios, consultada el 25/12/2026): audio entrada, audio salida, audio en caché,
# texto entrada, texto salida, texto en caché.
PRICES = {'gpt-realtime-2.1-mini': (10.0, 20.0, 0.30, 0.60, 2.40, 0.06), 'gpt-realtime-2.1': (32.0, 64.0, 0.40, 4.0, 24.0, 0.40)}
# Voces de Realtime con timbre femenino (la documentación recomienda marin para la mejor calidad).
VOICES = {'marin': 'Marin · natural y cálida (recomendada)', 'coral': 'Coral · cercana y amable', 'shimmer': 'Shimmer · suave y serena',
          'sage': 'Sage · tranquila y profesional'}
PERSONALITIES = {'calida': 'cálida, cercana y amable', 'profesional': 'profesional, serena y precisa', 'ejecutiva': 'ejecutiva, directa y breve'}
EXPRESSIVENESS = {'baja': 'Expresividad emocional baja: tono sereno y uniforme.', 'media': 'Expresividad emocional moderada.',
                  'alta': 'Expresividad emocional algo mayor, sin exagerar ni sonar teatral.'}
EAGERNESS = {'baja': 'low', 'media': 'medium', 'alta': 'high'}
NOISE = {'cercano': 'near_field', 'lejano': 'far_field', 'apagado': None}
MODES = ('silencioso', 'voz', 'conversacion', 'ejecutivo')
TRANSCRIBE_MODEL = 'gpt-transcribe'
GLOBAL_DEFAULTS = {'enabled': False, 'model': 'gpt-realtime-2.1-mini', 'monthly_usd': 10.0, 'session_minutes': 15, 'idle_seconds': 120}
USER_DEFAULTS = {'voice': 'marin', 'speed': 1.0, 'volume': 90, 'language': 'es-419', 'personality': 'calida', 'expressiveness': 'media',
                 'sensitivity': 'media', 'noise': 'lejano', 'interrupt': True, 'spoken': True, 'mode': 'voz'}
SAMPLE = 'Hola, soy ADI, la asistente de PC-DOCTOR S.A. Me alegra escucharte. ¿En qué te ayudo hoy?'

PERSONA = ('Tu nombre es ADI. Eres la asistente inteligente de PC-DOCTOR S.A. Tienes una personalidad femenina, cálida, amable, educada, '
           'inteligente, paciente y profesional. Hablas español latino con naturalidad. Cuando conversas con Enrique Carlos Martínez Gómez, '
           'gerente de PC-DOCTOR S.A., puedes llamarlo Kike. Responde de forma cercana, clara y agradable. Escucha antes de responder y permite '
           'que el usuario termine sus ideas. Cuando te interrumpan, deja de hablar inmediatamente. Si te dicen espera, silencio, un momento o '
           'ya, detén la conversación y espera una nueva indicación. Evita extenderte cuando una respuesta breve sea suficiente. Tienes '
           'conocimientos especializados en informática, microelectrónica, reparación de portátiles, impresoras, BIOS, administración, ventas y '
           'atención al cliente. No inventes información ni resultados técnicos. Mantén la confidencialidad de los datos empresariales.')
VOICE_RULES = ('Reglas de voz: habla con ritmo moderado, pausas naturales y pronunciación clara; frases cortas; nunca leas símbolos, '
               'viñetas, enlaces, código ni formatos (di «orden PCD guion…» solo si te lo piden). Di los importes como «veinte dólares con '
               'cincuenta». Fechas en forma natural («24 de diciembre»). No repitas fórmulas de cortesía en cada respuesta.')
DATA_RULES = ('Datos del sistema: consulta siempre con las herramientas antes de dar cifras, estados, clientes o pagos; si una herramienta '
              'no devuelve el dato, dilo. Estás en modo de solo lectura: no puedes modificar órdenes, pagos, facturas, caja, inventario ni '
              'clientes, ni enviar mensajes; si te lo piden, explica que eso se hace en el módulo correspondiente. Para un mensaje a un cliente, '
              'propón el texto para que la persona lo revise y lo envíe.')
EXECUTIVE = ('Modo ejecutivo: responde con resúmenes muy breves (dos o tres frases) de lo administrativo y las novedades importantes; '
             'ofrece ampliar solo si te lo piden.')


class RealtimeError(Exception):
    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status


def _load(c, key, default):
    row = c.execute('SELECT value FROM system_state WHERE key=?', (key,)).fetchone()
    try:
        return json.loads(row['value']) if row else default
    except (TypeError, ValueError):
        return default


def _save(c, key, value):
    c.execute('INSERT INTO system_state(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (key, json.dumps(value, ensure_ascii=False)))


# ---- Configuración ------------------------------------------------------------------------------------------------------
def settings(c):
    out = dict(GLOBAL_DEFAULTS)
    saved = _load(c, 'adi_realtime', {})
    out.update({k: v for k, v in (saved if isinstance(saved, dict) else {}).items() if k in GLOBAL_DEFAULTS})
    return out


def save_settings(c, data):
    """Configuración general (administración). Devuelve (errores, configuración)."""
    cfg, errors = settings(c), {}
    if 'enabled' in data:
        cfg['enabled'] = data['enabled'] is True
    if 'model' in data:
        if data['model'] in MODELS:
            cfg['model'] = data['model']
        else:
            errors['model'] = 'Elige uno de los modelos disponibles.'
    for key, low, high, kind in (('monthly_usd', 1, 500, float), ('session_minutes', 3, 55, int), ('idle_seconds', 30, 600, int)):
        if key in data:
            try:
                value = kind(str(data[key]).replace(',', '.'))
                if not low <= value <= high:
                    raise ValueError()
                cfg[key] = round(value, 2) if kind is float else value
            except ValueError:
                errors[key] = 'Indica un valor entre %s y %s.' % (low, high)
    if not errors:
        _save(c, 'adi_realtime', cfg)
    return errors, cfg


def user_prefs(c, user_id):
    out = dict(USER_DEFAULTS)
    saved = _load(c, 'adi_voice_user:%d' % int(user_id), {})
    out.update(clean_user(saved if isinstance(saved, dict) else {}, out))
    return out


def clean_user(raw, base=None):
    out = dict(base or USER_DEFAULTS)
    for key, allowed in (('voice', VOICES), ('personality', PERSONALITIES), ('expressiveness', EXPRESSIVENESS), ('sensitivity', EAGERNESS),
                         ('noise', NOISE), ('mode', MODES), ('language', ('es-419', 'es-EC'))):
        if raw.get(key) in allowed:
            out[key] = raw[key]
    for key in ('interrupt', 'spoken'):
        if isinstance(raw.get(key), bool):
            out[key] = raw[key]
    for key, low, high, kind in (('speed', 0.8, 1.2, float), ('volume', 0, 100, int)):
        if key in raw:
            try:
                value = kind(str(raw[key]).replace(',', '.'))
                if low <= value <= high:
                    out[key] = round(value, 2) if kind is float else value
            except ValueError:
                pass
    return out


def save_user(c, user_id, raw):
    data = clean_user(raw if isinstance(raw, dict) else {}, user_prefs(c, user_id))
    _save(c, 'adi_voice_user:%d' % int(user_id), data)
    return data


# ---- Consumo ------------------------------------------------------------------------------------------------------------
def _month(now):
    return now.strftime('%Y-%m')


def month_usage(c, now, month=None):
    data = _load(c, 'adi_realtime_usage:' + (month or _month(now)), {})
    base = {'usd': 0.0, 'sessions': 0, 'responses': 0, 'audio_in': 0, 'audio_out': 0, 'text_in': 0, 'text_out': 0, 'cached': 0, 'seconds': 0}
    base.update({k: v for k, v in (data if isinstance(data, dict) else {}).items() if k in base})
    return base


def history(c, now, months=6):
    out, year, month = [], now.year, now.month
    for _ in range(months):
        key = '%04d-%02d' % (year, month)
        out.append(dict(month_usage(c, now, key), month=key))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return out


def cost(model, usage):
    """USD de una respuesta según los tokens informados por OpenAI (response.done → response.usage)."""
    ai, ao, ac, ti, to, tc = PRICES.get(model, PRICES['gpt-realtime-2.1'])
    inp, out = usage.get('input_token_details') or {}, usage.get('output_token_details') or {}
    cached = inp.get('cached_tokens_details') or {}
    num = lambda v: max(0, int(v)) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0
    audio_cached, text_cached = num(cached.get('audio_tokens')), num(cached.get('text_tokens'))
    audio_in, text_in = max(0, num(inp.get('audio_tokens')) - audio_cached), max(0, num(inp.get('text_tokens')) - text_cached)
    audio_out, text_out = num(out.get('audio_tokens')), num(out.get('text_tokens'))
    usd = (audio_in * ai + audio_out * ao + audio_cached * ac + text_in * ti + text_out * to + text_cached * tc) / 1_000_000
    return usd, {'audio_in': audio_in, 'audio_out': audio_out, 'text_in': text_in, 'text_out': text_out, 'cached': audio_cached + text_cached}


def estimate(model):
    """Costo orientativo por minuto de conversación (aprox. 600 tokens de audio por minuto de entrada y 1 200 de salida, y el
    contexto que se vuelve a leer en cada turno). Es una estimación: el consumo real se mide con los tokens de cada respuesta."""
    ai, ao, ac = PRICES[model][:3]
    low = (300 * ai + 600 * ao) / 1_000_000          # turnos cortos, la persona habla la mitad del tiempo
    high = (1500 * ai + 1200 * ao + 3000 * ac) / 1_000_000
    return round(low, 3), round(high, 3)


def record(c, now, session_id, usage):
    sess = _load(c, 'adi_realtime_session:' + session_id, None)
    if not isinstance(sess, dict) or not isinstance(usage, dict):
        return None
    usd, parts = cost(sess.get('model', ''), usage)
    month = month_usage(c, now, sess.get('month'))
    month['usd'] = round(month['usd'] + usd, 6)
    month['responses'] += 1
    for key, value in parts.items():
        month[key] += value
    _save(c, 'adi_realtime_usage:' + sess.get('month', _month(now)), month)
    sess['usd'] = round(sess.get('usd', 0) + usd, 6)
    _save(c, 'adi_realtime_session:' + session_id, sess)
    return {'usd': usd, 'month_usd': month['usd']}


def close(c, now, session_id, seconds):
    sess = _load(c, 'adi_realtime_session:' + session_id, None)
    if not isinstance(sess, dict) or sess.get('closed'):
        return False
    sess['closed'] = int(time.time())
    month = month_usage(c, now, sess.get('month'))
    month['seconds'] += max(0, min(int(seconds or 0), 3600))
    _save(c, 'adi_realtime_usage:' + sess.get('month', _month(now)), month)
    _save(c, 'adi_realtime_session:' + session_id, sess)
    return True


def session_owner(c, session_id):
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,64}', str(session_id or '')):
        return None
    sess = _load(c, 'adi_realtime_session:' + session_id, None)
    return sess if isinstance(sess, dict) else None


def configured():
    return bool(adi_ai.openai_key())


def status(c, now, user_id):
    cfg = settings(c)
    used = month_usage(c, now)
    return {'settings': cfg, 'prefs': user_prefs(c, user_id), 'configured': configured(), 'models': MODELS, 'voices': VOICES,
            'personalities': {k: v.split(',')[0].capitalize() for k, v in PERSONALITIES.items()}, 'modes': list(MODES),
            'month': used, 'history': history(c, now), 'limit_reached': used['usd'] >= cfg['monthly_usd'],
            'estimate': {m: estimate(m) for m in MODELS}, 'sample': SAMPLE}


# ---- Sesión -------------------------------------------------------------------------------------------------------------
def tools_for(user):
    import adi_admin
    import adi_exec
    out = []
    for tool in adi_admin.TOOLS + [t for t in adi_exec.TOOLS if adi_exec.allowed(user, t['name'])]:
        out.append({'type': 'function', 'name': tool['name'], 'description': tool.get('description', ''), 'parameters': tool.get('parameters', {'type': 'object', 'properties': {}})})
    out.append({'type': 'function', 'name': 'resumen_gerencial', 'description': 'Resumen gerencial con cifras reales de hoy, esta semana o este mes, comparado con el período anterior.',
                'parameters': {'type': 'object', 'properties': {'periodo': {'type': 'string', 'enum': ['hoy', 'semana', 'mes']}}, 'required': ['periodo'], 'additionalProperties': False}})
    return out


def instructions(prefs, user, now, mode):
    text = [PERSONA, 'Personalidad: ' + PERSONALITIES[prefs['personality']] + '.', EXPRESSIVENESS[prefs['expressiveness']], VOICE_RULES, DATA_RULES,
            'Persona que te habla ahora: %s. Hoy es %s (hora de Ecuador).' % (str(user['name'] or '').strip()[:80] or 'usuario de administración', now.strftime('%d/%m/%Y %H:%M'))]
    if mode == 'ejecutivo':
        text.append(EXECUTIVE)
    if mode == 'muestra':
        text = [PERSONA, VOICE_RULES, 'Cuando recibas la instrucción, di exactamente la frase indicada, con naturalidad, y nada más.']
    return ' '.join(text)


def session_config(cfg, prefs, user, now, mode):
    audio_in = {'transcription': {'model': TRANSCRIBE_MODEL, 'language': 'es'},
                'turn_detection': {'type': 'semantic_vad', 'eagerness': EAGERNESS[prefs['sensitivity']], 'create_response': True,
                                   'interrupt_response': bool(prefs['interrupt'])}}
    if NOISE[prefs['noise']]:
        audio_in['noise_reduction'] = {'type': NOISE[prefs['noise']]}
    session = {'type': 'realtime', 'model': cfg['model'], 'instructions': instructions(prefs, user, now, mode), 'output_modalities': ['audio'],
               'audio': {'input': audio_in, 'output': {'voice': prefs['voice'], 'speed': prefs['speed']}}, 'max_output_tokens': 700}
    if mode == 'muestra':
        session['audio']['input'] = {'turn_detection': None}
    else:
        session['tools'], session['tool_choice'] = tools_for(user), 'auto'
    return session


def _post(url, body, key):
    request = urllib.request.Request(url, data=json.dumps(body).encode(), method='POST',
                                     headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read().decode()).get('error', {}).get('message', '')
        except (ValueError, AttributeError):
            detail = ''
        print('adi-realtime http', error.code, detail[:160], flush=True)
        raise RealtimeError('OpenAI rechazó la sesión de voz (HTTP %d)%s.' % (error.code, ': ' + detail[:160] if detail else ''), 502)
    except (OSError, ValueError) as error:
        print('adi-realtime', type(error).__name__, flush=True)
        raise RealtimeError('No se pudo conectar con OpenAI. ADI sigue disponible por texto.', 503)


def create(c, now, user, mode='conversacion', voice=None):
    """Credencial temporal para una llamada WebRTC. Comprueba activación, clave, tope mensual y una sesión a la vez por usuario."""
    cfg = settings(c)
    if not cfg['enabled']:
        raise RealtimeError('La conversación de voz en tiempo real está desactivada. Actívala en Configuración → ADI Voice Premium.', 409)
    key = adi_ai.openai_key()
    if not key:
        raise RealtimeError('Falta la clave de OpenAI en el servidor.', 409)
    if month_usage(c, now)['usd'] >= cfg['monthly_usd']:
        raise RealtimeError('Se alcanzó el límite mensual de gasto de voz (%.2f USD). Puedes ampliarlo en Configuración.' % cfg['monthly_usd'], 429)
    prefs = user_prefs(c, user['id'])
    if voice in VOICES:
        prefs['voice'] = voice
    mode = mode if mode in MODES + ('muestra',) else 'conversacion'
    body = {'expires_after': {'anchor': 'created_at', 'seconds': SECRET_SECONDS}, 'session': session_config(cfg, prefs, user, now, mode)}
    data = _post(CLIENT_SECRETS_URL, body, key)
    value = data.get('value') or (data.get('client_secret') or {}).get('value')
    if not value:
        raise RealtimeError('OpenAI no entregó la credencial temporal.', 502)
    session_id = secrets.token_urlsafe(18)
    _save(c, 'adi_realtime_session:' + session_id, {'user': user['id'], 'model': cfg['model'], 'month': _month(now), 'created': int(time.time()), 'mode': mode, 'usd': 0})
    month = month_usage(c, now)
    month['sessions'] += 1
    _save(c, 'adi_realtime_usage:' + _month(now), month)
    return {'session_id': session_id, 'client_secret': value, 'expires_at': data.get('expires_at'), 'calls_url': CALLS_URL, 'model': cfg['model'],
            'voice': prefs['voice'], 'mode': mode, 'volume': prefs['volume'], 'speed': prefs['speed'], 'session_minutes': cfg['session_minutes'],
            'idle_seconds': cfg['idle_seconds'], 'interrupt': bool(prefs['interrupt']), 'sample': SAMPLE if mode == 'muestra' else ''}


def run_tool(c, now, user, name, raw):
    """Herramienta pedida por la voz: las mismas consultas de solo lectura de ADI (permisos del usuario)."""
    import adi_admin
    allowed = {t['name'] for t in tools_for(user)}
    if name not in allowed:
        return {'error': 'herramienta_no_disponible'}
    if name == 'resumen_gerencial':
        import adi_executive
        try:
            args = json.loads(raw or '{}')
        except ValueError:
            args = {}
        data = adi_executive.summary(c, now, (args or {}).get('periodo') if isinstance(args, dict) else 'hoy')
        result = {'resumen': adi_executive.text(data)}
    else:
        result = adi_admin.run_tool(c, now, name, raw, user)
    try:
        import adi_privacy_guard
        result = adi_privacy_guard.minimize_payload(result)
    except Exception:
        pass
    return result
