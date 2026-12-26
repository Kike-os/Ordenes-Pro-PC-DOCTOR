'use strict';
// Chat flotante de ADI: asistente virtual y relevo real a un asesor. Compartido por el panel y la Agenda de Citas.
// 1.5.276 · Bilingüe: sigue el idioma de la interfaz (i18n.js) al instante y envía el idioma elegido con cada mensaje; el servidor lo valida
// y redacta la respuesta en ese idioma. Los mensajes ya enviados conservan su texto original.
(()=>{
 const root=document.getElementById('adi-widget');if(!root||root.dataset.ready)return;root.dataset.ready='true';
 const $=id=>document.getElementById(id),toggle=$('adi-toggle'),panel=$('adi-panel'),list=$('adi-messages'),form=$('adi-form'),input=$('adi-input'),submit=form.querySelector('button'),human=$('adi-human'),status=$('adi-status'),quick=$('adi-quick'),badge=$('adi-unread'),more=$('adi-more'),menu=$('adi-menu');
 const dashboard=document.body.dataset.page==='dashboard',prefsKey='ordenes-pro:adi-chat';
 {const orb=toggle.querySelector('.adi-orb');if(orb&&!orb.querySelector('.adi-orb-label')){const label=document.createElement('b');label.className='adi-orb-label';label.textContent='ADI';orb.append(label);for(const name of ['adi-level','adi-halo']){const piece=document.createElement('i');piece.className=name;piece.setAttribute('aria-hidden','true');toggle.prepend(piece);}}
  // Equipos modestos: menos efectos (sin desenfoques ni ondas interiores) para que la esfera no reste fluidez.
  if((navigator.hardwareConcurrency&&navigator.hardwareConcurrency<=2)||(navigator.deviceMemory&&navigator.deviceMemory<=2))root.classList.add('adi-lite');}
 // Modo administración (solo en el panel, con sesión de administración): ADI consulta los datos reales del taller por /api/adi/admin
 // (solo lectura, con permisos en el servidor). No usa la conversación de clientes, ni el relevo a un asesor ni las reservas.
 let staff=null,adminConv='',adminSeq=0,alertsShown=false;
 let lastId=0,busy=false,state='adi',transient='',started=false,loaded=false,typing=null,unread=0,lastDay='',failures=0,autoHidden=false,closing=null;
 let prefs={sound:true,motion:true};try{prefs=Object.assign(prefs,JSON.parse(localStorage.getItem(prefsKey)||'{}'));}catch{}// Solo se guardan preferencias (sonido, voz elegida, velocidad, animaciones). Nunca el estado de la conversación, la escucha ni la voz en curso.
 delete prefs.restore;let afterSave=null,savedHook=null;const savePrefs=()=>{try{localStorage.setItem(prefsKey,JSON.stringify(prefs));}catch{}afterSave?.();savedHook?.();};
 // Idioma: el mismo módulo i18n.js de la interfaz (sin sistema propio). Sin él (Agenda de Citas pública, todavía solo en español) queda en español.
 const I18N=window.i18n||null,LANG=()=>I18N?.lang==='en-US'?'en-US':'es-EC',EN=()=>LANG()==='en-US',T=text=>I18N?I18N.tr(text):text;
 const tx=(node,text)=>{if(I18N)I18N.text(node,text);else node.textContent=text??'';return node;},ta=(node,name,text)=>{if(I18N)I18N.attr(node,name,text);else node.setAttribute(name,text);};
 // el(): textos de la interfaz (se traducen y siguen los cambios de idioma). raw(): contenido de la conversación y datos escritos por personas, nunca traducidos.
 const el=(tag,text,className)=>{const node=document.createElement(tag);if(text!==undefined&&text!=='')tx(node,text);if(className)node.className=className;return node;};
 const raw=(tag,text,className)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(className)node.className=className;return node;};
 async function request(path,data){let response;try{response=await fetch(path,{method:data===undefined?'GET':'POST',credentials:'same-origin',headers:data===undefined?{}:{'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(/^\/api\/public\/adi\/(message|speech|listen)$/.test(path)?{...data,locale:LANG()}:data)});}catch{throw new Error('Sin conexión. Tu mensaje sigue en el editor.');}let result;try{result=await response.json();}catch{throw new Error('No se pudo conectar con ADI. Inténtalo de nuevo.');}if(!response.ok)throw Object.assign(new Error(result.error||'No se pudo enviar el mensaje.'),{fields:result.fields});return result;}
 // Tonos breves generados en el navegador; solo suenan si la persona ya interactuó con la página y no los desactivó.
 let voiceBeat=-Infinity;
 const ENVELOPE_RATE=60;
 // Envolvente de amplitud del audio de ADI: se decodifica aparte (sin tocar la reproducción, que sigue en el elemento de audio) y se resume
 // en 60 valores por segundo, normalizados para que la voz baja y la alta se distingan. Si el navegador no puede, se usa el latido por palabra.
 async function envelopeOf(bytes){const Offline=window.OfflineAudioContext||window.webkitOfflineAudioContext;if(!Offline)return null;
  const context=new Offline(1,1,22050),buffer=await new Promise((resolve,reject)=>{const out=context.decodeAudioData(bytes.buffer.slice(0),resolve,reject);out?.catch?.(reject);});
  const data=buffer.getChannelData(0),size=Math.max(1,Math.round(buffer.sampleRate/ENVELOPE_RATE)),levels=new Float32Array(Math.ceil(data.length/size));let peak=1e-4;
  for(let i=0;i<levels.length;i++){let sum=0;const end=Math.min(data.length,(i+1)*size);for(let j=i*size;j<end;j++)sum+=data[j]*data[j];levels[i]=Math.sqrt(sum/Math.max(1,end-i*size));if(levels[i]>peak)peak=levels[i];}
  for(let i=0;i<levels.length;i++)levels[i]=Math.sqrt(Math.min(1,levels[i]/(peak*.85)));return levels;}
 const headHost=panel.querySelector('.adi-avatar'), launcher=toggle.querySelector('.adi-orb');
 for(const host of [headHost,launcher]){
  if(!host)continue;
  const portrait=el('img',undefined,'adi-crystal-still');
  portrait.alt='';portrait.decoding='async';
  portrait.onload=()=>{host.classList.add('adi-crystal-ready');host.append(portrait);};
  portrait.src='/static/adi-crystal/adi.webp?v=6.0';
 }
 let rt=null,rtCfg=null,rtLevel=0,rtHeld=false;const rtOn=()=>!!rt?.active;
 let headOrb,crystalObserver,appearanceTimer,openedAt=0,lastActivity=0,lastPose='',mountTurn=0,wakingUntil=0,criticalUntil=0;
 function crystalState(now=performance.now()){
  const elapsed=now-lastActivity,voice=root.dataset.voice;
  if(now<criticalUntil||root.dataset.orb==='error'||root.dataset.state==='offline')return {state:'error'};
  if(voice==='speaking'){
   if(rtOn())return {state:'speaking',voice:rtLevel};
   const env=premium?.adiEnvelope,age=Math.max(0,now-voiceBeat);
   const jaw=env?(env[Math.floor(premium.currentTime*ENVELOPE_RATE)]||0):age<340?.72*Math.exp(-age/190):0;
   return {state:'speaking',voice:jaw};
  }
  if(voice==='listening')return {state:'listening'};
  if(busy||voice==='processing'||transient==='consulting')return {state:'consulting'};
  if(now<wakingUntil)return {state:'waking'};
  if(root.classList.contains('adi-replied')||now-openedAt<950)return {state:'success'};
  return {state:elapsed>=180000?'sleep':elapsed>=45000?'rest':'idle'};
 }
 function paintCrystal(){
  const pose=crystalState().state;
  if(pose!==lastPose){lastPose=pose;headOrb?.wake();}
 }
 function scheduleCrystal(){
  clearTimeout(appearanceTimer);
  const now=performance.now(),elapsed=now-lastActivity;
  const next=Math.min(now-openedAt<950?openedAt+950:Infinity,
   now<wakingUntil?wakingUntil:Infinity,now<criticalUntil?criticalUntil:Infinity,
   elapsed<45000?lastActivity+45000:elapsed<180000?lastActivity+180000:Infinity);
  if(Number.isFinite(next))appearanceTimer=setTimeout(()=>{paintCrystal();scheduleCrystal();},Math.max(1,next-now+4));
 }
 function crystalActivity(){
  if(panel.hidden)return;
  const previous=crystalState().state;
  lastActivity=performance.now();
  if(previous==='sleep'||previous==='rest')wakingUntil=lastActivity+550;
  paintCrystal();scheduleCrystal();
 }
 function openHead(){
  if(!headHost||prefs.motion===false||headOrb||crystalObserver)return;
  openedAt=lastActivity=performance.now();lastPose='';
  const turn=++mountTurn;
  crystalObserver=new MutationObserver(paintCrystal);
  crystalObserver.observe(root,{attributes:true,attributeFilter:['class','data-voice','data-orb','data-state']});
  scheduleCrystal();
  import('/static/adi-crystal/avatar.js?v=7.0').then(({mount})=>{
   if(turn===mountTurn&&!panel.hidden&&prefs.motion!==false)headOrb=mount(headHost,crystalState,{interactionTarget:panel});
  }).catch(()=>{});
 }
 function closeHead(){
  mountTurn++;
  clearTimeout(appearanceTimer);crystalObserver?.disconnect();crystalObserver=null;
  headOrb?.destroy();headOrb=null;
 }
 // ADI Assistant Premium 7.0: robot 3D viva en el botón flotante del panel de trabajo (no en el acceso ni en el portal).
 // Las preferencias se guardan en este equipo junto con las demás del chat (prefs.living); nunca datos de la conversación.
 let living=null,livingTurn=0;
 const livingSave=patch=>{prefs.living={...(prefs.living||{}),...patch};savePrefs();};
 function startLiving(){
  if(!dashboard||!launcher||living||prefs.motion===false||(prefs.living&&prefs.living.enabled===false))return;
  const turn=++livingTurn;
  import('/static/adi-crystal/living.js?v=8.0').then(module=>{
   if(turn!==livingTurn||living)return;
   living=module.createLiving({root,toggle,host:launcher,save:livingSave,settings:prefs.living||{},read:()=>({voice:root.dataset.voice,jaw:rtOn()?rtLevel:0})});
   living.pause(isOpen());
  }).catch(()=>{});
 }
 function stopLiving(){livingTurn++;living?.destroy();living=null;root.classList.remove('adi-living');delete root.dataset.adiLiving;toggle.style.translate='';}
 window.adiLiving={
  prefs:()=>({...(living?living.prefs():prefs.living||{})}),
  update(patch){livingSave(patch);if(patch.enabled===false){stopLiving();return this.prefs();}if(living)living.update(patch);else startLiving();return this.prefs();},
  reset(){livingSave({x:0,y:0});living?.reset();},
  stats:()=>living?living.stats():{fps:0,frames:0,mode:'off'},
  state:()=>root.dataset.adiLiving||'',
  play:(state,ms)=>living?.play(state,ms||1800,2)
 };
 panel.addEventListener('pointerdown',crystalActivity);
 panel.addEventListener('keydown',crystalActivity);
 document.addEventListener('ordenes:notice',event=>{
  if(panel.hidden||!staff||event.detail?.kind!=='error')return;
  criticalUntil=performance.now()+1800;flash();crystalActivity();
 });
 // Efectos generados con Web Audio (sin archivos): tonos de cristal breves y suaves. Solo suenan tras una interacción real de la persona,
 // nunca al cargar la página; uno a la vez (el nuevo apaga al anterior) y callan mientras ADI habla para no pisar su voz.
 let audio=null,playing=null,touched=false;for(const kind of ['pointerdown','keydown','touchstart'])addEventListener(kind,()=>{touched=true;},{capture:true,passive:true});
 const tones={open:[[523.25,523.25,0,.55,.034,'sine'],[783.99,783.99,.07,.6,.03,'sine'],[1046.5,1046.5,.15,.7,.018,'sine'],[1567.98,1567.98,.15,.5,.006,'sine']],
  close:[[783.99,783.99,0,.38,.028,'sine'],[523.25,523.25,.09,.5,.03,'sine']],listen:[[880,880,0,.26,.024,'sine'],[1318.5,1318.5,.02,.22,.008,'sine']],
  message:[[659.25,659.25,0,.3,.026,'sine'],[987.77,987.77,.1,.46,.024,'sine'],[1975.5,1975.5,.1,.3,.004,'sine']],advisor:[[587.33,587.33,0,.3,.03,'sine'],[880,880,.12,.5,.028,'sine']],
  error:[[311.13,293.66,0,.3,.034,'sine'],[233.08,220,.16,.42,.03,'sine']]};
 let chain=null;
 const sound=type=>{if(!prefs.sound||!tones[type]||!(touched||navigator.userActivation?.hasBeenActive))return;if(type!=='error'&&'speechSynthesis' in window&&speechSynthesis.speaking)return;
  try{const Context=window.AudioContext||window.webkitAudioContext;if(!Context)return;audio=audio||new Context();if(audio.state==='suspended')audio.resume().catch(()=>{});const now=audio.currentTime;
   // Cadena común: filtro que quita aspereza y un eco corto y muy bajo que da sensación de espacio, sin alargar el sonido.
   if(!chain){const filter=audio.createBiquadFilter(),delay=audio.createDelay(.5),feedback=audio.createGain(),wet=audio.createGain();filter.type='lowpass';filter.frequency.value=3400;filter.Q.value=.4;delay.delayTime.value=.11;feedback.gain.value=.22;wet.gain.value=.16;filter.connect(audio.destination);filter.connect(delay);delay.connect(feedback);feedback.connect(delay);delay.connect(wet);wet.connect(audio.destination);chain=filter;}
   if(playing){try{playing.gain.cancelScheduledValues(now);playing.gain.setTargetAtTime(.0001,now,.03);}catch{}}
   const master=audio.createGain();master.gain.value=1;master.connect(chain);playing=master;
   for(const[from,to,at,length,level,shape]of tones[type]){const osc=audio.createOscillator(),gain=audio.createGain();osc.type=shape;osc.frequency.setValueAtTime(from,now+at);if(to!==from)osc.frequency.exponentialRampToValueAtTime(to,now+at+length*.85);
    gain.gain.setValueAtTime(.0001,now+at);gain.gain.linearRampToValueAtTime(level,now+at+.045);gain.gain.exponentialRampToValueAtTime(.0001,now+at+length);osc.connect(gain);gain.connect(master);osc.start(now+at);osc.stop(now+at+length+.05);}}catch{}};
 // Destello al tocar la esfera: el halo se expande una vez, a la par del sonido.
 const flash=()=>{root.classList.remove('adi-flash');void root.offsetWidth;root.classList.add('adi-flash');setTimeout(()=>root.classList.remove('adi-flash'),650);};
 // Enlaces seguros: solo direcciones https y la ruta interna de citas se convierten en vínculos.
 function rich(node,text){let last=0;for(const match of text.matchAll(/(?:https:\/\/[A-Za-z0-9.-]+(?::\d+)?)?\/citas(?:\?fecha=(\d{4})-(\d{2})-(\d{2})&hora=(\d{2}):(\d{2})&servicio=[a-z0-9_-]{1,40})?(?![\w?=&\/-])|https:\/\/[^\s<>"']+[^\s<>"'.,;:!?)]/g)){node.append(text.slice(last,match.index));
   // Un horario ofrecido por ADI se muestra como botón: abre la Agenda de Citas con esa fecha y hora ya elegidas.
   const slot=match[1]!==undefined,hour=slot?+match[4]:0,link=raw('a',slot?(EN()?'Book '+match[2]+'/'+match[3]+' · '+((hour%12)||12)+':'+match[5]+(hour<12?' AM':' PM'):'Reservar '+match[3]+'/'+match[2]+' · '+((hour%12)||12)+':'+match[5]+(hour<12?' a. m.':' p. m.')):/\/citas$/.test(match[0])?T('la Agenda de Citas'):match[0]);link.href=match[0];if(slot)link.className='adi-book';else if(!/\/citas$/.test(match[0])){link.target='_blank';link.rel='noopener noreferrer';}node.append(link);last=match.index+match[0].length;
   // El botón de horario ya ocupa su propia línea: el salto de línea que lo sigue dejaría un hueco vacío entre botones.
   if(slot&&text[last]==='\n')last++;}node.append(text.slice(last));}
 const zone={timeZone:'America/Guayaquil'},clock=date=>new Intl.DateTimeFormat(LANG(),{...zone,hour:'2-digit',minute:'2-digit'}).format(date),dayKey=date=>new Intl.DateTimeFormat('en-CA',{...zone,year:'numeric',month:'2-digit',day:'2-digit'}).format(date);
 const dayLabel=date=>{const key=dayKey(date),today=new Date();if(key===dayKey(today))return T('Hoy');if(key===dayKey(new Date(today.getTime()-86400000)))return T('Ayer');return new Intl.DateTimeFormat(LANG(),{...zone,day:'numeric',month:'long',year:'numeric'}).format(date);};
 const longStamp=date=>new Intl.DateTimeFormat(LANG(),{...zone,dateStyle:'long',timeStyle:'short'}).format(date);
 let pinned=true;const nearEnd=()=>list.scrollHeight-list.scrollTop-list.clientHeight<72;
 const bottom=force=>{if(force||pinned)list.scrollTop=list.scrollHeight;},place=node=>{pinned=nearEnd();typing?list.insertBefore(node,typing):list.append(node);};
 function note(text,kind){const node=raw('p',undefined,'adi-note'+(kind?' adi-note-'+kind:''));node.append(el('span',String(text??'').trim()),' ');if(kind==='error')node.setAttribute('role','alert');place(node);bottom();return node;}
 function setTyping(on){typing?.remove();typing=null;if(on){typing=el('p',undefined,'adi-message adi adi-typing');ta(typing,'aria-label','ADI está procesando tu consulta');typing.append(el('span'),el('span'),el('span'),el('em','ADI está procesando tu consulta…'));pinned=nearEnd();list.append(typing);bottom();}}
 // Estado real de la conversación: el servidor informa «asesor conectado» únicamente cuando una persona la tomó.
 const labels={adi:'ADI disponible',consulting:'Preparando respuesta…',requesting:'Contactando con soporte técnico…',waiting:'Esperando a un asesor',advisor:'Asesor conectado',closed:'Conversación finalizada',offline:'Sin conexión. Reintentando…'};
 const voiceLabels={listening:'Escuchando…',processing:'Preparando respuesta…',speaking:'ADI está hablando'};
 // Indicador de presencia (el punto de la esfera): refleja el estado REAL de ADI —conexión, micrófono, petición en curso, voz y asesor—.
 // Lo actualizan los propios eventos (cambios de clase y de data-voice, conexión del navegador); no hay temporizadores que simulen estados.
 const presenceText={available:'ADI · Disponible para ayudarte',listening:'Escuchando…',processing:'Preparando respuesta…',speaking:'ADI está hablando',waiting:'Esperando a un asesor',advisor:'Asesor conectado',offline:'Sin conexión · reintentando'};
 const presenceTip=el('span','','adi-presence-tip');presenceTip.setAttribute('aria-hidden','true');toggle.after(presenceTip);
 function presenceOf(){if(failures>=3||navigator.onLine===false)return 'offline';const v=root.dataset.voice;if(v==='listening')return 'listening';if(v==='speaking')return 'speaking';
  if(v==='processing'||root.classList.contains('adi-busy')||transient==='consulting')return 'processing';if(state==='waiting'||transient==='requesting')return 'waiting';if(state==='advisor')return 'advisor';return 'available';}
 function paintPresence(){const now=presenceOf();if(root.dataset.presence!==now)root.dataset.presence=now;tx(presenceTip,presenceText[now]);
  const base=unread?(EN()?'Open ADI assistant: '+unread+(unread===1?' new message':' new messages'):'Abrir asistente ADI: '+unread+(unread===1?' mensaje nuevo':' mensajes nuevos')):T('Abrir asistente ADI');toggle.setAttribute('aria-label',base+' · '+T(presenceText[now]).replace(/^ADI · /,''));toggle.removeAttribute('title');}
 function paint(){const shown=failures>=3?'offline':transient||state;root.dataset.state=shown;tx(status,(shown==='adi'||shown==='consulting')&&voiceLabels[root.dataset.voice]||labels[shown]);human.hidden=state==='advisor';human.disabled=state==='waiting'||transient==='requesting';tx(human,state==='waiting'?'Solicitud enviada: esperando a soporte técnico':transient==='requesting'?'Contactando…':'Contactar soporte técnico');paintPresence();}
 function setState(value){if(!labels[value]||value===state){paint();return;}const before=state;state=value;paint();if(!loaded)return;if(value==='advisor'){note('Un asesor se unió a la conversación.');sound('advisor');}else if(value==='closed')note('El asesor finalizó la conversación. Si escribes de nuevo, ADI continuará atendiéndote.');else if(value==='adi'&&before==='advisor')note('ADI continúa con la conversación.');}
 function showBadge(){badge.hidden=!unread;badge.textContent=unread>9?'9+':String(unread||'');paintPresence();}
 new MutationObserver(paintPresence).observe(root,{attributes:true,attributeFilter:['class','data-voice']});
 addEventListener('offline',paintPresence);addEventListener('online',()=>{paintPresence();poll();});
 function draw(items){let incoming=0;for(const item of items||[]){if(item.id<=lastId)continue;const date=new Date(item.created_at),valid=!Number.isNaN(date.getTime());if(valid&&dayKey(date)!==lastDay){lastDay=dayKey(date);const mark=raw('p',dayLabel(date),'adi-day');mark.dataset.day=date.toISOString();place(mark);}
   const bubble=el('p',undefined,'adi-message '+item.author),who=item.author==='client'?'':item.author==='operator'?'Asesor':'ADI';if(who)bubble.append(el('span',who,'adi-author'));const body=raw('span',undefined,'adi-text');body.dataset.raw=item.content;if(item.author==='client'&&item.content===HUMAN_REQUEST)body.dataset.system='true';rich(body,body.dataset.system?T(item.content):item.content);bubble.append(body);if(valid){const stamp=raw('time',clock(date));stamp.dateTime=date.toISOString();stamp.title=longStamp(date);bubble.append(stamp);}
   if(item.author!=='client'){const copy=el('button',undefined,'adi-copy');copy.type='button';ta(copy,'title','Copiar respuesta');ta(copy,'aria-label','Copiar respuesta');copy.append(svg(['M9 9h10a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2z','M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1']));const text=item.content;copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(text);copy.dataset.done='true';ta(copy,'title','Copiado');setTimeout(()=>{delete copy.dataset.done;ta(copy,'title','Copiar respuesta');},1600);}catch{note('No se pudo copiar. Selecciona el texto y cópialo manualmente.','error');}});bubble.append(copy);}
   bubble.dataset.mid=String(item.id);if(item.author==='client'){const rc=el('span',undefined,'adi-receipt');rc.dataset.mid=String(item.id);rc.hidden=true;bubble.append(rc);}else if(!staff&&readObserver)readObserver.observe(bubble);
   place(bubble);lastId=item.id;started=true;if(item.author!=='client')incoming++;}
  if(incoming&&loaded&&!panel.hidden){
   root.classList.add('adi-replied');
   clearTimeout(root.crystalReplyTimer);
   root.crystalReplyTimer=setTimeout(()=>root.classList.remove('adi-replied'),1500);
  }
  if(started){quick.hidden=true;list.querySelector('.adi-start')?.remove();}if(!items?.length)return 0;bottom();return incoming;}
 const HUMAN_REQUEST='El cliente solicita atención humana.';
 let spoken=0;const freshItems=items=>(items||[]).filter(item=>item.id>spoken&&item.author!=='client'),freshReplies=items=>freshItems(items).map(item=>item.content);
 let polling=null;
 // Live Read Receipts 1.0: vistos en los mensajes propios del cliente (solo lo que confirma el servidor) y confirmación de lectura de las
 // respuestas de ADI o del asesor SOLO cuando están visibles en la conversación abierta y con la pestaña activa.
 const RC_PATHS={single:['M20 6 9 17l-5-5'],double:['M18 6 7 17l-5-5','M22 10l-7.5 7.5L13 16']};
 function applyReceipts(map){if(!map)return;for(const node of list.querySelectorAll('.adi-receipt')){const r=map[node.dataset.mid];if(!r)continue;const read=r.status==='leido';node.hidden=false;node.dataset.status=read?'leido':'entregado';
  node.replaceChildren(svg(RC_PATHS.double));const label=read?'Leído':'Recibido';node.setAttribute('role','img');node.setAttribute('aria-label',label);node.title=label;}}
 let readMax=0,readTimer=null;const readObserver='IntersectionObserver' in window?new IntersectionObserver(entries=>{if(document.hidden||panel.hidden)return;for(const e of entries){if(e.isIntersecting&&e.intersectionRatio>=0.6){readMax=Math.max(readMax,Number(e.target.dataset.mid)||0);readObserver.unobserve(e.target);}}
  clearTimeout(readTimer);if(readMax&&readMax<1e9)readTimer=setTimeout(()=>{if(document.hidden||panel.hidden)return;request('/api/public/adi/read',{up_to:String(readMax),visible:true}).catch(()=>{});},800);},{threshold:[0.6]}):null;
 function poll(){if(staff)return Promise.resolve();if(polling)return polling;polling=(async()=>{try{const data=await request('/api/public/adi/messages?after='+lastId),replies=loaded?freshItems(data.messages):[],incoming=draw(data.messages);applyReceipts(data.receipts);spoken=Math.max(spoken,lastId);if(replies.length&&(prefs.voice||talk.on)&&!panel.hidden)speakItems(replies);if(failures>=3){list.querySelector('.adi-offline')?.remove();note('Conexión restablecida.');}failures=0;setState(data.state||(data.mode==='human'?'waiting':data.mode));if(loaded&&incoming&&!busy){if(panel.hidden){unread+=incoming;showBadge();root.classList.remove('adi-pulse');void root.offsetWidth;root.classList.add('adi-pulse');}sound('message');}loaded=true;list.querySelector('.adi-offline')?.remove();}catch{failures++;if(failures===3){paint();sound('error');if(!list.querySelector('.adi-offline')){const lost=note('Sin conexión con ADI. ','error');lost.classList.add('adi-offline');const again=el('button','Reintentar','adi-retry');again.type='button';again.addEventListener('click',()=>{again.disabled=true;poll().finally(()=>{again.disabled=false;});});lost.append(again);}}}finally{polling=null;}})();return polling;}
 const grow=()=>{input.style.height='auto';const full=input.scrollHeight+2,line=parseFloat(getComputedStyle(input).lineHeight)||20,pad=parseFloat(getComputedStyle(input).paddingTop)*2||16,cap=Math.round(line*5+pad+2);input.style.height=Math.min(full,cap)+'px';input.style.overflowY=full>cap?'auto':'hidden';root.classList.toggle('adi-has-draft',!!input.value.trim());};
 // ADI 8.0 (administración): detener la respuesta en curso. La consulta se cancela en el navegador y el texto vuelve al campo para editarlo.
 let staffAbort=null;
 async function send(text){text=text.trim();if(busy||!text)return;busy=true;root.classList.add('adi-busy');submit.disabled=true;submit.dataset.busy='true';quick.hidden=true;list.querySelector('.adi-note-error')?.remove();const draft=input.value;input.value='';grow();
  const pending=el('p',undefined,'adi-message client adi-pending');pending.append(raw('span',text,'adi-text'),el('time','Enviando…'));place(pending);bottom(true);if(state==='adi'||state==='closed'){transient='consulting';setTyping(true);bottom(true);}paint();
  try{delete root.dataset.orb;
   if(staff){staffAbort=new AbortController();const out=await staffRequest('/api/adi/admin',{message:text,conversation_id:adminConv,mode:modeOf(),shown:shownOrders.slice(0,50).join(','),module:currentModule()},staffAbort.signal);staffAbort=null;adminConv=String(out.conversation?.id||adminConv);pending.remove();setTyping(false);transient='';
    const at=out.created_at||new Date().toISOString(),reply={id:++adminSeq+1e9,author:'adi',content:out.answer,created_at:at};draw([{id:adminSeq+1e9-0.5,author:'client',content:text,created_at:at},reply]);staffLinks(out.links||[]);staffCards(out.cards);loaded=true;afterReference(out);if(panel.hidden){unread++;showBadge();}
    if((prefs.voice||talk.on)&&!panel.hidden)speakItems([reply]);else sound('message');paint();document.dispatchEvent(new CustomEvent('adi:sent'));return;}
   const sent=await request('/api/public/adi/message',{message:text});pending.remove();setTyping(false);transient='';const replies=freshItems(sent.messages);draw(sent.messages);spoken=Math.max(spoken,lastId);loaded=true;if(replies.length&&(prefs.voice||talk.on)&&!panel.hidden)speakItems(replies);else if(replies.length)sound('message');else if(talk.on)talkListen();if(sent.state)setState(sent.state);
   paintSuggestions(sent.suggestions||[]);if(sent.action?.type==='booking')bookingCard(sent.action);paint();poll();document.dispatchEvent(new CustomEvent('adi:sent'));}
  catch(error){if(error?.name==='AbortError'||staffAbort?.signal.aborted){staffAbort=null;pending.remove();setTyping(false);transient='';paint();if(!input.value.trim()){input.value=text;grow();}note('Respuesta detenida. Tu mensaje quedó en el campo para editarlo.');input.focus();return;}
   staffAbort=null;pending.remove();setTyping(false);transient='';paint();root.dataset.orb='error';clearTimeout(root.orbTimer);root.orbTimer=setTimeout(()=>{delete root.dataset.orb;},6000);if(!input.value.trim()){input.value=draft.trim()?draft:text;grow();}if(!started)quick.hidden=false;const failed=note(error.message+' ','error'),again=el('button','Reintentar','adi-retry');again.type='button';
   again.addEventListener('click',()=>{failed.remove();if(input.value.trim()===text){input.value='';grow();}send(text);});failed.append(again);sound('error');}
  finally{busy=false;root.classList.remove('adi-busy');submit.disabled=false;delete submit.dataset.busy;if(!panel.hidden&&!talk.on)input.focus();}}
 // ── Voz de ADI ─────────────────────────────────────────────────────────────────────────────────────────────
 // Entrada: reconocimiento de voz del navegador (Chrome, Edge, Safari). Salida: síntesis de voz del dispositivo con una voz femenina en español
 // cuando existe. El audio del micrófono lo procesa el navegador; al servidor solo llega el texto reconocido, como cualquier mensaje escrito.
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition,canSpeak='speechSynthesis' in window;let recognizer=null,voices=[];
 const svg=paths=>{const node=document.createElementNS('http://www.w3.org/2000/svg','svg');node.setAttribute('viewBox','0 0 24 24');node.setAttribute('fill','none');node.setAttribute('stroke','currentColor');node.setAttribute('stroke-width','1.9');node.setAttribute('stroke-linecap','round');node.setAttribute('stroke-linejoin','round');node.setAttribute('aria-hidden','true');for(const d of paths){const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d',d);node.append(path);}return node;};
 const micIcon=['M12 19v3','M19 10v2a7 7 0 0 1-14 0v-2','M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z'],voiceOn=['M11 4.7a.7.7 0 0 0-1.2-.5L6.4 7.6a1.4 1.4 0 0 1-1 .4H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.4a1.4 1.4 0 0 1 1 .4l3.4 3.4a.7.7 0 0 0 1.2-.5z','M16 9a5 5 0 0 1 0 6','M19.4 18.4a9 9 0 0 0 0-12.7'],voiceOff=['M11 4.7a.7.7 0 0 0-1.2-.5L6.4 7.6a1.4 1.4 0 0 1-1 .4H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.4a1.4 1.4 0 0 1 1 .4l3.4 3.4a.7.7 0 0 0 1.2-.5z','M22 9l-6 6','M16 9l6 6'];
 const mic=el('button',undefined,'adi-mic'),voiceToggle=el('button',undefined,'adi-voice');mic.type=voiceToggle.type='button';mic.append(svg(micIcon));submit.before(mic);more.before(voiceToggle);
 const stopVoice=el('button',undefined,'adi-stop');stopVoice.type='button';stopVoice.hidden=true;ta(stopVoice,'title','Detener la voz de ADI');ta(stopVoice,'aria-label','Detener la voz de ADI');stopVoice.append(svg(['M7 7h10v10H7z']));stopVoice.addEventListener('click',()=>hush());mic.before(stopVoice);
 const voiceState=value=>{if(value)root.dataset.voice=value;else delete root.dataset.voice;paint();mic.setAttribute('aria-pressed',String(value==='listening'||!!root.classList.contains('adi-talking')));{const tip=value==='listening'?'Detener el micrófono':'Hablar con ADI';ta(mic,'title',tip);ta(mic,'aria-label',tip);}stopVoice.hidden=value!=='speaking';};
 function paintVoice(){voiceToggle.replaceChildren(svg(prefs.voice?voiceOn:voiceOff));voiceToggle.setAttribute('aria-pressed',String(!!prefs.voice));{const tip=prefs.voice?'Voz de ADI activada. Pulsa para silenciarla':'Voz de ADI desactivada. Pulsa para que lea sus respuestas';ta(voiceToggle,'title',tip);ta(voiceToggle,'aria-label',tip);}voiceToggle.hidden=!canSpeak;}
 // Voz femenina en español cuando el dispositivo la ofrece; si no, la primera voz en español disponible.
 // Con English elegido se usan las voces en inglés del dispositivo (primero las de Estados Unidos).
 const loadVoices=()=>{const prefix=EN()?/^en(-|_|$)/i:/^es(-|_|$)/i;voices=canSpeak?speechSynthesis.getVoices().filter(voice=>prefix.test(voice.lang)):[];};if(canSpeak){loadVoices();speechSynthesis.addEventListener?.('voiceschanged',loadVoices);}
 // Elección de voz: la que la persona fijó; si no, una femenina (primero colombiana, luego latina, luego española). Nunca una masculina conocida
 // mientras exista otra. Los nombres dependen de las voces instaladas en cada equipo o teléfono.
 const femaleNames=/salom[eé]|ximena|soledad|paulina|helena|sabina|dalia|elena|laura|m[oó]nica|paloma|elvira|lupe|andrea|camila|marisol|esperanza|catalina|valentina|sof[ií]a|isabel|luc[ií]a|carmen|renata|beatriz|larissa|yolanda|abril|estrella|irene|lia|nuria|teresa|triana|vera|female|mujer|femenin|\b(samantha|zira|jenny|aria|ava|allison|susan|karen|victoria|emma|joanna|salli|kimberly|kendra|ivy|serena|moira|tessa|fiona|michelle|libby|sonia|natasha|nancy|amy|olivia)\b/i,maleNames=/pablo|ra[uú]l|jorge|diego|juan|carlos|[aá]lvaro|gonzalo|enrique|tom[aá]s|gerardo|jaime|luciano|pelayo|arnau|dar[ií]o|el[ií]as|nil|sa[uú]l|teo|alonso|cecilio|liberto|emilio|federico|manuel|rodrigo|sebasti[aá]n|\bmale\b|hombre|masculin|\b(david|mark|guy|alex|daniel|fred|aaron|james|ryan|eric|christopher|matthew|joey|justin|brian|george|andrew|roger|william|oliver|arthur|thomas)\b/i;
 const voiceName=voice=>voice.name.replace(/^(Microsoft|Google|Apple)\s+/i,'').replace(/\s+Online\s*\(Natural\)/i,'').replace(/\s*[-–(]\s*(Spanish|English|Español|Ingl[eé]s)\b.*$/i,'').trim()||voice.name;
 const langName=code=>{try{const n=new Intl.DisplayNames([EN()?'en':'es'],{type:'language'}).of(String(code||'').replace('_','-'));return n?n[0].toUpperCase()+n.slice(1):code;}catch{return code;}};
 const volume=()=>Math.max(0,Math.min(1,Number.isFinite(Number(prefs.volume))?Number(prefs.volume):1));
 // Frase de prueba: «Kike» solo para el gerente (nombre del usuario conectado en administración); a clientes y al resto, sin nombre.
 const trySample=()=>EN()?"Hi! I'm ADI, your PC-DOCTOR smart assistant. How can I help you today?":(staff&&/\b(enrique|kike)\b/i.test(staff.name||'')?'Hola, Kike. ':'Hola. ')+'Soy ADI, tu asistente inteligente de PC-DOCTOR. ¿En qué puedo ayudarte hoy?';
 const voiceScore=voice=>(femaleNames.test(voice.name)?100:maleNames.test(voice.name)?-100:/google/i.test(voice.name)?40:0)+(EN()?(/en[-_]US/i.test(voice.lang)?30:/en[-_]/i.test(voice.lang)?15:0):/es[-_]CO/i.test(voice.lang)?30:/es[-_](419|MX|US|PE|EC|VE|CL|AR)/i.test(voice.lang)?15:0)+(/natural|neural|online|premium|enhanced/i.test(voice.name)?10:0);
 const pickVoice=()=>voices.find(voice=>voice.name===prefs.voiceName)||[...voices].sort((a,b)=>voiceScore(b)-voiceScore(a))[0]||null;
 const voiceLabel=voice=>voiceName(voice)+' · '+langName(voice.lang);
 const GREETING='Bienvenido a Órdenes Pro. Soy Adi, tu asistente virtual. ¿En qué puedo ayudarte?',SAMPLE='Hola, bienvenido a PC-DOCTOR S.A. Soy ADI, tu asistente virtual de Órdenes Pro. Estoy aquí para ayudarte con tus órdenes de reparación, citas técnicas y consultas.';
 // Texto para la voz: representación fonética independiente del texto visible. El nombre oficial «PC-DOCTOR S.A.» no cambia en pantalla;
 // aquí se convierte en «Pe ce dóctor, ese a» para que el motor no lea guiones ni siglas raras. También se quitan símbolos que generan pausas.
 const speechText=text=>EN()?speechTextEn(text):String(text||'').replace(/https?:\/\/\S+/g,'el enlace indicado').replace(/(?:\borden\s+)?PCD-(\d{8})-0*(\d+)/gi,'orden $2').replace(/(?:\borden\s+)?OP-0*(\d+)/gi,'orden $1').replace(/PC[\s\-‑–]*DOCTOR(\s*,?\s*S\.?\s?A\.?(?![\wáéíóúñ]))?/gi,(match,company,at,all)=>'Pe ce dóctor'+(company?', ese a'+(/^\s*($|[A-ZÁÉÍÓÚÑ¿¡])/.test(all.slice(at+match.length))?'.':''):''))
  .replace(/\bS\.\s?A\.(?![\wáéíóúñ])/g,(match,at,all)=>'ese a'+(/^\s*($|[A-ZÁÉÍÓÚÑ¿¡])/.test(all.slice(at+match.length))?'.':'')).replace(/\bADI\b/g,'Adi').replace(/[«»"*_#`~|]/g,'').replace(/\s*[·•–—]\s*/g,', ').replace(/\s*\n+\s*/g,'. ').replace(/([.!?…:;,])\s*\.+/g,'$1').replace(/\.\s*,/g,',').replace(/,\s*,/g,',').replace(/\s{2,}/g,' ').trim();
 // Inglés: el nombre de la empresa y los códigos se dicen como en inglés; el texto visible no cambia.
 const speechTextEn=text=>String(text||'').replace(/https?:\/\/\S+/g,'the link shown').replace(/(?:\border\s+)?PCD-(\d{8})-0*(\d+)/gi,'order $2').replace(/(?:\border\s+)?OP-0*(\d+)/gi,'order $1').replace(/PC[\s\-‑–]*DOCTOR(\s*,?\s*S\.?\s?A\.?(?![\w]))?/gi,(match,company,at,all)=>'P C Doctor'+(company?', S A'+(/^\s*($|[A-Z¿¡])/.test(all.slice(at+match.length))?'.':''):'')).replace(/\bADI\b/g,'Adi').replace(/[«»"“”*_#`~|]/g,'').replace(/\s*[·•–—]\s*/g,', ').replace(/\s*\n+\s*/g,'. ').replace(/([.!?…:;,])\s*\.+/g,'$1').replace(/\s{2,}/g,' ').trim();
 // Lectura por frases: la voz empieza con la primera frase sin esperar a preparar todo el texto, y los navegadores no cortan respuestas largas.
 const speechParts=text=>{const parts=[];let current='';for(const piece of text.slice(0,1400).match(/[^.!?…]+[.!?…]*\s*/g)||[]){if(current&&(current+piece).length>220){parts.push(current.trim());current='';}current+=piece;}if(current.trim())parts.push(current.trim());return parts;};
 const RATE=1.12,rate=()=>Math.min(1.5,Math.max(.8,Number(prefs.rate)||RATE));let speech=0;
 function hush(){speech++;root.classList.remove('adi-beat');if(canSpeak)speechSynthesis.cancel();if(premium){premium.onended=premium.onerror=null;premium.pause();premium=null;}if(root.dataset.voice==='speaking')voiceState(talk.on?'listening':'');}
 function speak(text,force){if(!canSpeak||(!prefs.voice&&!force)||!text)return;hush();const turn=speech,voice=pickVoice(),parts=speechParts(speechText(text));if(!parts.length)return;
  parts.forEach((part,index)=>{const say=new SpeechSynthesisUtterance(part);say.lang=voice?.lang||(EN()?'en-US':'es-CO');if(voice)say.voice=voice;say.rate=rate();say.pitch=1.06;say.volume=volume();
   if(!index)say.onstart=()=>{if(turn===speech){voiceBeat=performance.now();voiceState('speaking');}};
   if(index===parts.length-1)say.onend=()=>{if(turn===speech&&root.dataset.voice==='speaking'){voiceState('');talkListen();}};
   say.onboundary=()=>{if(turn!==speech)return;voiceBeat=performance.now();root.classList.remove('adi-beat');void root.offsetWidth;root.classList.add('adi-beat');};
   say.onerror=()=>{if(turn===speech&&root.dataset.voice==='speaking')voiceState('');};speechSynthesis.speak(say);});}
 const micErrors={'not-allowed':'El micrófono está bloqueado. Permite su uso en el candado de la barra de direcciones y vuelve a intentarlo.','service-not-allowed':'El micrófono está bloqueado. Permite su uso en el candado de la barra de direcciones y vuelve a intentarlo.','audio-capture':'No se encontró ningún micrófono conectado.','no-speech':'No escuché nada. Pulsa el micrófono y habla de nuevo.',network:'No hay conexión para el reconocimiento de voz. Revisa tu internet.',aborted:''};
 let meter=null;const phone=/Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
 async function startMeter(){if(phone||meter||!navigator.mediaDevices?.getUserMedia||!(window.AudioContext||window.webkitAudioContext))return;
  try{const stream=await navigator.mediaDevices.getUserMedia({audio:true});if(root.dataset.voice!=='listening'){stream.getTracks().forEach(track=>track.stop());return;}
   const context=new (window.AudioContext||window.webkitAudioContext)(),analyser=context.createAnalyser();analyser.fftSize=256;context.createMediaStreamSource(stream).connect(analyser);const data=new Uint8Array(analyser.fftSize);let frame=0,smooth=0;
   const tick=()=>{analyser.getByteTimeDomainData(data);let sum=0;for(const value of data){const d=(value-128)/128;sum+=d*d;}smooth=smooth*.7+Math.min(1,Math.sqrt(sum/data.length)*5)*.3;root.style.setProperty('--adi-level',smooth.toFixed(3));frame=requestAnimationFrame(tick);};
   meter={stop(){cancelAnimationFrame(frame);stream.getTracks().forEach(track=>track.stop());context.close().catch(()=>{});root.style.removeProperty('--adi-level');delete root.dataset.meter;}};root.dataset.meter='true';tick();}catch{}}
 const stopMeter=()=>{meter?.stop();meter=null;};
 function listen(){if(recognizer){recognizer.stop();return;}if(!Recognition){note('Este navegador no permite hablar con ADI. Usa Chrome, Edge o Safari, o escribe tu mensaje.','error');return;}if(busy)return;hush();
  let heard='',failed=false;recognizer=new Recognition();recognizer.lang=LANG();recognizer.interimResults=true;recognizer.continuous=false;recognizer.maxAlternatives=1;
  recognizer.onstart=()=>{voiceState('listening');sound('listen');startMeter();tx(status,'ADI te está escuchando…');list.querySelector('.adi-note-error')?.remove();};
  recognizer.onresult=event=>{let text='';for(const result of event.results)text+=result[0].transcript;heard=text.trim();input.value=heard;grow();};
  recognizer.onspeechstart=()=>{root.dataset.heard='true';};recognizer.onspeechend=()=>{delete root.dataset.heard;};
  recognizer.onerror=event=>{failed=true;const message=micErrors[event.error]??(EN()?'Could not use the microphone (':'No se pudo usar el micrófono (')+event.error+').';if(message)note(message,'error');};
  recognizer.onend=()=>{recognizer=null;stopMeter();delete root.dataset.heard;voiceState('');paint();if(failed||!heard)return;if(!prefs.voice&&canSpeak){prefs.voice=true;savePrefs();paintVoice();}send(heard);};
  try{recognizer.start();}catch{recognizer=null;voiceState('');note('No se pudo iniciar el micrófono. Inténtalo de nuevo.','error');}}
 // ── Voz natural (OpenAI, desde el servidor) y conversación continua ─────────────────────────────────────────────
 // La voz natural lee respuestas de ADI guardadas en esta conversación; si no está disponible (sin clave, tope diario o fallo), se usa la
 // voz del navegador. En la conversación continua el navegador detecta cuándo empieza y termina de hablar la persona (con cancelación de
 // eco) y envía solo esa intervención al servidor para transcribirla. El micrófono se pide únicamente cuando la persona inicia la conversación.
 let voiceCfg=null,premium=null;const loadVoiceCfg=()=>voiceCfg?Promise.resolve(voiceCfg):request('/api/public/adi/voice').then(cfg=>voiceCfg=cfg).catch(()=>voiceCfg={premium:false,continuous:false,speed:1,vad:{threshold:.04,silence_ms:900}});loadVoiceCfg();
 async function playPremium(body){const turn=++speech;const data=staff?await staffRequest('/api/adi/speech',{text:body.text}):await request('/api/public/adi/speech',body);if(turn!==speech)return;
  const bytes=Uint8Array.from(atob(data.audio),ch=>ch.charCodeAt(0)),url=URL.createObjectURL(new Blob([bytes],{type:data.mime})),sound2=new Audio(url);sound2.volume=volume();
  envelopeOf(bytes).then(levels=>{if(levels)sound2.adiEnvelope=levels;}).catch(()=>{});sound2.addEventListener('ended',()=>URL.revokeObjectURL(url),{once:true});sound2.playbackRate=Math.min(1.25,Math.max(.8,Number(voiceCfg?.speed)||1));premium=sound2;
  sound2.onplay=()=>{if(turn===speech){voiceBeat=performance.now();voiceState('speaking');}};sound2.onended=()=>{if(premium===sound2)premium=null;if(turn===speech&&root.dataset.voice==='speaking'){voiceState('');talkListen();}};
  sound2.onerror=()=>{if(premium===sound2)premium=null;if(turn===speech){voiceState('');talkListen();}};await sound2.play();}
 async function speakItems(items){const last=items[items.length-1],text=items.map(item=>item.content).join(' ');await loadVoiceCfg();
  if(voiceCfg.premium&&(staff?text:last?.id)){try{hush();await playPremium(staff?{text:text.slice(0,2500)}:{message_id:String(last.id)});return;}catch(error){
   // Una interrupción (la persona habla encima o se cierra el chat) cancela la reproducción: no es un fallo y no apaga la voz natural.
   if(error?.name==='AbortError')return;
   // Solo un error del servidor (sin clave, tope diario, OpenAI caído) pasa a la voz del navegador durante esta visita.
   if(!(error instanceof DOMException))voiceCfg.premium=false;}}
  if(canSpeak)speak(text,true);else talkListen();}
 const talk={on:false,muted:false,stream:null,ctx:null,analyser:null,frame:0,rec:null,chunks:[],mime:'',floor:.008,started:0,voiceAt:0,lastVoice:0,loud:0,busy:false};
 const talkBar=el('div',undefined,'adi-talk'),talkDot=el('span',undefined,'adi-talk-dot'),talkText=el('span','Conversación por voz','adi-talk-text'),talkMute=el('button',undefined,'adi-talk-mute'),talkEnd=el('button','Finalizar','adi-talk-end');
 talkMute.type=talkEnd.type='button';talkMute.append(svg(micIcon));ta(talkMute,'title','Silenciar el micrófono');ta(talkMute,'aria-label','Silenciar el micrófono');talkMute.setAttribute('aria-pressed','false');ta(talkEnd,'aria-label','Finalizar la conversación por voz');
 talkBar.setAttribute('role','status');talkBar.hidden=true;talkBar.append(talkDot,talkText,talkMute,talkEnd);form.before(talkBar);
 const talkPaint=()=>{const v=root.dataset.voice;talkBar.dataset.state=talk.muted?'muted':v==='speaking'?'speaking':v==='processing'||talk.busy?'processing':'listening';tx(talkText,talk.muted?'Micrófono en pausa':v==='speaking'?'ADI está hablando · habla para interrumpirla':v==='processing'||talk.busy?'Procesando…':root.dataset.heard?'Te escucho…':'Escuchando · habla cuando quieras');};
 const pickMime=()=>['audio/webm;codecs=opus','audio/webm','audio/mp4','audio/ogg;codecs=opus'].find(type=>window.MediaRecorder?.isTypeSupported?.(type))||'';
 function talkListen(){if(!talk.on||talk.busy||root.dataset.voice==='speaking')return;voiceState('listening');talkPaint();}
 function talkRecord(now){if(talk.rec||!talk.stream)return;try{talk.chunks=[];talk.rec=new MediaRecorder(talk.stream,talk.mime?{mimeType:talk.mime}:undefined);talk.rec.ondataavailable=event=>{if(event.data?.size)talk.chunks.push(event.data);};talk.rec.start(250);talk.started=now;root.dataset.heard='true';talkPaint();}catch{talk.rec=null;}}
 function talkStop(){const rec=talk.rec;if(!rec)return;talk.rec=null;delete root.dataset.heard;const duration=Math.round(performance.now()-talk.started);
  rec.onstop=async()=>{const blob=new Blob(talk.chunks,{type:rec.mimeType||talk.mime||'audio/webm'});talk.chunks=[];if(!talk.on||duration<450||blob.size<1200){talkListen();return;}
   talk.busy=true;voiceState('processing');root.classList.add('adi-busy');talkPaint();
   try{const audio=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]||'');reader.onerror=reject;reader.readAsDataURL(blob);});
    const heard=await request('/api/public/adi/listen',{audio,mime:blob.type,duration_ms:String(duration)});talk.busy=false;root.classList.remove('adi-busy');
    if(!heard.text){talkListen();return;}if(talk.on)await send(heard.text);}
   catch(error){talk.busy=false;root.classList.remove('adi-busy');note(T(error.message)+(talk.on?' '+T('Puedes seguir escribiendo.'):''),'error');if(/disponible|límite/i.test(error.message||''))endTalk();else talkListen();}};
  try{rec.stop();}catch{talkListen();}}
 function talkTick(){if(!talk.on)return;const data=new Uint8Array(talk.analyser.fftSize);talk.analyser.getByteTimeDomainData(data);let sum=0;for(const value of data){const d=(value-128)/128;sum+=d*d;}const rms=Math.sqrt(sum/data.length),now=performance.now();
  root.style.setProperty('--adi-level',Math.min(1,rms*6).toFixed(3));root.dataset.meter='true';
  const cfg=voiceCfg?.vad||{threshold:.04,silence_ms:900},threshold=Math.max(cfg.threshold,talk.floor*3),speaking=root.dataset.voice==='speaking';
  if(!talk.muted&&!talk.busy){
   if(speaking){// Interrupción: la persona habla por encima de ADI (la cancelación de eco evita que se escuche a sí misma).
    if(rms>threshold*1.6){talk.loud=talk.loud||now;if(now-talk.loud>260){talk.loud=0;hush();talkRecord(now);talk.lastVoice=now;}}else talk.loud=0;}
   else if(rms>threshold){talk.lastVoice=now;if(!talk.rec){talk.voiceAt=talk.voiceAt||now;if(now-talk.voiceAt>90)talkRecord(now);}}
   else{talk.voiceAt=0;if(!talk.rec)talk.floor=talk.floor*.98+rms*.02;}
   if(talk.rec&&(now-talk.lastVoice>cfg.silence_ms||now-talk.started>30000))talkStop();}
  talk.frame=requestAnimationFrame(talkTick);}
 async function startTalk(){if(talk.on)return;await loadVoiceCfg();
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder||!voiceCfg.premium){listen();return;}
  try{talk.stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,channelCount:1}});}
  catch(error){note(error?.name==='NotAllowedError'?'El micrófono está bloqueado. Permite su uso en el candado de la barra de direcciones para conversar con ADI.':'No se pudo usar el micrófono. Puedes escribir tu mensaje.','error');return;}
  talk.on=true;talk.muted=false;talk.mime=pickMime();talk.ctx=new (window.AudioContext||window.webkitAudioContext)();talk.analyser=talk.ctx.createAnalyser();talk.analyser.fftSize=1024;talk.ctx.createMediaStreamSource(talk.stream).connect(talk.analyser);
  prefs.voice=true;savePrefs();paintVoice();talkBar.hidden=false;root.classList.add('adi-talking');mic.setAttribute('aria-pressed','true');sound('listen');talkTick();
  // Saludo hablado una sola vez, al iniciar la primera conversación (nunca al cargar la página).
  if(!started&&voiceCfg.premium&&!staff){try{await playPremium({kind:'greeting'});return;}catch(error){if(error?.name==='AbortError')return;}}talkListen();}
 function endTalk(){if(!talk.on)return;talk.on=false;cancelAnimationFrame(talk.frame);try{talk.rec?.stop();}catch{}talk.rec=null;talk.stream?.getTracks().forEach(track=>track.stop());talk.ctx?.close().catch(()=>{});talk.stream=talk.ctx=null;
  talkBar.hidden=true;root.classList.remove('adi-talking','adi-busy');delete root.dataset.meter;delete root.dataset.heard;root.style.removeProperty('--adi-level');hush();voiceState('');mic.setAttribute('aria-pressed','false');}
 talkMute.addEventListener('click',()=>{if(rtOn()){const on=talkMute.getAttribute('aria-pressed')!=='true';rt.mute(on);talkMute.setAttribute('aria-pressed',String(on));rtPaint(on?'held':'listening');return;}talk.muted=!talk.muted;talk.stream?.getAudioTracks().forEach(track=>{track.enabled=!talk.muted;});if(talk.muted&&talk.rec){try{talk.rec.stop();}catch{}talk.rec=null;}talkMute.setAttribute('aria-pressed',String(talk.muted));{const tip=talk.muted?'Activar el micrófono':'Silenciar el micrófono';ta(talkMute,'title',tip);ta(talkMute,'aria-label',tip);}talkPaint();});
 talkEnd.addEventListener('click',()=>{if(rtOn()){rt.stop();input.focus();return;}endTalk();input.focus();});
 new MutationObserver(()=>{if(talk.on&&!rtOn())talkPaint();}).observe(root,{attributes:true,attributeFilter:['data-voice','data-heard']});
 // El micrófono inicia la conversación continua (si la voz natural está disponible); si no, el dictado de un turno de siempre.
 // ADI Voice Premium 9.0 (administración): conversación natural en tiempo real si está activada y el modo es «Conversación natural» o «Ejecutivo».
 const rtWanted=()=>!!(staff&&rtCfg&&rtCfg.settings?.enabled&&rtCfg.configured&&!rtCfg.limit_reached&&['conversacion','ejecutivo'].includes(rtCfg.prefs?.mode));
 function loadRealtime(){if(!staff)return Promise.resolve(null);return staffRequest('/api/adi/realtime').then(cfg=>{applyRealtime(cfg);return cfg;}).catch(()=>null);}
 function applyRealtime(cfg,chosen){rtCfg=cfg;root.dataset.voiceMode=cfg?.prefs?.mode||'';if(!chosen)return;
  // Solo cuando la persona cambia el modo en Configuración: al cargar nunca se modifican sus preferencias guardadas.
  if(cfg?.prefs?.mode==='silencioso'&&prefs.voice){prefs.voice=false;savePrefs();paintVoice();hush();}
  if(cfg?.prefs?.mode==='voz'&&cfg.prefs.spoken!==prefs.voice){prefs.voice=cfg.prefs.spoken;savePrefs();paintVoice();}}
 document.addEventListener('adi:realtime',event=>{if(staff&&event.detail)applyRealtime(event.detail,(event.detail.changed||[]).some(k=>k==='mode'||k==='spoken'));});
 const rtPaint=value=>{talkBar.dataset.state=value==='held'?'muted':value==='speaking'?'speaking':value==='processing'||value==='connecting'?'processing':'listening';
  tx(talkText,value==='connecting'?'Conectando la voz…':value==='held'?'En espera · di «Adi, continúa» o «escúchame»':value==='speaking'?'ADI está hablando · habla para interrumpirla':value==='processing'?'Pensando…':value==='hearing'?'Te escucho…':'Escuchando · habla cuando quieras');};
 function rtLine(who,text){const bubble=el('p',undefined,'adi-message '+(who==='user'?'client':'adi')+' adi-rt');if(who!=='user')bubble.append(el('span','ADI','adi-author'));bubble.append(el('span',text,'adi-text'));place(bubble);bottom();}
 async function rtStart(){if(rtOn())return;let createRealtime;try{({createRealtime}=await import('/static/adi-realtime.js?v=9.0'));}catch{note('No se pudo cargar la voz en tiempo real. Puedes escribir tu mensaje.','error');return;}
  rt=rt||createRealtime({request:staffRequest,onLevel:value=>{rtLevel=value;},onTranscript:rtLine,onNote:text=>note(text),
   onEnd:()=>{talkBar.hidden=true;root.classList.remove('adi-talking','adi-rt-live');rtLevel=0;voiceState('');mic.setAttribute('aria-pressed','false');loadRealtime();},
   onState:value=>{rtHeld=value==='held';if(value==='hearing')root.dataset.heard='1';else delete root.dataset.heard;if(value)voiceState(value==='speaking'?'speaking':value==='processing'||value==='connecting'?'processing':'listening');rtPaint(value);}});
  talkBar.hidden=false;root.classList.add('adi-talking','adi-rt-live');mic.setAttribute('aria-pressed','true');hush();
  try{await rt.start({mode:rtCfg.prefs.mode,voice:rtCfg.prefs.voice,volume:rtCfg.prefs.volume});sound('listen');}
  catch(error){note(error.message||'No se pudo iniciar la voz en tiempo real.','error');}}
 mic.addEventListener('click',()=>{if(rtOn()){rt.stop();return;}if(rtWanted()&&window.RTCPeerConnection){rtStart();return;}if(talk.on){endTalk();return;}loadVoiceCfg().then(cfg=>cfg.continuous&&cfg.premium&&window.MediaRecorder?startTalk():listen());});voiceToggle.addEventListener('click',()=>{prefs.voice=!prefs.voice;savePrefs();paintVoice();if(!prefs.voice)hush();else speak(T(GREETING));});voiceState('');paintVoice();
 // Selector de voz en el menú de opciones: lista las voces en español del dispositivo; la elegida queda guardada.
 const voiceBox=el('label',undefined,'adi-voice-pick'),voiceSelect=el('select');ta(voiceSelect,'aria-label','Voz de ADI');voiceBox.append(el('span','Voz de ADI'),voiceSelect);voiceBox.hidden=!canSpeak;menu.append(voiceBox);
 const speedBox=el('label',undefined,'adi-voice-pick adi-voice-speed'),speed=el('input'),speedValue=el('b');speed.type='range';speed.min='0.8';speed.max='1.5';speed.step='0.02';speed.value=String(rate());ta(speed,'aria-label','Velocidad de la voz de ADI');const speedLabel=raw('span');speedLabel.append(el('span','Velocidad de voz'),' ',speedValue);speedBox.append(speedLabel,speed);speedBox.hidden=!canSpeak;
 const paintSpeed=()=>{speedValue.textContent=(EN()?Number(speed.value).toFixed(2):Number(speed.value).toFixed(2).replace('.',','))+'×';speed.setAttribute('aria-valuetext',speedValue.textContent);};paintSpeed();speed.addEventListener('input',paintSpeed);speed.addEventListener('change',()=>{prefs.rate=Number(speed.value);savePrefs();if(voices.length)speak(T('Así sonaré a esta velocidad.'),true);});speed.addEventListener('click',event=>event.stopPropagation());menu.append(speedBox);
 const sample=el('button','Escuchar muestra de voz','adi-voice-sample');sample.type='button';sample.hidden=!canSpeak;sample.addEventListener('click',event=>{event.stopPropagation();if(!voices.length){note(EN()?'This device has no English voices installed.':'Este dispositivo no tiene voces en español instaladas.','error');return;}speak(trySample(),true);});menu.append(sample);
 function fillVoices(){loadVoices();const chosen=pickVoice();voiceSelect.replaceChildren();if(!voices.length){voiceSelect.append(new Option(EN()?'This device has no English voices':'Este dispositivo no tiene voces en español',''));voiceSelect.disabled=true;return;}voiceSelect.disabled=false;for(const voice of [...voices].sort((a,b)=>voiceScore(b)-voiceScore(a)))voiceSelect.append(new Option(voiceLabel(voice),voice.name));if(chosen)voiceSelect.value=chosen.name;}
 voiceSelect.addEventListener('change',()=>{prefs.voiceName=voiceSelect.value;prefs.voice=true;savePrefs();paintVoice();speak(T(SAMPLE));});voiceSelect.addEventListener('click',event=>event.stopPropagation());
 if(canSpeak){fillVoices();speechSynthesis.addEventListener?.('voiceschanged',fillVoices);}
 function setMenu(open){menu.hidden=!open;more.setAttribute('aria-expanded',String(open));if(open){menu.style.maxHeight='';const top=menu.getBoundingClientRect().top,limit=Math.min(innerHeight,panel.getBoundingClientRect().bottom)-top-8;menu.style.maxHeight=Math.max(240,Math.round(limit))+'px';}}
 function setOpen(open,focus=true){clearTimeout(closing);living?.pause(open);let refocus=false;if(!open){setMenu(false);endTalk();rt?.stop();hush();recognizer?.abort();}if(!open)closeHead();if(open){panel.hidden=false;panel.classList.remove('adi-leaving');openHead();pinned=true;autoHidden=false;unread=0;showBadge();root.classList.remove('adi-pulse');poll();if(staff&&!alertsShown)staffAlerts();else if(root.dataset.mode==='team'&&!alertsShown){alertsShown=true;note('Este es el chat de atención a clientes. La consulta de órdenes, presupuestos, citas y licencias con ADI está disponible para administración.');}bottom();grow();if(focus)input.focus();}else if(!panel.hidden){panel.classList.add('adi-leaving');const done=()=>{panel.hidden=true;panel.classList.remove('adi-leaving');};matchMedia('(prefers-reduced-motion:reduce)').matches?done():closing=setTimeout(done,180);refocus=focus;}
  // El foco vuelve a la esfera después de quitar «adi-open»: acoplada al acceso, la esfera está oculta mientras el chat sigue abierto.
  toggle.setAttribute('aria-expanded',String(open));root.classList.toggle('adi-open',open);if(refocus)toggle.focus();}
 const isOpen=()=>root.classList.contains('adi-open');
 toggle.addEventListener('click',()=>{const opening=!isOpen();flash();sound(opening?'open':'close');setOpen(opening);});
 // Aviso de bienvenida en la pantalla de acceso: un mensaje pequeño junto a la esfera, una vez por visita. No abre el chat ni reproduce
 // sonido por su cuenta; se puede cerrar, se retira solo a los ocho segundos y al pulsarlo abre el chat que ya existe.
 if(!dashboard){const seenKey='ordenes-pro:adi-saludo';let seen=false;try{seen=sessionStorage.getItem(seenKey)==='1';}catch{}
  if(!seen){let hide=null;const nudge=el('div',undefined,'adi-nudge'),open=el('button',undefined,'adi-nudge-text'),close=el('button',undefined,'adi-nudge-close'),spark=document.createElementNS('http://www.w3.org/2000/svg','svg'),path=document.createElementNS(spark.namespaceURI,'path'),cross=document.createElementNS(spark.namespaceURI,'svg'),line=document.createElementNS(spark.namespaceURI,'path');
   spark.setAttribute('viewBox','0 0 24 24');spark.setAttribute('aria-hidden','true');path.setAttribute('d','M12 3l1.9 5.8a2 2 0 0 0 1.3 1.3L21 12l-5.8 1.9a2 2 0 0 0-1.3 1.3L12 21l-1.9-5.8a2 2 0 0 0-1.3-1.3L3 12l5.8-1.9a2 2 0 0 0 1.3-1.3z');spark.append(path);cross.setAttribute('viewBox','0 0 24 24');cross.setAttribute('aria-hidden','true');line.setAttribute('d','M18 6 6 18M6 6l12 12');cross.append(line);
   open.type='button';close.type='button';const greet=el('span','¡Hola! Soy ADI, tu asistente virtual de PC-DOCTOR. ¿Necesitas ayuda? ¡Puedes hablar conmigo!');loadVoiceCfg().then(cfg=>{if(cfg.greeting&&!EN()){delete greet.dataset.i18nSrc;greet.textContent=cfg.greeting;}});open.append(spark,greet);close.append(cross);ta(close,'aria-label','Cerrar el aviso de ADI');nudge.setAttribute('role','status');nudge.append(open,close);
   const remember=()=>{try{sessionStorage.setItem(seenKey,'1');}catch{}},dismiss=()=>{clearTimeout(hide);nudge.classList.remove('adi-nudge-in');setTimeout(()=>nudge.remove(),260);};
   close.addEventListener('click',event=>{event.stopPropagation();remember();dismiss();});open.addEventListener('click',()=>{remember();dismiss();if(!isOpen())toggle.click();});toggle.addEventListener('click',()=>{if(nudge.isConnected){remember();dismiss();}});
   // Tres segundos después de cargar, y solo si la persona no está ya usando el chat ni escribiendo sus credenciales.
   setTimeout(()=>{if(isOpen()||document.activeElement?.matches?.('#login-form input')&&document.activeElement.value)return;root.append(nudge);remember();
    // Si a la izquierda de la esfera taparía el botón de citas o el formulario, el aviso se coloca encima de la esfera.
    {const hit=node=>{if(!node)return false;const x=nudge.getBoundingClientRect(),y=node.getBoundingClientRect();return !(x.right<=y.left||y.right<=x.left||x.bottom<=y.top||y.bottom<=x.top);};if(hit(document.querySelector('.login-book'))||hit(document.querySelector('.access-card')))nudge.classList.add('adi-nudge-up');}
    requestAnimationFrame(()=>nudge.classList.add('adi-nudge-in'));hide=setTimeout(dismiss,8000);},3000);}}
 $('adi-minimize').addEventListener('click',()=>{sound('close');setOpen(false);});
 // Cerrar también descarta el borrador sin enviar; minimizar lo conserva. La conversación guardada no se pierde en ningún caso.
 $('adi-close').addEventListener('click',()=>{input.value='';sound('close');setOpen(false);});
 more.addEventListener('click',()=>setMenu(menu.hidden));
 const sounds=$('adi-sound'),restore=$('adi-restore');sounds.checked=prefs.sound;
 // La antigua opción «Abrir el chat al entrar» pasa a ser la preferencia de animaciones de la esfera.
 restore.checked=prefs.motion!==false;tx(restore.nextElementSibling,'Animaciones de la esfera');const applyMotion=()=>{root.classList.toggle('adi-still',prefs.motion===false);if(prefs.motion===false){closeHead();stopLiving();}else{if(isOpen())openHead();startLiving();}};applyMotion();
 sounds.addEventListener('change',()=>{prefs.sound=sounds.checked;savePrefs();if(prefs.sound)sound('message');});restore.addEventListener('change',()=>{prefs.motion=restore.checked;savePrefs();applyMotion();});
 // ADI Settings Premium 10.0: panel de configuración compacto (360–400 px). Las opciones reutilizan las preferencias reales de siempre:
 // sonido, animaciones, movimiento del personaje (robot 3D), respuestas habladas y voz del dispositivo. Nada es decorativo.
 const SET_ICONS={gear:['M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z','M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z'],
  close:['M18 6 6 18','M6 6l12 12'],check:['M20 6 9 17l-5-5'],sound:['M11 5 6 9H2v6h4l5 4V5z','M15.54 8.46a5 5 0 0 1 0 7.07','M19.07 4.93a10 10 0 0 1 0 14.14'],
  sparkle:['M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2z'],move:['M5 9l-3 3 3 3','M9 5l3-3 3 3','M15 19l-3 3-3-3','M19 9l3 3-3 3','M2 12h20','M12 2v20'],
  speech:['M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z','M7 9h10','M7 13h6'],silent:['M11 5 6 9H2v6h4l5 4V5z','M22 9l-6 6','M16 9l6 6'],
  reset:['M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8','M3 3v5h5'],play:['M7 4l13 8-13 8z'],stop:['M6 6h12v12H6z'],voice:['M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z','M19 10v2a7 7 0 0 1-14 0v-2','M12 19v3']};
 const setHead=el('div',undefined,'adi-set-head'),setIcon=el('span',undefined,'adi-set-icon'),setTitles=el('div',undefined,'adi-set-titles'),setSaved=el('span',undefined,'adi-set-saved'),setClose=el('button',undefined,'adi-set-close'),setBody=el('div',undefined,'adi-set-body'),sizeSlot=el('section',undefined,'adi-set-section adi-set-size');
 setIcon.append(svg(SET_ICONS.gear));const setSub=el('small','Personaliza tu asistente');setTitles.append(el('strong','Configuración de ADI'),setSub,setSaved);setSaved.setAttribute('role','status');setSaved.setAttribute('aria-live','polite');setSaved.hidden=true;
 setClose.type='button';setClose.append(svg(SET_ICONS.close));ta(setClose,'aria-label','Cerrar la configuración');ta(setClose,'title','Cerrar');setClose.addEventListener('click',event=>{event.stopPropagation();setMenu(false);more.focus();});
 setHead.append(setIcon,setTitles,setClose);sizeSlot.hidden=true;
 let savedTimer=0;savedHook=()=>{if(menu.hidden)return;setSaved.replaceChildren(svg(SET_ICONS.check),el('span','Cambios guardados'));setSaved.hidden=false;clearTimeout(savedTimer);setSub.hidden=true;savedTimer=setTimeout(()=>{setSaved.hidden=true;setSub.hidden=false;},1800);};
 const section=(title)=>{const box=el('section',undefined,'adi-set-section');box.append(el('h3',title,'adi-set-title'));return box;};
 const switchRow=(input,icon,label)=>{const row=el('label',undefined,'adi-set-switch'),ic=el('span',undefined,'adi-set-ico'),name=el('span',label,'adi-set-label'),knob=el('span',undefined,'adi-switch');input.type='checkbox';input.setAttribute('role','switch');input.className='adi-switch-input';ic.append(svg(icon));knob.setAttribute('aria-hidden','true');row.append(ic,name,input,knob);return row;};
 const spokenSw=el('input'),silent=el('input'),moving=el('input');
 const motionRow=switchRow(restore,SET_ICONS.sparkle,'Animaciones de ADI'),soundRow=switchRow(sounds,SET_ICONS.sound,'Efectos de sonido'),moveRow=switchRow(moving,SET_ICONS.move,'Movimiento del personaje'),spokenRow=switchRow(spokenSw,SET_ICONS.speech,'Respuestas habladas'),silentRow=switchRow(silent,SET_ICONS.silent,'Modo silencioso');
 const paintSwitches=()=>{sounds.checked=!!prefs.sound;spokenSw.checked=!!prefs.voice;silent.checked=!prefs.sound&&!prefs.voice;spokenRow.hidden=voiceToggle.hidden;const live=window.adiLiving;moveRow.hidden=!dashboard||!live||prefs.motion===false||live.prefs().enabled===false;if(!moveRow.hidden)moving.checked=live.prefs().movements!==false;};
 spokenSw.addEventListener('change',()=>{if(spokenSw.checked!==!!prefs.voice)voiceToggle.click();paintSwitches();});
 silent.addEventListener('change',()=>{if(silent.checked){prefs.sound=false;if(prefs.voice)voiceToggle.click();hush();}else prefs.sound=true;savePrefs();paintSwitches();});
 moving.addEventListener('change',()=>{window.adiLiving?.update({movements:moving.checked});savedHook();});
 sounds.addEventListener('change',paintSwitches);restore.addEventListener('change',paintSwitches);new MutationObserver(paintSwitches).observe(voiceToggle,{attributes:true,attributeFilter:['aria-pressed','hidden']});
 const effects=section('Sonido y animaciones');effects.append(soundRow,motionRow,moveRow,spokenRow,silentRow);
 // Voz del dispositivo: nombre simplificado con idioma y región, velocidad, volumen, probar y detener.
 const volBox=el('label',undefined,'adi-voice-pick adi-voice-volume'),vol=el('input'),volValue=el('b');vol.type='range';vol.min='0';vol.max='100';vol.step='5';vol.value=String(Math.round(volume()*100));ta(vol,'aria-label','Volumen de la voz de ADI');
 const volLabel=raw('span');volLabel.append(el('span','Volumen'),volValue);volBox.append(volLabel,vol);const paintVol=()=>{volValue.textContent=vol.value+' %';vol.setAttribute('aria-valuetext',vol.value+' %');};paintVol();
 vol.addEventListener('input',paintVol);vol.addEventListener('change',()=>{prefs.volume=Number(vol.value)/100;savePrefs();if(premium)premium.volume=volume();});vol.addEventListener('click',event=>event.stopPropagation());
 const voiceMeta=el('small','','adi-voice-meta');const paintMeta=()=>{const v=pickVoice();tx(voiceMeta,v?(femaleNames.test(v.name)?'Voz femenina':maleNames.test(v.name)?'Voz masculina':'Voz del dispositivo')+(/natural|neural|online|premium|enhanced/i.test(v.name)?' · natural':''):'');voiceMeta.hidden=!v;};
 voiceBox.append(voiceMeta);voiceSelect.addEventListener('change',paintMeta);if(canSpeak)speechSynthesis.addEventListener?.('voiceschanged',paintMeta);paintMeta();
 tx(sample,'');sample.append(svg(SET_ICONS.play),el('span','Escuchar muestra de voz'));const stopBtn=el('button',undefined,'adi-voice-stop');stopBtn.type='button';stopBtn.append(svg(SET_ICONS.stop));stopBtn.title='Detener';stopBtn.hidden=!canSpeak;ta(stopBtn,'aria-label','Detener la reproducción de la voz');
 stopBtn.addEventListener('click',event=>{event.stopPropagation();hush();});const voiceActions=el('div',undefined,'adi-voice-actions');voiceActions.append(sample,stopBtn);
 const voiceSection=section('Voz de ADI');voiceSection.append(voiceBox,speedBox,volBox,voiceActions);voiceSection.hidden=!canSpeak;tx(voiceBox.querySelector('span'),'Voz');
 setBody.append(sizeSlot,effects,voiceSection);menu.replaceChildren(setHead,setBody);menu.classList.add('adi-setpanel');menu.setAttribute('role','dialog');ta(menu,'aria-label','Configuración de ADI');paintSwitches();
 document.addEventListener('keydown',event=>{if(event.key!=='Escape'||!isOpen()||document.querySelector('dialog[open]'))return;
  // Dentro de la consulta de reparación, Escape la cancela sin cerrar el chat.
  if(check?.isConnected&&check.contains(event.target)){event.stopPropagation();check.querySelector('.adi-check-cancel').click();return;}
  if(booking?.isConnected&&booking.contains(event.target)){event.stopPropagation();booking.querySelector('.adi-check-cancel').click();return;}
  // Acoplado junto al acceso, Escape solo actúa cuando el foco está dentro del chat: no debe cerrarlo mientras se escribe la contraseña.
  if(root.classList.contains('adi-docked')&&!root.contains(document.activeElement))return;event.stopPropagation();if(!menu.hidden){setMenu(false);more.focus();}else if(!(centerEscape&&centerEscape()))setOpen(false);},true);
 document.addEventListener('pointerdown',event=>{if(root.contains(event.target))return void(!menu.hidden&&!menu.contains(event.target)&&!more.contains(event.target)&&setMenu(false));
  // En el panel de trabajo el chat se recoge al usar el resto de la pantalla, para no tapar actividad, menús ni tablas.
  if(dashboard&&isOpen())setOpen(false,false);},true);
 // Capas prioritarias (diálogos, notificaciones, menús): si se abren sobre el chat, este se minimiza y vuelve al cerrarlas.
 const layers='dialog[open],#notify-panel,#account-panel,#assistance-menu[open]';  // «Asistencia» es un details siempre visible en la barra: solo cuenta abierto
 let lastBox=null;const blocked=box=>{if(!box?.width)return false;for(const node of document.querySelectorAll(layers)){if(node.hidden||root.contains(node))continue;if(node.matches('dialog[open]'))return true;const other=node.getBoundingClientRect();if(Math.min(other.right,box.right)-Math.max(other.left,box.left)>16&&Math.min(other.bottom,box.bottom)-Math.max(other.top,box.top)>16)return true;}return false;};
 let layerTimer;new MutationObserver(()=>{clearTimeout(layerTimer);layerTimer=setTimeout(()=>{if(isOpen()){const box=panel.getBoundingClientRect();if(blocked(box)){setOpen(false,false);autoHidden=true;lastBox=box;}}},140);}).observe(document.body,{subtree:true,attributes:true,attributeFilter:['hidden','open'],childList:true});
 // «Comenzar conversación»: visible solo mientras no hay mensajes; lleva al campo de escritura.
 {const welcome=list.querySelector('.adi-welcome');if(welcome){const begin=el('button','Comenzar conversación','adi-start');begin.type='button';begin.addEventListener('click',()=>{input.focus();});const voice=el('button',undefined,'adi-start adi-start-voice');voice.type='button';voice.append(svg(micIcon),el('span','Hablar con ADI'));voice.hidden=true;voice.addEventListener('click',()=>startTalk());loadVoiceCfg().then(cfg=>{voice.hidden=!(cfg.continuous&&cfg.premium&&window.MediaRecorder&&navigator.mediaDevices);});welcome.after(begin,voice);}}
 input.addEventListener('input',()=>{grow();crystalActivity();});
 input.addEventListener('keydown',event=>{if(event.key!=='Enter'||event.shiftKey||event.isComposing||event.keyCode===229)return;event.preventDefault();form.requestSubmit();});
 form.addEventListener('submit',event=>{event.preventDefault();send(input.value);});
 quick.addEventListener('click',event=>{const option=event.target.closest('button');if(!option)return;runShortcut(option.dataset.action||'',option.dataset.message,option.dataset.href);});
 // Accesos rápidos y sugerencias: cada uno ejecuta una función real del chat (consulta, reserva, seguimiento o asesor).
 const shortcuts={licencias:['Comprar licencias','licenses'],servicios:['Servicios técnicos','services'],cita:['Agendar cita','booking'],reparacion:['Consultar reparación','order'],asesor:['Hablar con un asesor','human']};
 function runShortcut(action,message,href){if(action==='licenses')send(T('¿Qué licencias tienen disponibles?'));else if(action==='services')send(T('¿Qué servicios técnicos ofrecen?'));else if(action==='booking')bookingCard({});else if(action==='order')orderCheck();else if(action==='human')human.click();else if(href)location.href=href;else if(message)send(message);}
 function paintSuggestions(keys){list.querySelectorAll('.adi-suggest').forEach(node=>node.remove());const valid=keys.filter(key=>shortcuts[key]&&!(key==='asesor'&&(state==='waiting'||state==='advisor')));if(!valid.length)return;
  const row=el('div',undefined,'adi-suggest');row.setAttribute('role','group');ta(row,'aria-label','Opciones sugeridas');for(const key of valid){const b=el('button',shortcuts[key][0]);b.type='button';b.addEventListener('click',()=>{row.remove();runShortcut(shortcuts[key][1]);});row.append(b);}place(row);bottom();}
 // Consulta de reparación: conocer el número de orden no basta. El servidor envía un código temporal al correo registrado en la
 // orden y solo con ese código muestra el estado. El reto vive en la memoria de esta página; no se guarda en el navegador.
 let check=null;
 function orderCheck(){
  if(check?.isConnected){check.querySelector('input')?.focus();return;}
  const card=el('div',undefined,'adi-check'),title=el('strong','Consultar reparación'),help=el('p','Escribe el número de orden de tu comprobante. Enviaremos un código de verificación al correo registrado en la orden.'),field=el('input'),go=el('button','Enviar código'),cancel=el('button','Cancelar','adi-check-cancel'),message=el('p',undefined,'adi-check-message'),row=el('div',undefined,'adi-check-actions');
  let token='';card.setAttribute('role','group');ta(card,'aria-label','Consultar reparación');field.type='text';field.maxLength=24;field.autocomplete='off';field.spellcheck=false;field.placeholder='PCD-20260101-0001';ta(field,'aria-label','Número de orden');go.type=cancel.type='button';message.setAttribute('role','status');row.append(go,cancel);card.append(title,help,field,message,row);
  cancel.addEventListener('click',()=>{card.remove();check=null;input.focus();});
  const run=async()=>{const value=field.value.trim();if(go.disabled)return;if(!value){tx(message,token?'Escribe el código de 6 dígitos.':'Escribe el número de orden.');field.focus();return;}go.disabled=true;tx(message,token?'Verificando…':'Enviando el código…');
   try{if(!token){const result=await request('/api/public/adi/order/request',{order:value});token=result.token;tx(help,result.message);field.value='';field.maxLength=6;field.inputMode='numeric';field.autocomplete='one-time-code';ta(field,'placeholder','Código de 6 dígitos');ta(field,'aria-label','Código de verificación');tx(go,'Verificar código');tx(message,'');field.focus();}
    else{const order=(await request('/api/public/adi/order/verify',{token,code:value})).order;card.remove();check=null;const bubble=el('p',undefined,'adi-message adi adi-order-result'),body=el('span',undefined,'adi-text');bubble.append(el('span','ADI','adi-author'));
     // En inglés: etiquetas y estado traducidos, fechas como mes/día/año; número de orden, marca y modelo sin cambios.
     const date=value=>EN()&&/^\d{2}\/\d{2}\/\d{4}$/.test(value||'')?value.slice(3,5)+'/'+value.slice(0,2)+'/'+value.slice(6):value,device=order.device_label!==undefined?[T(order.device_label),order.device_name].filter(Boolean).join(' '):order.device;
     rich(body,T('Orden')+' '+order.code+' · '+T('Estado')+': '+T(order.status)+'.'+(device?'\n'+T('Equipo')+': '+device+'.':'')+(order.received?'\n'+T('Ingreso')+': '+date(order.received)+'.':'')+(order.estimated?'\n'+T('Entrega estimada')+': '+date(order.estimated)+'.':'')+(order.tracking_url?'\n'+T('Seguimiento completo')+': '+order.tracking_url:''));bubble.append(body,el('time',clock(new Date())));place(bubble);bottom();sound('message');if(prefs.voice)speak(EN()?'Your order status is '+T(order.status)+'.':'Tu orden está en estado '+order.status+'.');input.focus();}}
   catch(error){tx(message,error.message);sound('error');field.select();}finally{go.disabled=false;}};
  go.addEventListener('click',run);field.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();run();}});
  check=card;quick.hidden=true;place(card);bottom();field.focus();}
 // Reserva desde el chat: el cliente elige servicio, fecha y una hora realmente libre, escribe sus datos, revisa el resumen y acepta
 // las condiciones él mismo; la cita se guarda con la reserva pública de siempre (validaciones, cupos, hora límite, duplicados y correo).
 // ADI solo abre este formulario: nunca crea ni confirma una cita, y el código aparece únicamente cuando el sistema la guardó.
 let booking=null,bookingOptions=null;
 async function bookingCard(prefill){
  if(booking?.isConnected){booking.scrollIntoView({block:'nearest'});booking.querySelector('select,input')?.focus();return;}
  const card=el('div',undefined,'adi-check adi-booking'),title=el('strong','Reservar una cita'),stepText=el('small','','adi-booking-step'),body=el('div',undefined,'adi-booking-body'),message=el('p',undefined,'adi-check-message'),row=el('div',undefined,'adi-check-actions');
  card.setAttribute('role','group');ta(card,'aria-label','Reservar una cita');message.setAttribute('role','status');const head=el('div',undefined,'adi-booking-head');head.append(title,stepText);card.append(head,body,message,row);booking=card;quick.hidden=true;place(card);bottom();
  body.append(el('p','Cargando servicios y horarios…'));
  try{bookingOptions=bookingOptions||await request('/api/public/appointments/services');}catch(error){body.replaceChildren(raw('p',T(error.message)+' '+T('Puedes reservar en /citas o pedir un asesor.')));const close=el('button','Cerrar','adi-check-cancel');close.type='button';close.addEventListener('click',()=>{card.remove();booking=null;});row.replaceChildren(close);return;}
  const o=bookingOptions,key=Array.from(crypto.getRandomValues(new Uint8Array(18)),b=>b.toString(16).padStart(2,'0')).join(''),today=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Guayaquil'}).format(new Date());
  const field=(label,node,extra)=>{const box=el('label',undefined,'adi-booking-field'+(extra?' '+extra:''));box.append(el('span',label),node);return box;};
  const make=(type,name,attrs={})=>{const node=el('input');node.type=type;node.name=name;Object.assign(node,attrs);return node;},select=(name,options,value='')=>{const node=el('select');node.name=name;for(const[k,v]of options)node.append(tx(new Option('',k),v));node.value=value;return node;};
  const service=select('service',[['','Selecciona el servicio'],...o.services.map(item=>[item.code,item.label])],o.services.some(item=>item.code===prefill.service)?prefill.service:''),license=select('license_category',[['','Selecciona el tipo de licencia'],...Object.entries(o.license_categories||{})]);
  const day=make('date','date',{min:today,value:prefill.date&&prefill.date>=today?prefill.date:''}),hour=select('time',[['','Elige servicio y fecha']]),mode=el('p','','adi-booking-mode');hour.disabled=true;
  const name=make('text','name',{autocomplete:'name',maxLength:150}),docType=select('document_type',[['cedula','Cédula'],['ruc','RUC'],['pasaporte','Pasaporte']],'cedula'),ident=make('text','identification',{inputMode:'numeric',maxLength:20,autocomplete:'off'}),phone=make('tel','phone',{autocomplete:'tel',maxLength:20}),mail=make('email','email',{autocomplete:'email',maxLength:254});
  const device=select('device_type',[['','Selecciona el equipo'],...Object.entries(o.device_types||{})]),brand=make('text','brand',{maxLength:100}),reason=el('textarea');reason.name='description';reason.rows=2;reason.maxLength=1000;const notes=make('text','notes',{maxLength:300});
  const privacy=make('checkbox','privacy_consent'),terms=make('checkbox','terms_accept'),comms=make('checkbox','communications_consent'),last4=make('text','id_last4',{inputMode:'numeric',maxLength:4,autocomplete:'off'});
  const consent=(box,text,link)=>{const label=el('label',undefined,'adi-booking-check');const span=el('span');if(link){const a=el('a',link[0]);a.href=link[1];a.target='_blank';a.rel='noopener';span.append(el('span',text[0].trim()),' ',a,' ',el('span',text[1].trim()));}else tx(span,text);label.append(box,span);return label;};
  const licenseBox=field('Tipo de licencia',license);
  const step1=el('div',undefined,'adi-booking-grid'),step2=el('div',undefined,'adi-booking-grid'),step3=el('div',undefined,'adi-booking-grid');
  step1.append(field('Servicio',service,'wide'),licenseBox,field('Fecha',day),field('Hora disponible',hour),mode);
  step2.append(field('Nombre y apellidos',name,'wide'),field('Identificación',docType),field('Número',ident),field('Teléfono',phone),field('Correo (opcional)',mail),field('Tipo de equipo',device),field('Marca y modelo (opcional)',brand),field('Motivo o problema',reason,'wide'),field('Observaciones (opcional)',notes,'wide'));
  const instruction=()=>({cedula:'Ingresa los últimos 4 dígitos de tu cédula registrada',ruc:'Ingresa los últimos 4 dígitos de tu RUC registrado',pasaporte:'Ingresa los últimos 4 dígitos de tu pasaporte registrado'})[docType.value];
  const last4Field=field(instruction(),last4);
  last4Field.firstElementChild.id='adi-booking-identity-caption';
  last4.classList.add('public-identity-value');
  const last4Panel=el('div',undefined,'public-identity-panel');
  last4Panel.append(last4Field);
  window.mountPublicIdentity?.(last4Panel,{manual:true});
  docType.addEventListener('change',()=>tx(last4Field.firstElementChild,instruction()));
  const summary=el('dl',undefined,'adi-booking-summary');step3.append(summary,consent(privacy,['He leído el ',' y autorizo el uso de estos datos para gestionar esta cita.'],['aviso de privacidad','/privacidad']),consent(terms,['Acepto expresamente los ',' vigentes.'],['términos y condiciones del servicio',o.terms?.local_url||'/privacidad']),consent(comms,'Autorizo comunicaciones sobre esta cita por correo o WhatsApp (opcional).'),last4Panel);
  if(!o.terms)step3.append(el('p','No hay condiciones vigentes publicadas: la cita no puede confirmarse en línea ahora. Pide un asesor.','adi-booking-warn'));
  const steps=[step1,step2,step3];let at=0;body.replaceChildren(...steps);
  const back=el('button','Atrás','adi-check-cancel'),next=el('button','Continuar'),cancel=el('button','Cancelar','adi-check-cancel');back.type=next.type=cancel.type='button';row.append(cancel,back,next);
  const paintMode=()=>{const isLicense=service.value===o.license_code;licenseBox.hidden=!isLicense;tx(mode,service.value==='retiro'?'Modalidad: retiro del equipo en el taller.':service.value?'Modalidad: atención presencial en el taller. Si ya eres cliente, te reconocemos por tu identificación.':'');};
  async function loadHours(){const keep=hour.value||prefill.time||'';hour.disabled=true;hour.replaceChildren(tx(new Option('',''),service.value&&day.value?'Consultando horarios…':'Elige servicio y fecha'));if(!service.value||!day.value)return;
   try{const data=await request('/api/public/appointments/availability?date='+encodeURIComponent(day.value)+'&service='+encodeURIComponent(service.value));hour.replaceChildren(tx(new Option('',''),data.slots.length?'Selecciona la hora':'Sin horas libres ese día'));for(const slot of data.slots)hour.append(new Option(slot.time,slot.time));hour.disabled=!data.slots.length;if(data.slots.some(slot=>slot.time===keep))hour.value=keep;if(data.holiday)tx(message,'Ese día es '+data.holiday.label+'.');}
   catch(error){hour.replaceChildren(tx(new Option('',''),error.message));}}
  service.addEventListener('change',()=>{paintMode();loadHours();});day.addEventListener('change',loadHours);paintMode();loadHours();
  const missing=()=>{const need=at===0?[[service,'el servicio'],...(service.value===o.license_code?[[license,'el tipo de licencia']]:[]),[day,'la fecha'],[hour,'la hora']]:at===1?[[name,'tu nombre y apellidos'],[ident,'tu identificación'],[phone,'tu teléfono'],[device,'el tipo de equipo'],[reason,'el motivo']]:[];
   return need.find(([node])=>!String(node.value||'').trim());};
  const paintStepText=()=>{const name=T(['Servicio y horario','Tus datos','Confirmación'][at]);stepText.textContent=(EN()?'Step ':'Paso ')+(at+1)+(EN()?' of 3 · ':' de 3 · ')+name;};card.adiRelabel=paintStepText;
  function paintStep(){steps.forEach((node,index)=>{node.hidden=index!==at;});paintStepText();back.hidden=at===0;tx(next,at===2?'Confirmar cita':'Continuar');
   if(at===2){summary.replaceChildren();for(const[label,value]of [['Servicio',service.selectedOptions[0]?.text+(service.value===o.license_code&&license.value?' · '+license.selectedOptions[0].text:'')],['Fecha y hora',EN()?day.value.slice(5,7)+'/'+day.value.slice(8)+'/'+day.value.slice(0,4)+' at '+hour.value:day.value.split('-').reverse().join('/')+' a las '+hour.value],['Cliente',name.value.trim()],['Identificación',docType.selectedOptions[0].text+' '+ident.value.trim()],['Contacto',[phone.value.trim(),mail.value.trim()].filter(Boolean).join(' · ')],['Equipo',[device.selectedOptions[0]?.text,brand.value.trim()].filter(Boolean).join(' · ')],['Motivo',reason.value.trim()]]){const r=el('div');r.append(el('dt',label),raw('dd',value));summary.append(r);}}
   (steps[at].querySelector('select:not([disabled]),input,textarea'))?.focus();}
  back.addEventListener('click',()=>{at=Math.max(0,at-1);tx(message,'');paintStep();});
  cancel.addEventListener('click',()=>{card.remove();booking=null;note('Reserva cancelada. No se registró ninguna cita.');input.focus();});
  next.addEventListener('click',async()=>{tx(message,'');const lack=missing();if(lack){tx(message,EN()?'Please provide '+T(lack[1])+'.':'Falta '+lack[1]+'.');lack[0].focus();return;}
   if(at<2){at++;paintStep();return;}
   if(!privacy.checked||!terms.checked){tx(message,'Para confirmar, acepta el aviso de privacidad y los términos y condiciones.');(privacy.checked?terms:privacy).focus();return;}
   if(!/^\d{4}$/.test(last4.value)){tx(message,instruction());(last4Panel.querySelector('.public-identity-digits input')||last4).focus();return;}
   next.disabled=true;tx(next,'Guardando tu cita…');
   const data={request_key:key,service:service.value,license_category:service.value===o.license_code?license.value:'',date:day.value,time:hour.value,name:name.value.trim(),document_type:docType.value,identification:ident.value.trim(),phone:phone.value.trim(),email:mail.value.trim(),device_type:device.value,brand:brand.value.trim(),description:reason.value.trim(),notes:notes.value.trim(),
    privacy_consent:privacy.checked,terms_accept:terms.checked,communications_consent:comms.checked,terms_id:o.terms?.id||'',id_last4:last4.value};
   try{const result=await request('/api/public/appointments',data);const done=el('div',undefined,'adi-booking-done');done.setAttribute('role','status');
    const when=new Intl.DateTimeFormat(LANG(),{timeZone:'America/Guayaquil',dateStyle:'full',timeStyle:'short'}).format(new Date(result.starts_at));
    done.append(raw('strong',T('Cita registrada')+' · '+result.code),raw('span',when),el('span',result.message||''),el('small',result.status==='confirmada'?'Guarda tu código: lo necesitarás para consultar o cambiar la cita.':'El taller confirmará tu solicitud. Guarda tu código.'));
    card.replaceWith(done);booking=null;bottom(true);sound('message');document.dispatchEvent(new CustomEvent('adi:booked',{detail:{code:result.code}}));}
   catch(error){tx(message,T(error.fields&&Object.values(error.fields)[0]||error.message)+' '+T('No se registró la cita.'));next.disabled=false;tx(next,'Confirmar cita');sound('error');}});
  paintStep();}
 // La consulta queda siempre a mano bajo el chat, también cuando ya hay conversación (no en el panel interno del personal).
 if(!dashboard){const lookup=el('button','Consultar reparación','adi-human adi-order-open');lookup.type='button';lookup.addEventListener('click',()=>{if(!isOpen())setOpen(true,false);orderCheck();});const foot=el('div',undefined,'adi-foot');human.replaceWith(foot);foot.append(human,lookup);}
 human.addEventListener('click',async()=>{if(busy||state==='waiting'||state==='advisor')return;transient='requesting';paint();try{if(!started)await request('/api/public/adi/message',{message:T('Hola, necesito hablar con un asesor.')});const result=await request('/api/public/adi/human',{});transient='';await poll();setState(result.state||'waiting');note('Solicitud registrada. Te avisaremos aquí cuando un asesor tome la conversación.');document.dispatchEvent(new CustomEvent('adi:sent'));}catch(error){transient='';paint();note(error.message,'error');sound('error');}});
 // Abierto: consulta frecuente. Minimizado: solo si ya existe conversación, para avisar de respuestas del asesor.
 setInterval(()=>{if(!document.hidden&&isOpen()&&(started||dashboard))poll();},2500);
 setInterval(()=>{if(!document.hidden&&!isOpen()&&started)poll();},12000);
 // Al entrar permanece minimizado, salvo que la persona haya elegido «Abrir el chat al entrar» y exista una conversación.
 const docked=document.body.dataset.page==='login'&&matchMedia('(min-width:1100px) and (min-height:600px)').matches;if(docked){root.classList.add('adi-docked');
  // El panel acoplado copia la posición vertical y el alto de la tarjeta de acceso, para que formen un conjunto.
  const card=document.querySelector('.access-card'),align=()=>{const active=matchMedia('(min-width:1100px) and (min-height:600px)').matches,box=card?.getBoundingClientRect();if(!active||!box?.height){panel.style.top=panel.style.bottom=panel.style.height='';return;}const height=Math.min(Math.max(box.height,500),innerHeight-32);panel.style.top=Math.max(16,Math.min(box.top,innerHeight-height-16))+'px';panel.style.bottom='auto';panel.style.height=height+'px';};align();addEventListener('resize',align);addEventListener('load',align);setTimeout(align,700);setTimeout(align,2500);if(card&&'ResizeObserver' in window)new ResizeObserver(align).observe(card);}
 function staffRequest(path,data,signal){return fetch(path,{method:data===undefined?'GET':'POST',credentials:'same-origin',signal,headers:data===undefined?{}:{'Content-Type':'application/json','X-CSRF-Token':staff.csrf},body:data===undefined?undefined:JSON.stringify(data)})
  .catch(()=>{throw new Error('Sin conexión. Tu mensaje sigue en el editor.');}).then(async response=>{let result;try{result=await response.json();}catch{throw new Error('No se pudo conectar con ADI. Inténtalo de nuevo.');}if(!response.ok)throw new Error(result.error||'No se pudo consultar.');return result;});}
 // Enlaces de la respuesta (órdenes citadas, módulos consultados): abren el módulo del panel.
 function staffLinks(links){if(!links.length)return;const row=el('div',undefined,'adi-suggest adi-staff-links');row.setAttribute('role','group');row.setAttribute('aria-label','Abrir en Órdenes Pro');
  for(const item of links.slice(0,5)){if(!/^#[a-z]/.test(item.href||''))continue;const b=el('button',item.label);b.type='button';b.addEventListener('click',()=>{location.hash=item.href;if(matchMedia('(max-width:700px)').matches)setOpen(false,false);});row.append(b);}place(row);bottom();}
 // ── ADI Conversation Center 6.0 (solo administración) ─────────────────────────────────────────────────────
 // Ventana compacta 420×640, ampliada 720 px, pantalla completa y tamaño manual; historial de conversaciones propias; 5 modos que solo ajustan
 // las instrucciones de la IA en el servidor; tarjetas con filas reales (3 visibles y el resto al expandir). Nada de esto modifica registros.
 const CENTER_MODES=[['personal','Personal','ADI Personal · asistente general del gerente'],['management','Gerencia','ADI Gerencia · prioridades del día, atrasos y decisiones'],['technical','Técnico','ADI Technical Expert · informática, reparación y microelectrónica'],['customer','Clientes','ADI Customer Care · atención al cliente, ventas y garantías'],['finance','Finanzas','ADI Finanzas · ventas, cobros, cartera y caja (solo lectura)'],['education','Educación','ADI Education · capacitación técnica y profesional'],['business','Negocios','ADI Business Intelligence · órdenes, inventario y finanzas operativas']];
 // Sugerencias por categoría: solo consultas que ADI responde con datos reales (también sin proveedor de IA).
 const MODE_SUGGESTIONS={personal:[['Resumen del día','Dame el resumen del taller de hoy.'],['Citas de hoy','¿Qué citas hay hoy?'],['Citas de mañana','¿Qué citas hay mañana?'],['Conversaciones','¿Hay conversaciones con clientes pendientes?']],
  management:[['Resumen gerencial','Dame el resumen gerencial de hoy.'],['Trabajos atrasados','¿Qué trabajos están atrasados o pendientes?'],['Listos para entregar','¿Qué órdenes están listas para entregar?'],['Recibidas hoy','¿Qué órdenes se recibieron hoy?']],
  technical:[['Órdenes en proceso','¿Qué órdenes están en proceso?'],['En espera','¿Cuántas órdenes hay en espera?'],['Trabajos atrasados','¿Qué trabajos están atrasados o pendientes?'],['Mantenimientos','¿Qué mantenimientos están próximos?']],
  customer:[['Esperan respuesta','¿Qué órdenes esperan respuesta del cliente?'],['Presupuestos pendientes','¿Qué presupuestos están pendientes de respuesta del cliente?'],['Citas de hoy','¿Qué citas hay hoy?'],['Conversaciones','¿Hay conversaciones con clientes pendientes?']],
  finance:[['Por cobrar','¿Cuánto hay por cobrar en cartera?'],['Presupuestos aprobados','¿Qué presupuestos están aprobados?'],['Listos para entregar','¿Qué órdenes están listas para entregar?'],['Resumen del mes','Dame el resumen gerencial del mes.']],
  education:[['BIOS y UEFI','¿Qué es el BIOS y en qué se diferencia del UEFI?'],['Batería','¿Cómo diagnosticar una batería de laptop?'],['MOSFET','Explícame cómo funciona un MOSFET en la placa.'],['Firmware SPI','¿Qué es el firmware en la memoria SPI?']],
  business:[['Órdenes activas','¿Cuántas órdenes activas hay?'],['Clientes','¿Cuántos clientes hay registrados?'],['Licencias','¿Cómo está el inventario de licencias y cuáles vencen pronto?'],['Presupuestos pendientes','¿Qué presupuestos están pendientes de respuesta del cliente?']]};
 // Modo automático: la categoría sigue al módulo abierto (ruta #módulo). Elegir una categoría a mano lo desactiva.
 const MODULE_MODES={home:'management',reports:'management',activity:'management',system:'management',orders:'technical',devices:'technical',maintenance:'technical',deliveries:'technical',
  clients:'customer',appointments:'customer',live:'customer',pqrs:'customer',mail:'customer',invoicing:'finance',sales:'finance',inventory:'business',licenses:'business',adi:'personal',settings:'personal'};
 const MODULE_NAMES={home:'Inicio',reports:'Reportes',activity:'Actividad',system:'Sistema',orders:'Órdenes',devices:'Equipos',maintenance:'Mantenimientos',deliveries:'Entregas',clients:'Clientes',appointments:'Citas',live:'Atención en vivo',pqrs:'PQRS',mail:'Correo',invoicing:'Facturación',sales:'Ventas',inventory:'Inventario',licenses:'Licencias',adi:'ADI',settings:'Configuración'};
 const currentModule=()=>{const name=(location.hash.match(/^#([a-z]+)/)||[])[1]||'home';return MODULE_MODES[name]?name:'home';};
 const modeOf=()=>prefs.auto?MODULE_MODES[currentModule()]:(MODE_SUGGESTIONS[prefs.mode]?prefs.mode:'personal');
 const modeLabel=key=>(CENTER_MODES.find(m=>m[0]===key)||CENTER_MODES[0])[1];
 const CENTER_ICONS={history:['M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8','M3 3v5h5','M12 7v5l4 2'],wide:['M15 3h6v6','M9 21H3v-6','M21 3l-7 7','M3 21l7-7'],narrow:['M4 14h6v6','M20 10h-6V4','M14 10l7-7','M3 21l7-7'],full:['M8 3H5a2 2 0 0 0-2 2v3','M21 8V5a2 2 0 0 0-2-2h-3','M3 16v3a2 2 0 0 0 2 2h3','M16 21h3a2 2 0 0 0 2-2v-3'],exitFull:['M8 3v3a2 2 0 0 1-2 2H3','M21 8h-3a2 2 0 0 1-2-2V3','M3 16h3a2 2 0 0 1 2 2v3','M16 21v-3a2 2 0 0 1 2-2h3'],open:['M15 3h6v6','M10 14 21 3','M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6'],copy:['M8 8h12v12H8z','M16 8V4H4v12h4'],plus:['M12 5v14','M5 12h14'],back:['M19 12H5','M12 19l-7-7 7-7']};
 let centerEscape=null,centerReady=false,aiNoted=false;
 const centerButton=(icon,label,run,className)=>{const b=el('button',undefined,'adi-center-btn'+(className?' '+className:''));b.type='button';b.append(svg(icon));ta(b,'title',label);ta(b,'aria-label',label);b.addEventListener('click',run);return b;};
 const narrowScreen=()=>matchMedia('(max-width:640px)').matches;
  // ADI 8.0: compacto 400×580, normal 460×680 (predeterminado), ampliado 620 px de ancho y alto disponible, y pantalla completa.
 // El tamaño manual (asa) y la posición (arrastrando la cabecera) se recuerdan en este equipo y siempre se ajustan a la pantalla real.
 const LAYOUTS=['compact','normal','wide','full'];
 function centerLayout(){const layout=LAYOUTS.includes(prefs.layout)?prefs.layout:'normal';root.dataset.layout=layout;
  const custom=layout!=='full'&&!narrowScreen()&&prefs.size&&prefs.size.w>0;panel.style.width=custom?Math.min(prefs.size.w,innerWidth-24)+'px':'';panel.style.height=custom?Math.min(prefs.size.h,innerHeight-32)+'px':'';
  const full=panel.querySelector('.adi-center-full');
  if(full){full.replaceChildren(svg(layout==='full'?CENTER_ICONS.exitFull:CENTER_ICONS.full));const tip=layout==='full'?'Restaurar el tamaño de la ventana':'Maximizar la ventana';ta(full,'title',tip);ta(full,'aria-label',tip);full.setAttribute('aria-pressed',String(layout==='full'));}
  for(const b of panel.querySelectorAll('.adi-size-pick button'))b.setAttribute('aria-checked',String(b.dataset.layout===layout));
  placePanel();syncSide();}
 function setLayout(layout){if(layout==='full'){prefs.layout=prefs.layout==='full'?(prefs.restore||'normal'):'full';if(prefs.layout==='full')prefs.restore=LAYOUTS.includes(root.dataset.layout)&&root.dataset.layout!=='full'?root.dataset.layout:'normal';}else{prefs.layout=layout;delete prefs.size;}savePrefs();centerLayout();bottom(true);}
 // Posición: desplazamiento respecto del lugar original, limitado para que la ventana nunca quede fuera de la pantalla.
 function placePanel(x=prefs.pos?.x||0,y=prefs.pos?.y||0){panel.style.translate='';if(root.dataset.layout==='full'||narrowScreen()||panel.hidden)return[0,0];
  const r=panel.getBoundingClientRect(),m=8,dx=Math.round(Math.max(m-r.left,Math.min(innerWidth-m-r.right,x))),dy=Math.round(Math.max(m-r.top,Math.min(innerHeight-m-r.bottom,y)));
  panel.style.translate=dx||dy?dx+'px '+dy+'px':'';return[dx,dy];}
 function centerMove(head){head.addEventListener('pointerdown',event=>{if(event.button!==0||event.target.closest('button,a,input,select,textarea,label,.adi-menu')||root.dataset.layout==='full'||narrowScreen())return;
   const sx=event.clientX,sy=event.clientY,bx=prefs.pos?.x||0,by=prefs.pos?.y||0;let moved=false;head.setPointerCapture?.(event.pointerId);
   const move=e=>{if(!moved&&Math.hypot(e.clientX-sx,e.clientY-sy)<5)return;if(!moved){moved=true;root.classList.add('adi-moving');}placePanel(bx+e.clientX-sx,by+e.clientY-sy);};
   const up=e=>{head.removeEventListener('pointermove',move);head.removeEventListener('pointerup',up);head.removeEventListener('pointercancel',up);if(!moved)return;root.classList.remove('adi-moving');const[x,y]=placePanel(bx+e.clientX-sx,by+e.clientY-sy);prefs.pos={x,y};savePrefs();};
   head.addEventListener('pointermove',move);head.addEventListener('pointerup',up);head.addEventListener('pointercancel',up);});}
 function resetWindow(){delete prefs.size;delete prefs.pos;delete prefs.restore;prefs.layout='normal';savePrefs();centerLayout();bottom(true);note('Ventana restablecida: tamaño normal y posición original.');}
 // Menú de opciones: tamaño de la ventana, restablecer y (en ventanas estrechas) la voz, que sale de la cabecera.
 function centerMenu(){const box=el('div',undefined,'adi-size-pick');box.setAttribute('role','radiogroup');ta(box,'aria-label','Tamaño de la ventana');
  for(const[key,label]of [['compact','Compacto'],['normal','Normal'],['wide','Ampliado']]){const b=el('button',label);b.type='button';b.dataset.layout=key;b.setAttribute('role','radio');b.addEventListener('click',event=>{event.stopPropagation();setLayout(key);});box.append(b);}
  const reset=el('button',undefined,'adi-menu-action adi-set-reset');reset.type='button';reset.append(svg(SET_ICONS.reset),el('span','Restablecer tamaño y posición'));reset.addEventListener('click',event=>{event.stopPropagation();resetWindow();setMenu(false);more.focus();});
  sizeSlot.replaceChildren(el('h3','Tamaño de la ventana','adi-set-title adi-menu-title'),box,reset);sizeSlot.hidden=false;}
 // Tamaño manual (solo escritorio, modo compacto): asa en la esquina superior izquierda, con ratón, táctil o flechas del teclado.
 function centerGrip(){const grip=el('button',undefined,'adi-grip');grip.type='button';ta(grip,'aria-label','Cambiar el tamaño de la ventana (flechas). Doble clic para restablecer');ta(grip,'title','Arrastra para cambiar el tamaño · doble clic para restablecer');
  const clamp=(w,h)=>({w:Math.round(Math.max(360,Math.min(w,innerWidth-24))),h:Math.round(Math.max(480,Math.min(h,innerHeight-32)))});
  const commit=(w,h)=>{if(root.dataset.layout==='full')prefs.layout=prefs.restore||'normal';prefs.size=clamp(w,h);savePrefs();centerLayout();};
  grip.addEventListener('pointerdown',event=>{if(narrowScreen())return;event.preventDefault();const box=panel.getBoundingClientRect(),x=event.clientX,y=event.clientY;grip.setPointerCapture(event.pointerId);root.classList.add('adi-resizing');
   const move=e=>{const s=clamp(box.width+(x-e.clientX),box.height+(y-e.clientY));panel.style.width=s.w+'px';panel.style.height=s.h+'px';};
   const up=e=>{grip.removeEventListener('pointermove',move);grip.removeEventListener('pointerup',up);grip.removeEventListener('pointercancel',up);root.classList.remove('adi-resizing');const b=panel.getBoundingClientRect();commit(b.width,b.height);};
   grip.addEventListener('pointermove',move);grip.addEventListener('pointerup',up);grip.addEventListener('pointercancel',up);});
  grip.addEventListener('keydown',event=>{const step=event.shiftKey?60:20,d={ArrowLeft:[step,0],ArrowRight:[-step,0],ArrowUp:[0,step],ArrowDown:[0,-step]}[event.key];if(!d)return;event.preventDefault();const b=panel.getBoundingClientRect();commit(b.width+d[0],b.height+d[1]);});
  grip.addEventListener('dblclick',()=>{delete prefs.size;savePrefs();centerLayout();});return grip;}
 // Historial: solo las conversaciones del propio usuario (el servidor lo comprueba). Abrir una la continúa; «Nueva» empieza otra.
 let historyBox=null,historyView='recientes',historyTerm='',historyTimer=0;
 const sideHistory=()=>root.dataset.layout==='full'&&innerWidth>=900;
 function closeHistory(focus=true){if(!historyBox)return false;historyBox.remove();historyBox=null;delete root.dataset.side;panel.querySelector('.adi-center-history')?.setAttribute('aria-expanded','false');if(focus)panel.querySelector('.adi-center-history')?.focus();return true;}
 function keepSide(){return !!historyBox?.classList.contains('adi-history-side');}
 function newConversation(){adminConv='';shownOrders=[];list.replaceChildren();adminSeq=0;lastId=0;lastDay='';quick.hidden=false;note('Nueva conversación. Las anteriores siguen en el historial.');if(keepSide())refreshHistory();else closeHistory(false);input.focus();}
 // ADI 8.0 · fase 5: agrupación por fecha (zona de Ecuador). Las fijadas van primero en «Recientes».
 function historyGroup(stamp){const when=new Date(String(stamp||'').replace(' ','T'));if(Number.isNaN(when.getTime()))return 'Anteriores';
  const day=dayKey(when),today=dayKey(new Date()),diff=Math.round((Date.parse(today)-Date.parse(day))/864e5);
  return diff<=0?'Hoy':diff===1?'Ayer':diff<7?'Últimos 7 días':day.slice(0,7)===today.slice(0,7)?'Este mes':'Anteriores';}
 function manageConversation(row,action,extra){return staffRequest('/api/adi/conversations/'+encodeURIComponent(row.id),{action,...extra});}
 function historyRow(row,ready){const item=el('div',undefined,'adi-history-row');item.dataset.id=String(row.id);if(row.favorite)item.dataset.pinned='true';
  const open=el('button',undefined,'adi-history-item');open.type='button';if(String(row.id)===adminConv)open.setAttribute('aria-current','true');const when=new Date(String(row.updated_at||'').replace(' ','T'));
  if(row.favorite){const pin=el('span','Fijada','adi-history-pin');open.append(pin);}
  open.append(raw('strong',row.title||'Conversación'),raw('small',Number.isNaN(when.getTime())?'':longStamp(when)));open.addEventListener('click',()=>loadConversation(row.id));
  const more=centerButton(['M12 6h.01','M12 12h.01','M12 18h.01'],'Opciones de «'+(row.title||'Conversación')+'»',()=>toggleRowMenu(item,row,ready,more),'adi-history-more');more.setAttribute('aria-haspopup','true');more.setAttribute('aria-expanded','false');
  item.append(open,more);return item;}
 function closeRowMenus(){for(const m of historyBox?.querySelectorAll('.adi-history-menu,.adi-history-edit,.adi-history-confirm')||[])m.remove();for(const b of historyBox?.querySelectorAll('.adi-history-more[aria-expanded=true]')||[])b.setAttribute('aria-expanded','false');}
 function toggleRowMenu(item,row,ready,more){const open=item.querySelector('.adi-history-menu');closeRowMenus();if(open){more.focus();return;}
  const menu=el('div',undefined,'adi-history-menu');menu.setAttribute('role','menu');ta(menu,'aria-label','Opciones de la conversación');more.setAttribute('aria-expanded','true');
  const entry=(label,run,cls)=>{const b=el('button',label,'adi-history-menu-item'+(cls?' '+cls:''));b.type='button';b.setAttribute('role','menuitem');b.addEventListener('click',run);menu.append(b);return b;};
  entry('Renombrar',()=>renameRow(item,row));
  if(ready){entry(row.favorite?'Quitar de fijadas':'Fijar',()=>flagRow(row,'favorite',!row.favorite,row.favorite?'Conversación quitada de fijadas.':'Conversación fijada.'));
   entry(row.archived?'Desarchivar':'Archivar',()=>flagRow(row,'archive',!row.archived,row.archived?'Conversación restaurada.':'Conversación archivada. La encuentras en «Archivadas».'));}
  entry('Eliminar',()=>confirmDelete(item,row),'adi-danger');
  menu.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();closeRowMenus();more.focus();return;}if(!['ArrowDown','ArrowUp'].includes(event.key))return;event.preventDefault();const items=[...menu.querySelectorAll('button')],at=items.indexOf(document.activeElement);items[(at+(event.key==='ArrowDown'?1:-1)+items.length)%items.length].focus();});
  item.append(menu);menu.querySelector('button').focus();}
 async function flagRow(row,action,value,done){closeRowMenus();try{await manageConversation(row,action,{value});note(done);refreshHistory();}catch(error){note('No se pudo actualizar la conversación: '+error.message,'error');}}
 function renameRow(item,row){closeRowMenus();const form=el('form',undefined,'adi-history-edit'),field=el('input');field.value=row.title||'';field.maxLength=80;ta(field,'aria-label','Nuevo nombre de la conversación');
  const save=el('button','Guardar','adi-history-save');save.type='submit';const cancel=el('button','Cancelar','adi-history-cancel');cancel.type='button';
  const stop=()=>{form.remove();item.querySelector('.adi-history-more').focus();};cancel.addEventListener('click',stop);
  form.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();stop();}});
  form.addEventListener('submit',async event=>{event.preventDefault();const title=field.value.replace(/\s+/g,' ').trim();if(!title){field.focus();return;}if(title===row.title){stop();return;}
   save.disabled=true;try{await manageConversation(row,'rename',{title});note('Conversación renombrada.');refreshHistory();}catch(error){save.disabled=false;note('No se pudo renombrar: '+error.message,'error');}});
  form.append(field,save,cancel);item.append(form);field.focus();field.select();}
 function confirmDelete(item,row){closeRowMenus();const box=el('div',undefined,'adi-history-confirm');box.setAttribute('role','alertdialog');ta(box,'aria-label','Confirmar eliminación');
  const yes=el('button','Eliminar','adi-history-delete');yes.type='button';const no=el('button','Cancelar','adi-history-cancel');no.type='button';
  const stop=()=>{box.remove();item.querySelector('.adi-history-more').focus();};no.addEventListener('click',stop);
  box.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();stop();}});
  yes.addEventListener('click',async()=>{yes.disabled=true;try{await manageConversation(row,'delete');if(String(row.id)===adminConv){adminConv='';shownOrders=[];list.replaceChildren();adminSeq=0;lastId=0;lastDay='';quick.hidden=false;}note('Conversación eliminada.');refreshHistory();}catch(error){yes.disabled=false;note('No se pudo eliminar: '+error.message,'error');}});
  box.append(raw('p','¿Eliminar «'+(row.title||'Conversación')+'»? Se borran sus mensajes y no se puede deshacer.'),yes,no);item.append(box);no.focus();}
 async function refreshHistory(){const box=historyBox;if(!box)return;const rows=box.querySelector('.adi-history-list');
  for(const t of box.querySelectorAll('.adi-history-view'))t.setAttribute('aria-pressed',String(t.dataset.view===historyView));
  try{const data=await staffRequest('/api/adi/conversations?view='+encodeURIComponent(historyView)+(historyTerm?'&q='+encodeURIComponent(historyTerm):''));if(historyBox!==box)return;rows.replaceChildren();
   box.querySelector('.adi-history-views').hidden=!data.history_ready;
   if(!data.rows?.length){rows.append(el('p',historyTerm?'No hay conversaciones que coincidan con «'+historyTerm+'».':historyView==='favoritas'?'No hay conversaciones fijadas.':historyView==='archivadas'?'No hay conversaciones archivadas.':'Todavía no hay conversaciones guardadas.','adi-history-empty'));return;}
   const groups=new Map();
   for(const row of data.rows.slice(0,60)){const g=historyView==='recientes'&&row.favorite?'Fijadas':historyGroup(row.updated_at);if(!groups.has(g))groups.set(g,[]);groups.get(g).push(row);}
   for(const g of ['Fijadas','Hoy','Ayer','Últimos 7 días','Este mes','Anteriores']){if(!groups.has(g))continue;const sec=el('section',undefined,'adi-history-group');ta(sec,'aria-label',g);sec.append(raw('h4',g));for(const row of groups.get(g))sec.append(historyRow(row,data.history_ready));rows.append(sec);}}
  catch(error){if(historyBox===box){rows.replaceChildren();rows.append(el('p','No se pudo cargar el historial: '+error.message,'adi-history-empty'));}}}
 function placeSide(){if(!keepSide())return;const modes=panel.querySelector('.adi-modes');historyBox.style.top=(modes?modes.offsetTop+modes.offsetHeight:0)+'px';}
 function openHistory(side=false){if(historyBox&&side!==true){closeHistory();return;}if(historyBox)return;const box=el('section',undefined,'adi-history');box.setAttribute('role','region');ta(box,'aria-label','Historial de conversaciones');historyBox=box;panel.querySelector('.adi-center-history')?.setAttribute('aria-expanded','true');
  const head=el('div',undefined,'adi-history-head'),back=centerButton(CENTER_ICONS.back,side===true?'Ocultar historial':'Volver a la conversación',()=>closeHistory()),fresh=el('button',undefined,'adi-history-new');fresh.type='button';fresh.append(svg(CENTER_ICONS.plus),el('span','Nueva'));ta(fresh,'title','Nueva conversación');fresh.addEventListener('click',newConversation);
  head.append(back,el('strong','Historial'),fresh);
  const find=el('input',undefined,'adi-history-search');find.type='search';ta(find,'placeholder','Buscar conversaciones…');ta(find,'aria-label','Buscar en el historial');find.value=historyTerm;
  find.addEventListener('input',()=>{clearTimeout(historyTimer);historyTimer=setTimeout(()=>{historyTerm=find.value.trim().slice(0,100);refreshHistory();},300);});
  const views=el('div',undefined,'adi-history-views');views.setAttribute('role','group');ta(views,'aria-label','Vista del historial');
  for(const[key,label]of [['recientes','Recientes'],['favoritas','Fijadas'],['archivadas','Archivadas']]){const b=el('button',label,'adi-history-view');b.type='button';b.dataset.view=key;b.addEventListener('click',()=>{historyView=key;refreshHistory();});views.append(b);}
  const rows=el('div',undefined,'adi-history-list');rows.append(el('p','Cargando conversaciones…','adi-history-empty'));box.append(head,find,views,rows);
  if(side===true){box.classList.add('adi-history-side');root.dataset.side='true';panel.append(box);placeSide();}else{list.before(box);back.focus();}
  refreshHistory();}
 // En pantalla completa (≥ 900 px) el historial queda fijo a la izquierda; al salir de ella se retira.
 function syncSide(){if(!staff)return;if(sideHistory()){if(!historyBox)openHistory(true);else if(!keepSide()){closeHistory(false);openHistory(true);}else placeSide();}else if(keepSide())closeHistory(false);}
 addEventListener('resize',()=>{clearTimeout(syncSide.t);syncSide.t=setTimeout(syncSide,150);});
 async function loadConversation(id){try{const data=await staffRequest('/api/adi/conversations/'+encodeURIComponent(id));if(keepSide())refreshHistory();else closeHistory(false);adminConv=String(data.conversation.id);shownOrders=[];list.replaceChildren();adminSeq=0;lastId=0;lastDay='';quick.hidden=true;started=true;
   draw((data.messages||[]).map(m=>({id:++adminSeq+1e9,author:m.role==='user'?'client':'adi',content:m.content,created_at:m.created_at})));const lastLinks=[...(data.messages||[])].reverse().find(m=>m.role!=='user')?.links||[];staffLinks(lastLinks);bottom(true);input.focus();}
  catch(error){note('No se pudo abrir la conversación: '+error.message,'error');}}
 // Modos: preferencia de este navegador; el servidor valida el valor y solo cambia las instrucciones de la IA.
 let paintModes=()=>{},modePopClose=()=>false;
 function centerModes(){const wrap=el('div',undefined,'adi-modes'),bar=el('div',undefined,'adi-mode-radios');bar.setAttribute('role','radiogroup');ta(bar,'aria-label','Especialidad de ADI');
  const moreBtn=el('button',undefined,'adi-mode adi-mode-more');moreBtn.type='button';moreBtn.append(el('span','Más'),svg(['m6 9 6 6 6-6']));ta(moreBtn,'aria-haspopup','true');moreBtn.setAttribute('aria-expanded','false');ta(moreBtn,'title','Más categorías y modo automático');
  const pop=el('div',undefined,'adi-mode-pop');pop.hidden=true;pop.setAttribute('role','menu');ta(pop,'aria-label','Más especialidades y modo automático');
  const radios=[];
  const choose=key=>{const was=prefs.auto;if(!was&&(prefs.mode||'personal')===key)return;prefs.mode=key;prefs.auto=false;savePrefs();paintModes();const tip=CENTER_MODES.find(m=>m[0]===key)[2];note('Modo '+tip.split(' · ')[0]+'.'+(was?' Modo automático desactivado.':''));};
  for(const[key,label,tip]of CENTER_MODES){const b=el('button',label,'adi-mode');b.type='button';b.dataset.mode=key;b.setAttribute('role','radio');ta(b,'title',tip);b.addEventListener('click',()=>choose(key));bar.append(b);radios.push(b);}
  const setPop=open=>{pop.hidden=!open;moreBtn.setAttribute('aria-expanded',String(open));if(open){paintPop();(pop.querySelector('button')||moreBtn).focus();}};
  function paintPop(){pop.replaceChildren();const active=modeOf();const hidden=radios.filter(b=>b.hidden);
   if(hidden.length){pop.append(el('p','Categorías','adi-mode-pop-title'));for(const b of hidden){const i=el('button',b.textContent,'adi-mode-pop-item');i.type='button';i.setAttribute('role','menuitemradio');i.setAttribute('aria-checked',String(b.dataset.mode===active));ta(i,'title',b.title);i.addEventListener('click',()=>{setPop(false);choose(b.dataset.mode);moreBtn.focus();});pop.append(i);}}
   const auto=el('button',undefined,'adi-mode-pop-item adi-mode-auto');auto.type='button';auto.setAttribute('role','menuitemcheckbox');auto.setAttribute('aria-checked',String(!!prefs.auto));
   auto.append(el('strong','Modo automático'),el('small',prefs.auto?'Ahora: '+modeLabel(active)+' ('+MODULE_NAMES[currentModule()]+')':'Elige la categoría según el módulo abierto'));
   auto.addEventListener('click',()=>{prefs.auto=!prefs.auto;savePrefs();paintModes();paintPop();pop.querySelector('.adi-mode-auto')?.focus();note(prefs.auto?'Modo automático: ADI usará la categoría '+modeLabel(modeOf())+' en '+MODULE_NAMES[currentModule()]+'.':'Modo automático desactivado. Categoría '+modeLabel(modeOf())+'.');});pop.append(auto);}
  moreBtn.addEventListener('click',()=>setPop(pop.hidden));modePopClose=()=>{if(pop.hidden)return false;setPop(false);moreBtn.focus();return true;};
  pop.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();setPop(false);moreBtn.focus();return;}
   if(!['ArrowDown','ArrowUp'].includes(event.key))return;event.preventDefault();const items=[...pop.querySelectorAll('button')],at=items.indexOf(document.activeElement);items[(at+(event.key==='ArrowDown'?1:-1)+items.length)%items.length]?.focus();});
  document.addEventListener('pointerdown',event=>{if(!pop.hidden&&!wrap.contains(event.target))setPop(false);});
  // Las categorías que no caben en una fila pasan a «Más» (la elegida siempre queda visible).
  function fit(){for(const b of radios)b.hidden=false;if(!wrap.isConnected||!wrap.clientWidth)return;const active=modeOf();
   for(let i=radios.length-1;i>=0&&bar.scrollWidth>bar.clientWidth+1;i--){if(radios[i].dataset.mode!==active)radios[i].hidden=true;}
   if(bar.scrollWidth>bar.clientWidth+1)for(const b of radios)if(b.dataset.mode!==active)b.hidden=true;}
  paintModes=()=>{const active=modeOf();for(const b of radios){const on=b.dataset.mode===active;b.setAttribute('aria-checked',String(on));b.tabIndex=on?0:-1;b.dataset.auto=String(on&&!!prefs.auto);}
   root.dataset.adiMode=active;wrap.dataset.auto=String(!!prefs.auto);moreBtn.dataset.auto=String(!!prefs.auto);tx(moreBtn.firstChild,prefs.auto?'Auto':'Más');fit();moreBtn.dataset.hidden=String(radios.filter(b=>b.hidden).length);
   if(staff)staffQuick();if(!pop.hidden)paintPop();};
  bar.addEventListener('keydown',event=>{const keys=['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End'];if(!keys.includes(event.key))return;event.preventDefault();const items=radios.filter(b=>!b.hidden),at=items.findIndex(b=>b.dataset.mode===modeOf());
   const next=event.key==='Home'?0:event.key==='End'?items.length-1:(at+(['ArrowLeft','ArrowUp'].includes(event.key)?-1:1)+items.length)%items.length;items[next].click();items[next].focus();});
  if('ResizeObserver'in window)new ResizeObserver(()=>{const before=radios.map(b=>b.hidden).join();fit();if(before!==radios.map(b=>b.hidden).join())moreBtn.dataset.hidden=String(radios.filter(b=>b.hidden).length);}).observe(wrap);
  addEventListener('hashchange',()=>{if(prefs.auto)paintModes();});
  wrap.append(bar,moreBtn,pop);requestAnimationFrame(()=>paintModes());paintModes();return wrap;}
 // Tarjetas inteligentes: solo filas reales devueltas por el servidor; 3 visibles y el resto al expandir (forma simple).
 // ADI 8.0: si el servidor envía los datos de cada orden (item.order), cada una es una tarjeta individual con prioridad, datos y acciones.
 const CARD_ICONS={user:['M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2','M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8z'],wallet:['M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1','M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4'],
  chat:['M7.9 20A9 9 0 1 0 4 16.1L2 22z'],link:['M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71','M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71'],chevron:['m6 9 6 6 6-6'],
  red:['M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z','M12 9v4','M12 17h.01'],yellow:['M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z','M12 6v6l4 2'],
  blue:['M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z','M12 16v-4','M12 8h.01'],green:['M22 11.08V12a10 10 0 1 1-5.93-9.14','M22 4 12 14.01l-3-3'],gray:['M21 8v13H3V8','M1 3h22v5H1z','M10 12h4'],
  search:['M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z','m21 21-4.3-4.3']};
 const cardIcon=name=>CENTER_ICONS[name]||CARD_ICONS[name]||CENTER_ICONS.open;
 let shownOrders=[];   // ids de la última lista de órdenes mostrada, en el orden visible: «abre la segunda» se resuelve con ellos en el servidor
 // Tras una referencia («abre la segunda»): ir a la ruta pedida o abrir el borrador de WhatsApp de esa orden. Nunca envía nada.
 function afterReference(out){if(out.draft){const tile=[...list.querySelectorAll('.adi-card-rich[data-kind=selection] .adi-order')].pop();[...(tile?.querySelectorAll('.adi-order-act')||[])].find(b=>b.textContent==='WhatsApp')?.click();}
  if(out.navigate)setTimeout(()=>go(out.navigate),350);}
 const go=href=>{if(!/^#[a-z]/.test(href||''))return;location.hash=href;if(narrowScreen())setOpen(false,false);};
 function copyText(text,button,label){if(!navigator.clipboard){note('Este navegador no permite copiar al portapapeles.','error');return;}
  navigator.clipboard.writeText(text).then(()=>{button.dataset.done='true';const old=button.title;ta(button,'title','Copiado');setTimeout(()=>{delete button.dataset.done;ta(button,'title',old||label);},1600);}).catch(()=>note('No se pudo copiar al portapapeles.','error'));}
 function orderTile(o){const li=el('li',undefined,'adi-order');li.dataset.id=String(o.id);li.dataset.priority=o.priority;li.dataset.status=o.status;li.dataset.late=String(o.late||0);li.dataset.due=o.due?o.due.split('/').reverse().join(''):'99999999';
  li.dataset.search=[o.code,o.client,o.device,o.status,o.technician].join(' ').toLowerCase();
  const head=el('div',undefined,'adi-order-head'),mark=el('span',undefined,'adi-order-mark');mark.append(svg(cardIcon(o.priority)));
  const code=raw('strong',o.code,'adi-order-code'),badge=raw('span',o.priority_label,'adi-order-badge'),more=centerButton(CARD_ICONS.chevron,'Ver detalles de '+o.code,()=>{const open=li.dataset.open!=='true';li.dataset.open=String(open);more.setAttribute('aria-expanded',String(open));ta(more,'title',(open?'Ocultar detalles de ':'Ver detalles de ')+o.code);},'adi-order-more');
  more.setAttribute('aria-expanded','false');head.append(mark,code,badge,more);
  const who=raw('p',o.client,'adi-order-client'),what=raw('p',o.device,'adi-order-device');
  const facts=el('dl',undefined,'adi-order-facts'),fact=(label,value,cls)=>{if(!value)return;const row=el('div',undefined,cls||'');row.append(el('dt',label),raw('dd',value));facts.append(row);};
  fact('Entrega prevista',o.due||'Sin fecha');if(o.late)fact('Atraso',o.late===1?'1 día':o.late+' días','adi-order-late');fact('Estado',o.status);
  const extra=el('dl',undefined,'adi-order-facts adi-order-extra');const add=(label,value)=>{if(!value)return;const row=el('div');row.append(el('dt',label),raw('dd',value));extra.append(row);};
  add('Ingreso',o.received);add('Responsable',o.technician||'Sin asignar');add('Saldo pendiente',o.balance);add('Motivo',o.reason);
  const acts=el('div',undefined,'adi-order-actions'),rest=el('div',undefined,'adi-order-actions adi-order-more-actions'),primary=['Abrir orden','WhatsApp','Seguimiento'];
  for(const a of o.actions||[]){const b=el('button',undefined,'adi-order-act');b.type='button';b.append(svg(cardIcon(a.icon)),el('span',a.label));ta(b,'title',a.label+' · '+o.code);
   if(a.action==='whatsapp')b.addEventListener('click',()=>whatsappDraft(li,o,a.text,b));
   else if(a.action==='copy-link')b.addEventListener('click',()=>copyText(location.origin+'/'+a.href,b,a.label));
   else b.addEventListener('click',()=>go(a.href));
   (primary.includes(a.label)?acts:rest).append(b);}
  const details=el('div',undefined,'adi-order-details');details.append(extra,rest);li.append(head,who,what,facts,acts,details);return li;}
 // WhatsApp: ADI solo prepara el texto; la persona lo revisa, lo copia y lo envía desde WhatsApp. Nunca se envía desde aquí.
 function whatsappDraft(li,o,text,button){const open=li.querySelector('.adi-wa-draft');if(open){open.remove();button.setAttribute('aria-expanded','false');return;}
  const box=el('div',undefined,'adi-wa-draft'),area=el('textarea');area.value=text;area.rows=4;ta(area,'aria-label','Mensaje de WhatsApp para '+o.client);
  const copy=el('button',undefined,'adi-order-act');copy.type='button';copy.append(svg(CENTER_ICONS.copy),el('span','Copiar mensaje'));copy.addEventListener('click',()=>copyText(area.value,copy,'Copiar mensaje'));
  box.append(area,el('p','ADI no envía mensajes: revísalo, cópialo y envíalo desde WhatsApp.','adi-wa-note'),copy);li.append(box);button.setAttribute('aria-expanded','true');area.focus();}
 function orderCards(card,items){const box=el('section',undefined,'adi-card adi-card-rich');box.dataset.kind=card.kind||'';box.setAttribute('role','group');ta(box,'aria-label',card.title||'Resultados');
  const deduped=card.orders!=null,shown=deduped?items.length:(card.total||items.length);
  const head=el('header'),count=raw('span',String(shown),'adi-card-count');count.title=shown+' en total';head.append(raw('strong',card.title||'Resultados'),count);
  if(/^#[a-z]/.test(card.href||'')){const all=el('button','Ver todos','adi-card-all');all.type='button';all.addEventListener('click',()=>go(card.href));head.append(all);}box.append(head);
  if(card.summary?.length){const chips=el('div',undefined,'adi-card-summary');for(const c of card.summary){const chip=el('span',undefined,'adi-chip');chip.dataset.tone=c.tone;chip.append(raw('strong',String(c.count)),raw('span',c.label));chips.append(chip);}box.append(chips);}
  const ul=el('ul',undefined,'adi-order-list'),simple=[];
  for(const item of items){if(item.order)ul.append(orderTile(item.order));else simple.push(item);}
  const tiles=[...ul.children],LIMIT=assistant.card_limit||4;let expanded=false,query='',status='',order='priority';
  const tools=el('div',undefined,'adi-card-tools');
  const find=el('input');find.type='search';ta(find,'placeholder','Buscar…');ta(find,'aria-label','Buscar en estos resultados');
  const filter=el('select');ta(filter,'aria-label','Filtrar por estado');filter.add(new Option('Todos los estados',''));for(const st of [...new Set(tiles.map(t=>t.dataset.status))].sort())filter.add(new Option(st,st));
  const sort=el('select');ta(sort,'aria-label','Ordenar');for(const[v,t]of [['priority','Prioridad'],['late','Mayor atraso'],['due','Entrega más próxima']])sort.add(new Option(t,v));
  tools.append(find,filter,sort);if(tiles.length>LIMIT)box.append(tools);box.append(ul);
  const more=el('button',undefined,'adi-card-more');more.type='button';const empty=el('p','No hay resultados con ese filtro.','adi-card-note');empty.hidden=true;
  const rank={red:0,yellow:1,blue:2,green:3,gray:4};
  function paintList(){const match=tiles.filter(t=>(!query||t.dataset.search.includes(query))&&(!status||t.dataset.status===status));
   const sorted=[...match].sort((a,b)=>order==='late'?b.dataset.late-a.dataset.late:order==='due'?a.dataset.due.localeCompare(b.dataset.due):(rank[a.dataset.priority]-rank[b.dataset.priority])||(b.dataset.late-a.dataset.late));
   for(const t of tiles)t.hidden=true;sorted.forEach((t,i)=>{ul.append(t);t.hidden=!expanded&&i>=LIMIT;});
   if(card.kind!=='selection')shownOrders=sorted.map(t=>Number(t.dataset.id));
   const hiddenCount=sorted.length-LIMIT;more.hidden=hiddenCount<=0;tx(more,expanded?'Mostrar menos':'Ver '+hiddenCount+' más');more.setAttribute('aria-expanded',String(expanded));empty.hidden=sorted.length>0;}
  find.addEventListener('input',()=>{query=find.value.trim().toLowerCase();paintList();});filter.addEventListener('change',()=>{status=filter.value;paintList();});sort.addEventListener('change',()=>{order=sort.value;paintList();});
  more.addEventListener('click',()=>{expanded=!expanded;paintList();});box.append(empty,more);
  const beyond=deduped?0:Math.max(0,(card.total||0)-items.length);if(beyond)box.append(el('p',beyond===1?'1 resultado más en el módulo':beyond+' resultados más en el módulo','adi-card-note'));
  paintList();place(box);if(simple.length)staffCards([{...card,title:'Otros avisos',summary:null,total:simple.length,items:simple}]);}
 // ADI 8.0 · Resumen gerencial: cifras de la base por período, comparadas con el período anterior equivalente. Solo lectura.
 function execTile(i,compare){const tile=el(i.href?'button':'div',undefined,'adi-exec-tile');if(i.href){tile.type='button';ta(tile,'title','Abrir '+i.label);tile.addEventListener('click',()=>go(i.href));}
  if(i.tone)tile.dataset.tone=i.tone;tile.append(raw('span',i.label,'adi-exec-label'),raw('strong',i.display,'adi-exec-value'));
  if(i.prev_display!=null){const d=i.delta||0,better=d===0?'same':((d>0)===(i.good!=='down'))?'better':'worse',line=el('small',undefined,'adi-exec-cmp');line.dataset.trend=better;
   const sign=d>0?'▲ ':d<0?'▼ ':'= ';const amount=i.kind==='money'?(i.pct!=null?Math.abs(i.pct)+' %':''):String(Math.abs(d));
   line.append(raw('span',sign+(d===0?'Igual que '+compare:amount?amount+' vs '+compare:'vs '+compare)),raw('span',d===0?'':' ('+i.prev_display+')','adi-exec-prev'));
   ta(line,'title',compare.charAt(0).toUpperCase()+compare.slice(1)+': '+i.prev_display);tile.append(line);}
  return tile;}
 function executiveCard(data,replace){const box=el('section',undefined,'adi-card adi-card-exec');box.setAttribute('role','group');ta(box,'aria-label','Resumen gerencial · '+data.label);
  const head=el('header');head.append(raw('strong','Resumen gerencial'));const all=el('button','Reportes','adi-card-all');all.type='button';all.addEventListener('click',()=>go('#reports'));head.append(all);box.append(head);
  const tabs=el('div',undefined,'adi-exec-periods');tabs.setAttribute('role','group');ta(tabs,'aria-label','Período');
  for(const[key,label]of [['hoy','Hoy'],['semana','Semana'],['mes','Mes']]){const b=el('button',label,'adi-exec-period');b.type='button';b.setAttribute('aria-pressed',String(key===data.period));
   b.addEventListener('click',async()=>{if(key===data.period||box.dataset.loading)return;box.dataset.loading='true';b.setAttribute('aria-busy','true');
    try{const out=await staffRequest('/api/adi/admin/summary?period='+key);const next=executiveCard(out.card.summary_data,box);next.querySelector('.adi-exec-period[aria-pressed=true]')?.focus();}
    catch(error){delete box.dataset.loading;b.removeAttribute('aria-busy');note('No se pudo calcular el resumen: '+error.message,'error');}});tabs.append(b);}
  box.append(tabs,raw('p',data.range+' · comparado con '+data.compare+' ('+data.compare_range+')','adi-exec-range'));
  for(const sec of data.sections){if(!sec.items.length)continue;const block=el('div',undefined,'adi-exec-section');block.append(raw('h4',sec.title));const grid=el('div',undefined,'adi-exec-grid');
   for(const i of sec.items)grid.append(execTile(i,data.compare));block.append(grid);box.append(block);}
  if(data.missing?.length)box.append(raw('p','Sin datos disponibles de: '+data.missing.join(', ')+'.','adi-card-note'));
  box.append(raw('p',data.note,'adi-exec-note'));
  if(replace)replace.replaceWith(box);else place(box);return box;}
 function staffCards(cards){let richTop=null;for(const card of (cards||[]).slice(0,3)){if(card?.kind==='executive'&&card.summary_data){executiveCard(card.summary_data);richTop=richTop||list.lastElementChild;continue;}const items=(card.items||[]).filter(item=>item&&item.title);if(!items.length)continue;
  if(items.some(item=>item.order)){orderCards(card,items);richTop=richTop||list.lastElementChild;continue;}
  const box=el('section',undefined,'adi-card');box.dataset.kind=card.kind||'';box.setAttribute('role','group');ta(box,'aria-label',card.title||'Resultados');
  const head=el('header'),title=raw('strong',card.title||'Resultados'),count=raw('span',String(card.total||items.length),'adi-card-count');count.title=(card.total||items.length)+' en total';head.append(title,count);
  if(/^#[a-z]/.test(card.href||'')){const go=el('button','Ver todo','adi-card-all');go.type='button';go.addEventListener('click',()=>{location.hash=card.href;if(narrowScreen())setOpen(false,false);});head.append(go);}
  const ul=el('ul',undefined,'adi-card-list');box.append(head,ul);
  items.forEach((item,index)=>{const li=el('li',undefined,'adi-card-item');if(index>=3)li.hidden=true;if(item.tone)li.dataset.tone=item.tone;const text=el('div',undefined,'adi-card-text');text.append(raw('strong',item.title));
   if(item.subtitle)text.append(raw('span',item.subtitle));if(item.meta)text.append(raw('small',item.meta));if(item.detail)text.append(raw('small',item.detail));const acts=el('div',undefined,'adi-card-actions');
   if(/^#[a-z]/.test(item.href||'')){const b=centerButton(CENTER_ICONS.open,'Abrir '+item.title,()=>{location.hash=item.href;if(narrowScreen())setOpen(false,false);});acts.append(b);}
   if(item.copy&&navigator.clipboard){const b=centerButton(CENTER_ICONS.copy,'Copiar '+item.copy,async()=>{try{await navigator.clipboard.writeText(item.copy);b.dataset.done='true';ta(b,'title','Copiado');setTimeout(()=>{delete b.dataset.done;ta(b,'title','Copiar '+item.copy);},1600);}catch{note('No se pudo copiar al portapapeles.','error');}});acts.append(b);}
   li.append(text,acts);ul.append(li);});
  const hiddenCount=items.length-3,beyond=Math.max(0,(card.total||0)-items.length);
  if(hiddenCount>0){const more=el('button',undefined,'adi-card-more');more.type='button';const label=()=>tx(more,box.dataset.expanded?'Mostrar menos':'Ver '+hiddenCount+' más');label();more.setAttribute('aria-expanded','false');
   more.addEventListener('click',()=>{const open=!box.dataset.expanded;if(open)box.dataset.expanded='true';else delete box.dataset.expanded;[...ul.children].forEach((li,i)=>{if(i>=3)li.hidden=!open;});more.setAttribute('aria-expanded',String(open));label();if(open)ul.children[3]?.querySelector('button')?.focus();});box.append(more);}
  if(beyond)box.append(el('p',beyond+' más en el módulo','adi-card-note'));place(box);}
  // Con tarjetas de órdenes se muestra su comienzo (mensaje, resumen y primeras órdenes), no el final de la lista.
  if(richTop){const lead=richTop.previousElementSibling||richTop;requestAnimationFrame(()=>{list.scrollTop+=lead.getBoundingClientRect().top-list.getBoundingClientRect().top-8;});}else bottom();}
 function enterCenter(){if(centerReady)return;centerReady=true;root.classList.add('adi-center');
  const head=panel.querySelector('header'),name=head?.querySelector('strong');if(name){name.replaceChildren();name.append(raw('span','ADI','adi-center-name'),raw('span','8.0','adi-center-version'));ta(name.lastChild,'title','ADI Assistant Premium 8.0 · Enterprise Intelligence');ta(panel,'aria-label','ADI Assistant Premium 8.0');}
  const minimize=$('adi-minimize'),history=centerButton(CENTER_ICONS.history,'Historial de conversaciones',()=>openHistory(sideHistory()&&!historyBox),'adi-center-history');history.setAttribute('aria-expanded','false');
  const full=centerButton(CENTER_ICONS.full,'Maximizar la ventana',()=>setLayout('full'),'adi-center-full');
  voiceToggle.after(history);minimize.after(full);panel.prepend(centerGrip());centerMenu();centerMove(head);
  // Compositor: sugerencias, borrar el borrador y detener la respuesta (visible solo mientras ADI responde).
  const suggest=centerButton(['M9.94 14.06 3 21','M15 4V2','M15 16v-2','M8 9h2','M20 9h2','M17.8 11.8 19 13','M15 9h.01','M17.8 6.2 19 5','M12.2 6.2 11 5'],'Mostrar sugerencias',()=>{quick.hidden=!quick.hidden;suggest.setAttribute('aria-expanded',String(!quick.hidden));if(!quick.hidden)quick.querySelector('button')?.focus();},'adi-suggest');suggest.setAttribute('aria-expanded','false');
  const clear=centerButton(['M18 6 6 18','M6 6l12 12'],'Borrar el borrador',()=>{input.value='';grow();input.focus();},'adi-clear');
  const stop=centerButton(['M7 7h10v10H7z'],'Detener la respuesta',()=>staffAbort?.abort(),'adi-halt');
  form.insertBefore(suggest,input);input.after(clear);form.insertBefore(stop,submit);grow();
  const tag=panel.querySelector('.adi-staff-tag');(tag||head).after(centerModes());
  centerEscape=()=>{if(modePopClose())return true;const rowUi=historyBox?.querySelector('.adi-history-menu,.adi-history-edit,.adi-history-confirm');if(rowUi){const more=rowUi.closest('.adi-history-row')?.querySelector('.adi-history-more');closeRowMenus();more?.focus();return true;}if(historyBox){closeHistory();return true;}if(root.dataset.layout==='full'){setLayout('full');panel.querySelector('.adi-center-full')?.focus();return true;}return false;};
  addEventListener('resize',()=>centerLayout(),{passive:true});centerLayout();
  // Al abrir, la ventana se coloca (y se corrige si la pantalla cambió desde la última vez).
  new MutationObserver(()=>{if(!panel.hidden)requestAnimationFrame(()=>placePanel());}).observe(panel,{attributes:true,attributeFilter:['hidden']});}
 // Aviso al abrir: trabajos atrasados y pendientes reales (una vez por visita).
 // ADI 8.0 · fase 5: avisos nuevos con el chat cerrado. Cada 10 min (pestaña visible) se revisan los avisos; los que no se han visto en
 // esta sesión suman al contador del botón. Un aviso ya visto no vuelve a contar. Solo lectura: no envía nada a nadie.
 const SEEN_KEY='ordenes-pro:adi-seen-alerts';
 const seenAlerts=()=>{try{return new Set(JSON.parse(sessionStorage.getItem(SEEN_KEY)||'[]'));}catch{return new Set();}};
 const alertKey=a=>(a.tipo||'')+'|'+(a.enlace||a.texto||'');
 function markSeen(avisos){const seen=seenAlerts();for(const a of avisos||[])seen.add(alertKey(a));try{sessionStorage.setItem(SEEN_KEY,JSON.stringify([...seen].slice(-300)));}catch{}}
 async function checkAlerts(){if(!staff||!assistant.alert_check||isOpen()||document.visibilityState!=='visible')return;
  try{const data=await staffRequest('/api/adi/admin/alerts');const seen=seenAlerts(),fresh=(data.avisos||[]).filter(a=>!seen.has(alertKey(a)));
   if(!fresh.length)return;markSeen(fresh);unread=Math.min(99,unread+fresh.length);showBadge();alertsShown=false;root.dataset.adiAlerts=String(fresh.length);
   root.classList.add('adi-pulse');document.dispatchEvent(new CustomEvent('ordenes:adi-event',{detail:{key:'adi-alerts:'+alertKey(fresh[0]),kind:'warning',icon:'alert'}}));}
  catch(error){console.debug('adi-alerts',error?.message);}}
 setInterval(checkAlerts,600000);
 async function staffAlerts(){alertsShown=true;delete root.dataset.adiAlerts;if(!assistant.alerts_on_open)return;try{const data=await staffRequest('/api/adi/admin/alerts');markSeen(data.avisos);const at=new Date().toISOString();
  // ADI 8.0: con tarjeta inteligente, el texto queda en una línea y el detalle va en las tarjetas (no en un bloque largo).
  const rich=data.total&&data.card?.items?.some(item=>item.order);
  const nOrders=data.card?.orders||0,nOther=(data.card?.items||[]).filter(item=>!item.order).length;
  const head=rich?('Tienes '+nOrders+(nOrders===1?' orden que requiere':' órdenes que requieren')+' atención'+(nOther?(nOther===1?' y 1 aviso más.':' y '+nOther+' avisos más.'):'.')):data.total?('Tienes '+data.total+(data.total===1?' trabajo que requiere':' trabajos que requieren')+' atención:\n'+data.avisos.slice(0,5).map(item=>'• '+item.texto+(item.accion?'\n  → '+item.accion:'')).join('\n')+(data.total>5?'\n• y '+(data.total-5)+' más.':'')):'No hay trabajos que requieran atención: ninguna entrega vencida, ninguna orden sin movimiento ('+data.criterio_sin_movimiento+'), ningún presupuesto vencido ni inconsistencias entre diagnóstico, presupuesto y estado.';
  const n1=n=>Number(n)===1,extra=[data.citas_por_confirmar?data.citas_por_confirmar+(n1(data.citas_por_confirmar)?' cita por confirmar.':' citas por confirmar.'):'',data.ordenes_activas_sin_fecha_de_entrega?data.ordenes_activas_sin_fecha_de_entrega+(n1(data.ordenes_activas_sin_fecha_de_entrega)?' orden activa sin fecha de entrega estimada.':' órdenes activas sin fecha de entrega estimada.'):''].filter(Boolean).join(' ');
  draw([{id:++adminSeq+1e9,author:'adi',content:head+(extra&&!rich?'\n'+extra:''),created_at:at}]);if(rich)staffCards([data.card]);else staffLinks(data.avisos.slice(0,3).map(item=>({label:'Abrir '+item.texto.split(' ')[0],href:item.enlace})));if(data.total)sound('message');}
  catch(error){note('No se pudieron revisar los trabajos atrasados: '+error.message,'error');}}
 function staffQuick(){const key=modeOf(),stamp=key+'|'+assistant.summary_period;if(quick.dataset.mode===stamp)return;quick.dataset.mode=stamp;quick.replaceChildren();
  const period={hoy:'de hoy',semana:'de la semana',mes:'del mes'}[assistant.summary_period]||'de hoy';
  for(const[label,text]of MODE_SUGGESTIONS[key]){const ask=label==='Resumen gerencial'?'Dame el resumen gerencial '+period+'.':text;const b=el('button',label);b.type='button';ta(b,'title',ask);b.addEventListener('click',()=>send(ask));quick.append(b);}}
 // ADI 8.0 · fase 6: preferencias del asistente por usuario (servidor). Se aplican si el usuario ya guardó alguna; los cambios hechos en la
 // ventana (categoría, modo automático, tamaño, sonido y lectura en voz alta) se guardan para su usuario. Nunca activan el micrófono.
 let assistant={alerts_on_open:true,alert_check:true,card_limit:4,summary_period:'hoy'},lastPushed='',pushTimer=0;
 const prefSnapshot=()=>({mode:MODE_SUGGESTIONS[prefs.mode]?prefs.mode:'personal',auto:!!prefs.auto,layout:LAYOUTS.includes(prefs.layout)?prefs.layout:'normal',sound:prefs.sound!==false,voice_replies:!!prefs.voice});
 function applyAssistant(p){if(!p)return;Object.assign(prefs,{mode:p.mode,auto:!!p.auto,layout:p.layout,sound:p.sound!==false,voice:!!p.voice_replies});try{localStorage.setItem(prefsKey,JSON.stringify(prefs));}catch{}
  assistant={alerts_on_open:p.alerts_on_open!==false,alert_check:p.alert_check!==false,card_limit:+p.card_limit||4,summary_period:p.summary_period||'hoy'};lastPushed=JSON.stringify(prefSnapshot());
  root.dataset.adiPrefs='server';quick.dataset.mode='';paintModes();if(root.classList.contains('adi-center'))centerLayout();paintVoice();if(sounds)sounds.checked=prefs.sound!==false;staffQuick();}
 async function loadAssistant(){try{const data=await staffRequest('/api/adi/assistant/prefs');if(data.stored)applyAssistant(data.prefs);else{assistant={alerts_on_open:true,alert_check:true,card_limit:4,summary_period:'hoy'};lastPushed=JSON.stringify(prefSnapshot());}root.dataset.adiPrefsReady='true';}
  catch(error){console.debug('adi-prefs',error?.message);}
  // Preferencias: se guardan casi al instante (60 ms agrupan clics seguidos); si la página se oculta o se cierra antes, el cambio pendiente se envía en ese momento
  // (keepalive, mismo token CSRF) para que el último cambio no se pierda.
  let pendingPrefs=null;const pushPrefs=(leaving=false)=>{clearTimeout(pushTimer);if(!pendingPrefs||!staff)return;const snap=pendingPrefs,json=JSON.stringify(snap);pendingPrefs=null;if(json===lastPushed)return;lastPushed=json;
   fetch('/api/adi/assistant/prefs',{method:'POST',credentials:'same-origin',keepalive:leaving,headers:{'Content-Type':'application/json','X-CSRF-Token':staff.csrf},body:json}).then(r=>{if(!r.ok)lastPushed='';}).catch(()=>{lastPushed='';});};
  afterSave=()=>{if(!staff)return;const snap=prefSnapshot(),json=JSON.stringify(snap);if(json===lastPushed){pendingPrefs=null;clearTimeout(pushTimer);return;}pendingPrefs=snap;clearTimeout(pushTimer);pushTimer=setTimeout(()=>pushPrefs(false),60);};
  window.__adiFlushPrefs=pushPrefs;if(!window.__adiPrefsFlush){window.__adiPrefsFlush=true;addEventListener('pagehide',()=>window.__adiFlushPrefs?.(true));document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden')window.__adiFlushPrefs?.(true);});}}
 document.addEventListener('adi:prefs',event=>{if(staff&&event.detail)applyAssistant(event.detail);});
 function enterStaff(user){staff={csrf:user.csrf,name:user.name||''};root.dataset.mode='admin';list.replaceChildren();lastId=0;started=false;human.hidden=true;
  // Insignia compacta; el detalle va en el texto de ayuda (también para lectores de pantalla).
  const tag=el('p',undefined,'adi-staff-tag');tag.append(svg(['M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z']),el('span','Administración · Solo lectura'));const tagTip='Modo administración: ADI consulta datos reales del sistema (órdenes, estados, presupuestos, citas y licencias) y no modifica nada.';ta(tag,'title',tagTip);ta(tag,'aria-label',tagTip);tag.tabIndex=0;panel.querySelector('header')?.after(tag);
  labels.adi='Disponible';labels.consulting='Consultando información…';voiceLabels.processing='Pensando…';voiceLabels.speaking='Hablando…';
  staffQuick();
  ta(quick,'aria-label','Consultas de administración');quick.hidden=false;ta(input,'placeholder','Pregúntame lo que necesites…');paint();enterCenter();loadAssistant();loadRealtime();if(isOpen()&&!alertsShown)staffAlerts();}
 if(dashboard)fetch('/api/me',{credentials:'same-origin'}).then(response=>response.ok?response.json():null).then(me=>{if(me?.user?.role==='administrador')enterStaff(me.user);else if(me?.user)root.dataset.mode='team';}).catch(()=>{});
 // Textos de la plantilla HTML (iguales en el acceso, el panel y la Agenda): quedan enlazados al idioma de la interfaz.
 for(const node of [panel.querySelector('header strong'),list.querySelector('.adi-welcome'),...quick.querySelectorAll('button'),$('adi-sound')?.nextElementSibling,form.querySelector('label.sr-only')])if(node&&!node.childElementCount&&node.textContent.trim()&&!node.dataset.i18nSrc)tx(node,node.textContent.trim());
 for(const[node,names]of [[panel,['aria-label']],[more,['aria-label','title']],[$('adi-minimize'),['aria-label','title']],[$('adi-close'),['aria-label','title']],[list,['aria-label']],[input,['placeholder']],[submit,['aria-label','title']]])for(const name of names)if(node?.hasAttribute(name)&&!(node.dataset.i18nSrcAttr||'').includes('"'+name+'"'))ta(node,name,node.getAttribute(name));
 if(!quick.dataset.i18nSrcAttr&&quick.hasAttribute('aria-label'))ta(quick,'aria-label',quick.getAttribute('aria-label'));
 // Cambio de idioma sin recargar: i18n.js ya tradujo los textos enlazados; aquí se rehacen los compuestos (estado, horas, enlaces de reserva,
 // voz). Los mensajes de la conversación conservan su texto original; las respuestas nuevas llegan en el idioma recién elegido.
 document.addEventListener('i18n:change',()=>{paint();paintVoice();talkPaint();paintSpeed();
  for(const stamp of list.querySelectorAll('time[datetime]')){const date=new Date(stamp.dateTime);if(!Number.isNaN(date.getTime())){stamp.textContent=clock(date);stamp.title=longStamp(date);}}
  for(const mark of list.querySelectorAll('.adi-day[data-day]'))mark.textContent=dayLabel(new Date(mark.dataset.day));
  for(const body of list.querySelectorAll('.adi-text[data-raw]')){body.replaceChildren();rich(body,body.dataset.system?T(body.dataset.raw):body.dataset.raw);}
  booking?.adiRelabel?.();if(canSpeak){hush();fillVoices();}
  root.classList.remove('adi-relabel');void root.offsetWidth;root.classList.add('adi-relabel');clearTimeout(root.relabelTimer);root.relabelTimer=setTimeout(()=>root.classList.remove('adi-relabel'),260);});
 paint();poll();
})();
