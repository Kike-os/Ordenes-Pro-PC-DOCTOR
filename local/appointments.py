from reception import valid_ecuador_phone
"""Reglas transaccionales de reservas, disponibilidad y atención asistida."""
from datetime import date,datetime,time,timedelta
from zoneinfo import ZoneInfo
import hashlib,json,secrets,re,uuid
import reception
TZ=ZoneInfo('America/Guayaquil')
STATUSES={'solicitada':'Pendiente de confirmación','confirmada':'Confirmada','reprogramada':'Reprogramada','cancelada':'Cancelada','presente':'En atención','completada':'Completada','no_asistio':'No asistió'}
# Las reservas en línea verifican la disponibilidad en el servidor. «auto» las deja confirmadas al instante (comportamiento
# original); «manual» las deja pendientes hasta que el taller las confirme. Se guarda en system_state.
def confirmation_mode(c):
 row=c.execute("SELECT value FROM system_state WHERE key='appointments_confirmation'").fetchone()
 return 'manual' if row and row['value']=='manual' else 'auto'

def now():return datetime.now(TZ)
def stamp(value):return value.astimezone(TZ).isoformat(timespec='seconds')
def token_hash(value):return hashlib.sha256(value.encode()).hexdigest()
CATEGORY_ORDER=('Diagnóstico y reparación','Mantenimiento','BIOS','Software, sistemas y licencias','Redes y asistencia remota','Otros servicios')
def services(c):
 rows=[dict(r) for r in c.execute('SELECT code,label,duration_minutes,category,keywords FROM appointment_services WHERE active=1 ORDER BY label')]
 return sorted(rows,key=lambda row:CATEGORY_ORDER.index(row['category']) if row['category'] in CATEGORY_ORDER else len(CATEGORY_ORDER))
# Varios servicios en una cita: hasta MAX_SERVICES, sin repetir; la duración es la suma. El retiro de equipos se agenda solo.
MAX_SERVICES=5
MAX_TOTAL_MINUTES=480
LICENSE='licencia'
LICENSE_CATEGORIES={'windows':'Windows 10 y Windows 11','office':'Microsoft Office','m365':'Microsoft 365','antivirus':'Antivirus Kaspersky, ESET NOD32, McAfee, Norton y otros','otras':'Otras licencias de software'}
def selected(c,raw):
 """Servicios activos elegidos («a,b» o lista), en el orden indicado, y su duración total. ValueError con un mensaje claro si no son válidos."""
 codes=[str(x).strip() for x in (raw if isinstance(raw,list) else str(raw or '').split(',')) if str(x).strip()]
 if not codes:raise ValueError('Selecciona un servicio.')
 if len(set(codes))!=len(codes):raise ValueError('Cada servicio se elige una sola vez.')
 if len(codes)>MAX_SERVICES:raise ValueError('Elige hasta %d servicios por cita.'%MAX_SERVICES)
 rows=[c.execute('SELECT * FROM appointment_services WHERE code=? AND active=1',(code,)).fetchone() for code in codes]
 if not all(rows):raise ValueError('Selecciona un servicio disponible.')
 if len(codes)>1 and PICKUP in codes:raise ValueError('El retiro de equipos se agenda por separado, sin otros servicios.')
 total=sum(row['duration_minutes'] for row in rows)
 if total>MAX_TOTAL_MINUTES:raise ValueError('La duración total de los servicios supera la jornada: divídelos en varias citas.')
 return rows,total
def ensure_staff_hours(c,technician_id):
 for weekday in range(7):
  end='13:00' if weekday==5 else '17:00';enabled=0 if weekday==6 else 1
  c.execute('INSERT OR IGNORE INTO appointment_staff_hours(technician_id,weekday,start_time,end_time,enabled) VALUES (?,?,?,?,?)',(technician_id,weekday,'09:00',end,enabled))
def buffer_minutes(c):
 """Margen entre citas del mismo técnico (preparación y cierre de la atención). Por defecto 15 minutos; configurable de 0 a 60."""
 row=c.execute("SELECT value FROM system_state WHERE key='appointments_buffer'").fetchone()
 try:return max(0,min(60,int(row['value']))) if row else 15
 except (ValueError,TypeError):return 15
def clock12(value):
 hour,minute=(int(part) for part in value.split(':'));return '%d:%02d %s'%(hour%12 or 12,minute,'a. m.' if hour<12 else 'p. m.')
def pulse(c):
 """Huella del estado de la agenda: cambia con cualquier cita creada, confirmada, reprogramada, cancelada o eliminada, y con la configuración. No contiene datos personales."""
 row=c.execute("SELECT COUNT(*) total,COALESCE(MAX(updated_at),'') last,COALESCE(SUM(generation),0) moves,COUNT(deleted_at) gone FROM appointments").fetchone()
 events=c.execute('SELECT COALESCE(MAX(id),0) FROM appointment_events').fetchone()[0]
 extra=c.execute("SELECT COALESCE(group_concat(value,'|'),'') FROM system_state WHERE key IN ('appointments_buffer','appointments_confirmation','appointments_config_stamp')").fetchone()[0]
 import hashlib
 return hashlib.sha256(('%s|%s|%s|%s|%s|%s'%(row['total'],row['last'],row['moves'],row['gone'],events,extra)).encode()).hexdigest()[:16]
def settings(c):
 import no_show
 return dict(_settings(c),no_show=no_show.settings(c))
def _settings(c):return {'buffer':buffer_minutes(c),'confirmation':confirmation_mode(c),'hours':[dict(r) for r in c.execute('SELECT * FROM appointment_hours ORDER BY weekday')],'staff_hours':[dict(r) for r in c.execute('SELECT h.*,u.name technician FROM appointment_staff_hours h JOIN users u ON u.id=h.technician_id ORDER BY u.name,h.weekday')],'holidays':[dict(r) for r in c.execute('SELECT * FROM appointment_holidays WHERE hidden=0 ORDER BY day')],'services':[dict(r) for r in c.execute('SELECT code,label,duration_minutes,active FROM appointment_services ORDER BY label')]}
DAY_NAMES=('lunes','martes','miércoles','jueves','viernes','sábado','domingo')
def update_settings(c,data):
 try:
  for item in data.get('hours',[]):
   weekday=int(item['weekday']);start=time.fromisoformat(str(item['start_time']));end=time.fromisoformat(str(item['end_time']));enabled=1 if item.get('enabled') else 0
   if weekday not in range(7):return 400,{'error':'Revisa los días y horarios de atención.'}
   if start>=end:return 400,{'error':'Horario de atención del '+DAY_NAMES[weekday]+': la hora de cierre debe ser posterior a la de inicio.','field':'hours-'+str(weekday)}
   c.execute('UPDATE appointment_hours SET start_time=?,end_time=?,enabled=? WHERE weekday=?',(start.strftime('%H:%M'),end.strftime('%H:%M'),enabled,weekday))
  for item in data.get('staff_hours',[]):
   technician=int(item['technician_id']);weekday=int(item['weekday']);start=time.fromisoformat(str(item['start_time']));end=time.fromisoformat(str(item['end_time']));enabled=1 if item.get('enabled') else 0
   person=c.execute("SELECT name FROM users WHERE id=? AND active=1 AND role IN ('administrador','tecnico')",(technician,)).fetchone()
   if weekday not in range(7) or not person:return 400,{'error':'Horario de técnico inválido.'}
   if start>=end:return 400,{'error':'Horario de '+person['name']+' del '+DAY_NAMES[weekday]+': la hora de cierre debe ser posterior a la de inicio.','field':'staff-'+str(technician)+'-'+str(weekday)}
   c.execute('INSERT INTO appointment_staff_hours(technician_id,weekday,start_time,end_time,enabled) VALUES (?,?,?,?,?) ON CONFLICT(technician_id,weekday) DO UPDATE SET start_time=excluded.start_time,end_time=excluded.end_time,enabled=excluded.enabled',(technician,weekday,start.strftime('%H:%M'),end.strftime('%H:%M'),enabled))
  for item in data.get('services',[]):
   code=str(item.get('code',''));duration=int(item.get('duration_minutes',0));active=1 if item.get('active') else 0
   if not c.execute('SELECT 1 FROM appointment_services WHERE code=?',(code,)).fetchone() or duration not in range(15,241,15):return 400,{'error':'Duración de servicio inválida; usa intervalos de 15 minutos.'}
   c.execute('UPDATE appointment_services SET duration_minutes=?,active=? WHERE code=?',(duration,active,code))
  if str(data.get('buffer','')).strip()!='':
   margin=int(str(data['buffer']))
   if margin not in range(0,61,5):return 400,{'error':'El margen entre citas admite de 0 a 60 minutos, en pasos de 5.'}
   c.execute("INSERT INTO system_state(key,value) VALUES ('appointments_buffer',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(str(margin),))
  c.execute("INSERT INTO system_state(key,value) VALUES ('appointments_config_stamp',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(stamp(now()),))
  if data.get('confirmation') in ('auto','manual'):
   c.execute("INSERT INTO system_state(key,value) VALUES ('appointments_confirmation',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(data['confirmation'],))
  # Servicios administrables: renombrar los existentes y añadir nuevos (código interno generado).
  for item in data.get('services',[]):
   label=str(item.get('label','')).strip()
   if label and 3<=len(label)<=80:c.execute('UPDATE appointment_services SET label=? WHERE code=?',(label,str(item.get('code',''))))
  created=data.get('new_service')
  if created:
   label=str(created.get('label','')).strip();duration=int(created.get('duration_minutes',0))
   if not 3<=len(label)<=80 or duration not in range(15,241,15):return 400,{'error':'El servicio necesita un nombre de 3 a 80 caracteres y una duración en intervalos de 15 minutos.'}
   if c.execute('SELECT 1 FROM appointment_services WHERE lower(label)=lower(?)',(label,)).fetchone():return 400,{'error':'Ya existe un servicio con ese nombre.'}
   c.execute('INSERT INTO appointment_services(code,label,duration_minutes,active) VALUES (?,?,?,1)',('svc_'+secrets.token_hex(4),label,duration))
  holiday=data.get('holiday')
  if holiday:
   day=date.fromisoformat(str(holiday.get('day','')));label=str(holiday.get('label','')).strip()[:100]
   if not label:return 400,{'error':'Escribe el motivo del día no laborable.'}
   c.execute("INSERT INTO appointment_holidays(day,label) VALUES (?,?) ON CONFLICT(day) DO UPDATE SET label=excluded.label,mode='cerrado',hidden=0",(day.isoformat(),label))
  if data.get('remove_holiday'):
   c.execute('DELETE FROM appointment_holidays WHERE day=?',(str(data['remove_holiday']),))
  # Eliminar un servicio solo si nunca se usó: las citas y sus partidas lo referencian y su historial no se pierde.
  removed=str(data.get('remove_service') or '')
  if removed:
   if not c.execute('SELECT 1 FROM appointment_services WHERE code=?',(removed,)).fetchone():return 404,{'error':'Servicio no disponible.'}
   used=c.execute('SELECT (SELECT COUNT(*) FROM appointments WHERE service_code=?)+(SELECT COUNT(*) FROM appointment_service_items WHERE service_code=?)',(removed,removed)).fetchone()[0]
   if used:return 409,{'error':'Este servicio tiene citas registradas y no se puede eliminar sin perder su historial. Desactívalo para que no se ofrezca en la agenda.'}
   c.execute('DELETE FROM appointment_services WHERE code=?',(removed,))
  # La agenda en línea necesita al menos un servicio que ofrecer.
  if not c.execute('SELECT 1 FROM appointment_services WHERE active=1').fetchone():return 400,{'error':'Debe quedar al menos un servicio activo para la agenda en línea.'}
 except (ValueError,TypeError,KeyError):return 400,{'error':'La configuración de la agenda contiene datos inválidos.'}
 return 200,{'ok':True,'settings':settings(c)}
def parse_start(raw):
 try:
  value=datetime.fromisoformat(str(raw))
  if value.tzinfo is None:value=value.replace(tzinfo=TZ)
  value=value.astimezone(TZ)
  if value.second or value.microsecond or value.minute%15:raise ValueError()
  if value<=now()+timedelta(minutes=10) or value>now()+timedelta(days=90):raise ValueError()
  return value
 except (ValueError,TypeError):raise ValueError('Selecciona una fecha y una hora disponibles de la lista.')
def day_hours(c,day):
 """Horario de citas de una fecha: (inicio, fin) o None si no se atiende. Tiene en cuenta el horario del día de la semana y, si es feriado,
 su modo de atención (normal, horario especial o cerrado)."""
 import holidays
 return holidays.hours(c,day,c.execute('SELECT * FROM appointment_hours WHERE weekday=?',(day.weekday(),)).fetchone())
def slot_open(c,start,duration):
 if start.tzinfo is None:start=start.replace(tzinfo=TZ)
 local=start.astimezone(TZ);day=local.date()
 span=day_hours(c,day)
 if not span:return False
 begin,end=span;clock=local.timetz().replace(tzinfo=None)
 if clock<begin or (datetime.combine(day,clock)+timedelta(minutes=duration)).time()>end or ((clock.hour*60+clock.minute)-(begin.hour*60+begin.minute))%15:return False
 return True
def technicians(c,start,duration,exclude=None):
 margin=buffer_minutes(c);start_s=stamp(start);end_s=stamp(start+timedelta(minutes=duration+margin))
 staff=[dict(r) for r in c.execute("SELECT id,name FROM users WHERE active=1 AND role IN ('administrador','tecnico') ORDER BY id")]
 if not staff:return [None] if slot_open(c,start,duration) else []
 available=[]
 for person in staff:
  staff_hours=c.execute('SELECT * FROM appointment_staff_hours WHERE technician_id=? AND weekday=?',(person['id'],start.astimezone(TZ).weekday())).fetchone()
  if staff_hours:
   staff_time=start.astimezone(TZ).timetz().replace(tzinfo=None)
   if not staff_hours['enabled'] or staff_time<time.fromisoformat(staff_hours['start_time']) or (datetime.combine(start.astimezone(TZ).date(),staff_time)+timedelta(minutes=duration)).time()>time.fromisoformat(staff_hours['end_time']):continue
  args=[person['id'],end_s,margin,start_s]
  ignore=' AND id!=?' if exclude else ''
  if exclude:args.append(exclude)
  # Estados que bloquean la franja: solicitada, confirmada y reprogramada. Cancelada, completada y «no asistió» la liberan.
  clash=c.execute("SELECT 1 FROM appointments WHERE deleted_at IS NULL AND technician_id=? AND status NOT IN ('cancelada','completada','no_asistio') AND datetime(starts_at)<datetime(?) AND datetime(starts_at,'+'||(duration_minutes+?)||' minutes')>datetime(?)"+ignore,args).fetchone()
  if not clash and slot_open(c,start,duration):available.append(person['id'])
 return available
class _ReadCache:
 """Lecturas repetidas dentro de un mismo cálculo de disponibilidad: la misma consulta con los mismos parámetros se ejecuta una sola
 vez (antes, unas 460 por día, casi todas idénticas). Solo se usa para lecturas durante el cálculo, cuando los datos no cambian; las
 comprobaciones de choque de cada horario siguen consultándose una a una."""
 def __init__(self,c):self._c=c;self._rows={}
 def execute(self,sql,params=()):
  key=(sql,tuple(params))
  if key not in self._rows:self._rows[key]=self._c.execute(sql,params).fetchall()
  return _CachedRows(self._rows[key])
 def __getattr__(self,name):return getattr(self._c,name)
class _CachedRows:
 def __init__(self,rows):self._rows=rows
 def fetchone(self):return self._rows[0] if self._rows else None
 def fetchall(self):return list(self._rows)
 def __iter__(self):return iter(self._rows)
def available_slots(c,day_text,service_code,staff=False):
 # La reserva pública empieza mañana; el personal también puede registrar citas para hoy en los horarios que aún no pasan.
 try:day=date.fromisoformat(day_text)
 except (ValueError,TypeError):raise ValueError('Fecha no válida.')
 first=now().date() if staff else now().date()+timedelta(days=1)
 if day.isoformat()!=day_text or not first<=day<=now().date()+timedelta(days=90):raise ValueError('Elige una fecha entre hoy y los próximos 90 días.' if staff else 'Elige una fecha entre mañana y los próximos 90 días.')
 cache=_ReadCache(c)
 _,minutes=selected(cache,service_code)
 span=day_hours(cache,day)
 if not span:return []
 cursor=datetime.combine(day,span[0],TZ);finish=datetime.combine(day,span[1],TZ);out=[]
 while cursor+timedelta(minutes=minutes)<=finish:
  free=technicians(cache,cursor,minutes) if cursor>now()+timedelta(minutes=10) else []
  if free:out.append({'time':cursor.strftime('%H:%M'),'technician_id':free[0]})
  cursor+=timedelta(minutes=15)
 return out
def busy_slots(c,day_text,service_code,staff=False):
 """Agenda 8.0: horas del horario de atención que ya no tienen técnico libre para la duración pedida. Solo la hora: nunca quién
 ni por qué. Las horas que ya pasaron no se listan. Usa las mismas reglas que available_slots (feriados, horarios especiales)."""
 try:day=date.fromisoformat(day_text)
 except (ValueError,TypeError):return []
 cache=_ReadCache(c)
 try:_,minutes=selected(cache,service_code)
 except ValueError:return []
 span=day_hours(cache,day)
 if not span:return []
 cursor=datetime.combine(day,span[0],TZ);finish=datetime.combine(day,span[1],TZ);out=[]
 while cursor+timedelta(minutes=minutes)<=finish:
  if cursor>now()+timedelta(minutes=10) and not technicians(cache,cursor,minutes):out.append(cursor.strftime('%H:%M'))
  cursor+=timedelta(minutes=15)
 return out
def alternatives(c,day_text,service_code,after='',staff=False,limit=3):
 """Próximas horas realmente libres: primero el mismo día a partir de la hora pedida y luego los días siguientes (hasta una semana)."""
 out=[]
 try:day=date.fromisoformat(day_text)
 except (ValueError,TypeError):return out
 for offset in range(0,8):
  current=day+timedelta(days=offset)
  try:slots=available_slots(c,current.isoformat(),service_code,staff)
  except ValueError:continue
  for slot in slots:
   if offset==0 and after and slot['time']<=after:continue
   out.append({'date':current.isoformat(),'time':slot['time'],'label':('' if offset==0 else current.strftime('%d/%m')+' ')+clock12(slot['time'])})
   if len(out)>=limit:return out
 return out
def conflict(c,fields,staff=False):
 """Respuesta cuando la hora pedida no está libre: mensaje claro y alternativas actualizadas."""
 options=alternatives(c,fields.get('date',''),fields.get('service',''),fields.get('time',''),staff)
 text='El horario seleccionado ya no está disponible.'+(' Puede agendar su cita a las '+options[0]['label']+' o seleccionar otro horario.' if options and options[0]['date']==fields.get('date') else ' Puede agendar su cita el '+options[0]['label']+' o seleccionar otro horario.' if options else ' Ese día no quedan espacios: elija otra fecha.')
 return {'error':text,'fields':{'time':text},'alternatives':options}
PICKUP='retiro'
PICKUP_READY=('listo','espera_entrega')
def phone_key(value):
 """Teléfono reducido a sus dígitos significativos para comparar: 0991234567 y +593 99 123 4567 son el mismo número (también en otros países)."""
 import phones
 digits=re.sub(r'\D','',str(value or ''))
 found=phones.parse(value)
 if found:return __import__('phonenumbers').national_significant_number(found)
 return digits[3:] if digits.startswith('593') and len(digits)>=11 else digits.lstrip('0')
def valid_phone(value):
 """Número de contacto válido de cualquier país (Ecuador por defecto), con las reglas de cada país (1.5.251: phones)."""
 return __import__('phones').valid(value)
def pickup_order(c,fields,client=None):
 """Orden indicada para un retiro. Devuelve (orden, error). El mensaje es el mismo si la orden no existe o si es de otra persona:
 nunca se revela información de otro cliente. Agendar el retiro no entrega el equipo: la entrega se registra aparte en la orden."""
 code=re.sub(r'\s+','',fields.get('order_code','')).upper()
 if not code:return None,None
 unknown='No encontramos una orden con ese número asociada a tus datos. Verifícalo o deja el campo vacío.'
 if not re.fullmatch(r'[A-Z0-9-]{4,40}',code):return None,unknown
 row=c.execute("SELECT o.id,o.code,o.status,cl.id client_id,cl.identification,cl.phone FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE upper(o.code)=?",(reception.current_order_code(c,code).upper(),)).fetchone()
 if not row:return None,unknown
 same=(client is not None and client['id']==row['client_id']) or (fields['identification'] and row['identification'] and reception.same_identity(fields['identification'],row['identification'])) or (not row['identification'] and phone_key(fields['phone']) and phone_key(fields['phone'])==phone_key(row['phone']))
 if not same:return None,unknown
 if row['status']=='entregado':return None,'Esta orden ya figura como entregada. Si necesitas ayuda, contáctanos por WhatsApp.'
 if row['status'] not in PICKUP_READY:return None,'Tu equipo todavía no está listo para el retiro. Te avisaremos en cuanto puedas pasar a retirarlo; por ahora no es posible agendar el retiro de esta orden.'
 return dict(row),None
def validate_booking(data,c,public=False,client=None):
 fields={k:str(data.get(k,'')).strip() for k in ['name','identification','document_type','phone','email','device_type','brand','model','service','description','date','time','notes','order_code','license_category','license_notes']};errors={}
 if isinstance(data.get('service'),list):fields['service']=','.join(str(x).strip() for x in data['service'])
 chosen=[];fields['duration']=0
 try:chosen,fields['duration']=selected(c,fields['service'])
 except ValueError as error:errors['service']=str(error)
 fields['services']=[dict(row) for row in chosen]
 pickup=fields['service']==PICKUP
 if len(fields['name'])<2 or len(fields['name'])>150 or (public and len([part for part in fields['name'].split() if len(part)>=2])<2):errors['name']='Ingresa tu nombre y apellidos.' if public else 'Indica el nombre completo (2 a 150 caracteres).'
 if not valid_phone(fields['phone']):errors['phone']=__import__('phones').error(fields['phone']) or 'Ingresa un número de contacto válido.'
 else:fields['phone']=__import__('phones').normalize(fields['phone'])[0]  # 1.5.251: guardado en E.164
 # Identificación: tipo (cédula o RUC) y número. En la reserva pública es obligatoria; identifica al cliente sin depender del nombre.
 # Si no llega el tipo (citas del personal o clientes antiguos) se deduce de la longitud; nunca se guarda un tipo que no corresponda al número.
 passport=fields['document_type']=='pasaporte'
 if passport:fields['identification']=re.sub(r'\s+','',fields['identification']).upper()
 kind='pasaporte' if passport else fields['document_type'] if fields['document_type'] in ('cedula','ruc') else {10:'cedula',13:'ruc'}.get(len(fields['identification']),'')
 if public and fields['document_type'] not in ('cedula','ruc','pasaporte'):errors['document_type']='Selecciona el tipo de identificación.'
 if not fields['identification']:
  if public:errors['identification']='Ingresa tu número de identificación para continuar.'
 elif passport:
  # Pasaporte (personas sin cédula ecuatoriana): no tiene dígito verificador; se comprueba solo su forma.
  if not re.fullmatch(r'[A-Z0-9-]{5,20}',fields['identification']) or not re.search(r'[0-9]',fields['identification']):errors['identification']='Ingresa un número de pasaporte válido: de 5 a 20 letras y números, sin espacios.'
 elif not fields['identification'].isdigit() or (kind=='cedula' and len(fields['identification'])!=10) or (kind=='ruc' and len(fields['identification'])!=13) or not kind:
  errors['identification']='El RUC debe contener exactamente 13 dígitos.' if (fields['document_type']=='ruc' or (not fields['document_type'] and len(fields['identification'])>10)) else 'La cédula debe contener exactamente 10 dígitos.'
 elif reception.document_error(fields['identification'],kind) and not (c is not None and c.execute('SELECT 1 FROM clients WHERE identification=?',(fields['identification'],)).fetchone()):
  # 1.5.286: un documento ya registrado en una ficha no se vuelve a rechazar (por ejemplo, un RUC emitido por el SRI que no cumple la
  # regla de la cédula): el cliente agenda con el mismo documento con el que fue registrado. Uno nuevo sí debe ser válido.
  errors['identification']=reception.document_error(fields['identification'],kind)
 fields['document_type']=kind if fields['identification'] and 'identification' not in errors else ''
 if pickup and not fields['description']:fields['description']='Retiro de equipo'
 if not pickup:fields['order_code']=''
 if fields['email'] and (len(fields['email'])>254 or '..' in fields['email'] or not __import__('mail_pro').ADDRESS.fullmatch(fields['email'])):errors['email']='Ingresa un correo electrónico válido.'
 if fields['device_type'] not in reception.DEVICE_TYPES:errors['device_type']='Selecciona el tipo de equipo.'
 # Compra de licencia: tipo de licencia obligatorio y observaciones opcionales.
 if any(row['code']==LICENSE for row in chosen):
  if fields['license_category'] not in LICENSE_CATEGORIES:errors['license_category']='Selecciona el tipo de licencia.'
  if len(fields['license_notes'])>500:errors['license_notes']='Las observaciones de la licencia admiten hasta 500 caracteres.'
 else:fields['license_category']=fields['license_notes']=''
 if len(fields['description'])<3 or len(fields['description'])>1000:errors['description']='Describe brevemente la falla (3 a 1000 caracteres).'
 if len(fields['brand'])>100 or len(fields['model'])>100 or len(fields['notes'])>1000:errors['notes']='Revisa la longitud de marca, modelo u observaciones.'
 if data.get('privacy_consent') is not True:errors['privacy_consent']='Confirma el aviso de privacidad para registrar la cita.'
 if data.get('communications_consent') not in (True,False):errors['communications_consent']='Selecciona si autorizas comunicaciones de la cita.'
 try:
  start=parse_start(fields['date']+'T'+fields['time']+':00-05:00')
  if chosen and not slot_open(c,start,fields['duration']):errors['time']='Ese horario no está disponible. Consulta otros espacios.'
 except ValueError as error:errors['time']=str(error);start=None
 fields['pickup']=None
 if pickup and 'identification' not in errors and 'phone' not in errors:
  found,problem=pickup_order(c,fields,client)
  if problem:errors['order_code']=problem
  fields['pickup']=found
 return fields,errors,start
def equivalent_client(c,identification):
 """Cliente registrado con la identificación equivalente (cédula ↔ RUC de persona natural), o None. Si hay varias fichas, la más antigua."""
 base=reception.identity_base(identification)
 if not base:return None
 rows=[r for r in c.execute("SELECT * FROM clients WHERE identification=? OR (length(identification)=13 AND substr(identification,1,10)=?) ORDER BY id",(base,base)) if reception.same_identity(r['identification'],identification)]
 return rows[0] if rows else None
def lookup_client(c,identification,phone,email):
 """Cliente existente para una cita y cómo se encontró: (cliente, 'identificacion' | 'contacto') o (None, 'ambiguo' | '').
 La identificación manda. Por teléfono o correo solo se enlaza si no contradice la identificación: cuando el contacto coincide con
 un cliente que tiene OTRA cédula o RUC, no se enlaza ni se fusiona nada; se devuelve 'ambiguo' para que una persona lo revise."""
 if identification:
  row=c.execute('SELECT * FROM clients WHERE identification=? ORDER BY id LIMIT 1',(identification,)).fetchone()
  if row:return row,'identificacion'
  # 1.5.286: la misma persona puede estar registrada con su cédula o con su RUC de persona natural (cédula + establecimiento).
  # Se enlaza a esa ficha (sin cambiarle ningún dato) en lugar de crear un cliente duplicado.
  row=equivalent_client(c,identification)
  if row:return row,'identificacion'
 found=None;key=phone_key(phone)
 if key and len(key)>=7:
  found=next((row for row in c.execute("SELECT * FROM clients WHERE phone LIKE ? ORDER BY id",('%'+key[-7:],)) if phone_key(row['phone'])==key),None)
 if not found and email:
  found=c.execute('SELECT * FROM clients WHERE lower(email)=lower(?) ORDER BY id LIMIT 1',(email,)).fetchone()
 if not found:return None,''
 if identification and found['identification'] and found['identification']!=identification:return None,'ambiguo'
 return found,'contacto'
# ---- Autorización digital de la cita ----
# Al confirmar, el cliente marca la aceptación expresa de las condiciones vigentes y escribe los últimos 4 dígitos de su cédula. Se guarda
# una evidencia inmutable (appointment_authorizations). Los 4 dígitos solo comprueban la coherencia con la identificación escrita: no son
# una firma electrónica ni una prueba de identidad. Sin condiciones publicadas no se fabrica ninguna aceptación: la cita no se autoriza.
AUTHORIZED_MESSAGE='Cita confirmada correctamente. Su aceptación ha sido registrada con fecha, hora e identificador de autorización.'
REQUESTED_MESSAGE='Solicitud registrada. Su aceptación ha sido registrada con fecha, hora e identificador de autorización; le avisaremos cuando la cita quede confirmada.'
CHANNELS={'en_linea':'Reserva en línea','personal':'Registrada por el personal'}
def current_terms(c):
 import service_terms
 return service_terms.current(c,now())
def last4_error(value,identification='',kind=''):
 import public_identity
 value=str(value if value is not None else '')
 if not re.fullmatch(r'[0-9]{4}',value):return 'Ingresa exactamente 4 dígitos numéricos.'
 number=str(identification or '').strip()
 if not number or public_identity.matches(value,number):return ''
 # Las citas existentes admiten también la cédula contenida en un RUC natural.
 if public_identity.kind(number,kind)=='ruc' and reception.natural_ruc(number):
  if public_identity.matches(value,number[:10]):return ''
  return public_identity.MISMATCH+'. Puedes usar los últimos 4 dígitos de tu cédula o de tu RUC.'
 return public_identity.MISMATCH+'.'
 return ''
def authorization_errors(c,data,identification='',kind=''):
 """Errores de la autorización (casilla, versión de condiciones y 4 dígitos) y la versión vigente."""
 errors={};terms=current_terms(c)
 if not terms:errors['terms_accept']='No hay condiciones del servicio vigentes: la cita no puede autorizarse en este momento.'
 elif data.get('terms_accept') is not True:errors['terms_accept']='Acepta los términos y condiciones para confirmar la cita.'
 elif str(data.get('terms_id') or terms['id'])!=terms['id']:errors['terms_accept']='Las condiciones se actualizaron. Revisa la versión vigente y vuelve a aceptarla.'
 problem=last4_error(data.get('id_last4'),identification,kind)
 if problem:errors['id_last4']=problem
 return errors,terms
def authorization(c,aid,full=False):
 """Evidencia de la cita o None. `full` (solo administración) incluye los 4 dígitos y la copia de la cita al aceptar."""
 row=c.execute("SELECT z.*,COALESCE(u.name,'') recorded_by_name FROM appointment_authorizations z LEFT JOIN users u ON u.id=z.recorded_by WHERE z.appointment_id=?",(aid,)).fetchone()
 if not row:return None
 data={key:row[key] for key in ('authorization_id','appointment_id','client_id','accepted_at','timezone','terms_id','terms_version','terms_hash','express_consent','channel','recorded_by_name')}
 data['channel_label']=CHANNELS.get(row['channel'],row['channel'])
 if full:data['id_last4']=row['id_last4'];data['snapshot']=json.loads(row['snapshot'])
 return data
def authorize(c,aid,terms,last4,channel,user=None):
 """Registra la autorización de una cita (una sola por cita: si ya existe, se devuelve la existente sin duplicarla)."""
 existing=authorization(c,aid)
 if existing:return existing
 row=c.execute('SELECT a.*,COALESCE(NULLIF(a.services_summary,\'\'),s.label) service_label FROM appointments a JOIN appointment_services s ON s.code=a.service_code WHERE a.id=?',(aid,)).fetchone()
 accepted=stamp(now());code='AUT-'+str(uuid.uuid4()).upper()
 snapshot={'code':row['public_code'],'customer_name':row['customer_name'],'service':row['service_code'],'service_label':row['service_label'],'starts_at':row['starts_at'],'duration_minutes':row['duration_minutes'],'status':row['status']}
 c.execute('INSERT INTO appointment_authorizations(authorization_id,appointment_id,client_id,accepted_at,timezone,terms_id,terms_version,terms_hash,express_consent,id_last4,channel,recorded_by,snapshot) VALUES (?,?,?,?,?,?,?,?,1,?,?,?,?)',
           (code,aid,row['client_id'],accepted,'America/Guayaquil',terms['id'],terms['version'],terms['content_hash'],str(last4),channel,user['id'] if user else None,json.dumps(snapshot,ensure_ascii=False,sort_keys=True)))
 c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,created_at,detail) VALUES (?,?,'authorized',?,?)",(aid,user['id'] if user else None,accepted,'Autorización '+code+' · condiciones versión '+terms['version']+' · '+CHANNELS[channel]))
 return authorization(c,aid)
def save_services(c,aid,fields):
 """Servicios de la cita, en orden. Con más de uno, o con una licencia, la cita guarda también el resumen que muestran agenda y correos."""
 parts=[]
 for position,row in enumerate(fields['services'],1):
  detail=''
  if row['code']==LICENSE:detail=LICENSE_CATEGORIES[fields['license_category']]+(' · '+fields['license_notes'] if fields['license_notes'] else '')
  c.execute('INSERT INTO appointment_service_items(appointment_id,position,service_code,label,duration_minutes,detail) VALUES (?,?,?,?,?,?)',(aid,position,row['code'],row['label'],row['duration_minutes'],detail))
  parts.append(row['label']+(' ('+LICENSE_CATEGORIES[fields['license_category']]+')' if row['code']==LICENSE else ''))
 if len(parts)>1 or any(row['code']==LICENSE for row in fields['services']):c.execute('UPDATE appointments SET services_summary=? WHERE id=?',(' + '.join(parts)[:500],aid))
def service_items(c,aid):
 return [dict(r) for r in c.execute('SELECT position,service_code,label,duration_minutes,detail FROM appointment_service_items WHERE appointment_id=? ORDER BY position',(aid,))]
def ui_language(value):
 """Idioma de la interfaz pública validado en el servidor: solo es-EC o en-US; cualquier otro valor (o ninguno) es español."""
 return 'en-US' if str(value or '').strip().casefold() in ('en-us','en','en_us') else 'es-EC'
def create(c,data,user=None):
 key=str(data.get('request_key','')).strip()
 if key and c.execute('SELECT 1 FROM appointments WHERE deleted_at IS NULL AND request_key=?',(key,)).fetchone():return 409,{'error':'Esta solicitud ya fue registrada.'}
 chosen=str(data.get('client_id','')) if user else ''
 client=c.execute('SELECT * FROM clients WHERE id=?',(int(chosen),)).fetchone() if chosen.isdigit() else None
 if chosen and not client:return 404,{'error':'El cliente seleccionado ya no está disponible.'}
 fields,errors,start=validate_booking(data,c,public=not user,client=client)
 auth_errors,terms=authorization_errors(c,data,fields['identification'],fields['document_type'])
 errors.update(auth_errors)
 if set(errors)=={'time'} and start is not None:return 409,conflict(c,fields,bool(user))
 if errors:return 400,{'error':'Revisa los datos de la cita.','fields':errors}
 duration=fields['duration'];primary=fields['services'][0]['code']
 # Comprobación final dentro de la misma transacción de escritura: dos solicitudes simultáneas no pueden quedarse con la misma franja.
 staff=technicians(c,start,duration)
 if not staff:return 409,conflict(c,fields,bool(user))
 technician=staff[0];match='elegido' if client else ''
 if not client:client,match=lookup_client(c,fields['identification'],fields['phone'],fields['email'])
 # Cliente nuevo: se registra en Clientes con su origen. Si su contacto coincide con el de otra persona, queda marcado para revisión
 # y no se fusiona ni se sobrescribe nada. Un cliente existente no se modifica: solo se le vincula la cita.
 client_new=not client
 if client_new:client_id=c.execute("INSERT INTO clients(name,email,phone,identification,document_type,origin,notes,created_at) VALUES (?,?,?,?,?,'cita',?,?)",(fields['name'],fields['email'],fields['phone'],fields['identification'],fields['document_type'] or 'cedula','Registrado desde una cita. Su teléfono o correo coincide con otro cliente que tiene una identificación distinta: revisar posible duplicado.' if match=='ambiguo' else '',reception.reception_now().isoformat(timespec='seconds'))).lastrowid
 else:client_id=client['id']
 token=secrets.token_urlsafe(32);created=stamp(now());public='CIT-'+now().strftime('%Y%m%d')+'-'+secrets.token_hex(3).upper()
 initial='confirmada' if user or confirmation_mode(c)=='auto' else 'solicitada'
 # Se guarda primero como solicitud; pasa a confirmada solo después de registrar la autorización (la base lo exige).
 cursor=c.execute("INSERT INTO appointments(public_code,manage_token_hash,client_id,technician_id,customer_name,identification,phone,email,device_type,brand,model,service_code,description,notes,starts_at,duration_minutes,status,privacy_consent,communications_consent,created_at,updated_at,request_key) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?,?,?,?)",(public,token_hash(token),client_id,technician,fields['name'],fields['identification'],fields['phone'],fields['email'],fields['device_type'],fields['brand'],fields['model'],primary,fields['description'],fields['notes'],stamp(start),duration,'solicitada',int(data.get('communications_consent') is True),created,created,key or None))
 aid=cursor.lastrowid
 # Idioma de la reserva pública (1.5.277), validado: solo es-EC o en-US. Las citas que registra el personal quedan en español.
 if not user:c.execute('UPDATE appointments SET language=? WHERE id=?',(ui_language(data.get('locale')),aid))
 save_services(c,aid,fields)
 c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,new_start,new_status,created_at) VALUES (?,?,?,?,?,?)",(aid,user['id'] if user else None,'created',stamp(start),initial,created))
 evidence=authorize(c,aid,terms,data.get('id_last4'),'personal' if user else 'en_linea',user)
 if initial=='confirmada':c.execute("UPDATE appointments SET status='confirmada' WHERE id=?",(aid,))
 if initial=='confirmada' and fields['email'] and data.get('communications_consent') is True:c.execute("INSERT OR IGNORE INTO appointment_notifications(appointment_id,generation,event,channel,result,created_at) VALUES (?,1,'confirmation','email','pending',?)",(aid,created))
 if data.get('communications_consent') is True:whatsapp_notice(c,aid,'confirmation' if initial=='confirmada' else 'registered',1)
 if fields['document_type']:c.execute('UPDATE appointments SET document_type=? WHERE id=?',(fields['document_type'],aid))
 if fields.get('pickup'):
  c.execute('UPDATE appointments SET pickup_order_id=? WHERE id=?',(fields['pickup']['id'],aid))
  c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,created_at,detail) VALUES (?,?,'note',?,?)",(aid,user['id'] if user else None,created,'Retiro agendado para la orden '+fields['pickup']['code']+'. La entrega se registra aparte en la orden.'))
 if client_new and match=='ambiguo':c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,created_at,detail) VALUES (?,?,'note',?,?)",(aid,user['id'] if user else None,created,'Cliente registrado como nuevo: su teléfono o correo coincide con otro cliente que tiene una identificación distinta. Revisar posible duplicado.'))
 return 201,{'id':aid,'code':public,'manage_token':token,'starts_at':stamp(start),'status':initial,'duration_minutes':duration,'client_id':client_id,'client_new':client_new,'client_review':client_new and match=='ambiguo','pickup_order':fields['pickup']['code'] if fields.get('pickup') else '',
  'authorization':{key:evidence[key] for key in ('authorization_id','accepted_at','timezone','terms_version')},'message':AUTHORIZED_MESSAGE if initial=='confirmada' else REQUESTED_MESSAGE}
def reschedule(c,row,start,user):
 duration=row['duration_minutes'];staff=technicians(c,start,duration,exclude=row['id'])
 if not staff:
  local=start.astimezone(TZ);options=alternatives(c,local.date().isoformat(),row['service_code'],local.strftime('%H:%M'),bool(user))
  # Se devuelve un diccionario (como en el caso correcto): quien llama decide el código HTTP.
  return {'error':'Ese espacio no está disponible.'+(' Próximo espacio libre: '+options[0]['label']+'.' if options else ''),'alternatives':options}
 old=row['starts_at'];oldstatus=row['status'];created=stamp(now());generation=row['generation']+1
 c.execute("UPDATE appointments SET starts_at=?,technician_id=?,status='reprogramada',generation=?,updated_at=? WHERE id=?",(stamp(start),staff[0],generation,created,row['id']))
 # Reagendar una cita a la que el cliente no asistió la marca como «Reagendada» (con su origen) y cuenta para el límite de reagendamientos.
 if oldstatus=='no_asistio':c.execute('UPDATE appointments SET reschedules=reschedules+1,reschedule_origin=? WHERE id=?',('personal' if user else 'cliente',row['id']))
 c.execute('INSERT INTO appointment_events(appointment_id,actor_id,event,old_start,new_start,old_status,new_status,created_at) VALUES (?,?,?,?,?,?,?,?)',(row['id'],user['id'] if user else None,'rescheduled',old,stamp(start),oldstatus,'reprogramada',created))
 if row['email'] and row['communications_consent']:c.execute("INSERT OR IGNORE INTO appointment_notifications(appointment_id,generation,event,channel,result,created_at) VALUES (?,?,'rescheduled','email','pending',?)",(row['id'],generation,created))
 if row['communications_consent']:whatsapp_notice(c,row['id'],'rescheduled',generation)
 return {'ok':True,'starts_at':stamp(start)}
EDITABLE=('name','phone','email','device_type','brand','model','description','notes')
def edit(c,row,data,user):
 """Corrige los datos de contacto, equipo y descripción de una cita; fecha y estado se cambian con sus propias acciones."""
 fields={k:str(data.get(k,'')).strip() for k in EDITABLE};errors={}
 if len(fields['name'])<2 or len(fields['name'])>150:errors['name']='Indica el nombre completo (2 a 150 caracteres).'
 if not valid_phone(fields['phone']):errors['phone']=__import__('phones').error(fields['phone']) or 'Ingresa un número de teléfono válido.'
 else:fields['phone']=__import__('phones').normalize(fields['phone'])[0]  # 1.5.251: cualquier país, guardado en E.164
 if fields['email'] and (len(fields['email'])>254 or '..' in fields['email'] or not __import__('mail_pro').ADDRESS.fullmatch(fields['email'])):errors['email']='Ingresa un correo electrónico válido.'
 if fields['device_type'] not in reception.DEVICE_TYPES:errors['device_type']='Selecciona el tipo de equipo.'
 if len(fields['description'])<3 or len(fields['description'])>1000:errors['description']='Describe brevemente la falla (3 a 1000 caracteres).'
 if len(fields['brand'])>100 or len(fields['model'])>100 or len(fields['notes'])>1000:errors['notes']='Revisa la longitud de marca, modelo u observaciones.'
 if errors:return 400,{'error':'Revisa los datos de la cita.','fields':errors}
 columns={'name':'customer_name'};changed=[k for k in EDITABLE if fields[k]!=(row[columns.get(k,k)] or '')]
 if not changed:return 200,{'ok':True,'changed':[]}
 created=stamp(now());c.execute('UPDATE appointments SET customer_name=?,phone=?,email=?,device_type=?,brand=?,model=?,description=?,notes=?,updated_at=? WHERE id=?',(*(fields[k] for k in EDITABLE),created,row['id']))
 labels={'name':'nombre','phone':'teléfono','email':'correo','device_type':'tipo de equipo','brand':'marca','model':'modelo','description':'descripción','notes':'observaciones'}
 c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,old_start,new_start,old_status,new_status,created_at,detail) VALUES (?,?,'edited',?,?,?,?,?,?)",(row['id'],user['id'],row['starts_at'],row['starts_at'],row['status'],row['status'],created,'Datos modificados: '+', '.join(labels[k] for k in changed)))
 return 200,{'ok':True,'changed':changed}
REACTIVATE_NOTE='Cita reactivada por corrección administrativa de cierre accidental'
def reactivate(c,row,user,note=''):
 """Devuelve a la agenda una cita cerrada o marcada «En atención» por error: recupera el estado que tenía antes, conserva fecha, hora,
 cliente, equipo, servicio, código e historial, y comprueba que su horario siga libre (una cita «En atención» ya lo tiene reservado).
 No crea otra cita ni envía avisos al cliente. Devuelve (código HTTP, respuesta)."""
 if row['deleted_at']:return 404,{'error':'Cita no disponible.'}
 if row['status'] not in ('no_asistio','cancelada','completada','presente'):return 409,{'error':'Esta cita ya está agendada: no hace falta reactivarla.'}
 if row['converted_order_id']:return 409,{'error':'Esta cita ya generó una orden de servicio: no se puede reactivar.'}
 before=c.execute("SELECT old_status FROM appointment_events WHERE appointment_id=? AND new_status=? AND old_status!='' ORDER BY id DESC LIMIT 1",(row['id'],row['status'])).fetchone()
 target=before['old_status'] if before and before['old_status'] in ('solicitada','confirmada','reprogramada') else 'confirmada'
 # Sin autorización registrada (citas anteriores a la autorización digital) vuelve como solicitud: confirmarla exige la aceptación.
 if target=='confirmada' and not authorization(c,row['id']):target='solicitada'
 if row['status']!='presente':
  # El horario debe seguir libre para el mismo técnico (o para alguno, si la cita no tenía técnico asignado).
  free=technicians(c,datetime.fromisoformat(row['starts_at']),row['duration_minutes'],exclude=row['id'])
  if not free or (row['technician_id'] and row['technician_id'] not in free):return 409,{'error':'El horario de esta cita ya no está disponible. Reprográmala a otro horario.','conflict':True}
 created=stamp(now());base=REACTIVATE_NOTE if row['status']!='presente' else 'Cita devuelta a agendada por corrección administrativa: se marcó «En atención» por error';detail=(base+('. '+str(note).strip()[:200] if str(note or '').strip() else ''))
 c.execute('UPDATE appointments SET status=?,updated_at=? WHERE id=? AND status=?',(target,created,row['id'],row['status']))
 c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,old_start,new_start,old_status,new_status,created_at,detail) VALUES (?,?,'reactivated',?,?,?,?,?,?)",(row['id'],user['id'] if user else None,row['starts_at'],row['starts_at'],row['status'],target,created,detail))
 return 200,{'ok':True,'status':target,'status_label':STATUSES[target]}
def remove(c,row,user,reason):
 """Eliminación lógica: la cita sale de la agenda activa y libera su horario; la fila, su historial y la orden o el mantenimiento de origen se conservan."""
 created=stamp(now());reason=str(reason or '').strip()[:300]
 c.execute('UPDATE appointments SET deleted_at=?,deleted_by=?,delete_reason=?,updated_at=? WHERE id=? AND deleted_at IS NULL',(created,user['id'],reason,created,row['id']))
 c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,old_start,new_start,old_status,new_status,created_at,detail) VALUES (?,?,'deleted',?,?,?,?,?,?)",(row['id'],user['id'],row['starts_at'],row['starts_at'],row['status'],row['status'],created,reason))
 # Si era la cita de un mantenimiento, la previsión queda «programado» y marcada para que no se regenere sola.
 linked=c.execute('SELECT id FROM maintenance WHERE appointment_id=?',(row['id'],)).fetchone()
 if linked:c.execute("UPDATE maintenance SET appointment_id=NULL,state=CASE WHEN state='appointment' THEN 'scheduled' ELSE state END,auto_appointment_blocked=1,updated_at=? WHERE id=?",(now().isoformat(),linked['id']))
 return {'ok':True,'maintenance_id':linked['id'] if linked else None}
def create_for_maintenance(c,mid,user=None):
 """Cita automática del mantenimiento preventivo: se propone para la fecha prevista (o el primer día laborable con horario libre) y queda pendiente de confirmación.
 No duplica: si la previsión ya tiene una cita activa devuelve esa. Sin teléfono del cliente o sin horarios en 45 días no se crea."""
 row=c.execute("SELECT m.*,o.code,cl.id client_id,cl.name client,cl.phone,cl.email,cl.identification,COALESCE(NULLIF(d.kind,''),d.category) kind,d.brand,d.model FROM maintenance m JOIN orders o ON o.id=m.order_id JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE m.id=?",(mid,)).fetchone()
 if not row or row['state'] not in ('scheduled','appointment') or row['auto_appointment_blocked']:return None
 if row['appointment_id']:
  current=c.execute("SELECT id,public_code,starts_at,status FROM appointments WHERE deleted_at IS NULL AND id=? AND status NOT IN ('cancelada','no_asistio','completada')",(row['appointment_id'],)).fetchone()
  if current:return dict(current)
 phone=re.sub(r'\s+','',row['phone'] or '')
 if not 7<=len(phone)<=30 or len(row['client'] or '')<2:return None
 service=c.execute("SELECT * FROM appointment_services WHERE code='mantenimiento'").fetchone()
 if not service:return None
 day=max(date.fromisoformat(row['due_date']),now().date()+timedelta(days=1));start=technician=None
 for _ in range(45):
  span=day_hours(c,day)
  if span:
   cursor=datetime.combine(day,span[0],TZ);finish=datetime.combine(day,span[1],TZ)
   while cursor+timedelta(minutes=service['duration_minutes'])<=finish and start is None:
    free=technicians(c,cursor,service['duration_minutes'])
    if free:start=cursor;technician=free[0]
    cursor+=timedelta(minutes=30)
  if start:break
  day+=timedelta(days=1)
 if not start:return None
 created=stamp(now());public='CIT-'+now().strftime('%Y%m%d')+'-'+secrets.token_hex(3).upper();kind=row['kind'] if row['kind'] in reception.DEVICE_TYPES else 'otro'
 aid=c.execute("INSERT INTO appointments(public_code,manage_token_hash,client_id,technician_id,customer_name,identification,phone,email,device_type,brand,model,service_code,description,notes,starts_at,duration_minutes,status,privacy_consent,communications_consent,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'solicitada',1,0,?,?)",(public,token_hash(secrets.token_urlsafe(32)),row['client_id'],technician,row['client'],row['identification'] or '',phone,row['email'] or '',kind,row['brand'] or '',row['model'] or '','mantenimiento','Mantenimiento preventivo programado automáticamente tras la entrega de la orden '+row['code']+'.','Cita generada por el sistema. Fecha y hora propuestas: confirmar con el cliente.',stamp(start),service['duration_minutes'],created,created)).lastrowid
 c.execute("INSERT INTO appointment_events(appointment_id,actor_id,event,new_start,new_status,created_at,detail) VALUES (?,?,?,?,?,?,?)",(aid,user['id'] if user else None,'created',stamp(start),'solicitada',created,'Generada automáticamente al entregar la orden '+row['code']))
 c.execute("UPDATE maintenance SET appointment_id=?,state='appointment',updated_at=? WHERE id=?",(aid,now().isoformat(),mid))
 return {'id':aid,'public_code':public,'starts_at':stamp(start),'status':'solicitada'}
def admin_rows(c,start,end):
 return [dict(r) for r in c.execute("SELECT a.*,COALESCE(NULLIF(a.services_summary,''),s.label) service_label,u.name technician,(SELECT code FROM orders WHERE id=a.pickup_order_id) pickup_code,(SELECT authorization_id FROM appointment_authorizations WHERE appointment_id=a.id) authorization_id FROM appointments a JOIN appointment_services s ON s.code=a.service_code LEFT JOIN users u ON u.id=a.technician_id WHERE a.deleted_at IS NULL AND a.starts_at>=? AND a.starts_at<? ORDER BY a.starts_at,a.id",(start,end))]

def whatsapp_notice(c,aid,event,generation):
 """1.5.275: aviso por WhatsApp Business (cola propia; requiere la autorización de comunicaciones marcada al reservar). Nunca impide la cita."""
 try:
  import whatsapp_business
  whatsapp_business.on_appointment(c,aid,event,generation,now())
 except Exception as error:print('whatsapp-appointment',type(error).__name__,flush=True)
def queue_notice(c,row,event,generation=None):
 """Encola un correo al cliente (confirmación o cancelación) solo si dejó correo y autorizó comunicaciones."""
 whatsapp_notice(c,row['id'],event,generation or row['generation'])
 if row['email'] and row['communications_consent']:c.execute("INSERT OR IGNORE INTO appointment_notifications(appointment_id,generation,event,channel,result,created_at) VALUES (?,?,?,'email','pending',?)",(row['id'],generation or row['generation'],event,stamp(now())))
def client_history(c,row):
 """Agenda Pro 3.0: reparaciones anteriores del cliente de la cita (las 5 más recientes y el total). Solo con el cliente vinculado a la cita
 o, si no lo está, con una identificación que corresponda a un único cliente registrado; nunca por teléfono ni por nombre."""
 client=row['client_id']
 ident=(row['identification'] or '').strip()
 if not client and len(ident)>=10:
  found=c.execute('SELECT id FROM clients WHERE identification=? LIMIT 2',(ident,)).fetchall()
  client=found[0]['id'] if len(found)==1 else None
 if not client:return {'client':None,'total':0,'orders':[]}
 name=c.execute('SELECT name FROM clients WHERE id=?',(client,)).fetchone()
 if not name:return {'client':None,'total':0,'orders':[]}
 base="FROM orders o JOIN devices d ON d.id=o.device_id JOIN statuses s ON s.code=o.status WHERE d.client_id=?"
 total=c.execute('SELECT COUNT(*) '+base,(client,)).fetchone()[0]
 orders=[dict(r) for r in c.execute("SELECT o.id,o.code,o.created_at,o.status,s.label status_label,d.brand,d.model,o.problem "+base+" ORDER BY o.id DESC LIMIT 5",(client,))]
 for item in orders:
  item['problem']=(item['problem'] or '')[:120]
  try:item['date']=datetime.fromtimestamp(int(item.pop('created_at')),TZ).date().isoformat()
  except (TypeError,ValueError,OSError):item['date']=''
 return {'client':{'id':client,'name':name['name']},'total':total,'orders':orders}
def detail(c,aid,full=False):
 """Cita con su servicio, técnico, cliente vinculado e historial de modificaciones."""
 row=c.execute("SELECT a.*,COALESCE(NULLIF(a.services_summary,''),s.label) service_label,u.name technician FROM appointments a JOIN appointment_services s ON s.code=a.service_code LEFT JOIN users u ON u.id=a.technician_id WHERE a.id=? AND a.deleted_at IS NULL",(aid,)).fetchone()
 if not row:return None
 data=dict(row);data.pop('manage_token_hash',None);data.pop('request_key',None)
 data['events']=[dict(r) for r in c.execute("SELECT e.id,e.event,e.old_start,e.new_start,e.old_status,e.new_status,e.created_at,e.detail,u.name actor FROM appointment_events e LEFT JOIN users u ON u.id=e.actor_id WHERE e.appointment_id=? ORDER BY e.id DESC",(aid,))]
 data['notices']=[dict(r) for r in c.execute("SELECT event,channel,result,created_at,completed_at FROM appointment_notifications WHERE appointment_id=? ORDER BY id DESC",(aid,))]
 order=c.execute('SELECT id,code FROM orders WHERE id=?',(row['converted_order_id'],)).fetchone() if row['converted_order_id'] else None
 data['order']=dict(order) if order else None
 pickup=c.execute('SELECT o.id,o.code,o.status,s.label status_label FROM orders o JOIN statuses s ON s.code=o.status WHERE o.id=?',(row['pickup_order_id'],)).fetchone() if row['pickup_order_id'] else None
 data['pickup_order']=dict(pickup) if pickup else None
 source=c.execute('SELECT m.id,m.due_date,o.id order_id,o.code FROM maintenance m JOIN orders o ON o.id=m.order_id WHERE m.appointment_id=?',(aid,)).fetchone()
 data['maintenance']=dict(source) if source else None
 data['client_history']=client_history(c,row)
 import appointment_mail
 data['mails']=appointment_mail.history(c,aid)
 data['authorization']=authorization(c,aid,full)
 import appointment_whatsapp
 data['communications']=appointment_whatsapp.communications(c,dict(row));data['insights']=appointment_whatsapp.insights(c,dict(row),now(),data['communications'])
 data['services']=service_items(c,aid)
 import no_show
 data['reschedule_link']=no_show.latest(c,aid)
 return data
def agenda(c,start,end):
 """Fuente única de la Agenda de Mantenimientos de Clientes: citas del período y su resumen."""
 rows=admin_rows(c,start,end)
 for row in rows:row.pop('manage_token_hash',None);row.pop('request_key',None)
 today=now().date();day_start=stamp(datetime.combine(today,time.min,TZ));day_end=stamp(datetime.combine(today+timedelta(days=1),time.min,TZ));current=stamp(now())
 count=lambda sql,*args:c.execute(sql,args).fetchone()[0]
 summary={'today':count("SELECT COUNT(*) FROM appointments WHERE deleted_at IS NULL AND starts_at>=? AND starts_at<? AND status NOT IN ('cancelada','no_asistio')",day_start,day_end),
  'pending':count("SELECT COUNT(*) FROM appointments WHERE deleted_at IS NULL AND status='solicitada' AND starts_at>=?",current),
  'confirmed':count("SELECT COUNT(*) FROM appointments WHERE deleted_at IS NULL AND status IN ('confirmada','reprogramada') AND starts_at>=?",current),
  'attending':count("SELECT COUNT(*) FROM appointments WHERE deleted_at IS NULL AND status='presente'")}
 return rows,summary
