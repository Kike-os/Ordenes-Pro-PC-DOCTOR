// Corporate Footer Premium 4.0 · PC-DOCTOR S.A. (docs/PIE-DE-PAGINA-4.0.md)
// Componente global y único: <footer class="corp-footer" data-variant="public|internal"> en el acceso y en el interior del sistema.
// - El año nunca se escribe fijo: sale de Intl.DateTimeFormat con la zona America/Guayaquil y cambia solo al llegar el 1 de enero a
//   las 00:00 de Ecuador continental (UTC−5, sin horario de verano), aunque la aplicación siga abierta. Se revalida al recuperar el foco,
//   al volver a la pestaña o de la suspensión, y los temporizadores se limpian al desmontar. Lógica centralizada en window.PCDYear.
// - Los documentos se abren en una ventana compacta con el contenido real de /api/public/legal (no se redacta texto legal nuevo).
// - La conexión es real (consulta ligera a /api/public/ping, sin escrituras y eventos online/offline); la versión es la instalada.
(function(){
'use strict';
const TZ='America/Guayaquil';
const ICONS={globe:'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20z M2 12h20 M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z',
 sliders:'M4 21v-7 M4 10V3 M12 21v-9 M12 8V3 M20 21v-5 M20 12V3 M1 14h6 M9 8h6 M17 16h6',shield:'M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z M9 12l2 2 4-4',
 lock:'M5 11h14v10H5z M7 11V7a5 5 0 0 1 10 0v4',mail:'M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M22 6l-10 7L2 6',
 file:'M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z M14 2v4a2 2 0 0 0 2 2h4 M10 9H8 M16 13H8 M16 17H8',scale:'M16 16l3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1z M2 16l3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1z M7 21h10 M12 3v18 M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2',
 badge:'M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76z M9 12l2 2 4-4',
 headset:'M3 11h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-5a9 9 0 0 1 18 0v5a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3 M21 16v2a4 4 0 0 1-4 4h-5',
 tag:'M12.59 2.59A2 2 0 0 0 11.17 2H4a2 2 0 0 0-2 2v7.17a2 2 0 0 0 .59 1.42l8.7 8.7a2.43 2.43 0 0 0 3.42 0l6.58-6.58a2.43 2.43 0 0 0 0-3.42z M7.5 7.5h.01',
 copyright:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M14.83 14.83a4 4 0 1 1 0-5.66',x:'M18 6 6 18 M6 6l12 12',ext:'M15 3h6v6 M10 14 21 3 M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6',
 check:'M20 6 9 17l-5-5',phone:'M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z'};
const LANG_NAMES={'es-EC':'Español (Ecuador)','en-US':'English (United States)'};
function icon(name,cls){const ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('fill','none');s.setAttribute('stroke','currentColor');s.setAttribute('stroke-width','1.8');s.setAttribute('stroke-linecap','round');s.setAttribute('stroke-linejoin','round');s.setAttribute('aria-hidden','true');s.setAttribute('focusable','false');s.setAttribute('class','cf-icon'+(cls?' '+cls:''));
 for(const d of (ICONS[name]||'').split(/ (?=M)/)){const p=document.createElementNS(ns,'path');p.setAttribute('d',d);s.append(p);}return s;}
function node(tag,text,cls){const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n;}

// ---- Año automático, centralizado para todo el sistema.
const PCDYear={value:null,timer:null,listeners:new Set(),bound:false,
 read(){return Number(new Intl.DateTimeFormat('en-US',{timeZone:TZ,year:'numeric'}).format(new Date()));},
 // Próximo 1 de enero 00:00 en Ecuador continental = 05:00 UTC de ese día. setTimeout admite como máximo ~24,8 días: se reprograma.
 schedule(){clearTimeout(this.timer);const next=Date.UTC(this.value+1,0,1,5,0,0),wait=Math.max(250,Math.min(next-Date.now()+250,2000000000));this.timer=setTimeout(()=>this.check(),wait);},
 check(){const y=this.read();if(y!==this.value){this.value=y;for(const f of [...this.listeners])try{f(y);}catch{}}this.schedule();return y;},
 onWake:null,
 bind(){if(this.bound)return;this.bound=true;this.onWake=()=>{if(document.visibilityState!=='hidden')this.check();};document.addEventListener('visibilitychange',this.onWake);addEventListener('focus',this.onWake);addEventListener('pageshow',this.onWake);addEventListener('online',this.onWake);},
 subscribe(f){this.bind();if(this.value==null)this.check();this.listeners.add(f);f(this.value);return()=>{this.listeners.delete(f);if(!this.listeners.size)this.destroy();};},
 destroy(){clearTimeout(this.timer);this.timer=null;if(this.bound){document.removeEventListener('visibilitychange',this.onWake);removeEventListener('focus',this.onWake);removeEventListener('pageshow',this.onWake);removeEventListener('online',this.onWake);this.bound=false;}this.value=null;}};
window.PCDYear=PCDYear;

// ---- Ventana compacta de documentos.
let openDialog=null;
function dialogShell(title){openDialog?.close();const d=node('dialog',null,'cf-modal');d.setAttribute('aria-labelledby','cf-modal-title');const head=node('header',null,'cf-modal-head'),h=node('h2',title);h.id='cf-modal-title';
 const close=node('button',null,'cf-modal-close');close.type='button';close.setAttribute('aria-label','Cerrar');close.append(icon('x'));close.addEventListener('click',()=>d.close());head.append(h,close);
 const meta=node('p',null,'cf-modal-meta');meta.hidden=true;const body=node('div',null,'cf-modal-body');body.setAttribute('tabindex','0');body.append(node('p','Cargando…','cf-muted'));const foot=node('footer',null,'cf-modal-foot');foot.hidden=true;
 d.append(head,meta,body,foot);document.body.append(d);const opener=document.activeElement;d.addEventListener('close',()=>{d.remove();if(openDialog===d)openDialog=null;if(opener&&opener.isConnected)opener.focus({preventScroll:true});});d.showModal();close.focus();openDialog=d;return{d,h,meta,body,foot};}
function sections(body,list){for(const s of list||[]){const box=node('section',null,'cf-sec');if(s.title)box.append(node('h3',s.title));for(const p of s.paragraphs||[])box.append(node('p',p));body.append(box);}}
function linkBtn(label,href,newTab){const a=node('a',null,'cf-modal-link');a.href=href;if(newTab){a.target='_blank';a.rel='noopener';}a.append(node('span',label),icon(newTab?'ext':'file'));return a;}
async function openDoc(doc,fallbackTitle){const v=dialogShell(fallbackTitle);try{const r=await fetch('/api/public/legal?doc='+encodeURIComponent(doc),{credentials:'same-origin',cache:'no-store'});const data=await r.json();if(!r.ok)throw new Error(data.error||'No disponible');if(!v.d.isConnected)return;
  v.h.textContent=data.title||fallbackTitle;const meta=[];if(data.code)meta.push(data.code);if(data.version)meta.push('Versión '+data.version);if(data.date&&data.date!==data.version)meta.push('Vigente desde '+data.date);if(data.draft)meta.push('Borrador base pendiente de publicación');
  if(meta.length){v.meta.textContent=meta.join(' · ');v.meta.hidden=false;}v.body.replaceChildren();if(data.notice)v.body.append(node('p',data.notice,'cf-notice'));
  if(doc==='contact'){const ul=node('ul',null,'cf-channels');for(const ch of data.channels||[]){const li=node('li'),a=node('a');a.href=ch.href;if(ch.kind!=='mail'){a.target='_blank';a.rel='noopener';}a.append(icon(ch.kind==='mail'?'mail':ch.kind==='whatsapp'?'phone':'globe'),node('span',ch.label,'cf-ch-label'),node('strong',ch.value));li.append(a);ul.append(li);}
   if(data.company)v.body.append(node('p',data.company+(data.specialty?' · '+data.specialty:''),'cf-lead'));v.body.append(ul);const links=node('div',null,'cf-links');for(const l of data.links||[])links.append(linkBtn(l.label,l.href,true));v.body.append(links);}
  else if(doc==='legal'){const dl=node('dl',null,'cf-ident');for(const[k,val]of data.identity||[]){dl.append(node('dt',k),node('dd',val));}v.body.append(dl,node('h3','Documentos vigentes','cf-h3'));const ul=node('ul',null,'cf-docs');for(const x of data.documents||[]){const li=node('li'),b=node('button',null,'cf-doc');b.type='button';b.append(icon('file'),node('span',x.label),node('small',x.version));b.addEventListener('click',()=>openDoc(x.doc,x.label));li.append(b);ul.append(li);}v.body.append(ul);}
  else if(data.available===false){}
  else sections(v.body,data.sections);
  if(data.link){v.foot.replaceChildren(linkBtn(data.link_label||'Abrir documento',data.link,true));v.foot.hidden=false;}}
 catch(error){if(v.d.isConnected)v.body.replaceChildren(node('p','No se pudo abrir el documento. Revisa la conexión e inténtalo de nuevo.','cf-notice is-error'));}}
// Preferencias de privacidad de este navegador (sin datos personales). Las autorizaciones por orden las gestiona ADI Privacy Guard.
function privacyPrefs(){const v=dialogShell('Preferencias de privacidad');v.body.replaceChildren();
 let keys=[];try{for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(k&&k.startsWith('ordenes-pro:'))keys.push(k);}}catch{keys=[];}
 v.body.append(node('p','Órdenes Pro no usa cookies publicitarias ni de seguimiento. Solo usa lo imprescindible para funcionar:','cf-lead'));
 const ul=node('ul',null,'cf-list');for(const[t,dsc]of [['Cookies esenciales de sesión y seguridad','Mantienen tu sesión iniciada y protegen los formularios. Sin ellas no es posible entrar al sistema.'],['Preferencias de este navegador','Idioma, vista y ajustes de pantalla. Se guardan solo en este equipo ('+keys.length+(keys.length===1?' preferencia guardada':' preferencias guardadas')+').']])
 {const li=node('li');li.append(node('strong',t),node('span',dsc));ul.append(li);}v.body.append(ul);
 v.body.append(node('p','Las autorizaciones sobre los datos de cada equipo (acceso técnico, archivos, respaldo) se gestionan por orden con ADI Privacy Guard según la política PCD-POL-ST-001. Puedes revisarlas o revocarlas con tu enlace de consentimiento o mediante una solicitud PQRS.','cf-muted'));
 const row=node('div',null,'cf-links');const clear=node('button','Borrar las preferencias de este navegador','cf-modal-link is-danger');clear.type='button';clear.disabled=!keys.length;let armed=false;
 clear.addEventListener('click',()=>{if(!armed){armed=true;clear.textContent='Confirmar: borrar '+keys.length+(keys.length===1?' preferencia':' preferencias');return;}try{for(const k of keys)localStorage.removeItem(k);}catch{}clear.textContent='Preferencias borradas';clear.disabled=true;});
 const pol=node('button',null,'cf-modal-link');pol.type='button';pol.append(node('span','Protección de datos personales'),icon('shield'));pol.addEventListener('click',()=>openDoc('data','Protección de datos personales'));
 const prv=node('button',null,'cf-modal-link');prv.type='button';prv.append(node('span','Política de privacidad'),icon('lock'));prv.addEventListener('click',()=>openDoc('privacy','Privacidad'));
 row.append(pol,prv,clear);v.body.append(row);}

// ---- Selector de idioma (los idiomas que ya ofrece la interfaz).
function langMenu(anchor,label){const I=window.i18n;if(!I||!I.LANGS)return;const old=document.querySelector('.cf-lang-menu');if(old){old.remove();anchor.setAttribute('aria-expanded','false');return;}
 const m=node('div',null,'cf-lang-menu');m.setAttribute('role','menu');for(const code of Object.keys(I.LANGS)){const b=node('button',null,'cf-lang-opt');b.type='button';b.setAttribute('role','menuitemradio');b.setAttribute('aria-checked',String(code===I.lang));b.lang=code;b.append(node('span',LANG_NAMES[code]||I.LANGS[code].name));if(code===I.lang)b.append(icon('check'));
  b.addEventListener('click',()=>{close();if(code===I.lang)return;if(typeof window.chooseLanguage==='function')window.chooseLanguage(code);else I.set(code,{account:'pending'});});m.append(b);}
 const close=()=>{m.remove();anchor.setAttribute('aria-expanded','false');document.removeEventListener('click',outside,true);document.removeEventListener('keydown',esc,true);};
 const outside=e=>{if(!m.contains(e.target)&&e.target!==anchor&&!anchor.contains(e.target))close();};const esc=e=>{if(e.key==='Escape'){e.stopPropagation();close();anchor.focus();}};
 anchor.parentElement.append(m);anchor.setAttribute('aria-expanded','true');m.querySelector('button')?.focus();document.addEventListener('keydown',esc,true);setTimeout(()=>{if(m.isConnected)document.addEventListener('click',outside,true);});}

// ---- Montaje.
function item(label,iconName,action,cls){const b=node('button',null,'cf-link'+(cls?' '+cls:''));b.type='button';b.append(icon(iconName),node('span',label));b.addEventListener('click',action);return b;}
function mount(root){if(!root||root.dataset.mounted)return;root.dataset.mounted='1';const internal=root.dataset.variant==='internal';root.setAttribute('aria-label','Pie de página de PC-DOCTOR S.A.');
 const inner=node('div',null,'cf-inner'),left=node('nav',null,'cf-side cf-left'),right=node('nav',null,'cf-side cf-right');left.setAttribute('aria-label','Idioma y privacidad');right.setAttribute('aria-label','Información legal y soporte');
 const langLabel=()=>LANG_NAMES[window.i18n?.lang]||'Español (Ecuador)';const lang=item(langLabel(),'globe',()=>langMenu(lang,langLabel()),'cf-lang');lang.setAttribute('aria-haspopup','menu');lang.setAttribute('aria-expanded','false');
 const langWrap=node('div',null,'cf-lang-wrap');langWrap.append(lang);document.addEventListener('i18n:change',()=>{lang.querySelector('span').textContent=langLabel();});left.append(langWrap);
 const timers=[];let stop=()=>{};
 if(internal){
  const guard=item('ADI Privacy Guard','shield',()=>{if(document.body.dataset.role==='administrador'){location.hash='settings?tab=privacy';}else openDoc('data','Protección de datos personales');});left.append(guard);
  // Conexión real: eventos del navegador y una consulta ligera al servidor cada 60 s con la pestaña visible.
  const conn=node('span',null,'cf-conn');conn.setAttribute('role','status');conn.dataset.state='checking';const dot=node('i',null,'cf-dot'),txt=node('span','Comprobando conexión…');conn.append(dot,txt);left.append(conn);
  const paint=(st,t)=>{conn.dataset.state=st;txt.textContent=t;conn.title=t+' · comprobado a las '+new Intl.DateTimeFormat('es-EC',{timeZone:TZ,hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(new Date());};
  let busy=false;const ping=async()=>{if(busy)return;if(navigator.onLine===false){paint('offline','Sin conexión a internet');return;}busy=true;const ctl=new AbortController(),to=setTimeout(()=>ctl.abort(),8000);
   try{const r=await fetch('/api/public/ping?n='+Date.now(),{cache:'no-store',credentials:'same-origin',signal:ctl.signal});await r.text();/* consumir el cuerpo: si no, la petición queda abierta */paint(r.ok?'online':'down',r.ok?'Conectado':'Servidor no disponible');}catch{paint(navigator.onLine===false?'offline':'down',navigator.onLine===false?'Sin conexión a internet':'Servidor no disponible');}finally{clearTimeout(to);busy=false;}};
  const onOff=()=>paint('offline','Sin conexión a internet'),onOn=()=>ping(),onVis=()=>{if(document.visibilityState==='visible')ping();};
  addEventListener('offline',onOff);addEventListener('online',onOn);document.addEventListener('visibilitychange',onVis);timers.push(setInterval(()=>{if(document.visibilityState==='visible')ping();},60000));ping();
  if(root.dataset.env){const env=node('span',root.dataset.env,'cf-env');left.append(env);}
  right.append(item('Soporte técnico','headset',()=>openDoc('contact','Soporte técnico')),item('Privacidad','lock',()=>openDoc('privacy','Privacidad')),item('Aviso legal','scale',()=>openDoc('legal','Aviso legal')));
  const ver=node('a',null,'cf-link cf-version');ver.href='/novedades';ver.target='_blank';ver.rel='noopener';ver.title='Ver las novedades de esta versión';ver.append(icon('tag'),node('span','v'+(root.dataset.version||document.body.dataset.version||'—')));right.append(ver);
  stop=()=>{removeEventListener('offline',onOff);removeEventListener('online',onOn);document.removeEventListener('visibilitychange',onVis);};}
 else{
  left.append(item('Preferencias de privacidad','sliders',privacyPrefs),item('Protección de datos personales','shield',()=>openDoc('data','Protección de datos personales')));
  right.append(item('Contáctanos','mail',()=>openDoc('contact','Contáctanos')),item('Privacidad','lock',()=>openDoc('privacy','Privacidad')),item('Aviso legal','scale',()=>openDoc('legal','Aviso legal')),item('Términos y condiciones','file',()=>openDoc('terms','Términos y condiciones')),item('Garantías','badge',()=>openDoc('warranty','Garantías')));}
 const copy=node('span',null,'cf-copy');const yearNode=node('span','','cf-year');copy.append(document.createTextNode('©\u00a0'),yearNode,document.createTextNode('\u00a0PC-DOCTOR S.A.'));right.append(copy);
 const unsubscribe=PCDYear.subscribe(y=>{yearNode.textContent=String(y);root.dataset.year=String(y);});
 inner.append(left,right);root.replaceChildren(inner);
 // Desmontaje: limpia temporizadores y escuchas (también al descargar la página).
 root.corpFooterDestroy=()=>{timers.forEach(clearInterval);stop();unsubscribe();delete root.dataset.mounted;};addEventListener('pagehide',e=>{if(!e.persisted)root.corpFooterDestroy?.();},{once:true});}
function start(){document.querySelectorAll('footer.corp-footer').forEach(mount);}
window.CorporateFooter={mount,openDoc,privacyPrefs};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();
})();
