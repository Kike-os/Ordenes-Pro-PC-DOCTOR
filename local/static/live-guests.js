/* Entrar al Directo: formulario del seguidor y consulta de su turno. El identificador privado vive solo en esta pestaña. */
(()=>{'use strict';
const $=id=>document.getElementById(id),form=$('lg-form'),turn=$('lg-turn'),message=$('lg-message'),KEY='pcd-directo';
const random=()=>{const b=new Uint8Array(32);crypto.getRandomValues(b);return btoa(String.fromCharCode(...b)).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'')};
const read=()=>{try{return sessionStorage.getItem(KEY)||''}catch{return ''}},save=v=>{try{v?sessionStorage.setItem(KEY,v):sessionStorage.removeItem(KEY)}catch{}};
let token=read(),request=random(),pending=token||random(),timer=0,last='',title=document.title;
const say=(text='',kind='error')=>{message.textContent=text;message.dataset.kind=kind};
const api=async(path,body)=>{const r=await fetch('/api/public/live'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{headers:token?{'X-Live-Token':token}:{}});let d={};try{d=await r.json()}catch{}if(!r.ok)throw Object.assign(new Error(d.error||'No pudimos conectar. Inténtalo de nuevo.'),{status:r.status,fields:d.fields||{}});return d};
const TEXT={
 esperando:d=>['Ya estás en la lista, '+d.name,d.ahead?(d.ahead===1?'Hay 1 persona antes que tú.':'Hay '+d.ahead+' personas antes que tú.')+' Deja esta página abierta.':'Eres la siguiente persona. Deja esta página abierta.'],
 aceptado:d=>['¡Es tu turno, '+d.name+'!','Pulsa el botón y acepta la cámara y el micrófono. Te mostraremos en vivo cuando estés listo.'],
 atendido:()=>['Gracias por participar','Ya puedes cerrar la videollamada.'],descartado:()=>['Esta vez no alcanzamos a atenderte','Escríbenos por WhatsApp al 098 746 0591 y te ayudamos con tu equipo.'],retirado:()=>['Saliste de la lista','Puedes pedir otro turno cuando quieras.']};
function show(d){form.hidden=true;turn.hidden=false;$('lg-lead').hidden=true;const [state,detail]=TEXT[d.status](d);if($('lg-state').textContent!==state)$('lg-state').textContent=state;$('lg-detail').textContent=detail;
 const on=d.status==='aceptado',active=on||d.status==='esperando',safe=on&&/^https:\/\//.test(d.link||'');
 $('lg-tips').hidden=!active;$('lg-enter').hidden=!safe;if(safe)$('lg-enter').href=d.link;else $('lg-enter').removeAttribute('href');$('lg-leave').hidden=!active;$('lg-again').hidden=active;
 document.title=on?'¡Es tu turno! | PC-DOCTOR S.A.':title;if(on&&last!=='aceptado'&&navigator.vibrate)try{navigator.vibrate([200,100,200])}catch{}
 last=d.status;clearTimeout(timer);if(active)timer=setTimeout(poll,document.hidden?15000:6000)}
async function poll(){clearTimeout(timer);try{show(await api('/turn'));say()}catch(e){if(e.status===404){save('');token='';return start()}say('Sin conexión. Seguimos intentando…');timer=setTimeout(poll,10000)}}
async function start(){turn.hidden=true;form.hidden=true;last='';$('lg-lead').hidden=false;try{const d=await api('');if(d.open){form.hidden=false;say()}else{say();$('lg-lead').textContent='En este momento no estamos recibiendo seguidores. Cuando abramos turnos en el directo, podrás pedir el tuyo aquí.';timer=setTimeout(start,30000);return}$('lg-lead').textContent='Muéstranos tu equipo por videollamada y lo revisamos en vivo.'}catch(e){say(e.message);timer=setTimeout(start,10000)}}
function errors(fields){let first;for(const name of ['name','city','issue','adult','consent']){const el=form.elements[name],text=fields[name]||'';$('e-'+name).textContent=text;el.toggleAttribute('aria-invalid',!!text);if(text){el.setAttribute('aria-invalid','true');first=first||el}}first?.focus()}
form.addEventListener('submit',async e=>{e.preventDefault();const button=form.querySelector('button');button.disabled=true;say();errors({});const f=form.elements;
 try{const d=await api('/join',{name:f.name.value,city:f.city.value,issue:f.issue.value,adult:f.adult.checked,consent:f.consent.checked,request_key:request,token:pending});token=pending;save(token);show(d);$('lg-title').focus()}
 catch(x){errors(x.fields||{});say(x.message);if(x.status===409)setTimeout(start,4000)}finally{button.disabled=false}});
$('lg-leave').addEventListener('click',async()=>{try{await api('/leave',{token});show({status:'retirado'})}catch(e){say(e.message)}});
$('lg-again').addEventListener('click',()=>{save('');token='';request=random();pending=random();start()});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&token&&['esperando','aceptado',''].includes(last))poll()});
token?poll():start()})();
