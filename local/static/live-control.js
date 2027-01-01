/* Turnos del directo: panel de administración. Usa la sesión y los permisos de Órdenes Pro; todo texto se muestra como texto. */
(()=>{'use strict';
const $=id=>document.getElementById(id),message=$('lc-message');let csrf='',timer=0,data=null,busy=false,known=null;const title=document.title;
const say=(text='',kind='error')=>{message.textContent=text;message.dataset.kind=kind};
const api=async(path,body)=>{const r=await fetch(path,body?{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)}:{});let d={};try{d=await r.json()}catch{}if(!r.ok)throw Object.assign(new Error(d.error||'No se pudo conectar con Órdenes Pro.'),{status:r.status});return d};
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n};
const button=(text,action,id,name,primary)=>{const b=el('button',text,(primary?'lg-primary':'lg-secondary')+' lg-small');b.type='button';b.dataset.action=action;b.dataset.id=id;b.setAttribute('aria-label',text+' a '+name);return b};
const person=(r,tag,...buttons)=>{const n=el(tag,null,'lg-person'),info=el('div');info.append(el('strong',r.name+' · '+r.city),el('p',r.issue));if('online' in r){const s=el('small',r.online?'Conectado':'Cerró la página');s.dataset.on=r.online;info.append(s)}else info.append(el('small',{atendido:'Atendido',descartado:'No atendido',retirado:'Salió de la lista'}[r.status]));n.append(info);if(buttons.length){const a=el('div',null,'lg-actions');a.append(...buttons);n.append(a)}return n};
function draw(d){data=d;if(!d.installed){say(d.message);return}$('lc-body').hidden=false;const t=$('lc-toggle');t.hidden=false;t.textContent=d.open?'Cerrar turnos':'Abrir turnos';t.className=(d.open?'lg-secondary':'lg-primary')+' lg-small';
 const focus=document.activeElement?.dataset?.id?[document.activeElement.dataset.action,document.activeElement.dataset.id]:null;
 $('lc-current').replaceChildren(d.current?person(d.current,'div',button('Terminar','finish',d.current.id,d.current.name,true)):el('p','Nadie por ahora. Acepta a una persona de la lista.','lg-empty'));
 $('lc-wait').textContent='Esperando turno ('+d.waiting.length+')';
 $('lc-waiting').replaceChildren(...(d.waiting.length?d.waiting.map(r=>{const ok=button('Aceptar','accept',r.id,r.name,true);return person(r,'li',ok,button('Quitar','discard',r.id,r.name))}):[el('li',d.open?'Todavía no hay solicitudes.':'Los turnos están cerrados. Ábrelos para recibir seguidores.','lg-empty')]));
 $('lc-done').replaceChildren(...(d.done.length?d.done.map(r=>person(r,'li')):[el('li','Sin turnos terminados.','lg-empty')]));
 if(document.activeElement!==$('lc-url'))$('lc-url').value=d.link;if(!d.link)$('lc-url').closest('details').open=true;
 if(focus)document.querySelector('[data-action="'+focus[0]+'"][data-id="'+focus[1]+'"]')?.focus();
 const top=d.waiting.length?Math.max(...d.waiting.map(r=>r.id)):0;if(known!==null&&top>known)say('Nueva solicitud: '+d.waiting.find(r=>r.id===top).name+'.','ok');known=Math.max(known||0,top);document.title=(d.waiting.length?'('+d.waiting.length+') ':'')+title}
async function load(){clearTimeout(timer);if(!busy)try{draw(await api('/api/live-guests'))}catch(e){if(e.status===401||e.status===403)return stop(e);say(e.message)}timer=setTimeout(load,document.hidden?15000:5000)}
function stop(e){$('lc-body').hidden=true;$('lc-toggle').hidden=true;say(e.status===401?'Inicia sesión en Órdenes Pro como administrador y vuelve a abrir esta página.':e.message)}
async function act(body,done){if(busy)return;busy=true;document.querySelectorAll('button').forEach(b=>b.disabled=true);try{draw(await api('/api/live-guests',body));say(done||'','ok')}catch(e){say(e.message)}finally{busy=false;document.querySelectorAll('button').forEach(b=>b.disabled=false)}}
$('lc-toggle').addEventListener('click',()=>{if(data.open&&data.waiting.length&&!confirm('Hay '+data.waiting.length+' en espera. Si cierras, saldrán de la lista. ¿Cerrar los turnos?'))return;act({action:data.open?'close':'open'},data.open?'Turnos cerrados.':'Turnos abiertos. Ya pueden escanear el código QR.')});
document.addEventListener('click',e=>{const b=e.target.closest('button[data-action]');if(!b)return;const a=b.dataset.action;act({action:a,id:b.dataset.id},{accept:'Aceptado. Espera su imagen en vMix y luego aprieta SEGUIDOR.',finish:'Turno terminado. Vuelve a ESCENA PRO en vMix.',discard:'Solicitud quitada.'}[a])});
$('lc-link').addEventListener('submit',e=>{e.preventDefault();act({action:'link',link:$('lc-url').value},'Enlace guardado.')});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&csrf)load()});
(async()=>{try{csrf=(await api('/api/me')).user.csrf;load()}catch(e){stop(e)}})()})();
