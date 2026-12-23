 // ── ADI Conversation Center 6.0 (solo administración) ─────────────────────────────────────────────────────
 // Ventana compacta 420×640, ampliada 720 px, pantalla completa y tamaño manual; historial de conversaciones propias; 5 modos que solo ajustan
 // las instrucciones de la IA en el servidor; tarjetas con filas reales (3 visibles y el resto al expandir). Nada de esto modifica registros.
 const CENTER_MODES=[['personal','Personal','ADI Personal · asistente general del gerente'],['technical','Técnico','ADI Technical Expert · informática, reparación y microelectrónica'],['customer','Clientes','ADI Customer Care · atención al cliente, ventas y garantías'],['education','Educación','ADI Education · capacitación técnica y profesional'],['business','Negocios','ADI Business Intelligence · órdenes, inventario y finanzas operativas']];
 const CENTER_ICONS={history:['M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8','M3 3v5h5','M12 7v5l4 2'],wide:['M15 3h6v6','M9 21H3v-6','M21 3l-7 7','M3 21l7-7'],narrow:['M4 14h6v6','M20 10h-6V4','M14 10l7-7','M3 21l7-7'],full:['M8 3H5a2 2 0 0 0-2 2v3','M21 8V5a2 2 0 0 0-2-2h-3','M3 16v3a2 2 0 0 0 2 2h3','M16 21h3a2 2 0 0 0 2-2v-3'],exitFull:['M8 3v3a2 2 0 0 1-2 2H3','M21 8h-3a2 2 0 0 1-2-2V3','M3 16h3a2 2 0 0 1 2 2v3','M16 21v-3a2 2 0 0 1 2-2h3'],open:['M15 3h6v6','M10 14 21 3','M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6'],copy:['M8 8h12v12H8z','M16 8V4H4v12h4'],plus:['M12 5v14','M5 12h14'],back:['M19 12H5','M12 19l-7-7 7-7']};
 let centerEscape=null,centerReady=false,aiNoted=false;
 const centerButton=(icon,label,run,className)=>{const b=el('button',undefined,'adi-center-btn'+(className?' '+className:''));b.type='button';b.append(svg(icon));ta(b,'title',label);ta(b,'aria-label',label);b.addEventListener('click',run);return b;};
 const narrowScreen=()=>matchMedia('(max-width:640px)').matches;
 function centerLayout(){const layout=['wide','full'].includes(prefs.layout)?prefs.layout:'compact';root.dataset.layout=layout;
  const custom=layout==='compact'&&!narrowScreen()&&prefs.size&&prefs.size.w>0;panel.style.width=custom?Math.min(prefs.size.w,innerWidth-24)+'px':'';panel.style.height=custom?Math.min(prefs.size.h,innerHeight-96)+'px':'';
  const wide=panel.querySelector('.adi-center-wide'),full=panel.querySelector('.adi-center-full');
  if(wide){wide.replaceChildren(svg(layout==='wide'?CENTER_ICONS.narrow:CENTER_ICONS.wide));const tip=layout==='wide'?'Volver al tamaño compacto':'Ampliar la ventana';ta(wide,'title',tip);ta(wide,'aria-label',tip);wide.setAttribute('aria-pressed',String(layout==='wide'));}
  if(full){full.replaceChildren(svg(layout==='full'?CENTER_ICONS.exitFull:CENTER_ICONS.full));const tip=layout==='full'?'Salir de pantalla completa':'Pantalla completa';ta(full,'title',tip);ta(full,'aria-label',tip);full.setAttribute('aria-pressed',String(layout==='full'));}}
 function setLayout(layout){prefs.layout=prefs.layout===layout?'compact':layout;savePrefs();centerLayout();bottom(true);}
 // Tamaño manual (solo escritorio, modo compacto): asa en la esquina superior izquierda, con ratón, táctil o flechas del teclado.
 function centerGrip(){const grip=el('button',undefined,'adi-grip');grip.type='button';ta(grip,'aria-label','Cambiar el tamaño de la ventana (flechas). Doble clic para restablecer');ta(grip,'title','Arrastra para cambiar el tamaño · doble clic para restablecer');
  const clamp=(w,h)=>({w:Math.round(Math.max(360,Math.min(w,innerWidth-24))),h:Math.round(Math.max(480,Math.min(h,innerHeight-96)))});
  const commit=(w,h)=>{prefs.layout='compact';prefs.size=clamp(w,h);savePrefs();centerLayout();};
  grip.addEventListener('pointerdown',event=>{if(narrowScreen())return;event.preventDefault();const box=panel.getBoundingClientRect(),x=event.clientX,y=event.clientY;grip.setPointerCapture(event.pointerId);root.classList.add('adi-resizing');
   const move=e=>{const s=clamp(box.width+(x-e.clientX),box.height+(y-e.clientY));prefs.layout='compact';panel.style.width=s.w+'px';panel.style.height=s.h+'px';root.dataset.layout='compact';};
   const up=e=>{grip.removeEventListener('pointermove',move);grip.removeEventListener('pointerup',up);grip.removeEventListener('pointercancel',up);root.classList.remove('adi-resizing');const b=panel.getBoundingClientRect();commit(b.width,b.height);};
   grip.addEventListener('pointermove',move);grip.addEventListener('pointerup',up);grip.addEventListener('pointercancel',up);});
  grip.addEventListener('keydown',event=>{const step=event.shiftKey?60:20,d={ArrowLeft:[step,0],ArrowRight:[-step,0],ArrowUp:[0,step],ArrowDown:[0,-step]}[event.key];if(!d)return;event.preventDefault();const b=panel.getBoundingClientRect();commit(b.width+d[0],b.height+d[1]);});
  grip.addEventListener('dblclick',()=>{delete prefs.size;prefs.layout='compact';savePrefs();centerLayout();});return grip;}
 // Historial: solo las conversaciones del propio usuario (el servidor lo comprueba). Abrir una la continúa; «Nueva» empieza otra.
 let historyBox=null;
 function closeHistory(focus=true){if(!historyBox)return false;historyBox.remove();historyBox=null;panel.querySelector('.adi-center-history')?.setAttribute('aria-expanded','false');if(focus)panel.querySelector('.adi-center-history')?.focus();return true;}
 function newConversation(){adminConv='';list.replaceChildren();adminSeq=0;quick.hidden=false;note('Nueva conversación. Las anteriores siguen en el historial.');closeHistory();input.focus();}
 async function openHistory(){if(closeHistory())return;const box=el('section',undefined,'adi-history');box.setAttribute('role','region');ta(box,'aria-label','Historial de conversaciones');historyBox=box;panel.querySelector('.adi-center-history')?.setAttribute('aria-expanded','true');
  const head=el('div',undefined,'adi-history-head'),back=centerButton(CENTER_ICONS.back,'Volver a la conversación',()=>closeHistory()),fresh=el('button',undefined,'adi-history-new');fresh.type='button';fresh.append(svg(CENTER_ICONS.plus),el('span','Nueva conversación'));fresh.addEventListener('click',newConversation);
  head.append(back,el('strong','Historial'),fresh);const rows=el('div',undefined,'adi-history-list');rows.append(el('p','Cargando conversaciones…','adi-history-empty'));box.append(head,rows);list.before(box);back.focus();
  try{const data=await staffRequest('/api/adi/conversations');if(historyBox!==box)return;rows.replaceChildren();
   if(!data.rows?.length){rows.append(el('p','Todavía no hay conversaciones guardadas.','adi-history-empty'));return;}
   for(const row of data.rows.slice(0,40)){const b=el('button',undefined,'adi-history-item');b.type='button';if(String(row.id)===adminConv)b.setAttribute('aria-current','true');const when=new Date(String(row.updated_at||'').replace(' ','T'));
    b.append(raw('strong',row.title||'Conversación'),raw('small',Number.isNaN(when.getTime())?'':longStamp(when)));b.addEventListener('click',()=>loadConversation(row.id));rows.append(b);}}
  catch(error){if(historyBox===box){rows.replaceChildren();rows.append(el('p','No se pudo cargar el historial: '+error.message,'adi-history-empty'));}}}
 async function loadConversation(id){try{const data=await staffRequest('/api/adi/conversations/'+encodeURIComponent(id));closeHistory(false);adminConv=String(data.conversation.id);list.replaceChildren();adminSeq=0;quick.hidden=true;started=true;
   draw((data.messages||[]).map(m=>({id:++adminSeq+1e9,author:m.role==='user'?'client':'adi',content:m.content,created_at:m.created_at})));const lastLinks=[...(data.messages||[])].reverse().find(m=>m.role!=='user')?.links||[];staffLinks(lastLinks);bottom(true);input.focus();}
  catch(error){note('No se pudo abrir la conversación: '+error.message,'error');}}
 // Modos: preferencia de este navegador; el servidor valida el valor y solo cambia las instrucciones de la IA.
 function centerModes(){const bar=el('div',undefined,'adi-modes');bar.setAttribute('role','radiogroup');ta(bar,'aria-label','Especialidad de ADI');
  const paintModes=()=>{for(const b of bar.children){const on=b.dataset.mode===(prefs.mode||'personal');b.setAttribute('aria-checked',String(on));b.tabIndex=on?0:-1;}root.dataset.adiMode=prefs.mode||'personal';};
  for(const[key,label,tip]of CENTER_MODES){const b=el('button',label,'adi-mode');b.type='button';b.dataset.mode=key;b.setAttribute('role','radio');ta(b,'title',tip);b.addEventListener('click',()=>{if((prefs.mode||'personal')===key)return;prefs.mode=key;savePrefs();paintModes();note('Modo '+tip.split(' · ')[0]+'.');});bar.append(b);}
  bar.addEventListener('keydown',event=>{const keys=['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End'];if(!keys.includes(event.key))return;event.preventDefault();const items=[...bar.children],at=items.findIndex(b=>b.dataset.mode===(prefs.mode||'personal'));
   const next=event.key==='Home'?0:event.key==='End'?items.length-1:(at+(['ArrowLeft','ArrowUp'].includes(event.key)?-1:1)+items.length)%items.length;items[next].click();items[next].focus();});
  paintModes();return bar;}
 // Tarjetas inteligentes: solo filas reales devueltas por el servidor; 3 visibles y el resto al expandir.
 function staffCards(cards){for(const card of (cards||[]).slice(0,3)){const items=(card.items||[]).filter(item=>item&&item.title);if(!items.length)continue;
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
  if(beyond)box.append(el('p',beyond+' más en el módulo','adi-card-note'));place(box);}bottom();}
 function enterCenter(){if(centerReady)return;centerReady=true;root.classList.add('adi-center');
  const head=panel.querySelector('header'),name=head?.querySelector('strong');if(name){name.replaceChildren();name.append(raw('span','ADI','adi-center-name'),raw('span','6.0','adi-center-version'));ta(panel,'aria-label','ADI Conversation Center 6.0');}
  const minimize=$('adi-minimize'),history=centerButton(CENTER_ICONS.history,'Historial de conversaciones',()=>openHistory(),'adi-center-history');history.setAttribute('aria-expanded','false');
  const wide=centerButton(CENTER_ICONS.wide,'Ampliar la ventana',()=>setLayout('wide'),'adi-center-wide'),full=centerButton(CENTER_ICONS.full,'Pantalla completa',()=>setLayout('full'),'adi-center-full');
  voiceToggle.after(history);minimize.after(wide,full);panel.prepend(centerGrip());
  const tag=panel.querySelector('.adi-staff-tag');(tag||head).after(centerModes());
  centerEscape=()=>{if(historyBox){closeHistory();return true;}if(root.dataset.layout==='full'){setLayout('full');panel.querySelector('.adi-center-full')?.focus();return true;}return false;};
  addEventListener('resize',()=>centerLayout(),{passive:true});centerLayout();}
