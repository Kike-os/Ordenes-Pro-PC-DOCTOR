'use strict';
// Agenda de Citas Premium 8.0 · componentes compartidos por «Nueva cita» (personal) y el portal público /citas.
// Cada componente se monta sobre el control real del formulario (select o input de fecha), que sigue siendo el dato que se envía,
// se valida y se restaura: el componente solo ofrece una forma visual de elegirlo y se mantiene sincronizado con él.
(()=>{
 const tr=text=>window.i18n?window.i18n.tr(text):text,en=()=>window.i18n?.lang==='en-US';
 const NS='http://www.w3.org/2000/svg';
 const icon=d=>{const svg=document.createElementNS(NS,'svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');svg.setAttribute('class','bk-ico');
  for(const part of String(d).split(/\s(?=M)/)){const path=document.createElementNS(NS,'path');path.setAttribute('d',part);svg.append(path);}return svg;};
 const ICONS={
  portatil:'M20 16V7a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v9 M2 19.5h20l-1.3-3.5H3.3z',
  escritorio:'M4 3h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z M8 21h8 M12 17v4',
  impresora:'M6 9V2h12v7 M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2 M6 14h12v8H6z',
  consola:'M6 11h4 M8 9v4 M15 12h.01 M18 10h.01 M17.32 5H6.68a4 4 0 0 0-3.978 3.59l-.6 5.4A3 3 0 0 0 5.08 17.3c.85 0 1.64-.43 2.1-1.15L8 15h8l.82 1.15a2.5 2.5 0 0 0 2.1 1.15 3 3 0 0 0 2.98-3.31l-.6-5.4A4 4 0 0 0 17.32 5z',
  aio:'M3 4h18v12H3z M9 20h6 M12 16v4',
  tablet:'M6 2h12a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z M12 18h.01',
  more:'M3 3h7v7H3z M14 3h7v7h-7z M14 14h7v7h-7z M3 14h7v7H3z',
  prev:'m15 18-6-6 6-6',next:'m9 18 6-6-6-6',clock:'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20z M12 6v6l4 2',
  sun:'M12 4V2 M12 22v-2 M4.93 4.93l1.41 1.41 M17.66 17.66l1.41 1.41 M2 12h2 M20 12h2 M6.34 17.66l-1.41 1.41 M19.07 4.93l-1.41 1.41 M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z',
  sunset:'M12 10V2 M4.93 10.93l1.41 1.41 M2 18h2 M20 18h2 M19.07 10.93l-1.41 1.41 M22 22H2 M16 18a4 4 0 0 0-8 0',
  moon:'M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9z'
 };
 const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
 // El control real queda accesible para el envío y la validación, pero fuera de la vista; el foco se redirige al componente visual.
 const carry=(control,target)=>{control.classList.add('bk-carried');control.tabIndex=-1;control.setAttribute('aria-hidden','true');control.focus=()=>target()?.focus();};
 const fire=node=>{node.dispatchEvent(new Event('input',{bubbles:true}));node.dispatchEvent(new Event('change',{bubbles:true}));};
 const roving=(group,items)=>{group.addEventListener('keydown',event=>{const list=items().filter(b=>!b.disabled),at=list.indexOf(document.activeElement);if(at<0)return;
  const step={ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1}[event.key];if(!step)return;event.preventDefault();list[(at+step+list.length)%list.length].focus();});};

 // Tipo de equipo: tarjetas para los tipos más frecuentes y «Otros equipos», que muestra la lista completa del catálogo.
 function devices(select,{featured=['portatil','escritorio','impresora','consola','aio','tablet']}={}){
  const group=el('div','bk-devices');group.setAttribute('role','radiogroup');const title=select.closest('label')?.firstChild?.textContent?.trim()||'Tipo de equipo';group.setAttribute('aria-label',title.replace(/\s*\*$/,''));
  const label=select.closest('label'),heading=el('p','bk-group-title',title);label.before(heading,group);label.classList.add('bk-devices-more');
  const paint=()=>{const present=[...select.options].map(o=>o.value).filter(Boolean),keys=featured.filter(k=>present.includes(k)),value=select.value,other=!!value&&!keys.includes(value);
   group.replaceChildren();
   for(const key of [...keys,'__more']){const option=key==='__more'?null:[...select.options].find(o=>o.value===key),b=el('button','bk-device');b.type='button';b.setAttribute('role','radio');b.dataset.value=key;
    const checked=key==='__more'?other||group.dataset.more==='true':value===key;b.setAttribute('aria-checked',String(checked));b.tabIndex=checked||(!value&&key===keys[0])?0:-1;
    b.append(icon(ICONS[key==='__more'?'more':key]||ICONS.more),el('span','bk-device-name',key==='__more'?tr('Otros equipos'):option.textContent.replace(/\s*\(.*\)$/,'')));
    b.addEventListener('click',()=>{if(key==='__more'){group.dataset.more='true';label.classList.add('bk-open');if(keys.includes(select.value)){select.value='';fire(select);}paint();HTMLElement.prototype.focus.call(select);return;}
     group.dataset.more='false';label.classList.remove('bk-open');select.value=key;fire(select);paint();});
    group.append(b);}
   label.classList.toggle('bk-open',other||group.dataset.more==='true');heading.hidden=label.classList.contains('bk-open');
   group.toggleAttribute('data-invalid',select.getAttribute('aria-invalid')==='true');};
  roving(group,()=>[...group.children]);
  select.addEventListener('change',paint);new MutationObserver(paint).observe(select,{childList:true,attributes:true,attributeFilter:['aria-invalid']});
  // Si el dato está oculto en una tarjeta, el foco del validador va a la tarjeta elegida (o a la primera).
  const native=HTMLElement.prototype.focus;select.focus=()=>{if(label.classList.contains('bk-open'))native.call(select);else (group.querySelector('[aria-checked=true]')||group.firstElementChild)?.focus();};
  paint();return {paint};
 }

 // Horarios: botones agrupados en mañana, tarde y noche. Los ocupados aparecen deshabilitados (solo la hora, sin datos de nadie).
 function slots(select,{busy=()=>[],clock=t=>t}={}){
  const box=el('div','bk-slots');box.setAttribute('role','radiogroup');box.setAttribute('aria-label',tr('Horarios disponibles'));const empty=el('p','bk-slots-empty');empty.setAttribute('aria-live','polite');
  const label=select.closest('label');label.after(box);box.before(empty);carry(select,()=>box.querySelector('[aria-checked=true]')||box.querySelector('button:not(:disabled)'));
  const PARTS=[['Mañana','sun',0,12],['Tarde','sunset',12,18],['Noche','moon',18,24]];
  const paint=()=>{const free=[...select.options].filter(o=>o.value).map(o=>o.value),taken=busy().filter(t=>!free.includes(t)),all=[...new Set([...free,...taken])].sort();
   box.replaceChildren();box.toggleAttribute('data-invalid',select.getAttribute('aria-invalid')==='true');
   if(!free.length){empty.textContent=select.options[0]?.textContent||'';empty.hidden=false;box.hidden=!all.length;}else{empty.hidden=true;box.hidden=false;}
   for(const[name,ic,from,to]of PARTS){const times=all.filter(t=>{const h=+t.slice(0,2);return h>=from&&h<to;});if(!times.length)continue;
    const part=el('div','bk-slot-part'),head=el('p','bk-slot-head');head.append(icon(ICONS[ic]),el('span','',tr(name)),el('small','',free.filter(t=>times.includes(t)).length+' '+tr(free.filter(t=>times.includes(t)).length===1?'libre':'libres')));
    const grid=el('div','bk-slot-grid');
    for(const t of times){const b=el('button','bk-slot',clock(t));b.type='button';b.setAttribute('role','radio');b.dataset.time=t;const ok=free.includes(t);b.disabled=!ok||select.disabled;
     b.setAttribute('aria-checked',String(ok&&select.value===t));if(!ok){b.dataset.busy='true';b.title=tr('Ocupado');b.setAttribute('aria-label',clock(t)+' · '+tr('Ocupado'));}
     b.tabIndex=select.value===t||(!select.value&&t===free[0])?0:-1;
     b.addEventListener('click',()=>{select.value=t;fire(select);paint();box.querySelector('[aria-checked=true]')?.focus();});grid.append(b);}
    part.append(head,grid);box.append(part);}};
  roving(box,()=>[...box.querySelectorAll('.bk-slot')]);
  select.addEventListener('change',paint);new MutationObserver(paint).observe(select,{childList:true,attributes:true,attributeFilter:['disabled','aria-invalid']});
  paint();return {paint};
 }

 // Calendario: mes con días elegibles entre el mínimo y el máximo del campo; los días cerrados (feriados o cierres) se señalan.
 function calendar(input,{closed=()=>({}),locale=()=>en()?'en-US':'es-EC'}={}){
  const box=el('div','bk-cal'),head=el('div','bk-cal-head'),prev=el('button','bk-cal-nav'),next=el('button','bk-cal-nav'),title=el('strong','bk-cal-title'),week=el('div','bk-cal-week'),grid=el('div','bk-cal-grid'),legend=el('p','bk-cal-legend');
  prev.type=next.type='button';prev.append(icon(ICONS.prev));next.append(icon(ICONS.next));prev.setAttribute('aria-label',tr('Mes anterior'));next.setAttribute('aria-label',tr('Mes siguiente'));title.setAttribute('aria-live','polite');
  grid.setAttribute('role','grid');head.append(prev,title,next);box.append(head,week,grid,legend);
  const label=input.closest('label');label.after(box);carry(input,()=>grid.querySelector('[tabindex="0"]'));
  const iso=d=>d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'),parse=s=>{const[y,m,d]=s.split('-').map(Number);return new Date(y,m-1,d);};
  let view=null;
  const paint=()=>{const min=input.min||'',max=input.max||'',value=input.value,base=view||parse(value||min||iso(new Date()));view=new Date(base.getFullYear(),base.getMonth(),1);
   const loc=locale(),name=new Intl.DateTimeFormat(loc,{month:'long',year:'numeric'}).format(view);title.textContent=name.charAt(0).toUpperCase()+name.slice(1);
   week.replaceChildren();const monday=new Date(2024,0,1);for(let i=0;i<7;i++){const d=new Date(monday);d.setDate(1+i);week.append(el('span','',new Intl.DateTimeFormat(loc,{weekday:'narrow'}).format(d)));}
   grid.replaceChildren();const first=(view.getDay()+6)%7,days=new Date(view.getFullYear(),view.getMonth()+1,0).getDate(),shut=closed()||{},today=iso(new Date());
   for(let i=0;i<first;i++)grid.append(el('span','bk-cal-pad'));
   let focusable=null;
   for(let day=1;day<=days;day++){const d=new Date(view.getFullYear(),view.getMonth(),day),key=iso(d),b=el('button','bk-cal-day',String(day));b.type='button';b.dataset.date=key;
    const out=(min&&key<min)||(max&&key>max),note=shut[key];b.disabled=!!out||!!note;if(note){b.dataset.closed='true';b.title=note;}if(key===today)b.dataset.today='true';
    b.setAttribute('aria-pressed',String(key===value));b.setAttribute('aria-label',new Intl.DateTimeFormat(loc,{dateStyle:'full'}).format(d)+(note?' · '+note:''));b.tabIndex=-1;
    if(!b.disabled&&(key===value||(!focusable&&!value)))focusable=b;
    b.addEventListener('click',()=>{input.value=key;fire(input);paint();grid.querySelector('[aria-pressed=true]')?.focus();});grid.append(b);}
   if(!focusable)focusable=grid.querySelector('.bk-cal-day:not(:disabled)');if(focusable)focusable.tabIndex=0;
   prev.disabled=!!min&&iso(new Date(view.getFullYear(),view.getMonth(),0))<min;next.disabled=!!max&&iso(new Date(view.getFullYear(),view.getMonth()+1,1))>max;
   legend.hidden=!Object.keys(shut).some(k=>k.startsWith(iso(view).slice(0,7)));legend.textContent=tr('Los días tachados están cerrados por feriado o cierre.');
   box.toggleAttribute('data-invalid',input.getAttribute('aria-invalid')==='true');};
  prev.addEventListener('click',()=>{view=new Date(view.getFullYear(),view.getMonth()-1,1);paint();});next.addEventListener('click',()=>{view=new Date(view.getFullYear(),view.getMonth()+1,1);paint();});
  grid.addEventListener('keydown',event=>{const step={ArrowRight:1,ArrowLeft:-1,ArrowDown:7,ArrowUp:-7}[event.key];if(!step||!event.target.dataset.date)return;event.preventDefault();
   const d=parse(event.target.dataset.date);d.setDate(d.getDate()+step);const key=iso(d);if((input.min&&key<input.min)||(input.max&&key>input.max))return;
   if(d.getMonth()!==view.getMonth()){view=new Date(d.getFullYear(),d.getMonth(),1);paint();}const target=grid.querySelector('[data-date="'+key+'"]');if(target){grid.querySelectorAll('.bk-cal-day').forEach(b=>b.tabIndex=-1);target.tabIndex=0;target.focus();}});
  input.addEventListener('change',()=>{if(input.value)view=parse(input.value);paint();});new MutationObserver(paint).observe(input,{attributes:true,attributeFilter:['min','max','aria-invalid']});
  paint();return {paint};
 }

 window.BookingUI={devices,slots,calendar,icon};
})();
