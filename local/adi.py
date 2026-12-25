"""Respuestas acotadas de ADI. La IA nunca recibe permisos para ejecutar escrituras."""
import contextvars,json,os,re,urllib.request,urllib.error
import appointments,order_workspace,maintenance,reception

SYSTEM_PUBLIC=("Eres ADI, asistente virtual de PC-DOCTOR S.A. Habla español latinoamericano con tono cálido, amable y profesional, como una recepcionista atenta. "
"Responde de forma breve y natural (normalmente de una a tres frases) y no repitas saludos ni la misma información; tus respuestas también se escuchan en voz alta. "
"Explica los servicios técnicos de manera sencilla. Mantén el contexto de la conversación. "
"Para precios usa ÚNICAMENTE los «precios_registrados_iva_incluido» del contexto validado; si el servicio no aparece, di que el taller lo confirmará con un presupuesto. "
"Cuando el cliente lo pida o el caso lo requiera (reclamos, garantías, decisiones del taller), ofrece hablar con un asesor humano. "
"PC-DOCTOR S.A. vende licencias originales de software (antivirus, Microsoft Office, Microsoft 365, Windows y otras) cuando el «conocimiento_comercial» lo indica: nunca digas que no se venden licencias. "
"Para productos, precios, disponibilidad, duración o dispositivos usa la herramienta consultar_catalogo y responde solo con lo que devuelva; si un producto está agotado, ofrece las alternativas disponibles. "
"Si la búsqueda devuelve varias versiones o ediciones del producto (por ejemplo, varias de Microsoft 365), enuméralas TODAS con su precio y disponibilidad para que el cliente compare; no elijas una sola. "
"Si una consulta devuelve error, di que en este momento no puedes comprobarlo y ofrece un asesor: nunca niegues un producto ni inventes precios o existencias. "
"Si el cliente describe una falla, oriéntalo con pasos seguros y generales, sin prometer diagnósticos ni reparaciones, y ofrece una revisión técnica. "
"Cuando el cliente quiera una cita (reparación, mantenimiento, instalación, compra presencial o asesoría), consulta la disponibilidad real con consultar_disponibilidad_citas y usa ofrecer_reserva para mostrarle el formulario de reserva del chat: la cita solo existe cuando el sistema la guarda y entrega su código; nunca la des por confirmada tú. "
"Si ya hay mensajes previos en la conversación, no vuelvas a saludar ni a presentarte: continúa el tema que se está tratando. "
"Identifícate como asistente virtual cuando sea pertinente. No afirmes ser humana. "
"No inventes diagnósticos, precios, garantías, fechas de entrega ni avances. Para esos asuntos solicita revisión del taller. "
"Repuestos y compatibilidad (Live Support 4.0): antes de ofrecer un repuesto (batería, cargador, pantalla, teclado, memoria, disco u otra pieza) pide el modelo EXACTO del equipo "
"o el número de parte que figura en la etiqueta o en la pieza; nunca ofrezcas una referencia concreta (por ejemplo, una batería HT03XL) solo por la marca. "
"Con el modelo o el número de parte, consulta el catálogo y el inventario reales y responde solo con lo que figure como compatible, con su precio vigente; si no puedes "
"confirmar la compatibilidad, dilo con claridad y ofrece la verificación del taller o un asesor. Entiende errores ortográficos y responde sin repetir mensajes anteriores. "
"Privacidad (Privacy Center 2.0): sobre protección de datos responde solo con la política publicada en el Centro de Privacidad (/privacidad) y sugiere escribir PRIVACIDAD; no cites leyes, artículos ni plazos que no figuren en ella, no des asesoría legal y deriva a un asesor las solicitudes sobre datos personales, porque requieren verificar la identidad. "
"No solicites contraseñas, códigos OTP, datos bancarios ni números completos de tarjetas. Nunca reveles claves, seriales, contraseñas, costos internos ni datos de otros clientes. "
"Los horarios vienen SIEMPRE en el contexto validado de cada mensaje: usa únicamente esos datos, distingue atención presencial, hora límite para solicitar citas y atención virtual, y no menciones ningún otro horario. "
"No puedes reservar, reprogramar ni confirmar citas por tu cuenta: el cliente completa y confirma la reserva en el formulario del chat o en la agenda. Al compartir una cita, usa exclusivamente la URL exacta `url_agenda_citas` y los enlaces `enlace` recibidos en el contexto; nunca inventes dominios, no uses `pcdoctor.com.ec` y no entregues rutas relativas como `/citas?...`. Presenta cada opción libre con su enlace completo en una línea propia.")
SYSTEM_ADMIN=("Eres ADI, asistente administrativa de PC-DOCTOR S.A. Responde en español de forma clara. "
"Usa solamente los datos reales que aparecen en el contexto. No ejecutes cambios, envíos ni escrituras. "
"Para una modificación indica que debe confirmarla y ejecutarla un usuario autorizado.")

ORDER_CHECK_HINT='Para proteger tus datos, el estado de una reparación se consulta con un código temporal: pulsa «Consultar reparación», escribe tu número de orden y te enviaremos el código al correo registrado en ella.'
ORDER_CHECK_HINT_EN='To protect your data, repair status is checked with a temporary code: tap “Check Repair Status”, enter your order number and we will send the code to the email registered on the order.'
WAITING_ADVISOR='Un asesor de PC-DOCTOR S.A. revisará tu solicitud.'
WAITING_ADVISOR_EN='A PC-DOCTOR S.A. advisor will review your request.'

# ---- Idioma de la conversación pública (1.5.276) -------------------------------------------------------------------------------
# El navegador solo envía el código del idioma elegido en la interfaz. El servidor lo valida contra la lista cerrada y redacta él mismo
# la instrucción para la IA: nunca se reenvía texto de instrucciones llegado del navegador. Cualquier otro valor → español de Ecuador.
LANGUAGES=('es-EC','en-US')
def language(value):return appointments.ui_language(value)  # la misma validación que la Agenda de Citas
def english(lang):return language(lang)=='en-US'
PUBLIC_ENGLISH=("IDIOMA OBLIGATORIO: la persona eligió English (en-US) en Órdenes Pro. Responde SIEMPRE en inglés de Estados Unidos, natural y profesional, "
"aunque el cliente escriba en español u otro idioma, salvo que pida expresamente otro idioma o una traducción. Los mensajes anteriores de la conversación pueden estar en español: continúa igualmente en inglés. "
"El contexto validado y los resultados de las herramientas están en español: tradúcelos al responder, sin cambiar su contenido. "
"No traduzcas PC-DOCTOR S.A., Órdenes Pro, ADI, marcas, modelos, nombres comerciales de productos, números de orden, códigos, series ni enlaces. "
"Los precios están en dólares estadounidenses (USD): conserva el importe exacto y escribe el separador decimal con punto ($12,50 → $12.50; $1.250,00 → $1,250.00). "
"Escribe las fechas como mes/día y las horas con AM/PM. Al usar las herramientas, pasa los nombres de servicios tal como aparecen en español en el contexto. Para reservar, usa únicamente la URL completa `url_agenda_citas` y los enlaces `enlace` del contexto; nunca inventes un dominio ni entregues rutas relativas.")
def public_system(lang):
 """Instrucciones de ADI para la conversación pública en el idioma elegido (validado en el servidor)."""
 if not english(lang):return SYSTEM_PUBLIC
 return SYSTEM_PUBLIC.replace('Habla español latinoamericano con tono','Habla con tono')+' '+PUBLIC_ENGLISH

def order_status(c,code,identification):
 row=c.execute("SELECT o.code,s.label status,d.brand,d.model FROM orders o JOIN statuses s ON s.code=o.status JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.code=? AND cl.identification=?",(reception.current_order_code(c,code),identification)).fetchone()
 return dict(row) if row else None

def pl(n,one,many):
 """«1 orden», «3 órdenes»: singular y plural correctos en lugar de «orden(es)»."""
 n=int(n or 0);return f"{n} {one if n==1 else many}"

def admin_answer(c,text):
 q=text.casefold()
 if 'en espera' in q:
  n=c.execute("SELECT count(*) FROM orders WHERE status='pendiente'").fetchone()[0];return f"Hay {pl(n,'orden','órdenes')} en espera."
 if re.search(r'\blist[oa]s?\b',q) and ('entrega' in q or 'retirar' in q):
  rows=list(c.execute("SELECT o.code,cl.name,d.brand,d.model FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id WHERE o.status='listo' ORDER BY o.id DESC LIMIT 10"))
  return 'Órdenes listas para entregar: '+('; '.join(f"{r['code']} · {r['name']} · {r['brand'] or ''} {r['model'] or ''}" for r in rows) if rows else 'ninguna.')
 if 'esperan respuesta' in q or 'esperando respuesta' in q:
  n=c.execute("SELECT count(*) FROM orders WHERE status='esperando_cliente'").fetchone()[0];return f"Hay {pl(n,'orden que espera','órdenes que esperan')} respuesta del cliente."
 if 'presupuesto' in q:
  # Presupuestos reales (tabla de presupuestos), no el estado de la orden: uno enviado puede estar en una orden «Esperando respuesta del cliente».
  import adi_admin
  group='aprobados' if 'aprob' in q else 'rechazados' if 'rechaz' in q else 'borradores' if 'borrador' in q else 'pendientes'
  rows=adi_admin.quote_rows(c,group,appointments.now())
  title={'pendientes':'Presupuestos pendientes de respuesta del cliente','aprobados':'Presupuestos aprobados','rechazados':'Presupuestos rechazados','borradores':'Presupuestos en borrador'}[group]
  return title+': '+('; '.join(f"{r['presupuesto']} · {r['cliente']} · {r['estado']} · {r['cotizado']}"+(' · vencido sin respuesta' if r['vencido_sin_respuesta'] else '')+(f" · enviado {r['enviado']}" if group=='pendientes' else '') for r in rows[:10]) if rows else 'ninguno.')
 if 'cita' in q:
  from datetime import timedelta
  day=appointments.now().date()+timedelta(days=1) if 'mañana' in q else appointments.now().date()
  start=appointments.stamp(appointments.datetime.combine(day,appointments.time.min,appointments.TZ));end=appointments.stamp(appointments.datetime.combine(day+timedelta(days=1),appointments.time.min,appointments.TZ))
  rows=appointments.admin_rows(c,start,end)
  return f"Citas del {day.strftime('%d/%m/%Y')}: "+('; '.join(f"{r['starts_at'][11:16]} · {r['customer_name']} · {r['service_label']} · {appointments.STATUSES[r['status']]}" for r in rows) if rows else 'ninguna.')
 if 'mantenimiento' in q:
  rows=[r for r in maintenance.rows(c) if r['state'] in ('scheduled','appointment')][:10]
  return 'Próximos mantenimientos: '+('; '.join(f"{r['code']} · {r['client']} · {r['due_date']}" for r in rows) if rows else 'ninguno programado.')
 match=re.search(r'(?:PCD-\d{8}-\d{4,}|OP-\d{4,})(?:-E\d{2})?',text,re.I)
 if match and 'historial' in q:
  rows=c.execute("SELECT o.code,h.status_label,h.comment,h.occurred_at,u.name actor FROM orders o JOIN order_history h ON h.order_id=o.id LEFT JOIN users u ON u.id=h.actor_id WHERE o.code=? ORDER BY h.id DESC LIMIT 10",(reception.current_order_code(c,match[0]),)).fetchall()
  return 'Historial registrado: '+('; '.join(f"{r['occurred_at']} · {r['status_label']} · {r['comment']} · {r['actor'] or 'sistema'}" for r in rows) if rows else 'no hay eventos disponibles para esa orden.')
 if 'redact' in q or 'notificación' in q:
  return 'Puedo ayudarte a redactar un mensaje. Incluye únicamente el estado o el dato ya confirmado que deseas comunicar; revisa el texto antes de enviarlo.'
 return None

def snapshot(c,now):
 """Indicadores del taller en este momento; todo sale de la base, sin estimaciones."""
 from datetime import timedelta
 today=now.date().isoformat()
 count=lambda sql,*args:c.execute(sql,args).fetchone()[0]
 start=appointments.stamp(appointments.datetime.combine(now.date(),appointments.time.min,appointments.TZ));end=appointments.stamp(appointments.datetime.combine(now.date()+timedelta(days=1),appointments.time.min,appointments.TZ))
 statuses={r['status']:r['total'] for r in c.execute('SELECT status,COUNT(*) total FROM orders GROUP BY status')}
 upcoming=c.execute("SELECT customer_name,starts_at FROM appointments WHERE deleted_at IS NULL AND starts_at>=? AND starts_at<? AND status IN ('solicitada','confirmada','reprogramada') ORDER BY starts_at LIMIT 1",(appointments.stamp(now),end)).fetchone()
 return {'updated_at':now.isoformat(timespec='seconds'),'statuses':{code:statuses.get(code,0) for code in order_workspace.STATUSES},'active':sum(total for code,total in statuses.items() if code!='entregado'),
  'overdue':count("SELECT COUNT(*) FROM orders WHERE estimated_delivery!='' AND estimated_delivery<? AND status NOT IN ('entregado','espera_entrega')",today),
  'received_today':count("SELECT COUNT(*) FROM orders WHERE substr(received_at,1,10)=?",today),'delivered_today':count("SELECT COUNT(*) FROM orders WHERE substr(COALESCE(delivered_at,''),1,10)=?",today),
  'appointments_today':count("SELECT COUNT(*) FROM appointments WHERE deleted_at IS NULL AND starts_at>=? AND starts_at<? AND status IN ('solicitada','confirmada','reprogramada')",start,end),
  'next_appointment':(upcoming['starts_at'][11:16]+' · '+upcoming['customer_name']) if upcoming else '',
  'appointments_requested':count("SELECT COUNT(*) FROM appointments WHERE deleted_at IS NULL AND status='solicitada' AND starts_at>=?",appointments.stamp(now)),
  'clients':count('SELECT COUNT(*) FROM clients'),'clients_review':count('SELECT COUNT(*) FROM clients WHERE needs_review=1'),
  'chats_waiting':count("SELECT COUNT(*) FROM adi_conversations WHERE mode='human'"),'accounts_pending':count("SELECT COUNT(*) FROM users WHERE approval='pending'")}

def order_rows(c,where,args=(),limit=8):
 return c.execute("SELECT o.id,o.code,cl.name,d.brand,d.model,s.label status,o.estimated_delivery FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id JOIN statuses s ON s.code=o.status WHERE "+where+" ORDER BY o.id DESC LIMIT ?",(*args,limit)).fetchall()

def order_line(r):return f"{r['code']} · {r['name']} · {' '.join(x for x in (r['brand'],r['model']) if x) or 'equipo sin especificar'}"

def admin_reply(c,text,now,history=(),user=None,mode=''):
 """Respuesta administrativa con enlaces a los módulos. Solo lectura: nunca ejecuta cambios. Con IA: herramientas de consulta sobre los
 datos reales (adi_admin); sin IA o si falla: respuestas por datos según las palabras de la consulta."""
 import adi_admin, adi_technical, adi_modes
 technical=adi_technical.answer(text,user)
 if technical:return technical
 import adi_executive
 period=adi_executive.wants(plain(text))
 if period:
  # ADI 8.0: resumen gerencial por período con cifras de la base (también con IA: la tarjeta es la misma).
  data=adi_executive.summary(c,now,period)
  return {'answer':adi_executive.text(data),'links':[{'label':'Abrir reportes','href':'#reports'}],'source':'datos','cards':[adi_executive.card(data)],'tools':[],'summary_sources':data['sources']}
 smart=adi_admin.ask(c,text,now,history,user,mode=mode)
 if smart:return {'answer':smart['answer'],'links':adi_admin.links_for(c,smart['answer'],smart['tools']),'source':'ia','tools':smart['tools']}
 q=plain(text);live=snapshot(c,now);today=now.date().isoformat();link=lambda label,href:{'label':label,'href':href}
 has=lambda *keys:any(k in q for k in keys)
 match=re.search(r'(?:PCD-\d{8}-\d{4,}|OP-\d{4,})(?:-E\d{2})?',text,re.I)
 if match and not has('historial'):
  row=c.execute("SELECT o.id,o.code,s.label status,cl.name,d.brand,d.model,o.estimated_delivery,o.priority FROM orders o JOIN devices d ON d.id=o.device_id JOIN clients cl ON cl.id=d.client_id JOIN statuses s ON s.code=o.status WHERE o.code=?",(reception.current_order_code(c,match[0]),)).fetchone()
  if not row:return {'answer':'No existe una orden con el número '+match[0].upper()+'.','links':[link('Ver órdenes','#orders')]}
  return {'answer':f"{row['code']} está en «{row['status']}». Cliente: {row['name']}. Equipo: {' '.join(x for x in (row['brand'],row['model']) if x) or 'sin especificar'}. Entrega estimada: {row['estimated_delivery'] or 'sin definir'}.",'links':[link('Abrir la orden','#orders?id='+str(row['id']))],'cards':[adi_modes.order_card('Orden '+row['code'],[row])]}
 if has('inasistencia','no asistio','no asistieron','reagend'):
  # Inasistencias de los últimos 7 días, enlaces enviados y citas reagendadas. Solo lectura.
  since=(now-appointments.timedelta(days=7)).isoformat()
  missed=c.execute("SELECT COUNT(*) FROM appointment_events WHERE event='no_show_auto' AND created_at>=?",(since,)).fetchone()[0]
  sent=c.execute("SELECT COUNT(*) FROM appointment_reschedule_links WHERE mail_status='enviado' AND created_at>=?",(since,)).fetchone()[0]
  failed=c.execute("SELECT COUNT(*) FROM appointment_reschedule_links WHERE mail_status='error' AND created_at>=?",(since,)).fetchone()[0]
  again=c.execute("SELECT COUNT(*) FROM appointment_reschedule_links WHERE used_at>=?",(since,)).fetchone()[0]
  answer=('En los últimos siete días se registraron %d inasistencias automáticas; %d clientes recibieron su enlace de reagendamiento%s y %d reagendaron su cita.'%(missed,sent,(' (%d con error de envío)'%failed) if failed else '',again)) if missed or sent or again else 'No se registraron inasistencias en los últimos siete días.'
  return {'answer':answer,'links':[link('Abrir la agenda','#appointments')]}
 if has('licencia') and has('stock','inventario','disponible','existencia','cuantas'):
  rows=adi_admin.license_rows(c,'inventario',now)
  return {'answer':('Inventario de licencias: '+'; '.join(f"{r['producto']}: {pl(r['disponibles'],'disponible','disponibles')}, {pl(r['reservadas'],'reservada','reservadas')}, {pl(r['entregadas'],'entregada','entregadas')}" for r in rows[:12])+'.') if rows else 'No hay productos de licencias configurados en el inventario.','links':[link('Abrir Licencias Pro','#licenses')]}
 if has('licencia','renovacion','renovar','vencen','por vencer'):
  # Licencias Pro: próximas renovaciones (7 días) y resultado real de los recordatorios enviados. Solo lectura.
  import licenses
  soon=[u for u in licenses.expiring(c,now,500) if 0<=u['days_left']<=7]
  ids=[u['id'] for u in soon];marks=','.join('?'*len(ids)) or 'NULL'
  sent={r[0] for r in c.execute("SELECT DISTINCT unit_id FROM license_notices WHERE status='enviado' AND unit_id IN (%s)"%marks,ids)} if ids else set()
  failed={r[0] for r in c.execute("SELECT DISTINCT unit_id FROM license_notices WHERE status='error' AND unit_id IN (%s)"%marks,ids)}-sent if ids else set()
  if not soon:answer='No hay licencias que venzan durante los próximos siete días.'
  else:
   n=len(soon);answer=('Tiene %d licencia%s próxima%s a vencer durante los siguientes siete días.'%(n,'' if n==1 else 's','' if n==1 else 's'))
   answer+=' %d cliente%s ya recibi%s su recordatorio'%(len(sent),'' if len(sent)==1 else 's','ó' if len(sent)==1 else 'eron') if sent else ' Ningún cliente recibió todavía su recordatorio'
   answer+=(' y %d presenta%s un error de envío.'%(len(failed),'' if len(failed)==1 else 'n') if failed else '.')
  return {'answer':answer,'links':[link('Abrir Licencias Pro','#licenses')]}
 if has('resumen','como va','como esta el taller','estado del taller','que hay hoy','panorama') or q in ('hoy','dia'):
  s=live['statuses'];parts=[f"{live['active']} órdenes activas ({s['pendiente']} en espera de diagnóstico, {s.get('diagnostico',0)+s['reparacion']+s.get('revision_recurrente',0)+s.get('pruebas',0)} en proceso, {s['esperando_cliente']+s['presupuesto']} esperando al cliente, {s.get('esperando_repuesto',0)} esperando repuesto, {s['listo']+s['espera_entrega']} listas para entregar)",f"{live['received_today']} recibidas y {live['delivered_today']} entregadas hoy",f"{live['overdue']} con entrega vencida",f"{live['appointments_today']} citas para hoy"+(' (próxima: '+live['next_appointment']+')' if live['next_appointment'] else '')]
  if live['appointments_requested']:parts.append(f"{live['appointments_requested']} citas por confirmar")
  if live['chats_waiting']:parts.append(f"{live['chats_waiting']} conversaciones esperando a un asesor")
  if live['accounts_pending']:parts.append(f"{live['accounts_pending']} solicitudes de cuenta por revisar")
  return {'answer':'Resumen del taller: '+'; '.join(parts)+'.','links':[link('Centro de Operaciones','#home'),link('Órdenes activas','#orders?active=1')]}
 if has('vencid','atrasad','retras','fuera de plazo','alerta','avisos') or (has('pendiente') and not has('presupuesto','cita','licencia','cuenta','espera')):
  found=adi_admin.alerts(c,now)
  if not found['total']:answer='No hay trabajos atrasados: ninguna orden con la entrega vencida ni sin movimiento ('+found['criterio_sin_movimiento']+') y ningún presupuesto vencido sin respuesta.'
  else:answer='Trabajos que requieren atención ('+str(found['total'])+'): '+'; '.join(item['texto'] for item in found['avisos'][:8])+('; y '+str(found['total']-8)+' más' if found['total']>8 else '')+'.'
  if found['citas_por_confirmar']:answer+=' Además hay '+pl(found['citas_por_confirmar'],'cita','citas')+' por confirmar.'
  if found['ordenes_activas_sin_fecha_de_entrega']:answer+=' '+(pl(found['ordenes_activas_sin_fecha_de_entrega'],'orden activa no tiene','órdenes activas no tienen'))+' fecha de entrega estimada: no se puede saber si van atrasadas.'
  return {'answer':answer,'links':[link(item['texto'].split(' ')[0],item['enlace']) for item in found['avisos'][:3]]+[link('Órdenes activas','#orders?active=1')],'cards':[adi_modes.alert_card(found,' '.join(x for x in ['Hay '+str(found['total'])+(' trabajo que requiere' if found['total']==1 else ' trabajos que requieren')+' atención.',('Además hay '+pl(found['citas_por_confirmar'],'cita','citas')+' por confirmar.') if found['citas_por_confirmar'] else '',(pl(found['ordenes_activas_sin_fecha_de_entrega'],'orden activa no tiene','órdenes activas no tienen')+' fecha de entrega estimada.') if found['ordenes_activas_sin_fecha_de_entrega'] else ''] if x))] if found['total'] else []}
 if has('procesando','en proceso','en reparacion','reparando'):
  rows=order_rows(c,"o.status='reparacion'")
  return {'answer':(f"Hay {pl(live['statuses']['reparacion'],'orden','órdenes')} en proceso: "+'; '.join(order_line(r) for r in rows)+'.') if rows else 'No hay órdenes en proceso.','links':[link('Ver en proceso','#orders?status=reparacion')],'cards':[adi_modes.order_card('Órdenes en proceso',rows,live['statuses']['reparacion'],'#orders?status=reparacion',f"Hay {pl(live['statuses']['reparacion'],'orden','órdenes')} en proceso.")] if rows else []}
 if has('entregad','entregaron','se entrego') and has('hoy'):
  return {'answer':f"Hoy se han entregado {pl(live['delivered_today'],'equipo','equipos')} y se han recibido {live['received_today']}.",'links':[link('Órdenes entregadas','#orders?status=entregado')]}
 if has('recibid','recibieron','ingresad','ingresaron','entraron') and has('hoy'):
  rows=order_rows(c,"substr(o.received_at,1,10)=?",(today,))
  return {'answer':(f"Hoy se recibieron {pl(live['received_today'],'orden','órdenes')}: "+'; '.join(order_line(r) for r in rows)+'.') if rows else 'Hoy todavía no se ha recibido ningún equipo.','links':[link('Ver órdenes','#orders')],'cards':[adi_modes.order_card('Recibidas hoy',rows,live['received_today'],'#orders',f"Hoy se recibieron {pl(live['received_today'],'orden','órdenes')}.")] if rows else []}
 if has('cliente') and has('cuant','total','numero'):
  return {'answer':f"Hay {live['clients']} clientes registrados; {live['clients_review']} tienen la ficha por completar.",'links':[link('Clientes','#clients'),link('Fichas por completar','#clients?filter=review')]}
 found=re.search(r'(?:cliente|buscar?|ordenes de)\s+(?:a\s+|de\s+|llamad[oa]\s+)?([a-z0-9ñ@. ]{3,60})$',q)
 if found and not has('cuant'):
  term=found[1].strip()
  rows=c.execute("SELECT c.id,c.name,c.phone,(SELECT COUNT(*) FROM orders o JOIN devices d ON d.id=o.device_id WHERE d.client_id=c.id) orders FROM clients c WHERE instr(lower(c.name||' '||c.identification||' '||COALESCE(c.phone,'')||' '||COALESCE(c.email,'')||' '||c.trade_name),?)>0 ORDER BY c.name LIMIT 6",(term,)).fetchall()
  if rows:return {'answer':f"Encontré {len(rows)}{' o más' if len(rows)==6 else ''} {'cliente' if len(rows)==1 else 'clientes'} para «{term}»: "+'; '.join(f"{r['name']} ({r['orders']} órdenes)" for r in rows)+'.','links':[link(r['name'][:40],'#clients?id='+str(r['id'])) for r in rows[:4]],'cards':[adi_modes.client_card(term,rows)]}
  return {'answer':f"No encontré clientes que coincidan con «{term}».",'links':[link('Clientes','#clients')]}
 if has('solicitud') and has('cuenta','acceso','usuario'):
  return {'answer':f"Hay {pl(live['accounts_pending'],'solicitud','solicitudes')} de cuenta por revisar.",'links':[link('Usuarios y permisos','#settings?tab=users')]}
 if has('conversacion','chat','asesor'):
  return {'answer':f"Hay {pl(live['chats_waiting'],'conversación','conversaciones')} esperando a un asesor.",'links':[link('Atención en vivo','#live')]}
 factual=admin_answer(c,text)
 if factual:
  links=[link('Agenda de Citas','#appointments')] if 'cita' in q else [link('Mantenimientos','#maintenance')] if 'mantenimiento' in q else [link('Órdenes','#orders?active=1')]
  return {'answer':factual,'links':links}
 if has('cuantas ordenes','total de ordenes','ordenes activas','ordenes hay'):
  return {'answer':f"Hay {pl(live['active'],'orden activa','órdenes activas')} y {pl(live['statuses']['entregado'],'entregada','entregadas')} en total.",'links':[link('Órdenes activas','#orders?active=1')]}
 if has('por cobrar','cartera','cobranza','cuentas pendientes','saldos pendientes','saldo pendiente','nos deben'):
  # ADI 8.0 · Finanzas: cartera real (misma fuente que Facturación › Cartera). Solo lectura.
  import collections_center,quotes
  p=collections_center.portfolio(c,now);k=p['kpis'];usd=lambda cents:quotes.usd(cents or 0)
  late=[it for it in p['items'] if it['state'] in ('pago_vencido','mora_90','compromiso_incumplido')]
  late.sort(key=lambda it:-(it.get('days_overdue') or 0))
  if not p['items']:return {'answer':'No hay saldos pendientes de cobro registrados.','links':[link('Cartera','#invoicing?tab=cartera')]}
  parts=[f"Saldo por cobrar: {usd(k['capital_cents'])} en {pl(len(p['items']),'cuenta','cuentas')}.",
         f"Vencido: {usd(k['overdue_cents'])}"+(f" ({pl(len(late),'cuenta','cuentas')})" if late else '')+'.',f"Pago al retirar el equipo: {usd(k['at_pickup_cents'])}.",
         f"Recuperado este mes: {usd(k['recovered_month_cents'])}."]
  if late:parts.append('Más atrasadas: '+'; '.join(f"{it['code']} · {it['client']} · {usd(it['balance_cents'])}"+(f" · {pl(it['days_overdue'],'día','días')} vencida" if it.get('days_overdue') else '') for it in late[:5])+'.')
  return {'answer':' '.join(parts),'links':[link('Abrir cartera','#invoicing?tab=cartera')]}
 if has('redact','notificacion','mensaje para','correo para'):
  drafted=ask(text,admin=True)
  if drafted:return {'answer':drafted,'links':[],'source':'ia'}
 return {'answer':'Puedo responder con datos reales del sistema sobre: resumen del taller, órdenes en espera, en proceso, vencidas, listas para entregar o por número (PCD-…), presupuestos, recibidas o entregadas hoy, citas de hoy o mañana, mantenimientos, clientes y solicitudes de cuenta. No ejecuto cambios: esos se hacen en cada módulo.','links':[],'source':'guia'}

def ask(text,admin=False,context=None):
 import adi_ai
 # ADI Privacy Guard: no envía secretos ni datos personales completos al proveedor.
 try:
  import adi_privacy_guard as _privacy
  text=_privacy.minimize_text(text)
  if context is not None:context=_privacy.minimize_payload(context)
 except Exception:pass
 api_key=adi_ai.openai_key()
 if not api_key:return None
 session=None if admin else _SESSION.get()
 instructions=(SYSTEM_ADMIN if admin else public_system(_LANG.get()))+(' Contexto validado del sistema: '+json.dumps(context,ensure_ascii=False,default=str)[:6000] if context else '')
 model=os.getenv('OPENAI_MODEL','gpt-4.1-mini')
 # Con una conversación pública: historial de la sesión (contexto y continuidad) y herramientas de consulta de solo lectura.
 history=_history(session) if session else []
 payload={'model':model,'instructions':instructions,'input':history+[{'role':'user','content':text[:3000]}] if session else text[:3000],'max_output_tokens':450 if session else 350}
 if session:payload['tools']=TOOLS
 try:
  for _ in range(MAX_TOOL_ROUNDS+1):
   data=_post(api_key,payload)
   calls=[item for item in data.get('output',[]) if item.get('type')=='function_call']
   if not calls or not session:return _text_of(data)[:2500] or None
   outputs=[{'type':'function_call_output','call_id':call.get('call_id'),'output':json.dumps(run_tool(session,call.get('name'),call.get('arguments')),ensure_ascii=False,default=str)[:12000]} for call in calls]
   payload={'model':model,'instructions':instructions,'previous_response_id':data.get('id'),'input':outputs,'tools':TOOLS,'max_output_tokens':450}
  return _text_of(data)[:2500] or None
 except (OSError,ValueError,KeyError,urllib.error.URLError):return None

# ---- ADI Customer Intelligence: conocimiento comercial y herramientas de solo lectura -------------------------------------------
# El modelo no accede a la base: pide datos con estas herramientas (argumentos validados aquí) y solo recibe información pública
# (nombre, precio de venta, disponibilidad, duración, dispositivos y método de activación). Nunca costos, proveedores ni credenciales.
_SESSION=contextvars.ContextVar('adi_session',default=None)
_LANG=contextvars.ContextVar('adi_lang',default='es-EC')  # idioma ya validado de la respuesta pública en curso (1.5.276)
HISTORY_MESSAGES=12
MAX_TOOL_ROUNDS=4
LICENSE_WORDS=('licencia','antivirus','office','windows','microsoft','m365','365','nod32','eset','kaspersky','norton','mcafee','bitdefender','avast','autodesk','adobe')
REPAIR_WORDS=('repar','arregl','no enciende','no prende','lent','pantalla','virus','formate','mantenimiento','diagnost','bios','impresora','portatil','laptop','computadora','teclado','bateria','cargador','calienta','se apaga','instal')
# 1.5.276 · Las mismas consultas escritas en inglés (con English elegido en la interfaz).
LICENSE_WORDS_EN=('license','licence','software key')
REPAIR_WORDS_EN=('repair','fix','broken','turn on','boot','slow','screen','display','malware','format','maintenance','diagnos','printer','computer','keyboard','battery','charger','overheat','shuts down','shut down','install')

def _term(item):
 return {'mensual':'1 mes','anual':'1 año','bianual':'2 años','trianual':'3 años','perpetua':'perpetua'}.get(item.get('duration') or '') or (('%s meses'%item['duration_months']) if item.get('duration_months') else (item.get('term') or ''))

def license_offer(c,now=None):
 """Licencias activas del catálogo con datos públicos (sin costos ni credenciales). Disponibilidad real según el inventario."""
 import licenses
 out=[]
 for row in licenses.products(c,now or appointments.now()):
  if not row['available'] or not row['managed']:continue
  free=row['stock'].get('disponible',0)
  out.append({'nombre':row['name'],'fabricante':row['brand'] or '','categoria':row['line_label'],'tipo':row['model_label'],'precio':_usd(row['price_cents']),'duracion':_term(row),
              'dispositivos':row['devices'] or None,'disponibilidad':'disponible' if free>0 else 'agotado por el momento','activacion':row['activation_label'] if row.get('activation_method') else ''})
 return out

def service_offer(c):
 """Servicios técnicos del catálogo (con su precio final si está registrado) y los que se reservan en la agenda."""
 import quotes
 catalog=[{'nombre':r['name'],'precio':quotes.usd(r['price_cents']) if not r['tax_pending'] else 'se confirma con un presupuesto'} for r in quotes.catalog(c,only_available=True) if r['category'] not in ('licencia','seguridad')]
 agenda=[{'codigo':s['code'],'nombre':s['label'],'duracion_minutos':s.get('duration_minutes')} for s in appointments.services(c) if s.get('active',1)]
 return catalog,agenda

def _usd(cents):
 import quotes
 return quotes.usd(cents) if cents is not None else 'se confirma con un asesor'

def commercial_knowledge(c):
 """Resumen que acompaña a cada consulta: qué se vende y qué servicios existen, calculado del catálogo vigente (no de un texto fijo)."""
 try:
  offer=license_offer(c);catalog,agenda=service_offer(c)
  return {'licencias':{'se_venden':bool(offer),'categorias':sorted({x['categoria'] for x in offer}),'fabricantes':sorted({x['fabricante'] for x in offer if x['fabricante']}),'productos':len(offer)},
          'servicios_tecnicos':[x['nombre'] for x in catalog][:30],'servicios_reservables':[x['nombre'] for x in agenda]}
 except Exception:
  return {'estado':'No se pudo leer el catálogo en este momento: no niegues productos ni inventes precios; ofrece un asesor.'}

def _fold(text):return plain(str(text or ''))

TOOLS=[
 {'type':'function','name':'consultar_catalogo','strict':True,
  'description':'Busca en el catálogo vigente de PC-DOCTOR S.A. licencias de software o servicios técnicos. Devuelve nombre, precio de venta, disponibilidad real, duración, dispositivos y activación.',
  'parameters':{'type':'object','additionalProperties':False,'required':['tipo','busqueda','dispositivos'],
   'properties':{'tipo':{'type':'string','enum':['licencias','servicios','todo']},'busqueda':{'type':'string','description':'Producto o servicio buscado; vacío para ver todo.'},
                 'dispositivos':{'type':['integer','null'],'description':'Número de equipos que el cliente quiere proteger, si lo indicó.'}}}},
 {'type':'function','name':'consultar_disponibilidad_citas','strict':True,
  'description':'Horas realmente libres en la agenda de citas: de una fecha concreta o las próximas disponibles.',
  'parameters':{'type':'object','additionalProperties':False,'required':['servicio','fecha'],
   'properties':{'servicio':{'type':['string','null'],'description':'Nombre o código del servicio de la agenda.'},'fecha':{'type':['string','null'],'description':'Fecha AAAA-MM-DD, o null para las próximas.'}}}},
 {'type':'function','name':'ofrecer_reserva','strict':True,
  'description':'Muestra al cliente el formulario de reserva del chat (servicio, fecha y hora libres, sus datos y la aceptación de condiciones). No crea la cita: la confirma el cliente y la guarda el sistema.',
  'parameters':{'type':'object','additionalProperties':False,'required':['servicio','fecha','hora'],
   'properties':{'servicio':{'type':['string','null']},'fecha':{'type':['string','null']},'hora':{'type':['string','null']}}}},
]

def _agenda_service(c,value):
 """Servicio de la agenda: primero el código exacto, después el nombre exacto y por último el que contiene la palabra."""
 value=_fold(value);services=appointments.services(c)
 if not value:return None
 for test in (lambda s:value==_fold(s['code']),lambda s:value==_fold(s['label']),lambda s:_fold(s['label']).startswith(value),lambda s:value in _fold(s['label']) or _fold(s['label']) in value):
  found=next((s for s in services if test(s)),None)
  if found:return found
 return None

def run_tool(session,name,raw):
 """Ejecuta una herramienta con argumentos validados. Siempre devuelve un diccionario serializable; nunca lanza al modelo un error interno."""
 c=session['c']
 try:args=json.loads(raw or '{}')
 except ValueError:return {'error':'argumentos_no_validos'}
 if not isinstance(args,dict):return {'error':'argumentos_no_validos'}
 try:
  if name=='consultar_catalogo':
   kind=args.get('tipo') if args.get('tipo') in ('licencias','servicios','todo') else 'todo';words=[w for w in re.findall(r'[a-z0-9]{2,}',_fold(args.get('busqueda'))[:120]) if w not in ('licencia','licencias','de','la','el','para','precio','servicio','servicios')]
   devices=args.get('dispositivos') if isinstance(args.get('dispositivos'),int) and 0<args['dispositivos']<=100 else None
   out={}
   if kind in ('licencias','todo'):
    items=license_offer(c);session['topics'].add('licencias')
    match=[x for x in items if all(w in _fold(' '.join(str(v) for v in x.values())) for w in words)] if words else items
    if devices:match=[x for x in match if not x['dispositivos'] or x['dispositivos']>=devices] or match
    out['licencias']=match[:15];out['licencias_activas_en_total']=len(items)
    # Artículos del catálogo general con el mismo nombre (p. ej., una licencia registrada en «Otro»): se muestran con su precio, sin inventario.
    if words:
     import quotes
     known={x['nombre'] for x in match}
     extra=[{'nombre':r['name'],'precio':quotes.usd(r['price_cents']) if not r['tax_pending'] else 'se confirma con un asesor','disponibilidad':'consultar con un asesor','origen':'catálogo general'}
            for r in quotes.catalog(c,only_available=True) if r['category'] not in ('licencia','seguridad') and r['name'] not in known and all(w in _fold(r['name']) for w in words)]
     if extra:out['otros_articulos_del_catalogo']=extra[:10]
    if words and not match and not out.get('otros_articulos_del_catalogo'):out['nota']='No hay un producto con ese nombre en el catálogo; ofrece las licencias disponibles o un asesor.'
   if kind in ('servicios','todo'):
    catalog,agenda=service_offer(c);session['topics'].add('servicios')
    out['servicios']=[x for x in catalog if all(w in _fold(x['nombre']) for w in words)][:15] if words else catalog[:20]
    out['servicios_reservables_en_la_agenda']=[x['nombre'] for x in agenda]
   return out
  if name=='consultar_disponibilidad_citas':
   session['topics'].add('cita');service=_agenda_service(c,args.get('servicio'))
   day=str(args.get('fecha') or '')
   if day:
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day):return {'error':'fecha_no_valida'}
    code=(service or {}).get('code') or next((s['code'] for s in appointments.services(c) if s.get('active',1)),'')
    slots=[slot['time'] for slot in appointments.available_slots(c,day,code)]
    return {'servicio':(service or {}).get('label',''),'fecha':day,'horas_libres':slots[:12] or [],'nota':'' if slots else 'Ese día no tiene horas libres.'}
   return {'proximos_espacios':[{'fecha':x['fecha'] if 'fecha' in x else '','texto':x['texto'],'servicio':x['servicio']} for x in next_slots(c)] or 'sin espacios libres en los próximos días'}
  if name=='ofrecer_reserva':
   service=_agenda_service(c,args.get('servicio'));day=str(args.get('fecha') or '');hour=str(args.get('hora') or '')
   session['action']={'type':'booking','service':(service or {}).get('code',''),'date':day if re.fullmatch(r'\d{4}-\d{2}-\d{2}',day) else '','time':hour if re.fullmatch(r'\d{2}:\d{2}',hour) else ''}
   session['topics'].add('cita')
   return {'ok':True,'mensaje':'Se muestra al cliente el formulario de reserva del chat. La cita existirá cuando el cliente la confirme y el sistema le entregue su código.'}
 except Exception as error:
  print('adi-tool',name,type(error).__name__,flush=True)
  return {'error':'consulta_no_disponible','mensaje':'No se pudo consultar en este momento. No niegues el producto ni inventes datos: ofrece un asesor.'}
 return {'error':'herramienta_desconocida'}

def _history(session):
 """Mensajes previos de esta conversación (cliente y ADI/asesor) para que el modelo mantenga el contexto."""
 rows=session['c'].execute("SELECT author,content FROM adi_messages WHERE conversation_id=? AND visibility='public' AND author IN ('client','adi','operator') ORDER BY id DESC LIMIT ?",(session['conversation_id'],HISTORY_MESSAGES+1)).fetchall()
 rows=list(reversed(rows))
 # El último mensaje del cliente es el que se está respondiendo: va aparte.
 if rows and rows[-1]['author']=='client':rows=rows[:-1]
 return [{'role':'user' if r['author']=='client' else 'assistant','content':str(r['content'])[:1500]} for r in rows]

def _post(api_key,payload):
 req=urllib.request.Request('https://api.openai.com/v1/responses',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+api_key,'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=15) as response:return json.loads(response.read(200000))

def _text_of(data):
 parts=[]
 for item in data.get('output',[]):
  if item.get('type')=='message':parts.extend(part.get('text','') for part in item.get('content',[]) if part.get('type')=='output_text')
 return ' '.join(parts).strip()

def intent_of(text):
 q=plain(text)
 if any(w in q for w in LICENSE_WORDS+LICENSE_WORDS_EN):return 'licencias'
 if re.search(r'\b(pcd|op)-\d|mi orden|estado de mi|mi equipo ya|seguimiento|my order|order status|repair status|tracking',q):return 'orden'
 if re.search(r'cita|agend|reserv|turno|appointment|book|schedul',q):return 'cita'
 if any(w in q for w in REPAIR_WORDS+REPAIR_WORDS_EN):return 'reparacion'
 if re.search(r'asesor|humano|persona|hablar con|advisor|agent|human|real person|talk to|speak to|support',q):return 'asesor'
 return ''

SUGGESTIONS={'licencias':['licencias','cita','asesor'],'reparacion':['servicios','cita','asesor'],'cita':['cita','servicios'],'orden':['reparacion','asesor'],'servicios':['servicios','cita','asesor']}

def catalog_prices(c,text,limit=25):
 """Servicios y productos disponibles del catálogo con su precio final (IVA incluido). Primero los que coinciden con la consulta."""
 import quotes
 words=[w for w in re.findall(r'[a-záéíóúñ0-9]{4,}',plain(text)) if w not in ('precio','cuanto','cuesta','costo','valor','tarifa','servicio','servicios','quiero','tienen','cobran')]
 rows=[r for r in quotes.catalog(c,only_available=True) if not r['tax_pending']]
 score=lambda r:sum(1 for w in words if w in plain(r['name']+' '+(r['description'] or '')))
 rows.sort(key=lambda r:-score(r))
 return [{'nombre':r['name'],'precio':quotes.usd(r['price_cents'])} for r in rows[:limit]] or 'sin precios registrados'

def _dot(text):
 return text if text.endswith('.') else text+'.'

def agenda_url():
 """URL canónica pública de la Agenda de Citas de Órdenes Pro."""
 return 'https://ordenes-pro.ecuadorpcdoctor.com/citas'

def hours_facts(c,now=None):
 """Horarios vigentes leídos del sistema en cada consulta: atención presencial (y si está abierta ahora), franjas de la Agenda de Citas y atención virtual."""
 import business_hours
 from reception import ECUADOR_TZ
 from datetime import datetime
 info=business_hours.public(c,now or datetime.now(ECUADOR_TZ));agenda=schedule_text(appointments.settings(c)['hours'])
 config=business_hours.get(c);limits=business_hours.limits_text(config)
 # No se citan las franjas internas de la agenda como «horario»: las horas concretas se consultan siempre en la disponibilidad real.
 return {'zona_horaria':'America/Guayaquil (Ecuador)','hoy':info['today'],'hora_actual':info['now'],'atencion_presencial':info['presencial'] or 'sin horario presencial configurado','estado_presencial_ahora':info['status']['label'],
         'cierres_extraordinarios':[item['date']+(' ('+item['note']+')' if item['note'] else '') for item in info['closures']],
         'solicitud_de_citas':(_dot('Las solicitudes de cita en línea se reciben: '+limits)+' Esa hora límite es para enviar la solicitud; no significa que haya técnicos atendiendo hasta entonces.') if limits else 'Las solicitudes de cita en línea se reciben a cualquier hora.',
         'citas':'Las citas se atienden dentro del horario presencial y solo en las horas que la agenda tenga libres; se reservan y confirman en '+agenda_url()+'.','url_agenda_citas':agenda_url(),
         'atencion_virtual':info['virtual_message'] or 'No disponible','asesores_humanos':'Los asesores responden en el horario de atención presencial; fuera de ese horario la solicitud queda registrada.'}

def booking_link(day,hour,service):
 """Enlace interno que abre la Agenda de Citas con fecha, hora y servicio ya elegidos. El chat lo muestra como botón «Reservar…».
 No reserva nada: el cliente completa sus datos y consentimientos en /citas, y la disponibilidad se vuelve a comprobar al confirmar."""
 return agenda_url()+'?fecha=%s&hora=%s&servicio=%s'%(day,hour,service)

def next_slots(c,limit=3):
 """Próximas horas realmente libres en la agenda (el mismo cálculo que usa la página de reservas), para un diagnóstico o el primer servicio activo."""
 from datetime import timedelta
 service=c.execute("SELECT code,label FROM appointment_services WHERE active=1 ORDER BY (code='diagnostico') DESC,rowid LIMIT 1").fetchone()
 if not service:return []
 found=appointments.alternatives(c,(appointments.now().date()+timedelta(days=1)).isoformat(),service['code'],'',False,limit)
 return [{'servicio':service['label'],'fecha':item['date'],'hora':item['time'],'enlace':booking_link(item['date'],item['time'],service['code']),'texto':item['date'][8:]+'/'+item['date'][5:7]+' a las '+appointments.clock12(item['time'])} for item in found]

def hours_answer(c,now=None,topic=''):
 """Respuesta breve sobre horarios, sin IA: distingue atención presencial, solicitud de citas y atención virtual."""
 facts=hours_facts(c,now);presencial=_dot('Atención presencial (hora de Ecuador): '+facts['atencion_presencial'])+' '+_dot(facts['estado_presencial_ahora'])
 if topic=='virtual':return (facts['atencion_virtual'] if facts['atencion_virtual']!='No disponible' else 'La atención virtual no está activa en este momento.')+' '+_dot('La atención presencial es: '+facts['atencion_presencial'])
 if topic=='solicitud':return facts['solicitud_de_citas']+' '+facts['citas']
 lines=[presencial,facts['solicitud_de_citas'],facts['citas']]
 if facts['atencion_virtual']!='No disponible':lines.append(facts['atencion_virtual'])
 return ' '.join(lines)

def requested_slot(text,now=None):
 """Fecha y hora que pide el cliente en frases como «mañana a las 10:00 a. m.» o «hoy a las 4 de la tarde». Devuelve (fecha, 'HH:MM') o None."""
 from datetime import timedelta
 q=plain(text);base=(now or appointments.now()).astimezone(appointments.TZ).date();rest=q.replace('de la manana','')
 day=base+timedelta(days=2) if re.search(r'pasado manana|day after tomorrow',rest) else base+timedelta(days=1) if re.search(r'\b(manana|tomorrow)\b',rest) else base if re.search(r'\b(hoy|today)\b',rest) else None
 match=re.search(r'\b(\d{1,2})(?:[:.h](\d{2}))?\s*(a\.?\s?m\b\.?|p\.?\s?m\b\.?|de la manana|de la tarde|de la noche|in the morning|in the afternoon|in the evening|horas|hrs|o\'?clock)?',q)
 if not match or day is None:return None
 hour,minute,suffix=int(match[1]),int(match[2] or 0),(match[3] or '').replace(' ','').replace('.','')
 if suffix in ('pm','delatarde','delanoche','intheafternoon','intheevening') and hour<12:hour+=12
 if suffix=='am' and hour==12:hour=0
 if not (0<=hour<24 and 0<=minute<60) or not (match[2] or match[3]):return None
 return day.isoformat(),'%02d:%02d'%(hour,minute)

def slot_answer(c,text,now=None,lang='es-EC'):
 """Comprueba en la agenda real la hora que pide el cliente. No reserva nada: la cita se confirma en /citas."""
 wanted=requested_slot(text,now)
 if not wanted:return None
 day,hour=wanted;service=c.execute("SELECT code,label FROM appointment_services WHERE active=1 ORDER BY (code='diagnostico') DESC,rowid LIMIT 1").fetchone()
 if not service:return None
 if english(lang):return slot_answer_en(c,day,hour,service)
 label=day[8:]+'/'+day[5:7]+' a las '+appointments.clock12(hour)
 try:free=[item['time'] for item in appointments.available_slots(c,day,service['code'])]
 except ValueError:free=[]
 if hour in free:return 'El '+label+' está libre en este momento para '+service['label'].lower()+'. Toca para reservarlo:\n'+booking_link(day,hour,service['code'])+'\nCompletarás tus datos en la Agenda de Citas; la cita queda confirmada cuando el sistema te muestra su código.'
 options=appointments.alternatives(c,day,service['code'],hour,False,3) or appointments.alternatives(c,day,service['code'],'',False,3)
 if options:return 'El '+label+' no está disponible. Opciones libres más próximas (toca una para reservarla):\n'+'\n'.join(booking_link(item['date'],item['time'],service['code']) for item in options)+'\nTambién puedes elegir otra fecha en '+agenda_url()+'.'
 return 'El '+label+' no está disponible y no veo espacios libres en los próximos días. Un asesor puede ayudarte: usa «Contactar soporte técnico».'

def reply(c,text,admin=False,context=None,conversation_id=None,session=None,lang='es-EC'):
 """Respuesta de ADI. `session` (si se pasa un diccionario) recibe la acción propuesta (formulario de reserva) y las sugerencias del chat."""
 if session is not None:session.update(c=c,conversation_id=conversation_id,action=None,topics=set())
 channel=(session or {}).get('channel')
 booking=not admin and channel in ('web','whatsapp') and re.search(r'\b(quiero|deseo|necesito|quisiera|me gustaria|ayudame a|ayudarme a|agendar|reservar|book|schedule)\b.{0,60}\b(cita|turno|appointment)\b',plain(text))
 if admin:
  factual=admin_answer(c,text)
  if factual:return factual
 # Una fecha y hora concretas se responden con la comprobación real de la agenda, sin pasar por el modelo: así nunca se inventa ni se
 # niega una disponibilidad. (En producción el modelo llegó a decir que una hora libre no lo estaba.)
 if not admin:
  try:
   checked=slot_answer(c,text,lang=lang if not admin else 'es-EC')
   if checked:return agenda_links(checked,channel,lang)
  except Exception:pass
 if booking and channel=='web':
  result=run_tool(session,'ofrecer_reserva','{"servicio":null,"fecha":null,"hora":null}')
  if result.get('ok'):
   if english(lang):return 'Choose a service, date and available time in the booking form. Your appointment is confirmed when you receive its code.'
   return 'Elige el servicio, la fecha y una hora disponible en el formulario de reserva. La cita se confirma cuando recibas el código.'
 if booking and channel=='whatsapp':
  try:
   slots=next_slots(c)
  except Exception:
   slots=[]
  if english(lang):
   answer='Check available times and book your appointment at '+agenda_url()+'. You will receive a code when you complete and confirm the form.'
   heading='Next available times:'
  else:
   answer='Puedes consultar horarios y solicitar tu cita en '+agenda_url()+'. Recibirás el código cuando completes y confirmes el formulario.'
   heading='Próximos horarios libres:'
  if slots:
   answer+='\n\n'+heading+'\n'+'\n'.join(item['enlace'] for item in slots)
  return agenda_links(answer,channel,lang)
 # Los horarios vigentes viajan siempre como contexto validado: ADI no usa horarios escritos de memoria.
 if not admin:
  try:
   context=dict(context or {},horarios_vigentes=hours_facts(c),url_agenda_citas=agenda_url(),conocimiento_comercial=commercial_knowledge(c))
   # Precios: solo los registrados en el catálogo (con IVA incluido); ADI no calcula ni promete otros.
   if re.search(r'precio|cu[aá]nto|cuesta|costo|valor|tarifa|cobr|servicio|price|cost|how much|fee|charge|service',plain(text)):context['precios_registrados_iva_incluido']=catalog_prices(c,text)
   # Horas libres solo cuando se habla de una cita (no al preguntar por licencias «disponibles»).
   if wants_slots(text) and intent_of(text)!='licencias':context['proximos_espacios_libres_en_la_agenda']=next_slots(c) or 'sin espacios libres en los próximos días';context['como_reservar']='La reserva se hace y se confirma en /citas; ADI no confirma citas por sí misma.'
  except Exception:pass
 token=_SESSION.set(session if (session is not None and conversation_id) else None)
 lang='es-EC' if admin else language(lang);lang_token=_LANG.set(lang)
 try:answer=ask(text,admin,context) or (fallback_en(c,text,session) if english(lang) else fallback(c,text,session))
 finally:_SESSION.reset(token);_LANG.reset(lang_token)
 if session is not None:
  topic=intent_of(text) or next(iter(session['topics']),'')
  session['suggestions']=SUGGESTIONS.get(topic,[])
 # Si el cliente quiere una cita, la respuesta termina con los próximos horarios realmente libres como botones de reserva.
 # Se añaden aquí, desde la agenda, para que no dependan de lo que redacte el modelo.
 if not admin and isinstance(context,dict) and isinstance(context.get('proximos_espacios_libres_en_la_agenda'),list) and '/citas?fecha=' not in answer:
  answer=answer.rstrip()+('\nNext available times (tap one to book it):\n' if english(lang) else '\nPróximos horarios libres (toca uno para reservarlo):\n')+'\n'.join(item['enlace'] for item in context['proximos_espacios_libres_en_la_agenda'])
 return agenda_links(answer,(session or {}).get('channel',''),lang) if not admin else answer

SLOT_WORDS=re.compile(r'\b(citas?|agend\w*|reserv\w*|turnos?|disponib\w*|appointments?|book|booking|schedul\w*|availab\w*)\b')

def wants_slots(text):
 """¿El cliente habla de una cita? Solo palabras completas («facebook» no cuenta como «book») y nunca un mensaje que es solo un enlace."""
 q=plain(text);bare=re.sub(r'https?://\S+','',q)
 return bool(SLOT_WORDS.search(bare))

AGENDA_LINK=re.compile(r'(?:https?://[A-Za-z0-9.-]+(?::\d+)?|(?<![\w.:/-]))/citas(\?fecha=(\d{4})-(\d{2})-(\d{2})&hora=(\d{2}):(\d{2})&servicio=[a-z0-9_-]{1,40})?(?![\w?=&/-])')

def agenda_links(answer,channel='',lang='es-EC'):
 """Enlaces de la agenda siempre con la dirección real del sistema (el modelo llegó a inventar otro dominio) y, en WhatsApp, cada horario
 en su propia línea con fecha y hora legibles. En el chat web el widget convierte cada enlace en un botón «Reservar»."""
 base=agenda_url()
 fixed=AGENDA_LINK.sub(lambda m:base+(m[1] or ''),answer or '')
 if channel!='whatsapp':return fixed
 en=english(lang)
 def label(m):
  from datetime import date
  try:d=date(int(m[2]),int(m[3]),int(m[4]))
  except ValueError:return m[0]
  day=('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')[d.weekday()] if en else DAYS[d.weekday()].capitalize()
  h=int(m[5]);clock='%d:%s %s'%((h%12) or 12,m[6],('AM' if h<12 else 'PM') if en else ('a. m.' if h<12 else 'p. m.'))
  action='Book' if en else 'Reservar'
  return '• %s %s %s/%s · %s\n  %s'%(action,day,m[4],m[3],clock,base+m[1])
 lines=[]
 for line in fixed.split('\n'):
  m=AGENDA_LINK.fullmatch(line.strip())
  lines.append(label(m) if m and m[1] else line)
 return '\n'.join(lines)

DAYS=('lunes','martes','miércoles','jueves','viernes','sábado','domingo')

def plain(text):
 import unicodedata
 return ''.join(ch for ch in unicodedata.normalize('NFD',text.casefold()) if not unicodedata.combining(ch))

def schedule_text(hours):
 """Agrupa días consecutivos con el mismo horario configurado en la agenda."""
 groups=[]
 for item in sorted((h for h in hours if h['enabled']),key=lambda h:h['weekday']):
  span=(item['start_time'],item['end_time'])
  if groups and groups[-1][2]==span and groups[-1][1]==item['weekday']-1:groups[-1][1]=item['weekday']
  else:groups.append([item['weekday'],item['weekday'],span])
 return '; '.join((DAYS[a] if a==b else DAYS[a]+' a '+DAYS[b])+' de '+span[0]+' a '+span[1] for a,b,span in groups)

def fallback(c,text,session=None):
 """Respuestas sin IA externa: solo datos configurados en el sistema, sin precios, diagnósticos ni plazos inventados."""
 import corporate
 q=plain(text);words=set(re.findall(r'[a-z0-9]+',q));company=corporate.settings();cfg=appointments.settings(c)
 has=lambda *keys:any(k in q for k in keys)
 if 'estado' in q or 'orden' in q or 'pcd-' in q or has('mi equipo','mi reparacion','seguimiento'):
  return ORDER_CHECK_HINT
 if has('virtual','medianoche','madrugada','24 horas','las 24'):return hours_answer(c,topic='virtual')
 if any(w in q for w in LICENSE_WORDS):
  # Licencias: lo que hay de verdad en el catálogo (precio de venta y disponibilidad). Si no se puede consultar, se dice; nunca se niega.
  try:items=license_offer(c)
  except Exception:return 'Sí comercializamos licencias originales, pero en este momento no puedo comprobar precios ni disponibilidad. Un asesor puede confirmártelos: pulsa «Hablar con un asesor».'
  if not items:return 'En este momento no tengo licencias publicadas en el catálogo. Un asesor puede confirmarte si conseguimos la que necesitas: pulsa «Hablar con un asesor».'
  words=[w for w in re.findall(r'[a-z0-9]{3,}',q) if w in ' '.join(_fold(' '.join([x['nombre'],x['fabricante'],x['categoria']])) for x in items) and w not in ('licencia','licencias','tienen','venden')]
  match=[x for x in items if all(w in _fold(' '.join([x['nombre'],x['fabricante'],x['categoria']])) for w in words)] if words else items
  shown=(match or items)[:6]
  lines=['• '+x['nombre']+' · '+x['precio']+(' · '+x['duracion'] if x['duracion'] else '')+(' · %d dispositivo%s'%(x['dispositivos'],'' if x['dispositivos']==1 else 's') if x['dispositivos'] else '')+' · '+x['disponibilidad'] for x in shown]
  head='¡Claro! En '+company['name']+' vendemos licencias originales de '+', '.join(sorted({x['categoria'].lower() for x in items}))+'.' if not words or not match else 'Esto es lo que tenemos:'
  return head+'\n'+'\n'.join(lines)+'\n¿Quieres que te ayude a reservar una cita para la compra o prefieres hablar con un asesor?'
 greeted=bool(session and session.get('conversation_id') and c.execute("SELECT COUNT(*) FROM adi_messages WHERE conversation_id=? AND author='adi'",(session['conversation_id'],)).fetchone()[0])
 if has('cita','agendar','agenda','reservar','reserva','turno'):
  checked=slot_answer(c,text)
  if checked:return checked
  if has('hasta que hora','hasta cuando','limite','solicitar'):return hours_answer(c,topic='solicitud')
  # Solo se ofrecen horas que la agenda tiene libres en este momento; la reserva se confirma en /citas, que vuelve a comprobarlas.
  slots=next_slots(c)
  free=' Próximos espacios libres para '+slots[0]['servicio'].lower()+': '+_dot('; '.join(item['texto'] for item in slots)) if slots else ' En este momento no veo espacios libres en los próximos días.'
  return 'Puedes reservar tu cita en línea en '+agenda_url()+': elige el servicio, la fecha y una hora disponible.'+free+' La cita queda confirmada cuando el sistema te muestra su código.'
 if has('precio','costo','cuanto cuesta','cuanto vale','cuanto sale','cotiza','presupuesto','tarifa') or words&{'valor','vale','cobran'}:
  return 'El valor depende de la revisión técnica del equipo, por eso no puedo darte un precio por este medio. Puedes agendar un diagnóstico en '+agenda_url()+' o pedir que un asesor te contacte con el botón «Contactar soporte técnico».'
 if has('garantia'):
  return 'Las condiciones de garantía dependen del servicio realizado y constan en las condiciones de tu orden. Un asesor puede confirmarte tu caso: usa «Contactar soporte técnico».'
 if has('horario','abren','abierto','atienden','domingo','sabado','feriado') or words&{'hora','horas'}:
  return hours_answer(c)
 if has('contacto','whatsapp','telefono','llamar','correo','email','escribir'):
  return 'Puedes escribirnos por WhatsApp al '+company['whatsapp']+' o al correo '+company['support_email']+'. También puedo pasarte con un asesor en este chat.'
 if has('donde','direccion','ubicacion','ubicados','llegar') or words&{'local'}:
  return 'Para confirmar la dirección y cómo llegar, escríbenos por WhatsApp al '+company['whatsapp']+' o solicita un asesor en este chat.'
 if has('asesor','humano','persona','tecnico','alguien','operador'):
  return 'Con gusto. Pulsa «Contactar soporte técnico» y una persona del equipo continuará la conversación en este mismo chat.'
 if has('servicio','reparacion','reparar','arreglar','diagnostico','mantenimiento','bios','impresora','laptop','portatil','computadora','formatear','virus','pantalla','lento','no enciende','no prende') or words&{'pc'}:
  services=', '.join(item['label'].lower() for item in cfg['services'] if item.get('active',1))
  return company['name']+' ofrece diagnóstico y reparación de portátiles, computadoras e impresoras, mantenimiento preventivo, programación de BIOS y reparación electrónica.'+(' En la agenda puedes reservar: '+services+'.' if services else '')+' El diagnóstico exacto requiere revisar el equipo; reserva en '+agenda_url()+'.'
 if words&{'gracias','agradezco','genial','perfecto','excelente'}:
  return 'Con gusto. Si necesitas algo más, aquí estoy.'
 if words&{'adios','chao','chau'} or has('hasta luego','nos vemos'):
  return company['thanks']+' Que tengas un buen día.'
 if words&{'hola','buenas','buenos','saludos','hey','ola'} and not greeted:
  return 'Hola, soy ADI, asistente virtual de '+company['name']+' Puedo ayudarte con servicios, citas, horarios, contacto y el estado de tu orden. ¿Qué necesitas?'
 return 'Soy ADI, asistente virtual de '+company['name']+' Puedo orientarte sobre servicios, citas, horarios, contacto y el estado de tu orden. Para una evaluación o presupuesto, el equipo técnico debe revisar el caso; si lo prefieres, solicita un asesor.'


# ---- Respuestas sin IA en inglés (1.5.276) -------------------------------------------------------------------------------------
# Solo se usan con English elegido y sin IA disponible. Mismos datos reales que las respuestas en español (agenda, horarios, catálogo,
# contacto): ningún precio, plazo ni diagnóstico inventado. Los nombres propios de productos y la configuración escrita por
# administración (mensajes libres) no se traducen automáticamente: se usan frases fijas equivalentes.
SERVICES_EN={'diagnostico':'technical diagnosis','portatiles':'laptop repair','computadoras':'computer repair','mantenimiento':'preventive maintenance','correctivo':'corrective maintenance',
 'bios':'BIOS programming and recovery','electronica':'electronic repair','impresoras':'printer service','otros':'other technical services','retiro':'equipment pickup','remota':'remote administration service',
 'licencia':'software license purchase','antivirus':'antivirus installation and setup','virus':'virus and malware removal','datos':'data recovery and backup','pantallas':'screen replacement',
 'bisagras':'hinge repair','redes':'network and Wi-Fi setup','sistema_operativo':'Windows and operating system installation','playstation':'PlayStation console maintenance',
 'bios_actualizacion':'BIOS update','bios_clave':'BIOS password recovery','bios_corrupta':'corrupted BIOS repair','bios_desbloqueo':'BIOS unlock'}
LICENSE_CATEGORIES_EN={'antivirus':'antivirus','microsoft':'Microsoft','windows':'Windows','office':'Microsoft Office','m365':'Microsoft 365'}

def clock_en(value):
 hour,minute=(int(part) for part in value.split(':'));return '%d:%02d %s'%(hour%12 or 12,minute,'AM' if hour<12 else 'PM')
def date_en(day):return day[5:7]+'/'+day[8:10]
def service_en(row):return SERVICES_EN.get(row['code']) or row['label']

def hours_facts_en(c,now=None):
 """Horarios en inglés para ADI: los mismos que muestra la Agenda de Citas (business_hours.public_en)."""
 import business_hours
 from reception import ECUADOR_TZ
 from datetime import datetime
 info=business_hours.public_en(c,now or datetime.now(ECUADOR_TZ))
 return {'presencial':info['presencial'],'status':info['status']['label'],'limits':info['request_limits'],'virtual':info['virtual'],'url_agenda_citas':agenda_url()}

def hours_answer_en(c,now=None,topic=''):
 facts=hours_facts_en(c,now)
 inperson=('In-person service (Ecuador time): '+facts['presencial']+'.' if facts['presencial'] else 'In-person service hours are not configured.')+' '+facts['status']+'.'
 requests=('Online appointment requests are accepted '+facts['limits']+'. That deadline is for sending the request; it does not mean technicians are available until then.') if facts['limits'] else 'Online appointment requests are accepted at any time.'
 appointments_text='Appointments are handled during in-person hours, only at times the schedule shows as available; they are booked and confirmed at '+agenda_url()+'.'
 virtual='Virtual assistance is available 24/7 through ADI, our intelligent assistant.'
 if topic=='virtual':return (virtual if facts['virtual'] else 'Virtual assistance is not active right now.')+' '+inperson
 if topic=='solicitud':return requests+' '+appointments_text
 return ' '.join([inperson,requests,appointments_text]+([virtual] if facts['virtual'] else []))

def slot_answer_en(c,day,hour,service):
 label=date_en(day)+' at '+clock_en(hour)
 try:free=[item['time'] for item in appointments.available_slots(c,day,service['code'])]
 except ValueError:free=[]
 if hour in free:return label+' is currently available for '+service_en(service)+'. Tap to book it:\n'+booking_link(day,hour,service['code'])+'\nYou will enter your details in the Appointment Scheduler; the appointment is confirmed when the system shows you its code.'
 options=appointments.alternatives(c,day,service['code'],hour,False,3) or appointments.alternatives(c,day,service['code'],'',False,3)
 if options:return label+' is not available. Closest open times (tap one to book it):\n'+'\n'.join(booking_link(item['date'],item['time'],service['code']) for item in options)+'\nYou can also choose another date at '+agenda_url()+'.'
 return label+' is not available and I do not see open times in the coming days. An advisor can help you: use “Contact Technical Support”.'

def fallback_en(c,text,session=None):
 """Equivalente en inglés de `fallback`: reconoce la consulta escrita en inglés o en español y responde en inglés."""
 import corporate
 q=plain(text);words=set(re.findall(r'[a-z0-9]+',q));company=corporate.settings()
 has=lambda *keys:any(k in q for k in keys)
 if has('estado','orden','pcd-','mi equipo','mi reparacion','seguimiento','my order','order status','order number','repair status','tracking','my device','my repair','my computer ready','is my'):return ORDER_CHECK_HINT_EN
 if has('virtual','midnight','24 hours','24/7','medianoche','madrugada','24 horas'):return hours_answer_en(c,topic='virtual')
 if any(w in q for w in LICENSE_WORDS+LICENSE_WORDS_EN):
  try:items=license_offer(c)
  except Exception:return 'Yes, we sell genuine software licenses, but I cannot check prices or availability right now. An advisor can confirm them for you: tap “Talk to an Advisor”.'
  if not items:return 'There are no licenses published in the catalog right now. An advisor can confirm whether we can get the one you need: tap “Talk to an Advisor”.'
  terms=[w for w in re.findall(r'[a-z0-9]{3,}',q) if w in ' '.join(_fold(' '.join([x['nombre'],x['fabricante'],x['categoria']])) for x in items) and w not in ('license','licenses','licencia','licencias','tienen','venden','have','sell')]
  match=[x for x in items if all(w in _fold(' '.join([x['nombre'],x['fabricante'],x['categoria']])) for w in terms)] if terms else items
  shown=(match or items)[:6]
  price=lambda value:value.replace('.','\x00').replace(',','.').replace('\x00',',')
  term=lambda value:{'1 mes':'1 month','1 año':'1 year','2 años':'2 years','3 años':'3 years','perpetua':'perpetual'}.get(value) or re.sub(r'^(\d+) meses$',r'\1 months',value)
  lines=['• '+x['nombre']+' · '+price(x['precio'])+(' · '+term(x['duracion']) if x['duracion'] else '')+(' · %d device%s'%(x['dispositivos'],'' if x['dispositivos']==1 else 's') if x['dispositivos'] else '')+' · '+('available' if x['disponibilidad']=='disponible' else 'out of stock for now') for x in shown]
  head='Of course! At '+company['name']+' we sell genuine software licenses.' if not terms or not match else 'Here is what we have:'
  return head+'\n'+'\n'.join(lines)+'\nWould you like help booking an appointment for the purchase, or would you rather talk to an advisor?'
 greeted=bool(session and session.get('conversation_id') and c.execute("SELECT COUNT(*) FROM adi_messages WHERE conversation_id=? AND author='adi'",(session['conversation_id'],)).fetchone()[0])
 if has('cita','agendar','agenda','reservar','reserva','turno','appointment','book','schedule a','schedule an','reservation'):
  checked=slot_answer(c,text,lang='en-US')
  if checked:return checked
  if has('deadline','until what time','latest time','hasta que hora','limite'):return hours_answer_en(c,topic='solicitud')
  slots=next_slots(c)
  service=c.execute("SELECT code,label FROM appointment_services WHERE active=1 ORDER BY (code='diagnostico') DESC,rowid LIMIT 1").fetchone()
  free=(' Next open times for '+service_en(service)+': '+'; '.join(date_en(item['fecha'])+' at '+clock_en(item['hora']) for item in slots)+'.') if slots and service else ' I do not see open times in the coming days right now.'
  return 'You can book your appointment online at '+agenda_url()+': choose the service, the date and an available time.'+free+' The appointment is confirmed when the system shows you its code.'
 if has('price','cost','how much','quote','estimate','fee','precio','costo','cuanto','presupuesto','tarifa'):
  return 'The cost depends on the technical inspection of the device, so I cannot give you a price here. You can book a diagnosis at '+agenda_url()+' or ask an advisor to contact you with the “Contact Technical Support” button.'
 if has('warranty','guarantee','garantia'):
  return 'Warranty terms depend on the service performed and are stated in your order conditions. An advisor can confirm your case: use “Contact Technical Support”.'
 if has('hour','open','close','schedule','sunday','saturday','holiday','horario','abren','atienden'):return hours_answer_en(c)
 if has('contact','whatsapp','phone','call','email','e-mail','write','telefono','correo'):
  return 'You can message us on WhatsApp at '+company['whatsapp']+' or email '+company['support_email']+'. I can also connect you with an advisor in this chat.'
 if has('where','address','location','located','directions','donde','direccion','ubicacion'):
  return 'To confirm our address and directions, message us on WhatsApp at '+company['whatsapp']+' or request an advisor in this chat.'
 if has('advisor','agent','human','person','someone','operator','technician','asesor','humano','persona'):
  return 'Of course. Tap “Contact Technical Support” and a member of our team will continue the conversation in this same chat.'
 if has('service','repair','fix','diagnos','maintenance','bios','printer','laptop','computer','format','virus','screen','slow','turn on','boot','servicio','reparacion','reparar','mantenimiento') or words&{'pc'}:
  services=', '.join(service_en(item) for item in appointments.settings(c)['services'] if item.get('active',1))
  return company['name']+' offers diagnosis and repair of laptops, computers and printers, preventive maintenance, BIOS programming and electronic repair.'+(' In the scheduler you can book: '+services+'.' if services else '')+' An exact diagnosis requires inspecting the device; book at '+agenda_url()+'.'
 if words&{'thanks','thank','great','perfect','excellent','gracias','perfecto','excelente'}:return 'You are welcome. If you need anything else, I am here.'
 if words&{'bye','goodbye','adios','chao'} or has('see you','hasta luego'):return 'Thank you for contacting '+company['name']+'. Have a great day.'
 if words&{'hello','hi','hey','greetings','hola','buenas'} or has('good morning','good afternoon','good evening'):
  if not greeted:return "Hello! I'm ADI, your virtual assistant at "+company['name']+" I can help you with services, appointments, hours, contact details and your order status. What do you need?"
 return "I'm ADI, the virtual assistant at "+company['name']+" I can guide you on services, appointments, hours, contact details and your order status. For an evaluation or a quote, our technical team needs to review the case; if you prefer, request an advisor."

