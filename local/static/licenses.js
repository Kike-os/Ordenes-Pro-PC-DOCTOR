// Licencias Pro — Control de Vigencia y Renovaciones (solo administración). Panel con indicadores, productos (alta, edición, duplicado,
// stock, desactivación y logos), inventario con búsqueda, entregas confirmadas manualmente, renovaciones, avisos de vencimiento y
// notificaciones por correo. Las credenciales nunca se listan: se muestran una a una, con registro. El servidor vuelve a validar todo.
'use strict';
const licenseState={tab:'panel',product:'',state:'',q:'',from:'',to:'',etapa:'',proveedor:'',tipo:'',modalidad:''};
const licenseMoney=cents=>cents===null||cents===undefined?'—':'$'+(cents/100).toLocaleString('es-EC',{minimumFractionDigits:2,maximumFractionDigits:2})+' USD';
const licenseDay=value=>{if(!value)return '';const text=String(value);return /^\d{4}-\d{2}-\d{2}$/.test(text)?text.slice(8,10)+'/'+text.slice(5,7)+'/'+text.slice(0,4):formatOrderDate(text);};
const licenseIcons={renew:'M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8 M21 3v5h-5 M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16 M8 16H3v5',report:'M3 3v18h18 M7 16v-5 M12 16V8 M17 16v-8',print:'M6 9V2h12v7 M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2 M6 14h12v8H6z',plus:'M12 5v14 M5 12h14',list:'M3 12h.01 M3 18h.01 M3 6h.01 M8 12h13 M8 18h13 M8 6h13',history:'M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8 M3 3v5h5 M12 7v5l4 2',
 image:'M3 3h18v18H3z M9 9h.01 M21 15l-5-5L5 21',truck:'M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2 M15 18H9 M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14',gauge:'M12 14l4-4 M3.34 19a10 10 0 1 1 17.32 0',mail:'m22 7-8.99 5.73a2 2 0 0 1-2.02 0L2 7 M2 4h20v16H2z',cart:'M8 21a1 1 0 1 0 0-2 1 1 0 0 0 0 2 M19 21a1 1 0 1 0 0-2 1 1 0 0 0 0 2 M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12'};
let licenseMeta=null;
// 1.5.291 · Costo de compra protegido: oculto por defecto («••••••»). Solo se pide al servidor cuando una persona autorizada pulsa el ojo
// (y la consulta queda auditada); sin eso el servidor no lo envía, aunque se manipule la pantalla. El margen sigue la misma regla.
let licenseShowCosts=false;const LICENSE_MASK='••••••';
const licenseCostQ=path=>licenseShowCosts?path+(path.includes('?')?'&':'?')+'costos=1':path;
const licenseEye={on:'M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z',off:'M9.88 9.88a3 3 0 1 0 4.24 4.24 M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68 M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61 M2 2l20 20'};
function licenseToggleCosts(){licenseShowCosts=!licenseShowCosts;toast(licenseShowCosts?'Costos visibles en esta pantalla. La consulta queda registrada.':'Costos ocultos.','info');if(typeof window.licenseReload==='function')window.licenseReload();}
function licenseEyeButton(compact){const b=button('',licenseToggleCosts,compact?'license-eye':'secondary license-cost-toggle');b.setAttribute('aria-pressed',String(licenseShowCosts));const label=licenseShowCosts?'Ocultar costo':'Mostrar costo';b.setAttribute('aria-label',label);b.title=label;b.append(systemIcon(licenseShowCosts?licenseEye.off:licenseEye.on));if(!compact)b.append(el('span',label));return b;}
const licenseMargin=(price,cost)=>price===null||price===undefined||cost===null||cost===undefined?'':' · Margen '+licenseMoney(price-cost)+(price?' ('+((price-cost)*100/price).toFixed(1).replace('.',',')+' %)':'');
function licenseBadge(state,label){const badge=el('span',label||licenseMeta?.states?.[state]?.[0]||state,'license-badge');badge.dataset.state=state;return badge;}
// Contador de vigencia: barra con el tiempo restante (verde vigente, amarillo próxima a vencer, rojo vencida, azul pendiente de activación).
async function licenseLoadMeta(){licenseMeta=await api(licenseCostQ('/api/licenses'));if(!licenseMeta.can_view_costs)licenseShowCosts=false;return licenseMeta;}
async function renderLicenses(){
 const content=$('module-content');
 // License Management Pro 5.0 · identificación de ADI License Intelligence en el encabezado (se retira al cambiar de módulo: app.js).
 const head=$('module-title')?.closest('.module-heading');if(head&&!head.querySelector('.lic5-adi-badge')){head.classList.add('lic5-head');
  const shield=el('span',undefined,'lic5-head-icon');shield.setAttribute('aria-hidden','true');shield.append(systemIcon(lic5Icons.shieldKey));head.prepend(shield);
  const pill=el('span',undefined,'lic5-pill');pill.append(systemIcon(lic5Icons.adi),el('span','Enterprise'));$('module-title').append(' ',pill);
  const badge=el('div',undefined,'lic5-adi-badge'),spark=el('span',undefined,'lic5-adi-spark');spark.setAttribute('aria-hidden','true');spark.append(systemIcon(lic5Icons.adi));
  const text=el('div');text.append(el('strong','ADI License Intelligence 5.0'),el('small','Gestión inteligente de licencias'));badge.append(spark,text);head.append(badge);}
 // Esqueleto discreto mientras llegan los datos (solo la primera vez; las recargas redibujan sin parpadeos).
 if(!licenseMeta){const ghost=el('div',undefined,'lcat-skeleton');ghost.setAttribute('aria-hidden','true');for(let i=0;i<6;i++)ghost.append(el('span'));const note=el('p','Cargando licencias…','license-sr');note.setAttribute('role','status');content.replaceChildren(note,ghost);}
 try{await licenseLoadMeta();}catch(error){content.replaceChildren(el('p',error.message,'empty-module'));return;}
 content.replaceChildren();const wrap=el('section',undefined,'licenses');content.append(wrap);
 const bar=el('div',undefined,'licenses-actions'),action=(text,icon,run,kind='secondary')=>{const b=button('',run,kind);b.append(systemIcon(licenseIcons[icon]),el('span',text));bar.append(b);return b;};
 action('Registrar nueva licencia','plus',()=>licenseNewDialog(null),'primary');action('Asignar o entregar licencia','truck',()=>licenseAssignDialog({}));action('Ventas de licencias','cart',()=>{if(typeof salesState==='object')salesState.tab='licencias';go('sales');});
 // 1.5.290 · Búsqueda global: código, producto, cliente, cédula o RUC, orden, venta, proveedor o factura (y la clave por su huella, sin mostrarla).
 if(licenseMeta.can_view_costs)bar.append(licenseEyeButton(false));
 const finder=el('form',undefined,'license-finder'),findInput=el('input');findInput.type='search';findInput.maxLength=120;findInput.placeholder='Buscar licencia, cliente, cédula, orden o producto…';findInput.setAttribute('aria-label','Buscar en Licencias Pro');findInput.value=licenseState.q||'';
 const kbd=el('kbd','Ctrl + K','lic5-kbd');kbd.title='Atajo: Ctrl + K (la tecla / abre el buscador general)';finder.append(systemIcon(licenseCatalogIcons.search),findInput,kbd);finder.onsubmit=event=>{event.preventDefault();licenseState.q=findInput.value.trim();licenseState.tab='inventario';licenseState.state='';licenseState.page=1;paint();};bar.append(finder);
 const stats=el('div',undefined,'license-stats'),tabs=el('div',undefined,'licenses-tabs'),panel=el('div',undefined,'licenses-panel');tabs.setAttribute('role','tablist');tabs.setAttribute('aria-label','Secciones de Licencias Pro');panel.setAttribute('role','tabpanel');
 const defs=[['panel','Resumen','gauge'],['renovaciones','Renovaciones','renew'],['inventario','Inventario','list'],['productos','Catálogo','image'],['entregas','Entregas','truck'],['notificaciones','Notificaciones','mail'],['reportes','Reportes','report'],['historial','Historial','history']];
 for(const[key,label,icon]of defs){const tab=button('',()=>{licenseState.tab=key;paint();},'licenses-tab');tab.setAttribute('role','tab');tab.dataset.tab=key;tab.title={productos:'Productos y catálogo',notificaciones:'Notificaciones de renovación'}[key]||label;tab.append(systemIcon(licenseIcons[icon]),el('span',label));tabs.append(tab);}
 tabs.addEventListener('keydown',event=>{if(!['ArrowLeft','ArrowRight'].includes(event.key))return;const list=[...tabs.children],at=list.indexOf(document.activeElement);if(at<0)return;event.preventDefault();const next=list[(at+(event.key==='ArrowRight'?1:list.length-1))%list.length];next.focus();next.click();});
 const foot=el('footer',undefined,'lic5-foot'),guard=el('span',undefined,'lic5-foot-guard');guard.append(systemIcon(lic5Icons.lock),el('strong','ADI Privacy Guard'),el('span','Protección de datos y confidencialidad'));
 foot.append(el('span','PC-DOCTOR S.A. · Licencias Pro 5.0 — Enterprise License Management','lic5-foot-brand'),guard);
 wrap.append(bar,stats,tabs,panel,foot);
 // 1.5.291 · Indicadores superiores calculados en el servidor; cada uno filtra lo suyo (agotado ≠ vencido).
 function paintStats(){const d=licenseMeta.indicators;if(!d)return paintStatsLegacy();stats.replaceChildren();stats.classList.add('license-indicators');
  // 1.5.293 · Total, activas, próximas a vencer, vencidas, reservadas y renovaciones pendientes; además disponibles y agotados (no se pierde
  // nada: productos registrados y vendidas aparecen como detalle del total). Se recalculan tras cada operación sin recargar la página.
  // License Management Pro 5.0 · Ocho indicadores en el orden acordado, con su color, icono e información complementaria (datos del servidor).
  const pct=n=>d.total?(Math.round(1000*n/d.total)/10).toFixed(1).replace('.',',')+' % del total':'Sin licencias';
  const defs=[['total','Total de licencias','productos',{etapa:''},d.productos+' productos · '+d.vendidas+' vendidas','total'],['activas','Activas','activa',{etapa:'activadas'},pct(d.activas),'activas'],
   ['disponibles','Disponibles','disponible',{etapa:'disponible'},pct(d.disponibles),'disponibles'],['reservadas','Reservadas','reservada',{etapa:'reservada'},pct(d.reservadas),'reservadas'],
   ['por_vencer','Por vencer','por_vencer',{etapa:'por_vencer'},'≤ '+(d.soon_days||30)+' días','por_vencer'],['vencidas','Vencidas','vencida',{etapa:'vencida'},pct(d.vencidas),'vencidas'],
   ['renovaciones_pendientes','Renovaciones','renovar',{tab:'renovaciones'},'Pendientes','renovaciones'],['agotados','Stock bajo','agotado',{tab:'productos',stock:d.agotados?'out':'low'},(d.agotados||d.stock_bajo)?d.agotados+' agotados · '+d.stock_bajo+' bajos':'Inventario suficiente','agotados']];
  for(const[key,label,state,go,sub,tone]of defs){if(key!=='agotados'&&(d[key]===null||d[key]===undefined))continue;const n=key==='agotados'?d.agotados+d.stock_bajo:d[key];const card=button('',()=>{if(go.tab==='productos'){licenseState.tab='productos';licenseCatalogState.stock=go.stock||'';}else if(go.tab){licenseState.tab=go.tab;}else{licenseState.tab='inventario';licenseState.etapa=go.etapa;licenseState.state='';licenseState.page=1;}paint();},'license-stat');
   card.dataset.state=state;card.dataset.zero=String(!n);card.setAttribute('aria-pressed',String((go.etapa&&licenseState.tab==='inventario'&&licenseState.etapa===go.etapa)||(go.tab==='productos'&&licenseState.tab==='productos'&&licenseCatalogState.stock===(go.stock||''))));
   card.title=key==='agotados'?d.agotados+' agotados · '+d.stock_bajo+' con stock bajo (2 o menos disponibles)':'Filtrar: '+label.toLowerCase();card.dataset.tone=tone;const icon=el('span',undefined,'lic5-kpi-icon');icon.append(systemIcon(lic5Icons[tone]));card.append(icon,el('strong',String(n)),el('span',label));if(sub)card.append(el('small',sub,'license-stat-sub'));stats.append(card);}}
 function paintStatsLegacy(){const d=licenseMeta.dashboard;stats.replaceChildren();for(const[key,label,state]of [['disponibles','Disponibles','disponible'],['reservadas','Reservadas','reservada'],['activas','Activas','activa'],['por_vencer','Por vencer','por_vencer'],['vencidas','Vencidas','vencida'],['renovaciones','Renovaciones realizadas','renovada'],...(d.revision?[['revision','En revisión','revision']]:[])]){
  const card=button('',()=>{if(key==='renovaciones')licenseState.tab='historial';else{licenseState.tab='inventario';licenseState.state=state;licenseState.page=1;}paint();},'license-stat');card.dataset.state=state;card.setAttribute('aria-pressed',String(licenseState.tab==='inventario'&&licenseState.state===state));card.title=key==='renovaciones'?'Ver el historial':'Filtrar el inventario: '+label.toLowerCase();card.append(el('strong',String(d[key])),el('span',label));stats.append(card);}}
 async function paint(){for(const tab of tabs.children){const on=tab.dataset.tab===licenseState.tab;tab.setAttribute('aria-selected',String(on));tab.tabIndex=on?0:-1;if(on)tab.scrollIntoView({block:'nearest',inline:'nearest'});}
  // El catálogo se dibuja al instante con los datos ya cargados: sin «Cargando…» intermedio (evita el parpadeo al actualizar existencias).
  paintStats();if(licenseState.tab!=='productos')panel.replaceChildren(el('p','Cargando…','system-muted'));
  try{const t=licenseState.tab;if(t==='panel')await licenseSummary(panel);else if(t==='productos')licenseProducts(panel);else if(t==='inventario')await licenseInventory(panel);else if(t==='entregas')await licenseDeliveries(panel);else if(t==='notificaciones')await licenseNotices(panel);else if(t==='renovaciones')await licenseRenewals(panel);else if(t==='reportes')licenseReports(panel);else await licenseHistory(panel);}
  catch(error){panel.replaceChildren(el('p',error.message,'empty-module'));}}
 window.licenseReload=async()=>{const top=window.scrollY;try{await licenseLoadMeta();}catch(error){notify(error.message);}await paint();requestAnimationFrame(()=>window.scrollTo({top,behavior:'instant'}));};await paint();
 // Desde el Centro de Control («Gestionar renovación») o un enlace: #licenses?unidad=ID abre el expediente de esa licencia.
 const asked=routeState().params.get('unidad');if(asked&&/^\d{1,9}$/.test(asked))licenseView(Number(asked),null,()=>window.licenseReload());
 const askedProduct=routeState().params.get('producto');if(askedProduct&&/^\d{1,9}$/.test(askedProduct)){licenseState.tab='inventario';licenseState.product=askedProduct;licenseState.etapa='';licenseState.page=1;await paint();}
}
function licenseReloadAll(){if(typeof window.licenseReload==='function'&&document.querySelector('.licenses'))window.licenseReload();if(typeof window.clientLicensesReload==='function'&&document.querySelector('.client-licenses'))window.clientLicensesReload();}
// ===== License Management Pro 5.0 · Resumen ejecutivo con ADI License Intelligence 5.0 =====
// Diseño según la imagen de referencia de ADI: distribución, control de vigencias, alertas agrupadas y próximas acciones (Smart Renewal
// Center). Datos reales del servidor (/api/licenses/intelligence); debajo siguen el resumen de ADI y «Próximas renovaciones».
const lic5Icons={total:'M12 2 2 7l10 5 10-5-10-5z M2 17l10 5 10-5 M2 12l10 5 10-5',activas:'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z M9 12l2 2 4-4',
 disponibles:'M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z M3.27 6.96 12 12.01l8.73-5.05 M12 22.08V12',
 reservadas:'M5 11h14v10H5z M8 11V7a4 4 0 0 1 8 0v4',por_vencer:'M3 4h18v18H3z M16 2v4 M8 2v4 M3 10h18 M8 14h.01 M12 14h.01 M16 14h.01 M8 18h.01 M12 18h.01',
 vencidas:'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z M9.5 9.5l5 5 M14.5 9.5l-5 5',
 renovaciones:'M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8 M21 3v5h-5 M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16 M8 16H3v5',
 agotados:'M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z M12 9v4 M12 17h.01',
 adi:'M12 3l1.9 5.8L20 10.7l-6.1 1.9L12 18.5l-1.9-5.9L4 10.7l6.1-1.9z M19 2v4 M17 4h4 M5 17v4 M3 19h4',
 check:'M22 11.08V12a10 10 0 1 1-5.93-9.14 M22 4 12 14.01l-3-3',chart:'M3 3v18h18 M7 16v-5 M12 16V8 M17 16v-8',calendar:'M3 4h18v18H3z M16 2v4 M8 2v4 M3 10h18',
 calendarCheck:'M3 4h18v18H3z M16 2v4 M8 2v4 M3 10h18 M9 16l2 2 4-4',info:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 16v-4 M12 8h.01',
 lock:'M5 11h14v10H5z M8 11V7a4 4 0 0 1 8 0v4',shieldKey:'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z M12 9.5a2 2 0 1 0 0 .01 M12 11.5V16 M12 14h2'};
const lic5Steps={30:['Primer aviso de renovación','first'],15:['Recordatorio y propuesta comercial','second'],7:['Recordatorio prioritario','third'],1:['Aviso de vencimiento inminente','fourth'],0:['Notificación de licencia vencida','last']};
function lic5Go(tab,etapa,stock){licenseState.tab=tab;if(etapa!==undefined){licenseState.etapa=etapa;licenseState.state='';licenseState.page=1;}if(stock!==undefined&&typeof licenseCatalogState==='object')licenseCatalogState.stock=stock;
 document.querySelector('.licenses-tab[data-tab="'+tab+'"]')?.click();}
function lic5Card(area,title,icon){const card=el('section',undefined,'lic5-card');card.dataset.area=area;const head=el('header',undefined,'lic5-card-head'),mark=el('span',undefined,'lic5-card-icon');
 mark.append(systemIcon(lic5Icons[icon]));head.append(mark,el('h3',title));card.append(head);card.setAttribute('aria-label',title);return card;}
function lic5Positive(text,detail){const box=el('div',undefined,'lic5-positive'),mark=el('span',undefined,'lic5-positive-icon');mark.append(systemIcon(lic5Icons.check));box.append(mark,el('strong',text));if(detail)box.append(el('small',detail));return box;}
function lic5Days(days){return days<0?'Vencida hace '+(-days)+(days===-1?' día':' días'):days===0?'Vence hoy':days===1?'Vence mañana':'Vence en '+days+' días';}
function lic5Pct(value){return String(value).replace('.',',')+' %';}
function lic5Donut(dist){const wrap=el('div',undefined,'lic5-donut'),ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 42 42');svg.setAttribute('role','img');
 svg.setAttribute('aria-label','Distribución de '+dist.total+' licencias: '+dist.slices.filter(s=>s.count).map(s=>s.label+' '+s.count).join(', '));
 const ring=document.createElementNS(ns,'circle');ring.setAttribute('class','lic5-donut-ring');for(const[k,v]of Object.entries({cx:21,cy:21,r:15.915}))ring.setAttribute(k,v);svg.append(ring);
 let offset=25;for(const s of dist.slices){if(!s.count)continue;const part=100*s.count/dist.total,arc=document.createElementNS(ns,'circle');arc.setAttribute('class','lic5-donut-arc');arc.dataset.key=s.key;
  for(const[k,v]of Object.entries({cx:21,cy:21,r:15.915,'stroke-dasharray':part+' '+(100-part),'stroke-dashoffset':offset}))arc.setAttribute(k,v);svg.append(arc);offset=(offset-part+100)%100;}
 const center=el('div',undefined,'lic5-donut-center');center.append(el('strong',String(dist.total)),el('span',dist.total===1?'Licencia total':'Licencias totales'));wrap.append(svg,center);return wrap;}
// Alertas agrupadas por tipo (como en la referencia: «Inventario: 15 referencias agotadas o con stock bajo») + recomendaciones de ADI.
function lic5AlertGroups(data){const by={};for(const a of data.alerts)(by[a.kind]=by[a.kind]||[]).push(a);const out=[];
 const n=(k)=>(by[k]||[]).length,plural=(x,one,many)=>x+' '+(x===1?one:many);
 if(n('stock')){const out0=by.stock.filter(a=>a.title.startsWith('Licencias agotadas')).length;out.push({level:out0?'importante':'normal',icon:'agotados',title:'Inventario',
  detail:plural(n('stock'),'referencia agotada o con stock bajo','referencias agotadas o con stock bajo')+(out0?' · '+out0+(out0===1?' agotada':' agotadas'):'')+'.',label:'Revisar',run:()=>lic5Go('productos',undefined,out0?'out':'low')});}
 if(n('venta'))out.push({level:'urgente',icon:'agotados',title:'Ventas por entregar',detail:plural(n('venta'),'venta pagada pendiente de entrega.','ventas pagadas pendientes de entrega.'),label:'Consultar',run:()=>{location.hash='#sales';}});
 if(n('reserva'))out.push({level:'normal',icon:'info',title:'Licencias reservadas',detail:plural(n('reserva'),'reserva sin confirmar desde hace más de 3 días.','reservas sin confirmar desde hace más de 3 días.'),label:'Consultar',run:()=>lic5Go('inventario','reservada')});
 if(n('activacion'))out.push({level:'normal',icon:'info',title:'Activaciones pendientes',detail:plural(n('activacion'),'licencia entregada sin activación confirmada.','licencias entregadas sin activación confirmada.'),label:'Consultar',run:()=>lic5Go('inventario','entregada')});
 if(n('incidencia'))out.push({level:'urgente',icon:'agotados',title:'Incidencias abiertas',detail:plural(n('incidencia'),'incidencia de licencia por resolver.','incidencias de licencias por resolver.'),label:'Revisar',run:()=>{location.hash=by.incidencia[0].href;}});
 for(const i of data.insights)out.push({level:i.level,icon:'adi',adi:true,title:i.title,detail:i.detail,label:i.action.label,run:()=>{if(i.action.tab)lic5Go(i.action.tab);else if(i.action.href)location.hash=i.action.href;}});
 const v=data.vigencias;out.push(!v.por_vencer&&!v.vencidas?{level:'ok',icon:'check',title:'Estado del sistema',detail:'Todas las licencias y vigencias se encuentran al día.'}:
  {level:v.vencidas?'urgente':'importante',icon:'por_vencer',title:'Estado de vigencias',detail:[v.por_vencer?plural(v.por_vencer,'licencia por vencer','licencias por vencer'):'',v.vencidas?plural(v.vencidas,'vencida sin renovar','vencidas sin renovar'):''].filter(Boolean).join(' · ')+'.',label:'Revisar',run:()=>lic5Go('renovaciones')});
 const rank={urgente:0,importante:1,normal:2,ok:3};return out.sort((a,b)=>(rank[a.level]??2)-(rank[b.level]??2));}
async function licenseSummary(panel){
 const loading=el('div',undefined,'lic5-loading');loading.setAttribute('role','status');for(let i=0;i<4;i++)loading.append(el('span'));loading.append(el('p','Analizando licencias…','license-sr'));panel.replaceChildren(loading);
 let data;try{data=await api('/api/licenses/intelligence');}catch(error){panel.replaceChildren(el('p',error.message,'empty-module'));return;}
 panel.replaceChildren();const grid=el('div',undefined,'lic5-grid');
 // A · Distribución (etapas exclusivas: el total coincide con «Total de licencias»).
 const dist=lic5Card('dist','Distribución de licencias','calendar');
 if(!data.distribution.total)dist.append(lic5Positive('Aún no hay licencias registradas','Registra la primera para ver su distribución.'));
 else{const row=el('div',undefined,'lic5-dist'),legend=el('ul',undefined,'lic5-legend');
  for(const s of data.distribution.slices){if(!s.count&&!['disponible','reservada','activada'].includes(s.key))continue;const li=el('li'),b=button('',()=>lic5Go('inventario',s.key),'lic5-legend-item');b.dataset.key=s.key;
   b.append(el('i'),el('span',s.label),el('strong',String(s.count)),el('small',lic5Pct(s.percent)));b.title='Ver '+s.label.toLowerCase()+' en el inventario';li.append(b);legend.append(li);}
  row.append(lic5Donut(data.distribution),legend);dist.append(row);}
 // B · Control de vigencias: estado (positivo o próximas) a la izquierda y contadores a la derecha.
 const vig=lic5Card('vig','Control de vigencias','calendar'),v=data.vigencias,cols=el('div',undefined,'lic5-vig');
 const left=el('div',undefined,'lic5-vig-state');
 if(!v.por_vencer&&!v.vencidas){const ok=el('div',undefined,'lic5-vig-ok'),mark=el('span',undefined,'lic5-vig-ok-icon');mark.append(systemIcon(lic5Icons.check));
  ok.append(mark,el('strong','Vigencias al día'),el('small','Sin vencimientos registrados en los próximos '+(v.soon_days||30)+' días.'));left.append(ok);}
 else{const next=el('ul',undefined,'lic5-next');for(const r of v.next){const li=el('li'),b=button('',()=>licenseView(r.id,null,()=>window.licenseReload()),'lic5-next-item');b.dataset.late=String(r.days_left<0);
   b.append(el('strong',r.code),el('span',r.product),el('small',(r.client||'Sin cliente')+' · '+lic5Days(r.days_left)));li.append(b);next.append(li);}left.append(next);}
 const right=el('ul',undefined,'lic5-vig-list');
 for(const[key,label,icon,go]of[['por_vencer','Próximas a vencer','calendar',()=>lic5Go('inventario','por_vencer')],['vencidas','Vencidas','calendar',()=>lic5Go('inventario','vencida')],['renovaciones_pendientes','Renovaciones pendientes','renovaciones',()=>lic5Go('renovaciones')]]){
  if(v[key]===null||v[key]===undefined)continue;const li=el('li'),b=button('',go,'lic5-vig-row'),mark=el('span',undefined,'lic5-vig-icon');b.dataset.tone=key;b.dataset.zero=String(!v[key]);
  mark.append(systemIcon(lic5Icons[icon]));b.append(mark,el('span',label),el('strong',String(v[key])));li.append(b);right.append(li);}
 cols.append(left,right);vig.append(cols);
 // C · Alertas y recomendaciones.
 const alerts=lic5Card('alerts','Alertas y recomendaciones','agotados'),items=lic5AlertGroups(data),ul=el('ul',undefined,'lic5-alerts');
 items.forEach((it,i)=>{const li=el('li',undefined,'lic5-alert');li.dataset.level=it.level;if(i>=4&&it.level!=='ok')li.hidden=true;const tile=el('span',undefined,'lic5-alert-tile');tile.append(systemIcon(lic5Icons[it.icon]||lic5Icons.info));
  const txt=el('div');txt.append(el('strong',it.title),el('small',it.detail));if(it.adi){const tag=el('span','ADI','lic5-adi-tag');tag.title='Recomendación de ADI License Intelligence';txt.querySelector('strong').prepend(tag);}
  li.append(tile,txt);if(it.run)li.append(button(it.label,it.run,'secondary lic5-alert-action'));ul.append(li);});
 alerts.append(ul);const hidden=ul.querySelectorAll('[hidden]').length;if(hidden){const more=button('Ver '+hidden+' más',()=>{ul.querySelectorAll('[hidden]').forEach(x=>x.hidden=false);more.remove();},'text-action lic5-more');alerts.append(more);}
 // D · Próximas acciones (Smart Renewal Center): recordatorios configurados al cliente y licencias en cada etapa.
 const renew=lic5Card('renew','Próximas acciones (Smart Renewal Center)','calendar'),body=el('div',undefined,'lic5-renew'),line=el('ol',undefined,'lic5-timeline'),tl=data.timeline;
 for(const st of tl.stages){const[text,tone]=lic5Steps[st.days]||['Recordatorio de renovación','second'];const li=el('li',undefined,'lic5-step');li.dataset.tone=tone;li.dataset.active=String(!!st.count);
  li.append(el('i',undefined,'lic5-step-dot'),el('strong',st.days===0?'Vencimiento':st.days+(st.days===1?' día antes':' días antes')),el('span',text));
  if(st.count){const c=el('small',st.count+(st.count===1?' licencia':' licencias'),'lic5-step-count');c.title=st.items.map(x=>x.code+' · '+x.product+' · '+lic5Days(x.days_left)).join('\n');li.append(c);}line.append(li);}
 const art=el('span',undefined,'lic5-renew-art');art.setAttribute('aria-hidden','true');art.append(systemIcon(lic5Icons.calendarCheck));body.append(line,art);renew.append(body);
 const foot=el('div',undefined,'lic5-renew-foot'),mail=el('span',tl.mail_enabled?'Recordatorios por correo: activados':'Recordatorios por correo: desactivados','lic5-renew-mail');mail.dataset.on=String(!!tl.mail_enabled);
 foot.append(mail,el('span',tl.expired.count?tl.expired.count+(tl.expired.count===1?' vencida sin renovar':' vencidas sin renovar'):'Ninguna vencida sin renovar','lic5-renew-expired'),button('Configurar',()=>lic5Go('notificaciones'),'text-action'));renew.append(foot);
 grid.append(dist,vig,alerts,renew);
 // Resumen ejecutivo de ADI (frases construidas en el servidor con los conteos reales).
 const exec=el('section',undefined,'lic5-exec'),spark=el('span',undefined,'lic5-adi-spark');spark.setAttribute('aria-hidden','true');spark.append(systemIcon(lic5Icons.adi));const ebody=el('div'),list=el('ul');
 for(const line of data.executive)list.append(el('li',line));const when=new Date(data.generated_at);
 ebody.append(el('h2','Resumen ejecutivo · ADI License Intelligence 5.0','lic5-exec-title'),list,el('small','Analizado a las '+when.toLocaleTimeString('es-EC',{hour:'2-digit',minute:'2-digit',timeZone:'America/Guayaquil'})+' con los registros actuales. Cada licencia cuenta una sola vez según su etapa.','lic5-exec-note'));
 exec.append(spark,ebody);
 const upcoming=el('section',undefined,'lic5-upcoming');licensePanel(upcoming);
 panel.append(grid,exec,upcoming);}
// Ctrl + K dentro de Licencias: enfoca el buscador de licencias (fuera del módulo, y con «/», sigue el buscador general).
window.addEventListener('keydown',event=>{if(!(event.ctrlKey||event.metaKey)||event.altKey||event.key.toLowerCase()!=='k')return;if(!location.hash.startsWith('#licenses')||document.querySelector('dialog[open]'))return;
 const input=document.querySelector('.licenses .license-finder input');if(!input||!input.offsetParent)return;event.preventDefault();event.stopPropagation();input.focus();input.select();},true);
function licensePanel(panel){panel.replaceChildren();const rows=licenseMeta.expiring||[],soon=licenseMeta.display?.soon_days||30;
 const settings=el('form',undefined,'license-threshold'),days=el('input'),save=el('button','Guardar','secondary');days.type='number';days.min='1';days.max='180';days.value=String(soon);days.setAttribute('aria-label','Días de aviso de próximo vencimiento');save.type='submit';
 const label=el('label');label.append(el('span','Aviso de próximo vencimiento (amarillo):'),days,el('span','días'));settings.append(label,save);
 settings.onsubmit=async event=>{event.preventDefault();save.disabled=true;try{await api('/api/licenses/settings',{soon_days:days.value});toast('Umbral guardado: '+days.value+' días.','success');window.licenseReload();}catch(error){toast(error.message,'error');}finally{save.disabled=false;}};
 panel.append(el('h2','Próximas renovaciones','license-section-title'),el('p','Licencias vendidas que vencen en los próximos '+soon+' días o ya vencidas sin renovar. Las perpetuas y las que aún no se activan no aparecen. Verde: vigente · amarillo: próxima a vencer · rojo: vencida · gris: sin activar.','license-hint'),settings);
 if(!rows.length){panel.append(el('p','No hay licencias por vencer en los próximos '+soon+' días.','empty-module'));return;}
 const list=el('div',undefined,'license-table');for(const row of rows){const state=row.days_left<0?'vencida':'por_vencer',item=el('article',undefined,'license-row'),head=el('div',undefined,'license-row-main');
  head.append(el('strong',row.code),el('span',row.product),licenseBadge(state));item.append(head,el('p',row.client||'Sin cliente','license-row-facts'),licenseMeter({...row,state,activated_at:'',purchased_at:''}));
  const actions=el('div',undefined,'license-row-actions');actions.append(button('Ver licencia',()=>licenseView(row.id),'text-action'),button('Renovar',()=>licenseRenewDialog({id:row.id,code:row.code,expires_at:row.expires_at}),'text-action'));item.append(actions);list.append(item);}
 panel.append(list);}
// Catálogo de licencias: tarjetas uniformes con logotipo grande, nombre en dos líneas como máximo (completo al pasar el cursor), detalles
// secundarios, cuatro indicadores reales de inventario (estados exclusivos calculados en el servidor: una licencia nunca cuenta dos veces),
// precio destacado y acciones en «Editar» + menú «⋯». Los nombres guardados no cambian; nunca se muestran credenciales.
const licenseCatalogIcons={edit:'M12 20h9 M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4z',stock:'M12 5v14 M5 12h14',adjust:'M4 21v-7 M4 10V3 M12 21v-9 M12 8V3 M20 21v-5 M20 12V3 M1 14h6 M9 8h6 M17 16h6',copy:'M8 8h12v12H8z M4 16V4h12',
 list:'M3 12h.01 M3 18h.01 M3 6h.01 M8 12h13 M8 18h13 M8 6h13',history:'M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8 M3 3v5h5 M12 7v5l4 2',off:'M18.36 6.64a9 9 0 1 1-12.73 0 M12 2v10',on:'M20 6 9 17l-5-5',
 search:'M21 21l-4.3-4.3 M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z',card:'M3 5h18v14H3z M3 10h18',clock:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 6v6l4 2',
 device:'M5 4h14a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z M2 20h20',gallery:'M3 3h7v7H3z M14 3h7v7h-7z M14 14h7v7h-7z M3 14h7v7H3z',key:'M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z M16.5 7.5h.01'};
const licenseTermText=item=>({mensual:'1 mes',anual:'1 año',bianual:'2 años',trianual:'3 años',perpetua:'Perpetua'})[item.duration]||(item.duration==='personalizada'&&item.duration_months?item.duration_months+(item.duration_months===1?' mes':' meses'):item.duration_label||'');
const licenseFold=text=>String(text||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
// Logotipo: el subido para el producto o, si no hay, el de la marca guardado en el sistema (procedencia documentada). Sin ninguno, las
// iniciales del fabricante con un color propio de esa marca (nunca el mismo icono genérico para todos). El fondo se adapta al logotipo.
function licenseMonogram(item){const words=String(item.brand||item.name||'?').trim().split(/\s+/),initials=(words.length>1?words[0][0]+words[1][0]:words[0].slice(0,2)).toUpperCase();let hue=0;for(const ch of licenseFold(item.brand||item.name))hue=(hue*31+ch.charCodeAt(0))%360;
 const mono=el('span',initials,'lcat-mono');mono.style.setProperty('--hue',hue);mono.setAttribute('aria-hidden','true');return mono;}
function licenseCatalogLogo(item){const media=el('div',undefined,'lcat-media'),file=(licenseMeta.brand_logos||{})[brandSlug(item.brand||'')];
 if(!item.image&&!file){media.dataset.tone='dark';media.append(licenseMonogram(item));return media;}
 const image=new Image();image.alt='Logotipo de '+(item.brand||item.name);image.decoding='async';image.loading='lazy';
 image.onload=()=>{try{const canvas=document.createElement('canvas'),size=24;canvas.width=canvas.height=size;const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(image,0,0,size,size);const data=ctx.getImageData(0,0,size,size).data;let sum=0,count=0;
   for(let i=0;i<data.length;i+=4){if(data[i+3]<40)continue;sum+=(.2126*data[i]+.7152*data[i+1]+.0722*data[i+2])/255;count++;}media.dataset.tone=count&&sum/count>.72?'dark':'light';}catch{media.dataset.tone='light';}};
 image.onerror=()=>{image.remove();media.dataset.tone='dark';media.prepend(licenseMonogram(item));};
 image.src=item.image?'/api/catalog/'+item.id+'/image?v='+encodeURIComponent(item.image):'/static/brands/'+file;media.dataset.tone='light';media.append(image);return media;}
function licenseCatalogActions(item){const items=[];
 if(item.managed)items.push({label:'Consultar licencias',icon:'list',run:()=>{licenseState.tab='inventario';licenseState.product=String(item.id);licenseState.state='';window.licenseReload();}},
  {label:'Agregar stock',icon:'stock',run:()=>licenseNewDialog(item)},{label:'Ajustar stock',icon:'adjust',run:()=>licenseAdjustDialog(item)});
 items.push({label:'Ver historial',icon:'history',run:()=>licenseProductHistory(item)},{label:'Duplicar producto',icon:'copy',run:()=>licenseDuplicate(item)});
 items.push({label:item.available?'Desactivar producto':'Activar producto',icon:item.available?'off':'on',kind:item.available?'danger':'',run:async()=>{
  if(await confirmClose({title:(item.available?'¿Desactivar':'¿Activar')+' «'+item.name+'»?',text:item.available?'Dejará de ofrecerse en los presupuestos y en las ventas. Sus licencias, ventas e historial se conservan.':'Volverá a ofrecerse en los presupuestos y en las ventas.',keep:'Volver',discard:item.available?'Desactivar':'Activar',danger:item.available})!=='discard')return;
  try{await api('/api/licenses/products/toggle',{item_id:String(item.id),active:!item.available});toast(item.available?'Producto desactivado.':'Producto activado.','success');window.licenseReload();}catch(error){toast(error.message,'error');}}});
 return items;}
async function licenseProductHistory(item){const dialog=smallDialog('Movimientos · '+item.name);dialog.classList.add('license-dialog');const wait=el('p','Cargando…','system-muted');dialog.append(wait);
 try{const data=await api('/api/licenses/history?product='+item.id);wait.remove();if(!data.rows.length){dialog.append(el('p','Sin movimientos registrados.','empty-module'));return;}
  const list=el('ol',undefined,'license-history');for(const e of data.rows.slice(0,150)){const li=el('li');li.append(el('span',(e.unit_code?e.unit_code+' · ':'')+(e.detail||e.event)),el('small',formatOrderDate(e.created_at)+' · '+(e.actor||'Sistema')));list.append(li);}dialog.append(list);}
 catch(error){wait.textContent=error.message;}}
// Estado de existencias de un producto, para la etiqueta discreta de la tarjeta y la tabla (no confunde disponibles con vendidas o vencidas).
const LICENSE_LOW_STOCK=2;
// Productos anteriores sin método guardado: se indica que falta elegirlo (se elige al agregar stock o al editar).
const licenseActivationText=(item,short)=>!item.activation_method?'Método por definir':short?({clave:'Clave o serial',cuenta:'Usuario y contraseña',mixta:'Activación mixta',archivo:'Archivo de licencia'})[item.activation_method]||item.activation_label:item.activation_label;
function licenseStockStatus(item){const free=item.stock?.disponible||0;
 if(!item.available)return['off','Desactivado'];if(!item.managed)return['setup','Sin configurar'];if(!free)return['out','Agotado'];
 if(free<=LICENSE_LOW_STOCK||item.pending)return['low',item.pending?'Stock bajo · '+item.pending+' por cubrir':'Stock bajo'];return['ok','Disponible'];}
const licenseStockCells=[['disponible','Disponibles'],['reservada','Reservadas'],['entregada','Vendidas'],['vencida','Vencidas']];
let licenseCatalogPrev=null;  // existencias de la vista anterior: una cifra que cambia se resalta un instante (sin redibujar a destiempo)
function licenseStockValue(item,key){const value=item.stock?.[key]||0,node=el('b',String(value)),before=licenseCatalogPrev?.[item.id]?.[key];if(before!==undefined&&before!==value)node.classList.add('lcat-changed');return node;}
function licenseStatusPill(item){const[state,label]=licenseStockStatus(item),pill=el('span',label,'lcat-status');pill.dataset.state=state;return pill;}
// ===== 1.5.292 · Catálogo Premium Compact 3.0 =====
// Tres vistas (tarjetas compactas, lista empresarial y galería) con los mismos datos reales: imagen original del producto, nombre completo,
// fabricante, duración, precio de venta, existencias (disponibles, reservadas, vendidas y vencidas) y estado. El costo sigue oculto
// salvo con el control global (solo personal autorizado; lo vuelve a comprobar el servidor). Acciones rápidas: vender, reservar, detalles y editar.
const licenseQuickIcons={sell:licenseIcons.cart,reserve:'M19 21l-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z',info:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 16v-4 M12 8h.01',edit:licenseCatalogIcons.edit};
function licenseQuick(item){const free=item.stock?.disponible||0,ready=item.managed&&item.available&&free>0;
 const why=!item.managed?'Configura el producto (agrega su primera licencia) para venderlo':!item.available?'Producto desactivado':!free?'Sin licencias disponibles: agrega stock':'';
 return [{key:'sell',label:'Vender',run:()=>licenseSaleDialog({product_id:item.id}),disabled:!ready,why},{key:'reserve',label:'Reservar',run:()=>licenseSaleDialog({product_id:item.id,mode:'later'}),disabled:!ready,why},
  {key:'info',label:'Detalles',run:()=>licenseProductView(item)},{key:'edit',label:'Editar',run:()=>licenseProductDialog(item)}];}
function licenseQuickBar(item,mode){const bar=el('div',undefined,'lpc-quick');bar.dataset.mode=mode;bar.setAttribute('role','group');bar.setAttribute('aria-label','Acciones de '+item.name);
 for(const q of licenseQuick(item)){const b=button('',q.run,'lpc-q');b.dataset.q=q.key;b.append(systemIcon(licenseQuickIcons[q.key]),el('span',q.label));b.setAttribute('aria-label',q.label+' · '+item.name+(q.disabled?' (no disponible: '+q.why+')':''));b.title=q.disabled?q.why:q.label;if(q.disabled){b.disabled=true;}bar.append(b);}
 bar.append(licenseItemsMenu('Más acciones · '+item.name,()=>licenseCatalogActions(item)));return bar;}
// Existencias: barra segmentada proporcional + las cuatro cifras (nada se pierde; una cifra que cambia se resalta un instante).
function licenseStockMeter(item,compact){const box=el('div',undefined,'lpc-stock'),bar=el('div',undefined,'lpc-stock-bar'),legend=el('dl',undefined,'lpc-stock-legend');
 const total=licenseStockCells.reduce((n,[key])=>n+(item.stock?.[key]||0),0);bar.setAttribute('aria-hidden','true');
 for(const[key,label]of licenseStockCells){const n=item.stock?.[key]||0;if(n){const seg=el('i');seg.dataset.state=key;seg.style.flexGrow=String(n);bar.append(seg);}const d=el('div');d.dataset.state=key;const dd=el('dd');dd.append(licenseStockValue(item,key));d.append(dd,el('dt',compact?({disponible:'Disp.',reservada:'Res.',entregada:'Vend.',vencida:'Venc.'})[key]:label));d.title=label+': '+n;legend.append(d);}
 if(!total)bar.dataset.empty='true';legend.setAttribute('aria-label','Existencias de '+item.name);box.append(bar,legend);return box;}
function licensePriceBlock(item){const box=el('div',undefined,'lpc-money'),price=el('strong',item.price_cents!==null&&item.price_cents!==undefined?licenseMoney(item.price_cents):'Sin precio','lpc-price');price.title='Precio de venta';
 const cost=el('small',undefined,'lpc-cost');if(licenseShowCosts){cost.append(el('span',item.purchase_cents!==null&&item.purchase_cents!==undefined?'Costo '+licenseMoney(item.purchase_cents)+licenseMargin(item.price_cents,item.purchase_cents):'Sin costo registrado'));cost.dataset.visible='true';}else cost.append(el('span','Costo '+LICENSE_MASK));
 box.append(price,cost);return box;}
function licenseSpecs(item){const ul=el('ul',undefined,'lpc-specs');for(const[icon,text]of [['clock',licenseTermText(item)],['device',item.devices?item.devices+(item.devices===1?' dispositivo':' dispositivos'):''],['key',item.managed?licenseActivationText(item,true):'']])if(text){const li=el('li');li.append(systemIcon(licenseCatalogIcons[icon]),el('span',text));ul.append(li);}return ul;}
function licenseCatalogCard(item){const card=el('article',undefined,'lpc-card');card.dataset.off=String(!item.available);card.dataset.product=String(item.id);card.dataset.state=licenseStockStatus(item)[0];
 const top=el('header',undefined,'lpc-top'),id=el('div',undefined,'lpc-id'),name=el('h3',item.name,'lpc-name');
 id.append(name,el('p',[item.brand||'Fabricante sin indicar',item.managed?item.model_label:''].filter(Boolean).join(' · '),'lpc-maker'));top.append(licenseCatalogLogo(item),id,licenseStatusPill(item));
 const mid=el('div',undefined,'lpc-mid');mid.append(licensePriceBlock(item),licenseSpecs(item));
 card.append(top,mid,licenseStockMeter(item,true),licenseQuickBar(item,'card'));return card;}
function licenseGalleryCard(item){const card=el('article',undefined,'lpg-card');card.dataset.off=String(!item.available);card.dataset.product=String(item.id);card.dataset.state=licenseStockStatus(item)[0];
 const stage=el('div',undefined,'lpg-stage');stage.append(licenseCatalogLogo(item),licenseStatusPill(item));
 const body=el('div',undefined,'lpg-body'),free=item.stock?.disponible||0;body.append(el('h3',item.name,'lpc-name'),el('p',[item.brand||'Fabricante sin indicar',licenseTermText(item)].filter(Boolean).join(' · '),'lpc-maker'));
 const row=el('div',undefined,'lpg-row');row.append(licensePriceBlock(item),el('span',free+(free===1?' disponible':' disponibles'),'lpg-free'));body.append(row,licenseStockMeter(item,true));
 card.append(stage,body,licenseQuickBar(item,'gallery'));return card;}
// Lista empresarial: tabla compacta y ordenable con todas las cifras, el estado y las acciones rápidas en una sola fila.
function licenseCatalogTable(list,s,repaint){const wrap=el('div',undefined,'lcat-table-wrap lpl-wrap'),table=el('table',undefined,'lcat-table lpl-table'),head=el('thead'),row=el('tr'),body=el('tbody');
 const cols=[['nombre','Producto'],['fabricante','Fabricante'],['duracion','Duración'],['precio','Precio'],['','Costo'],['disponibles','Disp.'],['reservadas','Res.'],['vendidas','Vend.'],['vencidas','Venc.'],['estado','Estado'],['','Acciones']];
 for(const[key,label]of cols){const th=el('th');th.scope='col';if(key){const sort=button('',()=>{if(s.sort===key)s.dir=s.dir==='asc'?'desc':'asc';else{s.sort=key;s.dir=['precio','disponibles','reservadas','vendidas','vencidas'].includes(key)?'desc':'asc';}repaint();},'lcat-sort');sort.append(el('span',label));
   if(s.sort===key){th.setAttribute('aria-sort',s.dir==='asc'?'ascending':'descending');sort.append(el('i',s.dir==='asc'?'▲':'▼'));}th.append(sort);}else th.append(el('span',label));row.append(th);}
 head.append(row);table.append(head,body);wrap.append(table);
 for(const item of list){const tr=el('tr');tr.dataset.off=String(!item.available);tr.dataset.product=String(item.id);
  const product=el('td',undefined,'lpl-product'),text=el('div');text.append(el('strong',item.name),el('small',item.model_label||''));product.append(licenseCatalogLogo(item),text);
  const cost=el('td',undefined,'lpl-cost');cost.append(licensePriceBlock(item).querySelector('.lpc-cost'));
  tr.append(product,el('td',item.brand||'—'),el('td',licenseTermText(item)||'—'),el('td',item.price_cents!==null&&item.price_cents!==undefined?licenseMoney(item.price_cents):'—','lcat-t-price'),cost);
  for(const[key]of licenseStockCells){const td=el('td',undefined,'lcat-t-num');td.dataset.state=key;td.append(licenseStockValue(item,key));tr.append(td);}
  const st=el('td');st.append(licenseStatusPill(item));const act=el('td',undefined,'lpl-actions');act.append(licenseQuickBar(item,'list'));tr.append(st,act);body.append(tr);}
 return wrap;}
// Ficha del producto (panel lateral): datos comerciales, existencias y todas sus acciones, sin salir del catálogo.
function licenseProductView(item){const dialog=smallDialog(item.name);dialog.classList.add('license-dialog','license-detail','license-drawer','lpc-drawer');dialog.setAttribute('aria-label','Ficha del producto '+item.name);
 const body=el('div',undefined,'license-detail-body');dialog.append(body);
 const head=el('header',undefined,'license-detail-head'),title=el('div');title.append(el('strong',item.name),el('small',[item.brand,item.line_label].filter(Boolean).join(' · ')));head.append(licenseCatalogLogo(item),title,licenseStatusPill(item));body.append(head);
 body.append(licensePriceBlock(item),licenseStockMeter(item,false),licenseQuickBar(item,'drawer'));
 const facts=el('dl',undefined,'license-dates');for(const[label,value]of [['Fabricante',item.brand||'—'],['Modalidad',item.model_label||'—'],['Duración',licenseTermText(item)||'—'],['Dispositivos',item.devices?String(item.devices):'—'],['Activación',item.managed?licenseActivationText(item):'Sin configurar'],['Edición',item.edition||'—'],['Proveedor',item.supplier||'—'],['Por cubrir',item.pending?String(item.pending):'0']]){const box=el('div');box.append(el('dt',label),el('dd',value));facts.append(box);}
 body.append(facts);if(item.description)body.append(el('p',item.description,'license-hint'));
 const more=el('div',undefined,'license-card-actions license-detail-actions');for(const a of licenseCatalogActions(item))more.append(button(a.label,()=>{dialog.close();a.run();},a.kind==='danger'?'text-action license-danger':'secondary'));body.append(more);}
const licenseCatalogState={q:'',maker:'',line:'',stock:'',sort:'nombre',dir:'asc',view:(()=>{try{const v=localStorage.getItem('ordenes-pro:licencias-catalogo-vista');return v==='tabla'?'lista':['compacta','lista','galeria'].includes(v)?v:'compacta';}catch{return'compacta';}})()};
function licenseProducts(panel){
 panel.replaceChildren();const s=licenseCatalogState,m=licenseMeta,products=m.products;
 const head=el('div',undefined,'lcat-top'),titles=el('div'),add=button('',()=>licenseNewDialog(null),'primary lcat-new');titles.append(el('h2','Catálogo de Licencias y Productos Digitales'),el('p','Administración de productos, credenciales, existencias y renovaciones.'));add.append(systemIcon(licenseIcons.plus),el('span','Nueva licencia'));head.append(titles,add);
 const bar=el('div',undefined,'lcat-bar'),searchBox=el('label',undefined,'lcat-search'),search=el('input');search.type='search';search.placeholder='Buscar producto, fabricante, categoría o activación';search.setAttribute('aria-label','Buscar productos de licencia');search.value=s.q;searchBox.append(systemIcon(licenseCatalogIcons.search),search);
 const select=(label,options,value)=>{const node=el('select');node.setAttribute('aria-label',label);for(const[key,text]of options)node.add(new Option(text,key));node.value=value;return node;};
 const makers=[...new Set(products.map(p=>p.brand).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'es'));
 const maker=select('Fabricante',[['','Todos los fabricantes'],...makers.map(x=>[x,x])],s.maker),line=select('Categoría',[['','Todas las categorías'],...Object.entries(m.lines)],s.line),
  stockSel=select('Disponibilidad',[['','Toda disponibilidad'],['ok','Disponibles'],['low','Stock bajo'],['out','Agotados'],['off','Desactivados']],s.stock),
  sort=select('Ordenar',[['nombre','Ordenar: Nombre'],['precio','Ordenar: Precio'],['disponibles','Ordenar: Stock']],['nombre','precio','disponibles'].includes(s.sort)?s.sort:'nombre');
 const views=el('div',undefined,'lcat-views');views.setAttribute('role','group');views.setAttribute('aria-label','Vista del catálogo');
 for(const[key,label,icon]of [['compacta','Tarjetas','card'],['lista','Lista','list'],['galeria','Galería','gallery']]){const b=button('',()=>{s.view=key;try{localStorage.setItem('ordenes-pro:licencias-catalogo-vista',key);}catch{}paint();},'lcat-view');b.dataset.view=key;b.append(systemIcon(licenseCatalogIcons[icon]),el('span',label));views.append(b);}
 bar.append(searchBox,maker,line,stockSel,sort,views);
 const meta=el('div',undefined,'lcat-meta'),count=el('p','','lcat-count'),reset=button('Quitar filtros',()=>{Object.assign(s,{q:'',maker:'',line:'',stock:''});search.value='';maker.value=line.value=stockSel.value='';paint();},'text-action lcat-reset');count.setAttribute('aria-live','polite');meta.append(count,reset);
 const body=el('div',undefined,'lcat-body-view');panel.append(head,bar,meta,body);
 if(!products.length){body.append(el('p','Todavía no hay productos de licencias. Usa «Nueva licencia» para registrar el primero, aunque la marca no exista en el catálogo.','empty-module'));return;}
 const haystack=item=>licenseFold([item.name,item.brand,item.line_label,item.model_label,item.activation_label,item.edition,item.duration_label].join(' '));
 const value={nombre:i=>i.name,fabricante:i=>i.brand||'~',duracion:i=>i.duration_months||({mensual:1,anual:12,bianual:24,trianual:36,perpetua:999})[i.duration]||0,estado:i=>licenseStockStatus(i)[1],activacion:i=>i.activation_label||'~',precio:i=>i.price_cents??-1,disponibles:i=>i.stock?.disponible||0,reservadas:i=>i.stock?.reservada||0,vendidas:i=>i.stock?.entregada||0,vencidas:i=>i.stock?.vencida||0};
 function paint(){for(const b of views.children)b.setAttribute('aria-pressed',String(b.dataset.view===s.view));
  const words=licenseFold(s.q).split(/\s+/).filter(Boolean);
  let list=products.filter(item=>(!s.maker||item.brand===s.maker)&&(!s.line||item.line===s.line)&&(!s.stock||(s.stock==='ok'?['ok','low'].includes(licenseStockStatus(item)[0]):licenseStockStatus(item)[0]===s.stock))&&words.every(w=>haystack(item).includes(w)));
  const key=value[s.sort]||value.nombre;list=[...list].sort((a,b)=>{const x=key(a),y=key(b);const r=typeof x==='number'?x-y:String(x).localeCompare(String(y),'es',{sensitivity:'base'});return (s.dir==='desc'?-r:r)||a.name.localeCompare(b.name,'es');});
  const filtered=!!(s.q||s.maker||s.line||s.stock);reset.hidden=!filtered;count.textContent=list.length===products.length?products.length+(products.length===1?' producto':' productos'):list.length+' de '+products.length+' productos';
  body.replaceChildren(!list.length?el('p','Ningún producto coincide con la búsqueda o los filtros.','empty-module'):s.view==='lista'?licenseCatalogTable(list,s,paint):el('div',undefined,s.view==='galeria'?'lpg-grid':'lpc-grid'));
  if(list.length&&s.view!=='lista')body.firstChild.append(...list.map(s.view==='galeria'?licenseGalleryCard:licenseCatalogCard));body.dataset.view=s.view;
  licenseCatalogPrev=Object.fromEntries(products.map(p=>[p.id,{...p.stock}]));}
 let timer=0;search.addEventListener('input',()=>{s.q=search.value;clearTimeout(timer);timer=setTimeout(paint,120);});
 maker.onchange=()=>{s.maker=maker.value;paint();};line.onchange=()=>{s.line=line.value;paint();};stockSel.onchange=()=>{s.stock=stockSel.value;paint();};sort.onchange=()=>{s.sort=sort.value;s.dir=sort.value==='nombre'?'asc':'desc';paint();};
 paint();}
function licenseField(form,label,name,value='',options={}){const box=el('label',undefined,'license-field'+(options.wide?' wide':''));box.append(el('span',label));const node=el(options.textarea?'textarea':options.select?'select':'input');node.name=name;
 if(options.select)for(const[key,text]of options.select)node.add(new Option(text,key));else if(!options.textarea){node.type=options.type||'text';node.autocomplete='off';node.spellcheck=false;}
 if(options.required){node.dataset.required='1';node.setAttribute('aria-required','true');} if(options.max)node.maxLength=options.max;if(options.rows)node.rows=options.rows;if(options.placeholder)node.placeholder=options.placeholder;if(options.inputmode)node.inputMode=options.inputmode;if(options.accept)node.accept=options.accept;if(options.type!=='file')node.value=value??'';
 const hint=el('small',options.help||'','license-field-error');if(options.help)hint.classList.add('license-field-help');box.append(node,hint);form.append(box);return node;}
function licenseSecret(form,label,name,optional=true){const node=licenseField(form,label+(optional?'':' *'),name,'',{max:300,type:'password'});node.autocomplete='new-password';const show=button('Mostrar',()=>{const hidden=node.type==='password';node.type=hidden?'text':'password';show.textContent=hidden?'Ocultar':'Mostrar';show.setAttribute('aria-pressed',String(hidden));},'text-action license-reveal');show.setAttribute('aria-pressed','false');node.after(show);return node;}
function licenseErrors(form,error,message){form.querySelectorAll('.license-field-error:not(.license-field-help)').forEach(node=>node.textContent='');form.querySelectorAll('[aria-invalid]').forEach(node=>node.removeAttribute('aria-invalid'));
 for(const[key,text]of Object.entries(error.fields||{})){const node=form.querySelector('[name="'+key+'"]');if(node&&node.setAttribute){node.setAttribute('aria-invalid','true');const hint=node.closest('label')?.querySelector('.license-field-error');if(hint){hint.classList.remove('license-field-help');hint.textContent=text;}}}
 noticeValidation.report(form,error.fields,{anchor:message});
 message.textContent=error.message;form.querySelector('[aria-invalid=true]')?.focus();}
// Ventana de formulario: encabezado fijo (título y cierre), cuerpo con desplazamiento vertical y pie fijo con las acciones.
function licenseFormDialog(title,build,submit,label='Guardar'){const dialog=smallDialog(title);dialog.classList.add('license-dialog','license-dialog-form');
 const form=el('form',undefined,'license-form'),body=el('div',undefined,'license-form-body'),grid=el('div',undefined,'license-form-grid'),message=el('p','','form-message license-form-message'),save=el('button',label,'primary'),cancel=button('Cancelar',()=>requestModalClose(dialog),'secondary'),foot=el('div',undefined,'license-dialog-actions');
 message.setAttribute('role','alert');save.type='submit';form.noValidate=true;foot.append(message,cancel,save);body.append(grid);form.append(body,foot);dialog.append(form);
 // Un «Guardar» deshabilitado por datos incompletos no impide cerrar (solo un envío en curso lo impide). Si hay cambios, se pregunta antes.
 form.dataset.closeWhenInvalid='true';const markDirty=()=>{dialog.dataset.dirty='true';};form.addEventListener('input',markDirty);form.addEventListener('change',markDirty);
 dialog.beforeClose=async()=>{if(form.getAttribute('aria-busy')==='true')return false;if(dialog.dataset.dirty==='true'&&await confirmClose({title:'¿Deseas salir sin guardar los cambios?',text:'Los datos ingresados se descartarán. No se guardará ni se entregará ninguna licencia.',keep:'Continuar editando',discard:'Salir sin guardar'})!=='discard')return false;delete dialog.dataset.baseline;return true;};
 build(grid,dialog,{body,foot,save,message,markDirty});
 (grid.querySelector('input:not([type=hidden]):not([type=checkbox]):not([type=file]),select,textarea')||save).focus({preventScroll:true});
 // Validación inmediata: al salir de un campo obligatorio vacío se indica debajo del propio campo.
 grid.addEventListener('focusout',event=>{const node=event.target;if(!node.matches?.('[data-required]'))return;const hint=node.closest('label')?.querySelector('.license-field-error');if(!hint)return;const empty=!String(node.value||'').trim();node.toggleAttribute('aria-invalid',empty);if(empty){hint.classList.remove('license-field-help');hint.textContent='Este dato es obligatorio.';}else if(hint.textContent==='Este dato es obligatorio.')hint.textContent='';});
 grid.addEventListener('input',event=>{const node=event.target;if(node.getAttribute?.('aria-invalid')){node.removeAttribute('aria-invalid');const hint=node.closest('label')?.querySelector('.license-field-error:not(.license-field-help)');if(hint)hint.textContent='';}});
 form.onsubmit=async event=>{event.preventDefault();if(save.disabled)return;message.textContent='';
  const missing=[...grid.querySelectorAll('[data-required]')].filter(node=>!node.closest('[hidden]')&&!String(node.value||'').trim());
  for(const node of missing){node.setAttribute('aria-invalid','true');const hint=node.closest('label')?.querySelector('.license-field-error');if(hint){hint.classList.remove('license-field-help');hint.textContent='Este dato es obligatorio.';}}
  if(missing.length){
   function showRequired() {
    const entries = [...grid.querySelectorAll('[data-required]')].filter(field => !field.closest('[hidden]') &&
     !field.disabled && !String(field.value || '').trim()).map(field => ({field, text:'Este dato es obligatorio.'}));
    noticeValidation.show(form, entries, {anchor:message, refresh:showRequired});
   }
   showRequired();missing[0].scrollIntoView({block:'center'});missing[0].focus({preventScroll:true});return;}
  // Un solo envío a la vez: el botón queda bloqueado y la ventana no se cierra mientras el servidor responde.
  save.disabled=true;form.setAttribute('aria-busy','true');const text=save.textContent;save.textContent='Guardando…';try{await submit(form,dialog);}catch(error){if(!error.cancelled)licenseErrors(form,error,message);}finally{form.removeAttribute('aria-busy');save.textContent=text;save.disabled=false;dialog.paint&&dialog.paint();}};
 dialog.form=form;return dialog;}
const licenseFile=(file,limit,types)=>new Promise((resolve,reject)=>{if(!file){resolve('');return;}if(types&&!types.includes(file.type)){reject(new Error('Formato de archivo no admitido.'));return;}if(file.size>limit){reject(new Error('El archivo supera el tamaño máximo.'));return;}
 const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]||'');reader.onerror=()=>reject(new Error('No se pudo leer el archivo.'));reader.readAsDataURL(file);});
function licenseSection(form,letter,title,note){const box=el('fieldset',undefined,'license-group wide');box.id='license-section-'+letter;const legend=el('legend');legend.append(el('b',letter),el('span',title));box.append(legend);if(note)box.append(el('p',note,'license-hint wide'));form.append(box);return box;}
function licenseProductFields(form,item={}){const m=licenseMeta;
 const a=licenseSection(form,'A','Información del producto');
 licenseField(a,'Nombre de la licencia *','name',item.name||'',{max:120,wide:true,required:true,placeholder:'Por ejemplo, ESET NOD32 Antivirus'});licenseField(a,'Fabricante o marca','brand',item.brand||'',{max:60});
 licenseField(a,'Categoría *','line',item.line||'antivirus',{select:Object.entries(m.lines)});licenseField(a,'Versión o edición','edition',item.edition||'',{max:120});
 const logo=licenseField(a,item.image?'Reemplazar logotipo':'Logotipo del producto','logo','',{type:'file',accept:'image/png,image/jpeg,image/webp,image/svg+xml,.svg',help:'PNG, JPG, WebP o SVG. Usa el logotipo oficial del fabricante. Un SVG se convierte en imagen al guardar y las imágenes grandes se reducen (máximo 300 KB).'});
 const preview=el('div',undefined,'license-logo-preview');logo.closest('label').append(preview);if(item.image)preview.append(catalogLogo(item,{},'catalog-logo license-logo-large'));else preview.append(el('span','Sin logotipo','license-hint'));
 logo.addEventListener('change',()=>{const chosen=logo.files[0];if(!chosen)return;const image=new Image();image.className='license-logo-large';image.alt='Vista previa del logotipo';image.src=URL.createObjectURL(chosen);image.onload=()=>URL.revokeObjectURL(image.src);preview.replaceChildren(image);});
 const b=licenseSection(form,'B','Configuración de la licencia');
 licenseField(b,'Tipo de licencia *','model',item.model||'suscripcion',{select:Object.entries(m.models)});
 const duration=licenseField(b,'Duración *','duration',item.duration||'anual',{select:Object.entries(m.durations)}),months=licenseField(b,'Meses de la duración personalizada *','duration_months',item.duration_months||'',{inputmode:'numeric',max:3});
 const validity=licenseField(b,'Inicio de la vigencia *','validity_mode',item.validity_mode||'activacion',{select:Object.entries(m.validity),help:'Desde la activación real, desde la compra o hasta una fecha fija del proveedor.'});
 licenseField(b,'Dispositivos permitidos','devices',item.devices||'',{inputmode:'numeric',max:4,placeholder:'1'});licenseField(b,'Clientes por clave (clave compartida)','shared_seats',String(item.shared_seats||0),{inputmode:'numeric',max:3,help:'0 = cada cliente recibe su propia clave.'});
 const c=licenseSection(form,'C','Información comercial');
 licenseField(c,'Precio de venta (USD) *','price',item.price_cents!==undefined&&item.price_cents!==null?(item.price_cents/100).toFixed(2):'',{inputmode:'decimal',placeholder:'0,00',required:true});
 const costField=licenseField(c,'Costo de adquisición (USD)','purchase_price',item.purchase_cents!==undefined&&item.purchase_cents!==null?(item.purchase_cents/100).toFixed(2):'',{inputmode:'decimal',placeholder:'0,00'});
 if(item.id&&!licenseShowCosts){costField.value='';costField.placeholder=LICENSE_MASK+' (oculto: se conserva el guardado)';costField.disabled=true;costField.removeAttribute('name');costField.title='Pulsa «Mostrar costo» para verlo o cambiarlo.';}
 licenseField(c,'Proveedor','supplier',item.supplier||'',{max:120});licenseField(c,'Descripción','description',item.description||'',{textarea:true,rows:2,max:500,wide:true});
 const paint=()=>{months.closest('label').hidden=duration.value!=='personalizada';months.toggleAttribute('data-required',duration.value==='personalizada');if(duration.value==='perpetua')validity.value='activacion';validity.disabled=duration.value==='perpetua';form.dispatchEvent(new CustomEvent('license:validity',{bubbles:true}));};
 duration.addEventListener('change',paint);validity.addEventListener('change',paint);paint();return c;}
// Método de activación: cuatro tarjetas pequeñas (radio). Cada producto guarda el suyo y solo se piden los campos de ese método.
const licenseMethodIcons={clave:'M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z M16.5 7.5h.01',
 cuenta:'M18 20a6 6 0 0 0-12 0 M12 14a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',mixta:'M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12 M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17',
 archivo:'M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z M14 2v4a2 2 0 0 0 2 2h4 M10 15.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3z M11.1 13.9l3.4-3.4 M13.5 11.5l1 1'};
const licenseMethodHelp={clave:'Un código por licencia',cuenta:'Usuario o correo y contraseña',mixta:'Clave, usuario y contraseña',archivo:'Archivo del fabricante'};
const licenseFieldLabels={key:'Clave de producto o serial',username:'Usuario o correo electrónico',password:'Contraseña de activación',license_code:'Identificador del fabricante',file:'Archivo de licencia'};
function licenseMethodPicker(parent,value,onPick){const box=el('div',undefined,'license-methods wide'),cards={};box.setAttribute('role','radiogroup');box.setAttribute('aria-label','Método de activación');box.dataset.value=value||'';
 for(const[key,label]of Object.entries(licenseMeta.activation)){const card=el('label',undefined,'license-method'),input=el('input'),icon=el('span',undefined,'license-method-icon'),text=el('span',undefined,'license-method-text');
  input.type='radio';input.name='activation_method';input.value=key;input.checked=value===key;icon.append(systemIcon(licenseMethodIcons[key]));text.append(el('strong',label),el('small',licenseMethodHelp[key]));card.dataset.method=key;card.append(input,icon,text);box.append(card);cards[key]=input;
  input.addEventListener('change',async()=>{const before=box.dataset.value;if(!input.checked||before===key)return;const ok=onPick?await onPick(key,before):true;if(ok===false){if(cards[before])cards[before].checked=true;else input.checked=false;return;}box.dataset.value=key;box.dispatchEvent(new CustomEvent('license:method',{bubbles:true,detail:key}));});}
 parent.append(el('p','Método de activación *','license-methods-title wide'),box);return{box,get value(){return box.dataset.value;}};}
const licenseSha=async file=>{try{if(!file||!crypto?.subtle)return '';const digest=await crypto.subtle.digest('SHA-256',await file.arrayBuffer());return [...new Uint8Array(digest)].map(b=>b.toString(16).padStart(2,'0')).join('');}catch{return '';}};
// Aviso de duplicado bajo el campo: gris (comprobando), verde (sin coincidencias), ámbar (revisar) o rojo (no permitido). Nunca muestra credenciales.
function licenseDupPaint(node,info,pending){node.replaceChildren();if(!info&&!pending){node.hidden=true;delete node.dataset.level;return;}node.hidden=false;node.dataset.level=pending?'pending':info.level;
 const text=pending?'Comprobando coincidencias…':info.level==='green'?(info.message==='Sin coincidencias.'?'Sin coincidencias detectadas.':info.message):info.message;node.append(el('span',text,'license-dup-text'));
 if(!pending&&info.level!=='green'){for(const match of info.matches||[]){const row=el('div',undefined,'license-dup-match');row.append(el('span',[match.code,match.product,match.state_label,'registrada el '+licenseDay(String(match.created_at||'').slice(0,10))].filter(Boolean).join(' · ')),button('Ver registro',()=>licenseView(match.unit_id),'text-action'));node.append(row);}}}
function licenseUnitFields(form,product,commercial){
 // C (compra de este lote) y D (credenciales). Con «Varias», una fila por licencia; nunca se sobrescriben las existentes.
 if(!commercial)commercial=licenseSection(form,'C','Información comercial de esta compra');
 licenseField(commercial,'Fecha de adquisición','purchased_at','',{type:'date'});licenseField(commercial,'Número de factura de compra','invoice','',{max:80});
 if(product)licenseField(commercial,'Proveedor','supplier',product.supplier||'',{max:120});
 licenseField(commercial,'Costo de esta compra por unidad (USD)','unit_cost','',{inputmode:'decimal',placeholder:product&&product.purchase_cents!=null?(product.purchase_cents/100).toFixed(2):'Igual al costo del producto'});
 licenseField(commercial,'Comprobante de compra','receipt','',{type:'file',accept:'application/pdf,image/png,image/jpeg,image/webp',help:'PDF o imagen, hasta 1,5 MB. Privado.'});
 licenseField(commercial,'Observaciones','notes','',{max:500,wide:true});
 const m=licenseMeta,d=licenseSection(form,'D','Inventario y credenciales','Las claves, usuarios, contraseñas y archivos se guardan cifrados y nunca aparecen en listados ni correos.');d.dataset.unit='true';
 const method=licenseMethodPicker(d,product?product.activation_method||'':'clave',pickMethod);
 if(product&&!product.activation_method)d.append(el('p','Este producto se registró antes de elegir el método. Elígelo y quedará guardado para las próximas licencias; las ya registradas conservan sus datos.','license-hint wide'));
 const mode=el('div',undefined,'license-mode wide'),single=el('div',undefined,'license-subgrid wide'),multi=el('div',undefined,'license-rows wide'),count=el('p','','license-count-live wide'),adi=el('div',undefined,'license-adi-note wide');count.setAttribute('aria-live','polite');adi.hidden=true;adi.setAttribute('role','status');
 const one=button('Una licencia',()=>setMode(false),'secondary'),many=button('Varias licencias',()=>setMode(true),'secondary');mode.setAttribute('role','group');mode.setAttribute('aria-label','Cantidad de licencias');mode.append(one,many);d.append(mode,single,multi,count,adi);
 // Una licencia: los cinco campos posibles; el método decide cuáles se ven, cuáles son obligatorios y cuáles se envían.
 const types=m.file_types.map(x=>'.'+x).join(',');let singleSha='';
 const singles={key:licenseSecret(single,licenseFieldLabels.key,'key'),username:licenseField(single,licenseFieldLabels.username,'username','',{max:300}),password:licenseSecret(single,licenseFieldLabels.password,'password'),
  license_code:licenseField(single,licenseFieldLabels.license_code,'license_code','',{max:300,help:'Opcional: número de pedido, ID o código que entrega el fabricante.'}),
  file:licenseField(single,licenseFieldLabels.file,'file','',{type:'file',accept:types,help:m.file_types.map(x=>'.'+x).join(', ')+' · hasta '+Math.round(m.file_limit/1024)+' KB. Se guarda cifrado.'})};
 const dups={};for(const[key,node]of Object.entries(singles)){const box=el('div',undefined,'license-dup');box.hidden=true;box.setAttribute('aria-live','polite');node.closest('label').append(box);dups[key]=box;}
 singles.file.addEventListener('change',async()=>{singleSha=await licenseSha(singles.file.files[0]);scheduleCheck();});
 // Varias licencias: filas compactas con copiar y quitar; «Pegar lista» convierte líneas («clave», «usuario;contraseña»…) en filas.
 let rows=[{}];const rowsHead=el('div',undefined,'license-rows-head'),rowsList=el('div',undefined,'license-rows-list'),rowsTools=el('div',undefined,'license-rows-tools');
 const addRow=button('',()=>{rows.push({});paintRows();focusRow(rows.length-1);scheduleCheck();},'secondary');addRow.append(systemIcon(licenseIcons.plus),el('span','Agregar fila'));
 const pasteRows=button('Pegar lista',()=>licensePasteRows(fields=>{const added=fields.map(parts=>{const r={};if(parts.length===1){if(method.value==='cuenta')r.username=parts[0];else r.key=parts[0];}else if(parts.length===2){if(parts[0].includes('@')||method.value==='cuenta'){r.username=parts[0];r.password=parts[1];}else{r.key=parts[0];r.license_code=parts[1];}}else{r.key=parts[0];r.username=parts[1];r.password=parts[2];if(parts[3])r.license_code=parts[3];}return r;});rows=rows.filter(r=>Object.keys(r).some(k=>r[k]))
  .concat(added);if(!rows.length)rows=[{}];paintRows();scheduleCheck();}),'text-action');rowsTools.append(addRow,pasteRows);multi.append(rowsHead,rowsList,rowsTools);
 const columns=()=>[...(m.activation_fields[method.value]||['key','license_code'])].sort((a,b)=>['key','username','password','license_code'].indexOf(a)-['key','username','password','license_code'].indexOf(b)).concat(method.value==='archivo'?['file']:[]);
 const required=()=>[...(m.activation_required[method.value]||[]),...(method.value==='archivo'?['file']:[])];
 function focusRow(index){rowsList.children[index]?.querySelector('input')?.focus();}
 function paintRows(){const cols=columns(),need=required();rowsHead.replaceChildren(el('span','#'),...cols.map(k=>el('span',licenseFieldLabels[k]+(need.includes(k)?' *':''))),el('span','Acciones','license-sr'));rowsHead.style.setProperty('--cols',cols.length);rowsList.style.setProperty('--cols',cols.length);rowsList.replaceChildren();
  rows.forEach((row,index)=>{const n=index+1,line=el('div',undefined,'license-row'),msg=el('p','','license-row-msg');line.dataset.row=String(n);line.style.setProperty('--cols',cols.length);line.append(el('span',String(n),'license-row-n'));
   for(const key of cols){if(key==='file'){const box=el('label',undefined,'license-row-file'),input=el('input');input.type='file';input.accept=types;input.name='row-'+n+'-file';input.setAttribute('aria-label','Archivo de licencia de la fila '+n);box.append(input,el('span',row.file?row.file.name:'Elegir archivo'));input.addEventListener('change',async()=>{row.file=input.files[0]||null;row.sha=await licenseSha(row.file);box.lastChild.textContent=row.file?row.file.name:'Elegir archivo';scheduleCheck();});line.append(box);continue;}
    const input=el('input');input.name='row-'+n+'-'+key;input.dataset.field=key;input.type=key==='password'?'password':'text';input.autocomplete=key==='password'?'new-password':'off';input.spellcheck=false;input.maxLength=300;input.value=row[key]||'';input.placeholder=licenseFieldLabels[key];input.setAttribute('aria-label',licenseFieldLabels[key]+' de la fila '+n);
    input.addEventListener('input',()=>{row[key]=input.value;input.removeAttribute('aria-invalid');scheduleCheck();});line.append(input);}
   const acts=el('span',undefined,'license-row-actions'),copy=button('',()=>{rows.splice(index+1,0,{...row,file:null,sha:''});paintRows();focusRow(index+1);scheduleCheck();},'license-icon-btn'),drop=button('',()=>{rows.splice(index,1);if(!rows.length)rows=[{}];paintRows();scheduleCheck();},'license-icon-btn');
   copy.append(systemIcon('M8 8h12v12H8z M4 16V4h12'));copy.title='Copiar fila';copy.setAttribute('aria-label','Copiar la fila '+n);drop.append(systemIcon('M18 6 6 18 M6 6l12 12'));drop.title='Quitar fila';drop.setAttribute('aria-label','Quitar la fila '+n);acts.append(copy,drop);line.append(acts,msg);rowsList.append(line);});paintCount();if(lastReport)paintDups(lastReport);}
 function filled(){return rows.filter(r=>['key','username','password','license_code'].some(k=>String(r[k]||'').trim())||r.file);}
 function paintCount(){const adding=multi.hidden?1:filled().length,available=product?(product.stock?.disponible||0):0;count.textContent=(adding===1?'1 registro nuevo':adding+' registros nuevos')+' · disponibles después de guardar: '+(available+adding);}
 function setMode(on){single.hidden=on;multi.hidden=!on;one.setAttribute('aria-pressed',String(!on));many.setAttribute('aria-pressed',String(on));d.dataset.many=String(on);applyMethod();scheduleCheck();}
 function applyMethod(){const key=method.value,show=columns(),need=required();for(const[name,node]of Object.entries(singles)){const label=node.closest('label'),on=!!key&&show.includes(name),was=!label.hidden;label.hidden=!on;node.toggleAttribute('data-required',on&&need.includes(name)&&!single.hidden);
   label.firstChild.textContent=licenseFieldLabels[name]+(on&&need.includes(name)?' *':'');if(on&&!was){label.classList.remove('license-field-in');void label.offsetWidth;label.classList.add('license-field-in');}}
  d.dataset.method=key||'';paintRows();}
 // Cambiar de método no borra lo escrito: si quedan datos en campos que el nuevo método no usa, se pregunta (no se guardarán).
 async function pickMethod(next,before){const nextCols=(m.activation_fields[next]||[]).concat(next==='archivo'?['file']:[]);
  const lost=[...new Set((multi.hidden?Object.entries(singles).filter(([k,node])=>!nextCols.includes(k)&&(k==='file'?node.files.length:String(node.value).trim())).map(([k])=>k):rows.flatMap(r=>Object.keys(r).filter(k=>k in licenseFieldLabels&&!nextCols.includes(k)&&r[k]))))];
  if(lost.length&&before&&await confirmClose({title:'¿Cambiar el método de activación?',text:'Con «'+m.activation[next]+'» no se usan: '+lost.map(k=>licenseFieldLabels[k].toLowerCase()).join(', ')+'. Lo escrito se conserva en el formulario por si vuelves al método anterior, pero no se guardará.',keep:'Mantener método',discard:'Cambiar método'})!=='discard')return false;
  setTimeout(()=>{applyMethod();scheduleCheck();});return true;}
 const extra=el('div',undefined,'license-subgrid wide');d.append(extra);
 licenseField(extra,'Enlace oficial de descarga o activación','download_url','',{max:300,placeholder:'https://',wide:true});licenseField(extra,'Instrucciones de instalación','instructions','',{textarea:true,rows:3,max:2000,wide:true});
 const fixed=licenseField(extra,'Fecha de vencimiento del proveedor *','expires_at','',{type:'date',help:'Solo para productos con fecha fija.'});
 // ADI Duplicate Protection Pro: comprobación en el servidor mientras se escribe y otra vez al guardar.
 const override=el('div',undefined,'license-dup-override wide'),consent=el('label',undefined,'license-dup-consent'),consentBox=el('input');consentBox.type='checkbox';consent.append(consentBox,el('span','Registrar de todas formas: la coincidencia es legítima'));
 const reason=licenseField(override,'Justificación *','duplicate_reason','',{textarea:true,rows:2,max:300,wide:true,help:'Mínimo '+m.duplicate_reason_min+' caracteres. Queda en el historial con tu usuario, la fecha y la hora.'});reason.closest('label').hidden=true;override.prepend(consent);override.hidden=true;d.append(override);
 consentBox.addEventListener('change',()=>{reason.closest('label').hidden=!consentBox.checked;reason.toggleAttribute('data-required',consentBox.checked);if(consentBox.checked)reason.focus();});
 let timer=0,seq=0,lastReport=null;
 const filterEntry=row=>{const out={};for(const k of (m.activation_fields[method.value]||['key','username','password','license_code']))out[k]=String(row[k]||'').trim();if(method.value==='archivo'&&row.sha)out.file_sha256=row.sha;return out;};
 const entries=()=>multi.hidden?[filterEntry({key:singles.key.value,username:singles.username.value,password:singles.password.value,license_code:singles.license_code.value,sha:singleSha})]:rows.map(filterEntry);
 function scheduleCheck(){paintCount();clearTimeout(timer);const list=entries();if(!list.some(e=>Object.values(e).some(Boolean))){lastReport=null;paintDups(null);return;}paintDups(null,true);timer=setTimeout(runCheck,450);}
 async function runCheck(){clearTimeout(timer);const list=entries();if(!list.some(e=>Object.values(e).some(Boolean))){lastReport=null;paintDups(null);return null;}const mine=++seq;
  try{const report=await api('/api/licenses/check',{product_id:product?String(product.id):'',shared_seats:String(form.closest('form')?.elements.shared_seats?.value||'0'),rows:list});if(mine!==seq)return lastReport;lastReport=report;paintDups(report);return report;}catch(error){if(mine===seq){paintDups(null);adi.hidden=false;adi.dataset.level='pending';adi.replaceChildren(el('span','No se pudo comprobar duplicados ahora ('+error.message+'). Se comprobará al guardar.'));}return null;}}
 function paintDups(report,pending){
  if(multi.hidden){const entry=report?.entries?.[0],values=entries()[0]||{};for(const key of Object.keys(singles)){const field=key==='file'?'file_sha256':key,has=key==='file'?!!singleSha:!!values[key];const info=entry?.fields?.[key==='file'?'file':key];
    const target=key==='password'?entry?.fields?.account:info;licenseDupPaint(dups[key],has&&target?target:null,pending&&has&&key!=='password');}}
  else{for(const line of rowsList.children){const n=+line.dataset.row,entry=report?.entries?.find(e=>e.row===n),msg=line.querySelector('.license-row-msg');line.dataset.level=pending?'pending':entry?entry.level:'';msg.replaceChildren();
    if(entry&&entry.level!=='green')for(const info of Object.values(entry.fields).filter(i=>i.level!=='green')){const p=el('span',info.label+': '+info.message+(info.matches?.length?' ('+info.matches.map(x=>x.code+' · '+x.state_label).join(', ')+')':''));p.dataset.level=info.level;msg.append(p);for(const match of info.matches||[])msg.append(button('Ver '+match.code,()=>licenseView(match.unit_id),'text-action'));}}}
  const level=report?.level||'';d.dataset.dup=level;adi.hidden=!(level==='amber'||level==='red');override.hidden=level!=='amber';if(level!=='amber'){consentBox.checked=false;reason.closest('label').hidden=true;reason.removeAttribute('data-required');}
  if(!adi.hidden){adi.dataset.level=level;adi.replaceChildren();const mark=el('span',undefined,'license-adi-mark');mark.append(el('b','ADI'));const copy=el('div');copy.append(el('strong','Atención: encontré una licencia que podría estar duplicada.'),el('span',level==='red'?'Hay un duplicado que no se puede registrar: corrige el dato o cancela el registro.':'Revisa el registro antes de continuar. Si la coincidencia es legítima, justifícala.'));
   const acts=el('div',undefined,'license-adi-actions');acts.append(button('Corregir información',()=>{(form.querySelector('.license-dup[data-level=red],.license-dup[data-level=amber]')?.closest('label')?.querySelector('input')||rowsList.querySelector('.license-row[data-level=red] input,.license-row[data-level=amber] input'))?.focus();},'text-action'),button('Cancelar registro',()=>requestModalClose(form.closest('dialog')),'text-action'));
   adi.append(mark,copy,acts);}}
 for(const node of [singles.key,singles.username,singles.password,singles.license_code])node.addEventListener('input',scheduleCheck);
 const sync=()=>{const validity=form.closest('form')?.querySelector('[name=validity_mode]')?.value||product?.validity_mode,duration=form.closest('form')?.querySelector('[name=duration]')?.value||product?.duration;const isFixed=validity==='fija'&&duration!=='perpetua';fixed.closest('label').hidden=!isFixed;fixed.toggleAttribute('data-required',isFixed);};
 form.addEventListener('license:validity',sync);setMode(false);setTimeout(sync);
 // Antes de enviar: método elegido, campos del método (filas validadas una a una), archivos leídos y comprobación final de duplicados.
 d.licenseUnit={async prepare(body){const key=method.value,need=required(),cols=columns();
   if(!key)throw Object.assign(new Error('Elige el método de activación.'),{fields:{activation_method:'Método obligatorio.'}});body.activation_method=key;
   for(const name of Object.keys(body))if(/^row-\d+-/.test(name)||['key','username','password','license_code','file','file_name'].includes(name))delete body[name];delete body.lines;
   if(multi.hidden){for(const name of cols){if(name==='file'){const chosen=singles.file.files[0];if(chosen){if(chosen.size>m.file_limit)throw Object.assign(new Error('El archivo de licencia supera el tamaño máximo.'),{fields:{file:'Archivo demasiado grande.'}});body.file=await licenseFile(chosen,m.file_limit);body.file_name=chosen.name;}continue;}const value=singles[name].value;if(String(value).trim())body[name]=value;}
    const missing=need.filter(name=>name==='file'?!body.file:!String(body[name]||'').trim());if(missing.length)throw Object.assign(new Error('Falta '+licenseFieldLabels[missing[0]].toLowerCase()+'.'),{fields:Object.fromEntries(missing.map(n=>[n,'Dato obligatorio.']))});}
   else{const list=filled();if(!list.length)throw Object.assign(new Error('Agrega al menos una licencia.'),{fields:{}});const errors={};
    rows.forEach((row,index)=>{if(!list.includes(row))return;for(const name of need)if(name==='file'?!row.file:!String(row[name]||'').trim())errors['row-'+(index+1)+'-'+name]='Dato obligatorio.';});
    if(Object.keys(errors).length){const first=Object.keys(errors)[0].split('-');throw Object.assign(new Error('Fila '+first[1]+': falta '+licenseFieldLabels[first.slice(2).join('-')].toLowerCase()+'.'),{fields:errors});}
    body.rows=[];for(const row of list){const item={};for(const name of cols){if(name==='file'){if(row.file.size>m.file_limit)throw new Error('Fila '+(rows.indexOf(row)+1)+': el archivo supera el tamaño máximo.');item.file=await licenseFile(row.file,m.file_limit);item.file_name=row.file.name;}else if(String(row[name]||'').trim())item[name]=row[name];}body.rows.push(item);}}
   const report=await runCheck()||lastReport;
   if(report?.level==='red')throw Object.assign(new Error('Hay un duplicado que no se puede registrar. Corrige el dato o cancela el registro.'),{fields:{}});
   if(report?.level==='amber'){const text=String(reason.value||'').trim();if(!consentBox.checked||text.length<m.duplicate_reason_min){override.hidden=false;if(!consentBox.checked){consentBox.focus();throw Object.assign(new Error('Posible licencia duplicada: revísala o marca «Registrar de todas formas» y justifícalo.'),{fields:{}});}throw Object.assign(new Error('Escribe la justificación (mínimo '+m.duplicate_reason_min+' caracteres).'),{fields:{duplicate_reason:'Justificación obligatoria.'}});}
    const flagged=report.entries.flatMap(e=>Object.values(e.fields).filter(i=>i.level==='amber').map(i=>(report.entries.length>1?'Fila '+e.row+' · ':'')+i.label+(i.matches.length?' con '+i.matches.map(x=>x.code).join(', '):' en esta lista')));
    if(await confirmClose({title:'¿Registrar con coincidencias?',text:'Coinciden: '+flagged.slice(0,4).join('; ')+(flagged.length>4?'…':'')+'. Quedará registrado con tu usuario, la fecha, la hora y el motivo.',keep:'Revisar',discard:'Registrar de todas formas'})!=='discard')throw Object.assign(new Error(''),{cancelled:true});
    body.duplicate_reason=text;}
   else delete body.duplicate_reason;},
  showServer(error){if(error.duplicates){lastReport=error.duplicates;paintDups(error.duplicates);}if(error.reason_required){override.hidden=false;}}};
 return d;}
// «Pegar lista»: convierte líneas en filas (una licencia por línea; campos separados por «;»). No registra nada hasta guardar.
function licensePasteRows(done){const dialog=smallDialog('Pegar lista de licencias');dialog.classList.add('license-dialog');const area=el('textarea');area.rows=8;area.spellcheck=false;area.setAttribute('aria-label','Licencias, una por línea');area.placeholder='CLAVE-0001\ncuenta@ejemplo.com;contraseña\nCLAVE-0002;cuenta@ejemplo.com;contraseña';
 const add=button('Convertir en filas',()=>{const lines=area.value.split('\n').map(x=>x.trim()).filter(Boolean).slice(0,licenseMeta.max_bulk).map(line=>line.split(';').map(x=>x.trim()));dialog.close();done(lines);},'primary');
 dialog.append(el('p','Una licencia por línea: «clave», «usuario;contraseña», «clave;código» o «clave;usuario;contraseña». Podrás revisar y corregir cada fila antes de guardar.','license-hint'),area,add);area.focus();}
// Logotipo: PNG, JPG o WebP pequeños se envían tal cual. Un SVG (nunca se guarda como SVG: podría contener código) o una imagen grande se
// dibujan en el navegador y se envían como PNG (o WebP si el PNG sigue siendo grande), con el lado mayor en 512 px y sin deformar.
async function licenseLogoData(file){const raster=['image/png','image/jpeg','image/webp'].includes(file.type),svg=file.type==='image/svg+xml'||/\.svg$/i.test(file.name);
 if(!raster&&!svg)throw Object.assign(new Error('Usa un logotipo PNG, JPG, WebP o SVG.'),{fields:{logo:'Formato no admitido.'}});
 if(raster&&file.size<=300000)return licenseFile(file,300000,['image/png','image/jpeg','image/webp']);
 if(file.size>3000000)throw Object.assign(new Error('El logotipo supera los 3 MB.'),{fields:{logo:'Archivo demasiado grande.'}});
 const url=URL.createObjectURL(file);try{const image=await new Promise((resolve,reject)=>{const node=new Image();node.onload=()=>resolve(node);node.onerror=()=>reject(new Error('No se pudo leer el logotipo.'));node.src=url;});
  const width=image.naturalWidth||512,height=image.naturalHeight||512,scale=Math.min(1,512/Math.max(width,height)),canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(width*scale));canvas.height=Math.max(1,Math.round(height*scale));canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
  for(const[type,quality]of [['image/png'],['image/webp',.92],['image/webp',.8]]){const blob=await new Promise(resolve=>canvas.toBlob(resolve,type,quality));if(blob&&blob.size<=300000&&blob.type===type)return licenseFile(blob,300000);}
  throw Object.assign(new Error('El logotipo sigue superando 300 KB. Usa una imagen más sencilla.'),{fields:{logo:'Archivo demasiado grande.'}});}
 catch(error){if(error.fields)throw error;throw Object.assign(new Error('No se pudo procesar el logotipo.'),{fields:{logo:'Imagen no válida.'}});}finally{URL.revokeObjectURL(url);}}
async function licenseCollect(form){const body={};for(const node of form.elements){if(!node.name||node.type==='file'||(node.type==='radio'&&!node.checked))continue;body[node.name]=node.type==='checkbox'?node.checked:node.value;}
 const logo=form.elements.logo?.files?.[0],receipt=form.elements.receipt?.files?.[0];
 if(logo)body.logo=await licenseLogoData(logo);
 if(receipt){if(receipt.size>1500000)throw Object.assign(new Error('El comprobante supera 1,5 MB.'),{fields:{receipt:'Archivo demasiado grande.'}});body.receipt=await licenseFile(receipt,1500000,['application/pdf','image/png','image/jpeg','image/webp']);body.receipt_name=receipt.name;}return body;}
function licenseNewDialog(product){
 // Sin producto: «Registrar nueva licencia» crea el producto (aunque la marca no exista) y su primera licencia o varias.
 // Con producto: «Agregar stock» solo pide la compra y las claves nuevas.
 const dialog=licenseFormDialog(product?'Agregar stock · '+product.name:'Registrar nueva licencia',(form,dialog,parts)=>{
  const nav=el('nav',undefined,'license-steps wide');nav.setAttribute('aria-label','Secciones del formulario');
  const sections=product?[['C','Compra'],['D','Inventario y credenciales']]:[['A','Producto'],['B','Configuración'],['C','Comercial'],['D','Inventario y credenciales']];
  for(const[letter,label]of sections){const go=button('',()=>form.querySelector('#license-section-'+letter)?.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'}),'license-step');go.append(el('b',letter),el('span',label));nav.append(go);}
  form.append(nav);
  if(product){const card=el('div',undefined,'license-product-summary wide');card.append(catalogLogo(product,{},'catalog-logo license-logo'),el('div'));card.lastChild.append(el('strong',product.name),el('small',[product.line_label,product.duration_label,product.validity_label,(product.stock?.disponible||0)+' disponibles'].filter(Boolean).join(' · ')));form.append(card);licenseUnitFields(form,product);}
  else{const commercial=licenseProductFields(form);licenseUnitFields(form,null,commercial);}
  form.dispatchEvent(new CustomEvent('license:validity',{bubbles:true}));},
  async(form,dialog)=>{const body=await licenseCollect(form);const many=form.querySelector('[data-many]')?.dataset.many==='true',unit=form.querySelector('[data-unit]')?.licenseUnit;let result;
   await unit.prepare(body);
   try{if(product){body.product_id=String(product.id);result=await api(many?'/api/licenses/units/bulk':'/api/licenses/units',body);}
    else result=await api('/api/licenses/new',body);}catch(error){unit.showServer(error);throw error;}
   dialog.close();toast(product?((many?result.count+' licencias agregadas':'Licencia agregada')+' al inventario de '+product.name+'.'):'Producto y '+((result.count||1)===1?'licencia registrados':result.count+' licencias registradas')+' en el inventario.','success');licenseReloadAll();},'Guardar licencia');
 dialog.classList.add('license-dialog-wide');}
// Ajustar stock: corrige las existencias disponibles al número real. Para disminuir se eligen las licencias a retirar (pasan a
// «Anulada» con el motivo; claves e historial se conservan). Para aumentar se registran las licencias reales con «Agregar stock».
async function licenseAdjustDialog(item){let info;try{info=await api('/api/licenses/products/'+item.id+'/stock');}catch(error){toast(error.message,'error');return;}
 const current=info.available.length;let picked=new Set();
 const dialog=licenseFormDialog('Ajustar stock',(form,dialog,parts)=>{form.classList.add('license-adjust-form');
  const head=el('dl',undefined,'license-adjust-facts wide'),fact=(k,v,cls)=>{const row=el('div',undefined,cls||'');row.append(el('dt',k),el('dd',v));head.append(row);return row.lastChild;};
  fact('Producto',info.product.name);fact('Stock disponible registrado',String(current));const diffNode=fact('Diferencia','0','license-adjust-diff');fact('Responsable',(typeof currentUser!=='undefined'&&currentUser?.name)||'Administración');fact('Fecha y hora','Al confirmar el ajuste');form.append(head);
  form.append(el('p','Las existencias se calculan siempre desde las licencias individuales (LIC-…): este recuento ya está recalculado desde los registros válidos ('+info.counts.disponible+' disponibles, '+(info.counts.reservada||0)+' reservadas, '+(info.counts.entregada||0)+' entregadas). Las reservadas y entregadas no se tocan.','license-hint wide'));
  const real=licenseField(form,'Cantidad real disponible *','real_quantity',String(current),{type:'number',required:true});real.min='0';real.max=String(current+500);real.step='1';
  const reason=licenseField(form,'Motivo del ajuste *','reason','',{select:[['','Selecciona el motivo'],...Object.entries(info.reasons)],required:true});
  licenseField(form,'Observaciones','notes','',{max:300,wide:true,textarea:true,rows:2});
  const pickBox=el('fieldset',undefined,'license-group wide license-adjust-pick');pickBox.append(el('legend','Licencias a retirar del inventario'));const pickHelp=el('p','','license-hint');const list=el('div',undefined,'license-adjust-list');pickBox.append(pickHelp,list);form.append(pickBox);
  const more=el('div',undefined,'license-alert wide');more.hidden=true;more.append(el('span',''),button('Agregar stock',()=>{dialog.dataset.dirty='';dialog.close();licenseNewDialog(item);},'secondary'));form.append(more);
  for(const unit of info.available){const row=el('label',undefined,'license-adjust-unit'),box=el('input');box.type='checkbox';box.value=String(unit.id);box.addEventListener('change',()=>{if(box.checked)picked.add(unit.id);else picked.delete(unit.id);paint();});
   const text=el('span');text.append(el('strong',unit.code),el('small',[unit.hint,unit.purchased_at?'Compra '+licenseDay(unit.purchased_at):'','Registrada '+formatOrderDate(unit.created_at).split(',')[0],unit.supplier,unit.invoice?'Factura '+unit.invoice:'',unit.expires_at?'Vence '+licenseDay(unit.expires_at):''].filter(Boolean).join(' · ')));row.append(box,text);list.append(row);}
  if(!info.available.length)list.append(el('p','No hay licencias disponibles de este producto.','license-hint'));
  function paint(){const value=parseInt(real.value,10),valid=Number.isFinite(value)&&value>=0,diff=valid?value-current:0,need=diff<0?-diff:0;
   diffNode.textContent=valid?(diff>0?'+':'')+diff:'—';diffNode.parentElement.dataset.sign=diff<0?'down':diff>0?'up':'zero';
   pickBox.hidden=!(diff<0);more.hidden=!(diff>0);more.firstChild.textContent=diff>0?'Para aumentar el stock registra las '+diff+' licencia(s) reales con su clave (el inventario no es un contador).':'';
   pickHelp.textContent=need?'Selecciona exactamente '+need+' licencia(s) duplicadas, incorrectas o que deban retirarse ('+picked.size+' seleccionada'+(picked.size===1?'':'s')+'). No se borran claves, usuarios ni historial.':'';
   for(const box of list.querySelectorAll('input'))box.disabled=!picked.has(+box.value)&&picked.size>=need;
   parts.save.disabled=!valid||diff>=0||picked.size!==need;}
  real.addEventListener('input',()=>{const value=parseInt(real.value,10);if(Number.isFinite(value)&&value-current<0&&picked.size>current-value){picked=new Set([...picked].slice(0,current-value));list.querySelectorAll('input').forEach(b=>b.checked=picked.has(+b.value));}paint();});
  dialog.paint=paint;paint();},
 async(form,dialog)=>{const v=name=>form.elements[name].value,target=parseInt(v('real_quantity'),10),codes=info.available.filter(u=>picked.has(u.id)).map(u=>u.code);
  if(await confirmClose({title:'¿Ajustar el stock de «'+info.product.name+'»?',text:'Disponibles: '+current+' → '+target+'. Se retirarán del inventario: '+codes.join(', ')+'. Quedarán anuladas (no se venden) y su clave e historial se conservan. Quedará registrado con tu usuario, fecha y hora.',keep:'Revisar',discard:'Aplicar ajuste',danger:true})!=='discard')throw Object.assign(new Error(''),{cancelled:true});
  const out=await api('/api/licenses/products/adjust',{item_id:String(item.id),real_quantity:String(target),reason:v('reason'),notes:v('notes'),unit_ids:[...picked].map(String)});
  dialog.dataset.dirty='';dialog.close();toast('Stock ajustado: '+out.before+' → '+out.after+'. Retiradas: '+out.retired.join(', ')+'.','success');licenseReloadAll();},'Aplicar ajuste');
 dialog.classList.add('license-adjust-dialog');}
function licenseProductDialog(item){licenseFormDialog('Editar producto',form=>{licenseProductFields(form,item);if(licenseMeta.activation){const box=licenseSection(form,'D','Método de activación','Solo se piden los campos de este método al agregar stock. Cambiarlo no modifica las licencias ya registradas.');licenseMethodPicker(box,item.activation_method||'',async(next,before)=>!before||await confirmClose({title:'¿Cambiar el método de activación?',text:'Las próximas licencias de '+item.name+' pedirán los campos de «'+licenseMeta.activation[next]+'». Las ya registradas conservan todos sus datos.',keep:'Mantener método',discard:'Cambiar método'})==='discard');}},async(form,dialog)=>{const body=await licenseCollect(form);body.item_id=String(item.id);await api('/api/licenses/products',body);dialog.close();toast('Producto actualizado.','success');licenseReloadAll();}).classList.add('license-dialog-wide');}
function licenseDuplicate(item){licenseFormDialog('Duplicar producto',form=>{form.append(el('p','Se copian los datos y el logotipo de «'+item.name+'», sin licencias. Útil para otra edición o duración.','license-hint wide'));licenseField(form,'Nombre del nuevo producto *','name',item.name+' (copia)',{max:120,wide:true});},
 async(form,dialog)=>{await api('/api/licenses/products/duplicate',{item_id:String(item.id),name:form.elements.name.value});dialog.close();toast('Producto duplicado.','success');licenseReloadAll();},'Duplicar');}
// ---- Inventario profesional: tabla (o tarjetas compactas), orden por columnas, paginación, selección y menú de acciones por licencia ----
Object.assign(licenseState,{view:'cliente',sort:'',dir:'',page:1,size:25,field:'',selected:new Set(),open:new Set(),fabricante:'',groupSort:'vencimiento'});
// 1.5.293 · Clientes abiertos o cerrados y orden de los grupos: se conservan al navegar (sesión del navegador; no se guardan datos de clientes).
try{const kept=JSON.parse(sessionStorage.getItem('ordenes-pro:licencias-grupos')||'{}');if(Array.isArray(kept.open))licenseState.open=new Set(kept.open.filter(k=>typeof k==='string').slice(0,500));if(['vencimiento','cliente','creacion'].includes(kept.sort))licenseState.groupSort=kept.sort;}catch{}
const licenseKeepGroups=()=>{try{sessionStorage.setItem('ordenes-pro:licencias-grupos',JSON.stringify({open:[...licenseState.open],sort:licenseState.groupSort}));}catch{}};
// Documento del cliente identificado: cédula, RUC o pasaporte (si un cliente antiguo no lo tiene guardado, se deduce: 13 dígitos → RUC, 10 → cédula).
function licenseDocLabel(type,ident){if(!ident)return '';const t=String(type||'').toLowerCase(),digits=/^\d+$/.test(ident);const label=t==='ruc'?'RUC':t.startsWith('ced')||t.startsWith('céd')?'Cédula':t.startsWith('pas')?'Pasaporte':digits&&ident.length===13?'RUC':digits&&ident.length===10?'Cédula':'Identificación';return label+' '+ident;}
try{const saved=localStorage.getItem('ordenes-pro:licencias-vista');if(['cliente','tarjetas','tabla'].includes(saved))licenseState.view=saved;}catch{}
const licenseDateFields=[['','Cualquier fecha'],['compra','Fecha de compra'],['registro','Fecha de registro'],['entrega','Fecha de entrega'],['activacion','Fecha de activación'],['vencimiento','Fecha de vencimiento']];
const licensePaymentLabels={pendiente:'Pendiente de pago',parcial:'Pago parcial',pagado:'Pagado',cancelado:'Cancelado'};
// Barra de vigencia premium (140 × 7 px): se acorta según los días restantes y cambia de color de forma progresiva (verde → amarillo →
// naranja → rojo; rojo a 7 días o menos), con brillo LED discreto y un punto luminoso en el extremo que avanza con ella. Sin animación
// continua: solo una transición suave al cambiar (desactivada con movimiento reducido). Vencida: barra vacía, 0 % y «Vencida». Sin
// activar no corre la vigencia. La proporción usa las fechas reales y la duración del producto (term_days), nunca 365 días supuestos.
const LICENSE_CRITICAL_DAYS=7;
// 1.5.293 · Vigencia: barra proporcional a los días restantes del período contratado (duración del producto; los días se calculan en el
// servidor con la fecha de Ecuador). Verde normal · amarillo 30 días o menos · naranja 15 o menos · rojo vencida · azul reservada ·
// gris perpetua o sin activar (sin porcentajes ni fechas inventadas).
function licenseMeter(row,compact=true){const box=el('div',undefined,'license-meter license-led'+(compact?' is-compact':'')),track=el('span',undefined,'license-meter-track'),bar=el('span',undefined,'license-meter-fill'),info=el('div',undefined,'license-meter-info'),text=el('small'),date=el('small',undefined,'license-meter-date');
 track.append(bar);info.append(text,date);box.append(track,info);
 const days=row.days_left,has=days!==null&&days!==undefined&&!!row.expires_at,perpetual=row.duration==='perpetua',reserved=row.status==='reservada';
 const level=row.status==='anulada'?'off':reserved?'reserved':!has||perpetual||(['entregada'].includes(row.status)&&!row.activated&&!row.expires_at)?'idle':days<0?'expired':days<=15?'orange':days<=30?'yellow':'green';
 box.dataset.level=level;
 if(level==='off'||level==='idle'||(level==='reserved'&&!has)){bar.style.width=level==='reserved'?'100%':'0%';
  text.textContent=level==='off'?'Anulada':level==='reserved'?'Reservada':perpetual?'Perpetua':row.status==='disponible'||row.status==='vencida'?'En inventario':'Sin activar';
  date.textContent=level==='reserved'?'Pendiente de entrega':perpetual?'No vence':row.status==='entregada'?'La vigencia empieza al activarla':'';date.hidden=!date.textContent;
  box.setAttribute('aria-label',text.textContent+(date.textContent?' · '+date.textContent:''));box.title=box.getAttribute('aria-label');return box;}
 const total=row.term_days||null,ratio=days<0?0:total?Math.max(0,Math.min(1,days/total)):1,pct=Math.round(ratio*100);
 // Mission Control Compact: misma barra de plazos que el resto del sistema; los días los calcula el servidor (fecha de Ecuador).
 if(typeof mcTimeBar==='function'){const bar=mcTimeBar({title:'Vigencia'+(row.code?' · '+row.code:''),size:compact?'compact':'standard',percent:days<0?0:total?pct:100,expired:days<0,
   counter:days<0?'Vencida hace '+(-days)+(days===-1?' día':' días'):days===0?'Vence hoy':days+(days===1?' día':' días'),note:(days<0?'Venció el ':'Vence el ')+licenseDay(row.expires_at)+(total?' · período de '+total+' días':'')});
  bar.classList.add('license-meter');return bar;}

 bar.style.width=(days<0?0:Math.max(pct,3))+'%';
 text.textContent=days<0?'Vencida hace '+(-days)+(days===-1?' día':' días'):(total?pct+' % · ':'')+(days===0?'vence hoy':days+(days===1?' día':' días'));
 date.textContent=(days<0?'Venció el ':'Vence el ')+licenseDay(row.expires_at)+(reserved?' · reservada':'');
 box.title=date.textContent+(total?' · período de '+total+' días':'');
 box.setAttribute('role','meter');box.setAttribute('aria-valuemin','0');box.setAttribute('aria-valuemax','100');box.setAttribute('aria-valuenow',String(pct));box.setAttribute('aria-valuetext',text.textContent+' · '+date.textContent);box.setAttribute('aria-label','Vigencia de '+(row.code||'la licencia'));return box;}
// Acciones válidas según el estado; las delicadas piden confirmación y motivo, y quedan en el historial.
function licenseActionList(row,refresh){const done=()=>{refresh&&refresh();licenseReloadAll();},list=[];const add=(label,run,kind='')=>list.push({label,run,kind});
 add('Ver detalles',()=>licenseView(row.id,row,refresh));
 if(!['entregada','anulada'].includes(row.status))add('Editar',()=>licenseEditDialog(row,refresh));
 if(row.status==='disponible')add('Asignar o entregar',()=>licenseAssignDialog({product_id:row.product_id,unit:row}));
 if(['entregada','reservada'].includes(row.status)&&!row.renewed_to&&!row.activated)add('Confirmar activación',()=>licenseActivateDialog(row,refresh));
 if(row.status==='entregada'&&!row.renewed_to)add('Renovar',()=>licenseRenewDialog(row,refresh));
 add('Historial',()=>licenseHistoryDialog(row));
 // 1.5.295 · Gestionar entrega: la venta (pagos, entrega, enlace privado) o la tarjeta de la entrega; sin ellas, la pestaña Entregas.
 if(['reservada','entregada'].includes(row.status))add('Gestionar entrega',()=>{if(row.sale_id&&typeof licenseSaleView==='function')licenseSaleView(row.sale_id,done);else if(row.delivery_id&&typeof licenseCard==='function')licenseCard(row.delivery_id);else{licenseState.tab='entregas';window.licenseReload&&window.licenseReload();}});
 add('Consultar movimientos',()=>{const item=(licenseMeta?.products||[]).find(p=>p.id===row.product_id)||{id:row.product_id,name:row.product};licenseProductHistory(item);});
 if(row.status==='entregada'&&row.client_id)add('Enviar información',async()=>{if(await confirmClose({title:'¿Enviar la información de '+row.code+'?',text:'El cliente recibirá por correo el producto, las fechas y la vigencia. Nunca se envían claves ni contraseñas.',keep:'Volver',discard:'Enviar correo'})!=='discard')return;try{const result=await api('/api/licenses/units/'+row.id,{action:'send_info'});toast(result.ok?'Correo aceptado por el servidor de correo.':'No se pudo enviar: '+(result.result?.error||''),result.ok?'success':'error');}catch(error){toast(error.message,'error');}});
 if(row.status==='reservada'&&!row.sale_id)add('Anular reserva',async()=>{if(await confirmClose({title:'¿Anular la reserva de '+row.code+'?',text:'Vuelve a estar disponible solo si no fue activada ni entregada. Quedará en el historial.',keep:'Conservar reserva',discard:'Anular reserva'})!=='discard')return;try{await api('/api/licenses/units/'+row.id,{action:'release'});toast('Reserva anulada.','success');done();}catch(error){toast(error.message,'error');}},'danger');
 if(row.status!=='anulada'&&!(row.status==='reservada'&&row.sale_id)){const returned=row.status==='entregada';add(returned?'Registrar devolución':'Anular',()=>licenseFormDialog(returned?'Devolución de '+row.code:'Anular '+row.code,form=>{form.append(el('p',returned?'Devolución autorizada: la licencia queda anulada, no vuelve al inventario y el cliente deja de verla en su enlace. Quedará en el historial.':'El registro queda invalidado y no vuelve a venderse. Su historial se conserva.','license-hint wide'));licenseField(form,'Motivo *','reason','',{max:300,wide:true,required:true});},
  async(form,dialog)=>{if(await confirmClose({title:returned?'¿Registrar la devolución de '+row.code+'?':'¿Anular '+row.code+'?',text:'Esta acción no se puede deshacer y quedará en el historial con tu usuario.',keep:'Volver',discard:returned?'Registrar devolución':'Anular'})!=='discard')throw Object.assign(new Error(''),{cancelled:true});await api('/api/licenses/units/'+row.id,{action:'void',reason:form.elements.reason.value});dialog.dataset.dirty='';dialog.close();toast(returned?'Devolución registrada.':'Licencia anulada.','success');done();},returned?'Registrar devolución':'Anular'),'danger');}
 return list;}
// Botones de acción con iconos Lucide (16 px) y color por función: azul ver, morado enviar información, azul claro editar, verde renovar,
// rojo anular o devolver (solo si corresponde) y gris «Más opciones» con todas las acciones válidas. El nombre aparece al pasar el cursor
// o al enfocar; las acciones delicadas siguen pidiendo motivo y confirmación.
const licenseActionIcons={'Historial':['view','M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8 M3 3v5h5 M12 7v5l4 2'],'Ver detalles':['view','M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0 M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6'],
 'Enviar información':['send','M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z M21.854 2.147l-10.94 10.939'],
 'Editar':['edit','M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z M15 5l4 4'],
 'Renovar':['renew','M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8 M21 3v5h-5 M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16 M8 16H3v5'],
 'Registrar devolución':['danger','M9 14 4 9l5-5 M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5 5.5 5.5 0 0 1-5.5 5.5H11'],
 'Anular':['danger','M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M4.929 4.929 19.07 19.071']};
function licenseActionBar(row,refresh){const bar=el('div',undefined,'license-actionbar'),actions=licenseActionList(row,refresh);
 for(const label of ['Ver detalles','Enviar información','Renovar','Editar','Historial','Registrar devolución','Anular']){const item=actions.find(action=>action.label===label);if(!item)continue;const[kind,path]=licenseActionIcons[label];
  const node=button('',()=>item.run(),'license-icon-btn');node.dataset.kind=kind;node.dataset.tip=label;node.setAttribute('aria-label',label+' · '+row.code);node.append(systemIcon(path));bar.append(node);}
 const more=licenseActionMenu(row,refresh);more.querySelector('.license-menu-trigger').dataset.tip='Más opciones';bar.append(more);return bar;}
// Menú compacto de acciones (teclado: Enter/Espacio abre, flechas recorren, Escape cierra y devuelve el foco).
function licenseActionMenu(row,refresh){return licenseItemsMenu('Más opciones · '+row.code,()=>licenseActionList(row,refresh));}
// 1.5.295 · Menú de opciones flotante: la lista se coloca fuera de las tablas y tarjetas con desplazamiento (en el cuerpo de la página o,
// si hay una ventana abierta, dentro de ella para quedar por encima). Mide el espacio disponible, abre hacia abajo o hacia arriba, nunca
// sale de la pantalla (con desplazamiento interno si hace falta), sigue al botón al desplazarse y se cierra con Escape, Tab o un clic fuera.
function licenseItemsMenu(label,list){const wrap=el('div',undefined,'license-menu'),trigger=button('',()=>open(),'license-menu-trigger'),menu=el('div',undefined,'license-menu-list license-menu-float');
 trigger.append(systemIcon('M12 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2z M19 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2z M5 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2z'));trigger.setAttribute('aria-label',label);trigger.setAttribute('aria-haspopup','menu');trigger.setAttribute('aria-expanded','false');
 menu.setAttribute('role','menu');menu.setAttribute('aria-label',label);menu.hidden=true;wrap.append(trigger);
 const place=()=>{if(menu.hidden)return;if(!trigger.isConnected){close(false);return;}const r=trigger.getBoundingClientRect();if(!r.width&&!r.height){close(false);return;}
  const margin=8,vw=document.documentElement.clientWidth,vh=window.innerHeight;menu.style.maxHeight='none';const natural=menu.scrollHeight,width=menu.offsetWidth;
  const below=vh-r.bottom-margin,above=r.top-margin,up=natural>below&&above>below,room=Math.max(140,(up?above:below)-6),height=Math.min(natural,room);
  menu.style.maxHeight=room+'px';menu.style.top=Math.round(up?r.top-height-6:r.bottom+6)+'px';menu.style.left=Math.round(Math.min(Math.max(margin,r.right-width),vw-width-margin))+'px';menu.dataset.up=String(up);};
 const outside=event=>{if(!menu.contains(event.target)&&!wrap.contains(event.target))close(false);},keys=event=>{if(event.key==='Escape'&&!menu.hidden){event.preventDefault();event.stopPropagation();close();}};
 function close(focus=true){if(menu.hidden)return;menu.hidden=true;menu.remove();trigger.setAttribute('aria-expanded','false');document.removeEventListener('pointerdown',outside,true);document.removeEventListener('keydown',keys,true);
  window.removeEventListener('scroll',place,true);window.removeEventListener('resize',place);if(focus&&trigger.isConnected)trigger.focus();}
 wrap.closeMenu=close;
 function open(){if(!menu.hidden){close();return;}document.querySelectorAll('.license-menu').forEach(other=>{if(other!==wrap&&other.closeMenu)other.closeMenu(false);});menu.replaceChildren();
  for(const item of list()){const option=button(item.icon?'':item.label,()=>{close(false);item.run();},'license-menu-item'+(item.kind?' is-'+item.kind:''));if(item.icon)option.append(systemIcon(licenseCatalogIcons[item.icon]),el('span',item.label));if(item.tip)option.title=item.tip;option.setAttribute('role','menuitem');option.tabIndex=-1;menu.append(option);}
  (trigger.closest('dialog[open]')||document.body).append(menu);menu.hidden=false;trigger.setAttribute('aria-expanded','true');place();
  document.addEventListener('pointerdown',outside,true);document.addEventListener('keydown',keys,true);window.addEventListener('scroll',place,true);window.addEventListener('resize',place);menu.firstChild?.focus({preventScroll:true});}
 menu.addEventListener('keydown',event=>{const items=[...menu.children],at=items.indexOf(document.activeElement);if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();items[(at+(event.key==='ArrowDown'?1:items.length-1))%items.length].focus();}
  else if(event.key==='Home'||event.key==='End'){event.preventDefault();items[event.key==='Home'?0:items.length-1].focus();}else if(event.key==='Tab')close(false);});
 return wrap;}
// Inventario: los filtros se pintan una vez y la búsqueda es inmediata (cliente, cédula o RUC, código LIC, producto…) sin perder el foco;
// solo se actualizan el aviso de revisión, el resumen y la lista.
async function licenseInventory(panel){
 const m=licenseMeta,s=licenseState,tools=el('form',undefined,'licenses-filters license-inv-filters');tools.setAttribute('role','search');
 const search=el('input'),product=el('select'),state=el('select'),field=el('select'),from=el('input'),to=el('input');
 search.type='search';search.value=s.q;search.placeholder='Cliente, cédula o RUC, código LIC o producto';search.title='También: fabricante, orden, venta o serial exacto';search.spellcheck=false;search.autocomplete='off';search.dataset.key='q';
 product.add(new Option('Todos los productos',''));for(const item of m.products.filter(row=>row.managed))product.add(new Option(item.name,String(item.id)));product.value=s.product;
 state.add(new Option('Todos los estados',''));for(const[key,[text]]of Object.entries(m.states))state.add(new Option(text,key));state.add(new Option('En revisión','revision'));state.value=s.state;
 for(const[key,text]of licenseDateFields)field.add(new Option(text,key));field.value=s.field;from.type=to.type='date';from.value=s.from;to.value=s.to;
 const labeled=(label,node,cls='')=>{const box=el('label',undefined,'license-inv-field'+(cls?' '+cls:''));box.append(el('span',label),node);return box;};
 const go=el('button','Buscar','secondary');go.type='submit';const clear=button('Limpiar filtros',()=>{search.value='';product.value=state.value=field.value=from.value=to.value=etapa.value=supplier.value=kindSel.value=modal.value=maker.value='';load(true);search.focus();},'text-action');
 const exp=button('Exportar',async()=>{exp.disabled=true;try{const query=new URLSearchParams({product:s.product,state:s.state,q:s.q,from:s.from,to:s.to,field:s.field,etapa:s.etapa||'',proveedor:s.proveedor||'',tipo:s.tipo||'',modalidad:s.modalidad||'',fabricante:s.fabricante||''});if(s.selected.size)query.set('ids',[...s.selected].join(','));else if(s.q){query.set('ids',rows.map(r=>r.id).join(',')||'0');}if(s.q)query.delete('q');await downloadFile('/api/licenses/units/export.csv?'+query,'licencias-ordenes-pro.csv');toast('Exportación generada (sin claves ni contraseñas).','success');}catch(error){toast(error.message,'error');}finally{exp.disabled=false;}},'secondary');
 const etapa=el('select'),supplier=el('select'),kindSel=el('select'),modal=el('select'),maker=el('select');
 maker.add(new Option('Todos los fabricantes',''));for(const name of [...new Set((m.products||[]).map(p=>p.brand).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'es')))maker.add(new Option(name,name));maker.value=s.fabricante||'';
 for(const[k,v]of [['','Todo el ciclo'],['disponible','Disponibles'],['reservada','Reservadas'],['vendidas','Vendidas'],['entregada','Entregadas sin activar'],['activadas','Activadas'],['por_vencer','Próximas a vencer'],['vencida','Vencidas'],['renovada','Renovadas'],['anulada','Anuladas']])etapa.add(new Option(v,k));etapa.value=s.etapa||'';
 supplier.add(new Option('Todos los proveedores',''));if(s.proveedor){supplier.add(new Option(s.proveedor,s.proveedor));supplier.value=s.proveedor;}kindSel.add(new Option('Todos los tipos',''));for(const[k,v]of Object.entries(m.kinds||{}))kindSel.add(new Option(v,k));kindSel.value=s.tipo||'';
 for(const[k,v]of [['','Toda modalidad'],['suscripcion','Suscripción'],['perpetua','Perpetua']])modal.add(new Option(v,k));modal.value=s.modalidad||'';
 tools.append(labeled('Buscar',search,'is-wide'),labeled('Producto',product,'is-product'),labeled('Fabricante',maker,'is-product'),labeled('Ciclo de vida',etapa,'is-state'),labeled('Estado',state,'is-state'),labeled('Proveedor',supplier,'is-product'),labeled('Tipo',kindSel,'is-state'),labeled('Modalidad',modal,'is-state'),labeled('Fecha',field,'is-field'),labeled('Desde',from,'is-date'),labeled('Hasta',to,'is-date'));const buttons=el('div',undefined,'license-inv-buttons');
 const dupes=button('',()=>licenseDuplicatesDialog(),'secondary license-dupes-open');dupes.append(systemIcon('M8 8h12v12H8z M4 16V4h12'),el('span','Revisar duplicados'));buttons.append(go,clear,exp,dupes);tools.append(buttons);
 const note=el('div',undefined,'license-review-slot'),head=el('div',undefined,'license-inv-head'),count=el('p','','license-count'),bulk=el('div',undefined,'license-inv-bulk'),views=el('div',undefined,'license-inv-views'),list=el('div',undefined,'license-inv-list'),pager=el('div',undefined,'license-inv-pager');
 views.setAttribute('role','group');views.setAttribute('aria-label','Vista del inventario');list.setAttribute('aria-live','polite');
 for(const[key,label]of [['cliente','Por cliente'],['tabla','Tabla'],['tarjetas','Tarjetas']]){const option=button(label,()=>{s.view=key;try{localStorage.setItem('ordenes-pro:licencias-vista',key);}catch{}paintList();views.querySelectorAll('button').forEach(node=>node.setAttribute('aria-pressed',String(node===option)));},'license-inv-view');option.setAttribute('aria-pressed',String(s.view===key));views.append(option);}
 const sizes=el('select');sizes.setAttribute('aria-label','Licencias por página');for(const value of [15,25,50,100])sizes.add(new Option(value+' por página',String(value)));sizes.value=String(s.size);sizes.onchange=()=>{s.size=+sizes.value;s.page=1;paintList();};
 head.append(count,bulk,views,sizes);panel.replaceChildren(tools,note,head,list,pager);
 let rows=[],ask=0,timer=0;const refresh=()=>load(false);
 async function load(reset=true){Object.assign(s,{product:product.value,state:state.value,q:search.value.trim(),field:field.value,from:from.value,to:to.value,etapa:etapa.value,proveedor:supplier.value,tipo:kindSel.value,modalidad:modal.value,fabricante:maker.value});if(reset){s.page=1;s.selected.clear();}
  const mine=++ask;list.setAttribute('aria-busy','true');const query=new URLSearchParams({product:s.product,state:s.state,q:s.q,from:s.from,to:s.to,field:s.field,etapa:s.etapa||'',proveedor:s.proveedor||'',tipo:s.tipo||'',modalidad:s.modalidad||'',fabricante:s.fabricante||''});
  try{const result=await api('/api/licenses/units/search',Object.fromEntries(query));if(mine!==ask)return;rows=result.rows;const keep=s.proveedor;supplier.replaceChildren(new Option('Todos los proveedores',''));for(const name of result.suppliers||[])supplier.add(new Option(name,name));supplier.value=keep||'';paintNote();paintList();}catch(error){if(mine===ask)list.replaceChildren(el('p',error.message,'empty-module'));}finally{if(mine===ask)list.removeAttribute('aria-busy');}}
 tools.onsubmit=event=>{event.preventDefault();clearTimeout(timer);load(true);};
 search.addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(()=>load(true),280);});
 for(const node of [product,state,field,from,to,etapa,supplier,kindSel,modal,maker])node.addEventListener('change',()=>load(true));
 function paintNote(){note.replaceChildren();const pending=m.dashboard.revision||0;if(!pending)return;const box=el('div',undefined,'license-alert license-review-note');
  box.append(el('span',pending+(pending===1?' licencia tiene':' licencias tienen')+' datos que no cuadran (por ejemplo, activación estando en inventario). No se corrigen automáticamente.'),button('Revisar inconsistencias',()=>licenseReviewDialog(),'secondary license-review-open'));note.append(box);}
 const keyOf={code:r=>r.code,product:r=>(r.product+' '+(r.manufacturer||r.brand||'')).toLowerCase(),client:r=>(r.client||'~').toLowerCase(),state:r=>r.state_label,activated_at:r=>r.activated_at||'~',expires_at:r=>r.expires_at||'~',days_left:r=>r.days_left===null||r.days_left===undefined?1e9:r.days_left};
 function sorted(){if(!s.sort||!keyOf[s.sort])return rows;const key=keyOf[s.sort],out=[...rows].sort((a,b)=>{const x=key(a),y=key(b);return typeof x==='number'?x-y:String(x).localeCompare(String(y),'es',{numeric:true});});return s.dir==='desc'?out.reverse():out;}
 function paintBulk(){bulk.replaceChildren();if(!s.selected.size)return;bulk.append(el('span',s.selected.size+(s.selected.size===1?' seleccionada':' seleccionadas')),button('Exportar selección',()=>exp.click(),'text-action'),button('Quitar selección',()=>{s.selected.clear();paintList();},'text-action'));}
 const stateCell=row=>{const st=el('div',undefined,'license-inv-state');st.append(licenseBadge(row.state,row.state_label));if(row.issues?.length){const flag=el('span','Revisar','license-issue');flag.title=row.issues.join(' ');st.append(flag);}return st;};
 const productCell=row=>{const prod=el('div',undefined,'license-inv-product'),item=(m.products||[]).find(p=>p.id===row.product_id)||{id:row.product_id,name:row.product,brand:row.brand};const text=el('div');text.append(el('strong',row.product),el('small',[row.manufacturer||row.brand,row.edition].filter(Boolean).join(' · ')||'—'));const logo=licenseCatalogLogo(item);logo.classList.add('license-inv-logo');prod.append(logo,text);return prod;};
 const expiryCell=row=>row.expires_at?el('span',licenseDay(row.expires_at)):el('span',row.duration==='perpetua'?'No aplica':['entregada','reservada'].includes(row.status)&&!row.activated?'Al activar':'—','system-muted');
 // Por cliente: encabezado desplegable con nombre, identificación y número de licencias; la tabla no repite la columna «Cliente».
 // 1.5.293 · Por cliente: tarjeta compacta con nombre o razón social, cédula o RUC identificado, total de licencias, activas, próximas a
 // vencer y vencidas; expandir o contraer cada cliente o todos (se recuerda en la sesión). Orden: vencimiento más cercano, cliente o creación.
 function paintGroups(all){const groups=new Map(),soon=m.indicators?.soon_days||30;
  for(const row of all){const key=row.client_id?'c'+row.client_id:'stock';if(!groups.has(key))groups.set(key,{key,name:row.client||'Inventario general (sin vender)',doc:licenseDocLabel(row.client_document_type,row.client_identification),rows:[]});groups.get(key).rows.push(row);}
  const live=r=>r.status==='entregada'&&!r.renewed_to,days=r=>r.days_left===null||r.days_left===undefined?null:r.days_left;
  for(const g of groups.values()){g.total=g.rows.length;g.active=g.rows.filter(r=>live(r)&&r.activated&&(days(r)===null?r.duration==='perpetua':days(r)>=0)).length;g.soon=g.rows.filter(r=>live(r)&&days(r)!==null&&days(r)>=0&&days(r)<=soon).length;
   g.expired=g.rows.filter(r=>(live(r)&&days(r)!==null&&days(r)<0)||r.status==='vencida').length;g.review=g.rows.filter(r=>r.issues?.length).length;
   const exp=g.rows.filter(r=>live(r)&&r.expires_at).map(r=>r.expires_at).sort();g.next=exp[0]||'';g.created=g.rows.map(r=>r.created_at||'').sort().pop()||'';}
  const by={vencimiento:(a,b)=>(a.next||'9999')<(b.next||'9999')?-1:(a.next||'9999')>(b.next||'9999')?1:a.name.localeCompare(b.name,'es'),cliente:(a,b)=>a.name.localeCompare(b.name,'es'),creacion:(a,b)=>b.created.localeCompare(a.created)||a.name.localeCompare(b.name,'es')}[s.groupSort]||((a,b)=>a.name.localeCompare(b.name,'es'));
  const ordered=[...groups.values()].sort((a,b)=>a.key==='stock'?1:b.key==='stock'?-1:by(a,b));const auto=ordered.length<=8||!!s.q;
  const isOpen=g=>s.open.has(g.key)||(auto&&!s.open.has('!'+g.key)&&(g.key!=='stock'||!!s.q||ordered.length===1));
  const tools2=el('div',undefined,'license-groups-tools'),sortSel=el('select');sortSel.setAttribute('aria-label','Ordenar clientes');for(const[k,v]of [['vencimiento','Vencimiento más cercano'],['cliente','Nombre del cliente'],['creacion','Fecha de creación']])sortSel.add(new Option('Ordenar: '+v,k));sortSel.value=s.groupSort;
  sortSel.onchange=()=>{s.groupSort=sortSel.value;licenseKeepGroups();paintList();list.querySelector('.license-groups-tools select')?.focus();};
  const setAll=open=>{for(const g of ordered){s.open.delete(g.key);s.open.delete('!'+g.key);s.open.add(open?g.key:'!'+g.key);}licenseKeepGroups();paintList();};
  const expandAll=button('Expandir todos',()=>setAll(true),'text-action'),collapseAll=button('Contraer todos',()=>setAll(false),'text-action');tools2.append(sortSel,expandAll,collapseAll);
  const box=el('div',undefined,'license-groups');list.append(tools2);
  for(const group of ordered){const open=isOpen(group);const card=el('section',undefined,'license-group-card'+(group.key==='stock'?' is-stock':'')),head=button('',()=>{s.open.delete(group.key);s.open.delete('!'+group.key);s.open.add(!open?group.key:'!'+group.key);licenseKeepGroups();paintList();list.querySelector('.license-group-head[data-key="'+group.key+'"]')?.focus();},'license-group-head');
   head.dataset.key=group.key;head.setAttribute('aria-expanded',String(open));const title=el('span',undefined,'license-group-title');title.append(el('strong',group.name),el('small',group.doc||(group.key==='stock'?'Licencias disponibles o sin cliente':'Sin identificación registrada')));
   const chips=el('span',undefined,'license-group-stats');const chip=(n,label,kind)=>{if(!n&&kind!=='total')return;const c=el('span',n+' '+label,'license-group-chip');c.dataset.kind=kind;chips.append(c);};
   chip(group.total,group.total===1?'licencia':'licencias','total');if(group.key!=='stock'){chip(group.active,group.active===1?'activa':'activas','active');chip(group.soon,group.soon===1?'próxima a vencer':'próximas a vencer','soon');chip(group.expired,group.expired===1?'vencida':'vencidas','expired');}chip(group.review,'en revisión','review');
   if(group.next&&group.key!=='stock'){const n=el('span','Próximo vencimiento: '+licenseDay(group.next),'license-group-next');chips.append(n);}
   head.append(systemIcon(open?'m6 9 6 6 6-6':'m9 18 6-6-6-6'),title,chips);card.append(head);
   if(open){const rows=[...group.rows].sort(s.groupSort==='creacion'?(a,b)=>(b.created_at||'').localeCompare(a.created_at||''):(a,b)=>(a.expires_at||'9999').localeCompare(b.expires_at||'9999')||a.code.localeCompare(b.code));
    const wrap=el('div',undefined,'license-inv-scroll is-group'),table=el('table',undefined,'license-inv-table license-group-table'),thead=el('thead'),hr=el('tr');for(const label of ['Código','Producto y fabricante','Estado','Vigencia','Vencimiento','Acciones']){const th=el('th');th.scope='col';th.append(label==='Acciones'?el('span',label,'sr-only'):document.createTextNode(label));hr.append(th);}thead.append(hr);const tbody=el('tbody');
    for(const row of rows){const tr=el('tr'),td=(label,...nodes)=>{const cell=el('td');cell.dataset.label=label;cell.append(...nodes);tr.append(cell);return cell;};
     td('Código',button(row.code,()=>licenseView(row.id,row,refresh),'text-action license-inv-code'));td('Producto y fabricante',productCell(row));td('Estado',stateCell(row));td('Vigencia',licenseMeter(row));td('Vencimiento',expiryCell(row));td('Acciones',licenseActionBar(row,refresh)).className='license-inv-actions';tbody.append(tr);}
    table.append(thead,tbody);wrap.append(table);card.append(wrap);}
   box.append(card);}
  list.append(box);pager.hidden=true;paintBulk();}
 function paintList(){count.textContent=rows.length+(rows.length===1?' licencia':' licencias');list.replaceChildren();if(!rows.length){list.append(el('p','No hay licencias con estos filtros.','empty-module'));pager.hidden=true;paintBulk();return;}
  const all=sorted(),pages=Math.max(1,Math.ceil(all.length/s.size));list.dataset.view=s.view;if(s.view==='cliente'){paintGroups(all);return;}s.page=Math.min(Math.max(1,s.page),pages);const slice=all.slice((s.page-1)*s.size,s.page*s.size);
  if(s.view==='tabla'){const wrap=el('div',undefined,'license-inv-scroll'),table=el('table',undefined,'license-inv-table license-flat-table'),thead=el('thead'),hr=el('tr'),selection=AppTableSelection({ids:()=>slice.map(r=>r.id),selected:s.selected,ariaLabel:'Seleccionar las licencias de esta página',onChange:()=>paintList()}),allBox=selection.input;
   const th0=el('th');th0.append(allBox);hr.append(th0);
   for(const[label,key]of [['Código','code'],['Producto','product'],['Cliente','client'],['Estado','state'],['Activación','activated_at'],['Vencimiento','expires_at'],['Vigencia','days_left'],['Acciones','']]){const th=el('th');th.scope='col';if(!key){th.append(el('span',label,'sr-only'));hr.append(th);continue;}const on=s.sort===key,desc=on&&s.dir==='desc',sorter=button('',()=>{s.dir=on&&!desc?'desc':'';s.sort=key;paintList();},'license-sort');sorter.append(el('span',label),systemIcon(on?(desc?'m6 9 6 6 6-6':'m18 15-6-6-6 6'):'m7 15 5 5 5-5 M7 9l5-5 5 5'));th.setAttribute('aria-sort',on?(desc?'descending':'ascending'):'none');th.append(sorter);hr.append(th);}
   thead.append(hr);const tbody=el('tbody');
   for(const row of slice){const tr=el('tr'),td=(label,...nodes)=>{const cell=el('td');cell.dataset.label=label;cell.append(...nodes);tr.append(cell);return cell;},pick=el('input');pick.type='checkbox';pick.checked=s.selected.has(row.id);pick.setAttribute('aria-label','Seleccionar '+row.code);pick.onchange=()=>{if(pick.checked)s.selected.add(row.id);else s.selected.delete(row.id);paintBulk();selection.sync();};
    td('',pick).className='license-inv-pick';td('Código',button(row.code,()=>licenseView(row.id,row,refresh),'text-action license-inv-code'));td('Producto',productCell(row));
    td('Cliente',row.client?el('span',row.client):el('span','Sin asignar','system-muted'));td('Estado',stateCell(row));
    td('Activación',row.activated_at?el('span',licenseDay(row.activated_at)):el('span',['entregada','reservada'].includes(row.status)?'Pendiente':'—','system-muted'));
    td('Vencimiento',expiryCell(row));td('Vigencia',licenseMeter(row));td('Acciones',licenseActionBar(row,refresh)).className='license-inv-actions';tbody.append(tr);}
   table.append(thead,tbody);wrap.append(table);list.append(wrap);}
  else{const grid=el('div',undefined,'license-inv-cards');for(const row of slice){const card=el('article',undefined,'license-inv-card'),top=el('header'),pick=el('input');pick.type='checkbox';pick.checked=s.selected.has(row.id);pick.setAttribute('aria-label','Seleccionar '+row.code);pick.onchange=()=>{if(pick.checked)s.selected.add(row.id);else s.selected.delete(row.id);paintBulk();};
    top.append(pick,button(row.code,()=>licenseView(row.id,row,refresh),'text-action license-inv-code'),licenseBadge(row.state,row.state_label),licenseActionMenu(row,refresh));card.append(top,el('strong',row.product),el('small',[row.manufacturer||row.brand,row.client||'Sin asignar'].filter(Boolean).join(' · ')));
    card.append(el('p',[row.activated_at?'Activada '+licenseDay(row.activated_at):'',row.expires_at?'Vence '+licenseDay(row.expires_at):''].filter(Boolean).join(' · ')||'Sin fechas de vigencia','license-row-facts'),licenseMeter(row));if(row.issues?.length)card.append(el('p','Revisar: '+row.issues.join(' '),'license-issue-text'));grid.append(card);}list.append(grid);}
  pager.replaceChildren();const prev=button('Anterior',()=>{s.page--;paintList();},'license-page'),next=button('Siguiente',()=>{s.page++;paintList();},'license-page');prev.disabled=s.page<=1;next.disabled=s.page>=pages;
  pager.append(prev,el('span',((s.page-1)*s.size+1)+'–'+Math.min(all.length,s.page*s.size)+' de '+all.length+' · página '+s.page+' de '+pages,'license-page-info'),next);pager.hidden=pages<=1;paintBulk();}
 await load(false);}
// Revisión de inconsistencias: cada licencia afectada con su problema, sus fechas, su estado y su historial, y la corrección manual que
// corresponda. Nada se corrige solo: la corrección pide motivo y confirmación y queda en el historial con usuario, fecha y hora.
function licenseReviewDialog(){const dialog=smallDialog('Revisar inconsistencias');dialog.classList.add('license-dialog','license-dialog-wide','license-review');
 const body=el('div',undefined,'license-review-body');dialog.append(el('p','Licencias cuyos datos no cuadran entre sí. Nada se corrige automáticamente: cada corrección la autoriza administración, con motivo, y queda en el historial con tu usuario, la fecha y la hora.','license-hint'),body);
 const after=async()=>{await paint();licenseReloadAll();};
 async function paint(){body.replaceChildren(el('p','Cargando…','system-muted'));let rows;try{rows=(await api('/api/licenses/units?state=revision')).rows;}catch(error){body.replaceChildren(el('p',error.message,'empty-module'));return;}
  body.replaceChildren();if(!rows.length){body.append(el('p','No quedan licencias con datos inconsistentes.','empty-module'));return;}body.append(el('p',rows.length+(rows.length===1?' licencia afectada':' licencias afectadas'),'license-count'));
  for(const row of rows){const card=el('article',undefined,'license-review-item'),top=el('header');top.append(el('strong',row.code),el('span',row.product),licenseBadge(row.state,row.state_label));card.append(top);
   const problems=el('ul',undefined,'license-review-problems');for(const text of row.issues)problems.append(el('li',text));card.append(problems);
   const facts=el('dl',undefined,'license-review-facts');for(const[label,value]of [['Estado registrado',({disponible:'Disponible (sin vender)',reservada:'Reservada',entregada:'Entregada',vencida:'Vencida en inventario',anulada:'Anulada'})[row.status]||row.status],['Cliente',row.client||'Sin asignar'],['Fecha de compra',licenseDay(row.purchased_at)||'Sin indicar'],['Fecha de registro',row.created_at?formatOrderDate(row.created_at):'—'],['Fecha de entrega',row.delivered_at?licenseDay(row.delivered_at.slice(0,10)):'No entregada'],['Activación registrada',licenseDay(row.activated_at)||(row.activated?'Marcada sin fecha':'—')],['Vencimiento registrado',licenseDay(row.expires_at)||'—']]){const item=el('div');item.append(el('dt',label),el('dd',value));facts.append(item);}card.append(facts);
   const history=el('div',undefined,'license-review-history');history.hidden=true;const actions=el('div',undefined,'license-row-actions');
   const showHistory=button('Ver historial',async()=>{if(!history.hidden){history.hidden=true;showHistory.textContent='Ver historial';return;}history.hidden=false;showHistory.textContent='Ocultar historial';history.replaceChildren(el('p','Cargando…','system-muted'));try{const result=await api('/api/licenses/history?unit='+row.id);const list=el('ol',undefined,'license-detail-history');for(const item of result.rows)list.append(el('li',formatOrderDate(item.created_at)+' · '+(item.actor||'Sistema')+' · '+item.detail));history.replaceChildren(result.rows.length?list:el('p','Sin movimientos.','system-muted'));}catch(error){history.replaceChildren(el('p',error.message,'system-muted'));}},'text-action');
   actions.append(showHistory,button('Ver detalles',()=>licenseView(row.id,row,after),'text-action'));
   const stock=['disponible','vencida'].includes(row.status)&&(row.activated||row.activated_at);
   if(stock)actions.append(button('Retirar activación',()=>licenseFormDialog('Corregir '+row.code,form=>{form.append(el('p','Se retirará la activación registrada ('+(licenseDay(row.activated_at)||'sin fecha')+') de esta licencia en inventario y se recalculará el vencimiento. La activación real se registrará al entregarla. El valor anterior, el motivo y tu usuario quedan en el historial.','license-hint wide'));licenseField(form,'Motivo de la corrección *','reason','',{max:300,wide:true,required:true,placeholder:'Ej.: se registró la fecha de activación por error al cargar el lote'});},
    async(form,dialog)=>{if(await confirmClose({title:'¿Retirar la activación de '+row.code+'?',text:'La licencia quedará como disponible y sin activar. El cambio queda registrado con tu usuario, fecha y hora.',keep:'Volver',discard:'Retirar activación'})!=='discard')throw Object.assign(new Error(''),{cancelled:true});
     await api('/api/licenses/units/'+row.id,{action:'retire_activation',reason:form.elements.reason.value});dialog.dataset.dirty='';dialog.close();toast('Corrección registrada en el historial de '+row.code+'.','success');after();},'Retirar activación'),'secondary'));
   else if(['entregada','reservada'].includes(row.status)&&!row.renewed_to&&(!row.activated||!row.activated_at))actions.append(button('Confirmar activación',()=>licenseActivateDialog(row,after),'secondary'));
   else if(!['entregada','anulada'].includes(row.status))actions.append(button('Editar',()=>licenseEditDialog(row,after),'secondary'));
   card.append(actions,history);body.append(card);}}
 paint();}
// ADI Duplicate Protection Pro · revisión del inventario guardado: informe de solo lectura (no corrige nada) sin credenciales.
async function licenseDuplicatesDialog(){const dialog=smallDialog('Revisión de duplicados');dialog.classList.add('license-dialog','license-dialog-wide','license-dupes');
 const body=el('div',undefined,'license-dupes-body');dialog.append(el('p','Busca seriales, archivos y códigos repetidos, cuentas usadas en varios productos, entregas en conflicto y errores de stock. Es solo un informe: no modifica ningún registro.','license-hint'),body);body.append(el('p','Analizando el inventario…','system-muted'));
 let report;try{report=await api('/api/licenses/duplicates');}catch(error){body.replaceChildren(el('p',error.message,'empty-module'));return;}
 body.replaceChildren();const head=el('div',undefined,'license-dupes-summary');head.dataset.level=report.total?'amber':'green';head.append(el('strong',report.total?(report.total===1?'1 hallazgo para revisar':report.total+' hallazgos para revisar'):'Sin duplicados ni errores de stock detectados'),el('small','Análisis del '+formatOrderDate(report.checked_at)));body.append(head);
 const sections=[['delivered','Entregas en conflicto','El mismo serial o archivo figura entregado más veces de las que permite la licencia.','red'],['serials','Seriales duplicados','La misma clave registrada en varias licencias.','red'],['files','Archivos de licencia repetidos','El mismo archivo en varias licencias.','red'],
  ['codes','Identificadores del fabricante repetidos','El mismo código en varias licencias del mismo producto.','amber'],['accounts','Cuentas en diferentes productos','El mismo usuario de activación en licencias de productos distintos.','amber']];
 const unitLine=item=>{const li=el('li');li.append(el('span',[item.code,item.product,item.state_label,item.hint,'registrada el '+licenseDay(String(item.created_at||'').slice(0,10))].filter(Boolean).join(' · ')),button('Ver registro',()=>licenseView(item.unit_id),'text-action'));if(item.problem)li.prepend(el('b',item.problem+' '));return li;};
 for(const[key,title,help,level]of sections){const groups=report[key]||[];if(!groups.length)continue;const box=el('section',undefined,'license-dupes-section');box.dataset.level=level;box.append(el('h3',title+' ('+groups.length+')'),el('p',help,'license-hint'));
  for(const group of groups){const list=el('ul',undefined,'license-dupes-group');for(const item of group)list.append(unitLine(item));box.append(list);}body.append(box);}
 for(const[key,title,help]of [['stock','Posibles errores de stock','Estados que no cuadran con sus vínculos (cliente, venta o entrega).'],['unreadable','Credenciales ilegibles','No se pudieron verificar con la clave de cifrado actual.']]){const items=report[key]||[];if(!items.length)continue;const box=el('section',undefined,'license-dupes-section');box.dataset.level='amber';box.append(el('h3',title+' ('+items.length+')'),el('p',help,'license-hint'));const list=el('ul',undefined,'license-dupes-group');for(const item of items)list.append(unitLine(item));box.append(list);body.append(box);}}
// Ventana de detalles por secciones: producto, información comercial, activación y vigencia, credenciales protegidas e historial.
// 1.5.290 · Expediente de la licencia en un panel lateral: estados separados (inventario, activación y vigencia) con semáforo,
// seguimiento comercial de la renovación, contacto, dispositivos registrados, renovaciones anteriores e historial. Las credenciales siguen
// ocultas: se muestran una a una, con registro. Cada cambio se guarda en el servidor y el expediente se vuelve a leer.
const licenseLights={verde:'Activa',amarillo:'Próxima a vencer',rojo:'Vencida',gris:'Sin activar o sin fecha aplicable'};
function licenseLight(axes){const dot=el('span','','license-light');dot.dataset.light=axes?.light||'gris';dot.title=licenseLights[axes?.light]||'';dot.setAttribute('aria-hidden','true');return dot;}
async function licenseView(id,known,refresh){
 let data;try{data=await api(licenseCostQ('/api/licenses/units/'+id+'/dossier'));}catch(error){toast(error.message,'error');return;}
 const dialog=smallDialog('Licencia '+data.unit.code);dialog.classList.add('license-dialog','license-detail','license-drawer');dialog.setAttribute('aria-label','Expediente de la licencia '+data.unit.code);
 const body=el('div',undefined,'license-detail-body');dialog.append(body);let busy=false;
 dialog.addEventListener('cancel',event=>{if(busy)event.preventDefault();});
 const reload=async(message)=>{if(message)toast(message,'success');const top=dialog.scrollTop;try{data=await api(licenseCostQ('/api/licenses/units/'+id+'/dossier'));}catch(error){toast(error.message,'error');return;}paint();dialog.scrollTop=top;refresh&&refresh();licenseReloadAll();};
 // Envío protegido: un solo envío a la vez (doble clic), errores en el propio formulario y el expediente se relee al terminar.
 const submitTo=(form,msg,run)=>{form.onsubmit=async event=>{event.preventDefault();if(busy)return;busy=true;const save=form.querySelector('button[type=submit]');if(save)save.disabled=true;msg.textContent='';
   try{const text=await run();await reload(text);}catch(error){msg.textContent=error.message;for(const key of Object.keys(error.fields||{}))form.elements[key]?.setAttribute('aria-invalid','true');}finally{busy=false;if(save&&save.isConnected)save.disabled=false;}};};
 function paint(){const row=data.unit,ax=row.axes||{};body.replaceChildren();
  const product=(licenseMeta?.products||[]).find(item=>item.id===row.product_id)||{id:row.product_id,name:row.product,category:'licencia'};
  const head=el('header',undefined,'license-detail-head'),title=el('div');title.append(el('strong',row.product),el('small',[row.manufacturer||row.brand,row.code].filter(Boolean).join(' · ')));head.append(catalogLogo(product,{},'catalog-logo license-logo'),title,licenseBadge(row.state,row.state_label));body.append(head);
  // Tres estados que no se contradicen: cada uno mira su propio dato.
  const axes=el('div',undefined,'license-axes');for(const[label,value,kind]of [['Inventario',ax.inventory_label,'inv'],['Activación',ax.activation_label,'act'],['Vigencia',ax.validity_label,'val']]){const box=el('div',undefined,'license-axis');box.dataset.kind=kind;if(kind==='val')box.append(licenseLight(ax));box.append(el('small',label),el('strong',value||'—'));axes.append(box);}
  if(ax.days_left!==null&&ax.days_left!==undefined){const box=el('div',undefined,'license-axis');box.append(el('small','Tiempo restante'),el('strong',ax.days_left<0?'Vencida hace '+(-ax.days_left)+' d':ax.days_left===0?'Vence hoy':ax.days_left+' días'));axes.append(box);}
  body.append(axes);
  // 1.5.295 · Resumen de la licencia: código, cliente e identificación, activación, vencimiento, días restantes, porcentaje de vigencia
  // (sobre el período contratado; sin porcentaje en perpetuas o sin activar) y dispositivos autorizados. Todo sale de los datos guardados.
  const summary=el('section',undefined,'license-summary');summary.setAttribute('aria-label','Resumen de la licencia');const facts=el('dl');
  for(const[label,value]of [['Código',row.code],['Cliente',row.client||'Sin asignar'],['Identificación',licenseDocLabel(row.client_document_type,row.client_identification)||'—'],['Activación',row.activated_at?licenseDay(row.activated_at):'Pendiente de confirmar'],
    ['Vencimiento',row.expires_at?licenseDay(row.expires_at):row.duration==='perpetua'?'No vence (perpetua)':'Se calcula al activar'],['Días restantes',ax.days_left===null||ax.days_left===undefined?'—':ax.days_left<0?'Vencida hace '+(-ax.days_left)+' d':String(ax.days_left)],
    ['Dispositivos autorizados',row.devices?String(row.devices):'Sin límite registrado']]){const d=el('div');d.append(el('dt',label),el('dd',value));facts.append(d);}
  const meter=el('div',undefined,'license-summary-meter');meter.append(el('span','Vigencia','license-summary-label'),licenseMeter(row,false));summary.append(facts,meter);body.append(summary);
  // 1.5.291 · Ciclo de vida: Disponible → Reservada → Vendida → Entregada → Activada → Vencida (o Renovada / Anulada).
  const steps=['disponible','reservada','vendida','entregada','activada','vencida'],stepper=el('ol',undefined,'license-stepper'),at=steps.indexOf(row.stage);stepper.setAttribute('aria-label','Ciclo de vida: '+(row.stage_label||''));
  for(const[i,key]of steps.entries()){const li=el('li',data.stages?.[key]||key);li.dataset.state=at<0?'off':i<at?'done':i===at?'now':'next';if(i===at)li.setAttribute('aria-current','step');stepper.append(li);}
  if(at<0){const li=el('li',row.stage_label||'');li.dataset.state='now';li.dataset.special=row.stage;stepper.append(li);}body.append(stepper);
  const dates=el('dl',undefined,'license-dates');const exp=row.expiry||{};
  for(const[label,value]of [['Adquisición',row.purchased_at?licenseDay(row.purchased_at):'Sin indicar'],['Venta',row.sold_at?licenseDay(row.sold_at.slice(0,10))+(row.sale?' · '+row.sale.code:''):'—'],['Activación',row.activated_at?licenseDay(row.activated_at):'Pendiente de confirmar'],
    [exp.kind==='estimada'?'Vencimiento estimado':'Vencimiento',exp.kind==='real'?licenseDay(exp.date)+' (real)':exp.kind==='estimada'?licenseDay(exp.date)+' (estimado si se activa hoy; no se guarda)':exp.kind==='no_aplica'?'No aplica (perpetua)':'Pendiente: se calcula al activar']]){const box=el('div');box.append(el('dt',label),el('dd',value));if(label.startsWith('Vencimiento'))box.dataset.kind=exp.kind||'';dates.append(box);}
  body.append(dates);
  if(row.issues?.length){const alert=el('div',undefined,'license-alert');alert.append(el('strong','Datos para revisión administrativa: '),document.createTextNode(row.issues.join(' ')+' No se corrigen automáticamente; usa «Editar» si corresponde (queda en el historial).'));body.append(alert);}
  const actions=el('div',undefined,'license-card-actions license-detail-actions');for(const item of licenseActionList(row,()=>reload()).filter(item=>!['Ver detalles','Historial'].includes(item.label)))actions.append(button(item.label,()=>{if(['Editar','Asignar o entregar','Confirmar activación','Renovar'].includes(item.label))dialog.close();item.run();},item.kind==='danger'?'text-action license-danger':'secondary'));body.append(actions);
  if(data.cycle)paintCycle();
  paintWarranty();paintIncidents();
  const section=(title,pairs,extra)=>{const box=el('section',undefined,'license-detail-section');box.append(el('h3',title));const dl=el('dl');for(const[label,value]of pairs){if(value===''||value===null||value===undefined)continue;const row=el('div');row.append(el('dt',label),el('dd',String(value)));dl.append(row);}box.append(dl);if(extra)box.append(extra);body.append(box);return box;};
 const grid=el('div',undefined,'license-detail-grid');body.append(grid);const into=box=>{grid.append(box);return box;};
 into(section('Información del producto',[['Producto',row.product],['Fabricante',row.manufacturer||row.brand],['Tipo',row.kind_label],['Versión o edición',row.edition],['Tipo de licencia',row.license_type],['Versión',row.version],['Duración',row.term||licenseMeta?.durations?.[row.duration]],['Dispositivos autorizados',row.devices]]));
 into(section('Información comercial',[['Fecha de compra',licenseDay(row.purchased_at)||'Sin indicar'],['Fecha de registro',row.created_at?formatOrderDate(row.created_at):''],['Proveedor',row.batch_supplier],['Factura',row.invoice],['Costo de adquisición',licenseShowCosts?(row.unit_cost_cents!==null&&row.unit_cost_cents!==undefined?licenseMoney(row.unit_cost_cents):'Sin costo registrado'):LICENSE_MASK],['Cliente asignado',row.client||'Sin asignar'],['Venta',row.sale_code],['Estado del pago',row.sale_payment?licensePaymentLabels[row.sale_payment]:''],['Orden',row.order_code],['Presupuesto',row.quote_code]],row.has_receipt?Object.assign(el('a','Ver comprobante de compra','text-action'),{href:'/api/licenses/batches/'+row.batch_id+'/receipt',target:'_blank',rel:'noopener'}):null));
 into(section('Activación y vigencia',[['Fecha de entrega',row.delivered_at?licenseDay(row.delivered_at.slice(0,10)):'No entregada'],['Activación real',row.activated_at?licenseDay(row.activated_at):(['entregada','reservada'].includes(row.status)?'Pendiente de activación':'—')],['Vencimiento',row.expires_at?licenseDay(row.expires_at):row.duration==='perpetua'?'No aplica (perpetua)':'Se calculará al activar'],['Días restantes',row.days_left===null||row.days_left===undefined?'':row.days_left],['Período',row.term_days?row.term_days+' días':''],['Renovaciones',row.renewals||'']],licenseMeter(row,false)));
 const secret=section('Credenciales',[]);secret.append(el('p','Protegidas. Solo administración puede verlas y cada consulta queda registrada.','license-hint'),button('Mostrar credenciales',async()=>{try{const view=licenseSecretList(await licenseReveal(row.id),row.id);secret.querySelector('.license-secret-view')?.remove();secret.append(view);setTimeout(()=>{if(view.isConnected)view.replaceWith(el('p','Credenciales ocultas de nuevo.','license-hint'));},60000);}catch(error){toast(error.message,'error');}},'secondary'));into(secret);
 if(row.instructions||row.download_url||row.notes)section('Instrucciones y observaciones',[['Enlace de descarga',row.download_url],['Instrucciones',row.instructions],['Observaciones',row.notes]]);
  paintDevices();paintRenewals();
  if(row.client_id&&row.status==='entregada')body.append(lic5WhatsApp('licencia',row.id));
  const history=section('Historial cronológico',[]);if(!data.history.length)history.append(el('p','Sin movimientos.','system-muted'));else{const list=el('ol',undefined,'license-detail-history');for(const item of data.history.slice(0,40))list.append(el('li',formatOrderDate(item.created_at)+' · '+(item.actor||'Sistema')+' · '+item.detail));history.append(list);}}
 // Seguimiento comercial del ciclo actual: estado, contacto y registro (aceptar no renueva: la vigencia cambia solo con «Renovar»).
 function paintCycle(){const cyc=data.cycle,box=el('section',undefined,'license-detail-section license-cycle');box.append(el('h3','Seguimiento de la renovación'));
  const top=el('div',undefined,'license-cycle-top'),badge=el('span',cyc.status_label,'license-follow');badge.dataset.status=cyc.status;top.append(badge,el('span','Ciclo que vence el '+licenseDay(cyc.expires_at),'license-hint'));if(cyc.next_contact)top.append(el('span','Próximo contacto: '+licenseDay(cyc.next_contact),'license-next'));box.append(top);
  const contact=el('div',undefined,'license-contact'),c=data.contact||{};
  if(c.phone){const a=el('a',undefined,'secondary license-contact-btn');a.href='tel:'+c.phone.replace(/[^\d+]/g,'');a.append(systemIcon('M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6A19.79 19.79 0 0 1 2.12 4.18 2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z'),el('span','Llamar'));contact.append(a);}
  if(c.whatsapp&&data.unit.order_id&&typeof waCenter==='function'){const b=button('',()=>waCenter('orden',data.unit.order_id,{preferred:'licencia_renovacion'}),'secondary license-contact-btn');b.append(systemIcon('M7.9 20A9 9 0 1 0 4 16.1L2 22z'),el('span','WhatsApp Business'));contact.append(b);}
  if(c.whatsapp){const a=el('a',undefined,'secondary license-contact-btn');a.href='https://wa.me/'+c.whatsapp;a.target='_blank';a.rel='noopener noreferrer';a.append(systemIcon('M7.9 20A9 9 0 1 0 4 16.1L2 22z'),el('span','Chat manual'));contact.append(a);}
  if(c.email){const a=el('a',undefined,'secondary license-contact-btn');a.href='mailto:'+c.email;a.append(systemIcon(licenseIcons.mail),el('span','Correo'));contact.append(a);}
  if(contact.childElementCount){box.append(contact,el('p','WhatsApp Business envía la plantilla aprobada con confirmación; el chat manual, el teléfono y el correo abren tu aplicación y no envían nada solos.','license-hint'));}else box.append(el('p','El cliente no tiene teléfono ni correo registrados.','license-hint'));
  if(!data.ready.followups)box.append(el('p','El seguimiento comercial estará disponible cuando se aplique la actualización de la base de datos.','license-hint'));
  else{const form=el('form',undefined,'license-cycle-form'),msg=el('p','','license-form-error');msg.setAttribute('role','alert');form.noValidate=true;
   const pick=(label,name,options,value)=>{const box2=el('label');const s=el('select');s.name=name;for(const[v,t]of options){const o=el('option',t);o.value=v;s.append(o);}if(value!==undefined)s.value=value;box2.append(el('span',label),s);form.append(box2);return s;};
   const status=pick('Estado','status',Object.entries(data.statuses).filter(([k])=>k!=='completado'),cyc.status==='sin_contactar'?'contactado':cyc.status);
   pick('Canal','channel',[['',' — '],...Object.entries(data.channels)],cyc.last?.channel||'');
   const noteBox=el('label',undefined,'wide'),note=el('textarea');note.name='note';note.maxLength=1000;note.rows=2;note.placeholder='Qué se habló (sin claves ni contraseñas)';noteBox.append(el('span','Nota'),note);form.append(noteBox);
   const nextBox=el('label'),next=el('input');next.type='date';next.name='next_contact';next.min=licenseToday();nextBox.append(el('span','Próximo contacto'),next);form.append(nextBox);
   const save=el('button','Registrar seguimiento','primary');save.type='submit';const row2=el('div',undefined,'license-form-actions wide');row2.append(save);form.append(msg,row2);
   status.onchange=()=>{nextBox.hidden=status.value==='rechazado';};
   submitTo(form,msg,async()=>{const out=await api('/api/licenses/units/'+id,{action:'followup',status:status.value,channel:form.elements.channel.value,note:note.value.trim(),next_contact:status.value==='rechazado'?'':next.value});
    return out.duplicate?'Ese seguimiento ya estaba registrado.':status.value==='aceptado'?'Aceptación registrada. Para actualizar la vigencia, usa «Renovar» con la fecha efectiva.':'Seguimiento registrado.';});
   box.append(form);}
  const past=(data.followups||[]);if(past.length){const list=el('ol',undefined,'license-detail-history license-follow-list');for(const f of past.slice(0,20)){const li=el('li');const b=el('span',f.status_label,'license-follow');b.dataset.status=f.status;li.append(b,document.createTextNode(' '+formatOrderDate(f.created_at)+' · '+(f.actor||'Sistema')+(f.channel_label?' · '+f.channel_label:'')+(f.note?' · '+f.note:'')+(f.next_contact?' · próximo contacto '+licenseDay(f.next_contact):'')+(f.expires_at!==data.cycle.expires_at?' · ciclo '+licenseDay(f.expires_at):'')));list.append(li);}box.append(list);}
  body.append(box);}
 // Incidencias de activación y reemplazo atómico por otra licencia disponible del mismo producto.
 // License Recovery Center 2.0 · garantía y casos: el reemplazo aprobado no genera venta ni cobro.
 function paintWarranty(){const w=data.warranty,row=data.unit;if(!w||!(w.ready||row.status==='entregada'))return;const box=el('section',undefined,'license-detail-section license-warranty');box.append(el('h3','Garantía'));
  if(!w.ready){box.append(el('p','La garantía estará disponible cuando se aplique la migración 139 desde Sistema.','license-hint'));body.append(box);return;}
  const g=w.warranty;
  if(g){const tag=el('span',g.active?'Vigente · '+g.days_left+(g.days_left===1?' día':' días'):'No vigente','license-warranty-tag');tag.dataset.state=g.active?'ok':'off';box.append(tag,el('p','Del '+licenseDay(g.starts_on)+' al '+licenseDay(g.effective_end)+(g.effective_end!==g.ends_on?' (vencimiento de la licencia)':g.basis==='entrega'?' (se ajusta al activarla)':'')+(g.origin_unit_id!==row.id?' · heredada de '+g.origin_code:'')+'.','license-hint'));
   const terms=el('details');terms.append(el('summary','Qué cubre y qué no'),el('p',g.coverage),el('p',g.exclusions));box.append(terms);}
  else box.append(el('p',w.policy?'Esta licencia no tiene garantía registrada.':'Aún no hay una política de garantía publicada.','license-hint'));
  if(w.cases.length){const ul=el('ul',undefined,'license-device-list');for(const x of w.cases){const li=el('li'),t=el('div');t.append(el('strong',x.code+' · '+x.kind_label+' · '+x.status_label),el('small',formatOrderDate(x.opened_at)+' · '+x.opened_name+' · '+x.detail+(x.decided_at?' → '+x.decision_note+(x.replacement_code?' (nueva: '+x.replacement_code+', sin costo)':'')+' · '+x.decided_name+' '+formatOrderDate(x.decided_at):'')));li.append(t);
    if(x.status==='abierto'){const f=el('form',undefined,'license-inline-form'),m=el('p','','license-form-error'),note=el('input'),pick=el('select');note.maxLength=500;note.name='note';note.placeholder='Motivo de la decisión';note.setAttribute('aria-label','Motivo de la decisión del caso '+x.code);pick.setAttribute('aria-label','Decisión del caso '+x.code);
     if(data.can_replace)pick.add(new Option('Aprobar y reemplazar sin costo','aprobado'));pick.add(new Option('Rechazar','rechazado'));const ok=el('button','Registrar decisión','primary');ok.type='submit';f.append(pick,note,ok,m);
     submitTo(f,m,async()=>{const yes=pick.value==='aprobado';if(await confirmClose({title:yes?'¿Aprobar la garantía y reemplazar '+row.code+'?':'¿Rechazar el caso '+x.code+'?',text:yes?'Se entrega otra licencia del mismo producto sin venta ni cobro; '+row.code+' queda anulada.':'La decisión queda registrada y no se puede cambiar.',keep:'Volver',discard:yes?'Aprobar y reemplazar':'Rechazar',danger:!yes})!=='discard')return '';
      const out=await api('/api/licenses/units/'+id,{action:'warranty_decide',case:String(x.id),decision:pick.value,note:note.value.trim()});return yes?'Garantía aprobada. Nueva licencia: '+out.new_code+'.':'Caso rechazado.';});li.append(f);
     if(!data.can_replace)li.append(el('small','Para aprobarlo hace falta otra licencia disponible del mismo producto.'));}ul.append(li);}box.append(ul);}
  if(g?.active&&!w.cases.some(x=>x.status==='abierto')){const f=el('form',undefined,'license-inline-form'),m=el('p','','license-form-error'),kind=el('select'),detail=el('input');kind.setAttribute('aria-label','Motivo del caso de garantía');for(const[k,v]of Object.entries(w.kinds))kind.add(new Option(v,k));detail.name='detail';detail.maxLength=1000;detail.placeholder='Qué ocurrió (sin claves ni contraseñas)';detail.setAttribute('aria-label','Detalle del caso de garantía');const ok=el('button','Abrir caso de garantía','secondary');ok.type='submit';f.append(kind,detail,ok,m);
   submitTo(f,m,async()=>{const out=await api('/api/licenses/units/'+id,{action:'warranty_open',kind:kind.value,detail:detail.value.trim()});return 'Caso '+out.code+' registrado.';});box.append(f);}
  box.append(button(w.policy?'Actualizar política de garantía':'Publicar política de garantía',()=>licenseWarrantyPolicy(w,()=>reload('Política de garantía publicada.')),'text-action'));body.append(box);}
 function paintIncidents(){const row=data.unit,list=data.incidents||[];if(!['entregada','reservada'].includes(row.status)&&!list.length)return;const box=el('section',undefined,'license-detail-section license-incidents');box.append(el('h3','Incidencias y reemplazos'));
  if(!data.ready.incidents){box.append(el('p','Las incidencias estarán disponibles cuando se aplique la actualización de la base de datos.','license-hint'));body.append(box);return;}
  const ul=el('ul',undefined,'license-device-list');for(const x of list){const li=el('li');li.dataset.removed=String(x.status==='resuelta');const t=el('div');t.append(el('strong',x.kind_label+' · '+(x.status==='abierta'?'Abierta':'Resuelta')),el('small',formatOrderDate(x.opened_at)+' · '+(x.opened_name||'Sistema')+' · '+x.detail+(x.status==='resuelta'?' → '+x.resolution+(x.replacement_code?' (nueva: '+x.replacement_code+')':'')+' · '+(x.resolved_name||'')+' '+formatOrderDate(x.resolved_at):'')));li.append(t);
   if(x.status==='abierta'){const rs=button('Resolver',()=>{const form=el('form',undefined,'license-inline-form'),msg=el('p','','license-form-error'),text=el('input');text.name='resolution';text.maxLength=1000;text.placeholder='Cómo se resolvió';text.setAttribute('aria-label','Cómo se resolvió la incidencia');const ok=el('button','Registrar solución','secondary');ok.type='submit';form.append(text,ok,msg);rs.replaceWith(form);text.focus();
     submitTo(form,msg,async()=>{await api('/api/licenses/units/'+id,{action:'incident_resolve',incident:String(x.id),resolution:text.value.trim()});return 'Incidencia resuelta.';});},'text-action');li.append(rs);}ul.append(li);}
  if(!list.length)ul.append(el('li','Sin incidencias.','system-muted'));box.append(ul);
  if(['entregada','reservada'].includes(row.status)&&!row.renewed_to){const form=el('form',undefined,'license-inline-form'),msg=el('p','','license-form-error'),kind=el('select'),detail=el('input');kind.name='kind';kind.setAttribute('aria-label','Tipo de incidencia');for(const[k,v]of Object.entries(data.incident_kinds||{}))kind.add(new Option(v,k));
   detail.name='detail';detail.maxLength=1000;detail.placeholder='Qué ocurrió (sin claves ni contraseñas)';detail.setAttribute('aria-label','Qué ocurrió');const ok=el('button','Registrar incidencia','secondary');ok.type='submit';form.append(kind,detail,ok,msg);
   submitTo(form,msg,async()=>{const out=await api('/api/licenses/units/'+id,{action:'incident_open',kind:kind.value,detail:detail.value.trim()});return out.duplicate?'Esa incidencia ya estaba registrada.':'Incidencia registrada.';});box.append(form);
   if(data.can_replace){const open=list.find(x=>x.status==='abierta');const rp=button('Reemplazar por otra licencia disponible',()=>{const f=el('form',undefined,'license-inline-form'),m=el('p','','license-form-error'),reason=el('input');reason.name='reason';reason.maxLength=500;reason.placeholder='Motivo del reemplazo';reason.setAttribute('aria-label','Motivo del reemplazo');const go=el('button','Confirmar reemplazo','primary');go.type='submit';f.append(reason,go,m);rp.replaceWith(f);reason.focus();
     submitTo(f,m,async()=>{if(await confirmClose({title:'¿Reemplazar '+row.code+'?',text:'Se toma otra licencia disponible del mismo producto para el mismo cliente; '+row.code+' queda anulada y no vuelve al inventario. Todo queda en el historial.',keep:'Volver',discard:'Reemplazar',plain:true})!=='discard')return '';
      const out=await api('/api/licenses/units/'+id,{action:'replace',reason:reason.value.trim(),incident:open?String(open.id):''});return 'Reemplazada por '+out.new_code+'.';});},'secondary');box.append(rp);}
   else box.append(el('p','Para reemplazarla hace falta otra licencia disponible del mismo producto en el inventario.','license-hint'));}
  body.append(box);}
 function paintDevices(){const row=data.unit,box=el('section',undefined,'license-detail-section license-devices');const allowed=row.devices;box.append(el('h3','Dispositivos registrados'+(allowed?' ('+data.devices_active+' de '+allowed+')':' ('+data.devices_active+')')));
  if(!data.ready.devices){box.append(el('p','El registro de dispositivos estará disponible cuando se aplique la actualización de la base de datos.','license-hint'));body.querySelector('.license-detail-grid').append(box);return;}
  const list=el('ul',undefined,'license-device-list');for(const d of data.devices){const li=el('li');li.dataset.removed=String(!!d.removed_at);const text=el('div');text.append(el('strong',d.label),el('small',(d.serial?'Serie '+d.serial+' · ':'')+'Registrado por '+(d.added_name||'Sistema')+' · '+formatOrderDate(d.added_at)+(d.removed_at?' · Retirado: '+d.removed_reason+' ('+(d.removed_name||'Sistema')+', '+formatOrderDate(d.removed_at)+')':'')));li.append(text);
   if(!d.removed_at){const rm=button('Retirar',()=>{const form=el('form',undefined,'license-inline-form'),msg=el('p','','license-form-error'),reason=el('input');reason.name='reason';reason.maxLength=300;reason.placeholder='Motivo del retiro';reason.setAttribute('aria-label','Motivo del retiro de '+d.label);const ok=el('button','Confirmar retiro','secondary');ok.type='submit';form.append(reason,ok,msg);rm.replaceWith(form);reason.focus();
     submitTo(form,msg,async()=>{await api('/api/licenses/units/'+id,{action:'device_remove',device:String(d.id),reason:reason.value.trim()});return 'Equipo retirado. Queda en el historial.';});},'text-action license-danger');li.append(rm);}list.append(li);}
  if(!data.devices.length)list.append(el('li','Sin equipos registrados.','system-muted'));box.append(list);
  if(['entregada','reservada'].includes(row.status)&&(!allowed||data.devices_active<allowed)){const form=el('form',undefined,'license-inline-form'),msg=el('p','','license-form-error'),label=el('input'),serial=el('input');label.name='label';label.maxLength=120;label.placeholder='Equipo (por ejemplo: Portátil HP de recepción)';label.setAttribute('aria-label','Equipo');serial.name='serial';serial.maxLength=80;serial.placeholder='Serie (opcional)';serial.setAttribute('aria-label','Serie del equipo');
   const ok=el('button','Registrar equipo','secondary');ok.type='submit';form.append(label,serial,ok,msg);submitTo(form,msg,async()=>{await api('/api/licenses/units/'+id,{action:'device_add',label:label.value.trim(),serial:serial.value.trim()});return 'Equipo registrado.';});box.append(form);}
  body.querySelector('.license-detail-grid').append(box);}
 function paintRenewals(){const box=el('section',undefined,'license-detail-section');box.append(el('h3','Renovaciones anteriores'));if(!data.renewals.length)box.append(el('p','Sin renovaciones registradas.','system-muted'));
  else{const list=el('ol',undefined,'license-detail-history');for(const r of data.renewals)list.append(el('li',formatOrderDate(r.created_at)+' · '+(r.by_name||'Sistema')+' · vencía '+(r.previous_expires_at?licenseDay(r.previous_expires_at):'—')+' → nueva vigencia '+licenseDay(r.starts_at)+' – '+licenseDay(r.expires_at)+(r.new_code?' · nueva clave '+r.new_code:' · misma clave')));box.append(list);}
  body.querySelector('.license-detail-grid').append(box);}
 paint();}
function licenseSecretList(credentials,unitId){const list=el('dl',undefined,'license-secret-view');for(const item of credentials){const box=el('div'),dd=el('dd');
  if(item.file)dd.append(el('code',item.value),button('Descargar',()=>licenseFileDownload(unitId),'text-action'));
  else dd.append(el('code',item.value),button('Copiar',async()=>{try{await navigator.clipboard.writeText(item.value);toast('Copiado.','success');}catch{toast('No se pudo copiar.','error');}},'text-action'));box.append(el('dt',item.label),dd);list.append(box);}return list;}
// Archivo de licencia: lo entrega el servidor solo a administración y la descarga queda en el historial. No se guarda en el navegador.
function licenseWarrantyPolicy(w,done){const base=w.policy||w.draft;
 licenseFormDialog('Política de garantía de licencias',(form)=>{form.append(el('p',(w.policy?'Publicada el '+formatOrderDate(w.policy.published_at)+' por '+w.policy.published_name+'. ':'Propuesta: revísala antes de publicarla. ')+'La garantía dura lo mismo que la licencia, hasta los meses indicados.','license-hint wide'));
  licenseField(form,'Meses de garantía *','months',String(base.months),{inputmode:'numeric',required:true});
  for(const[name,label]of[['coverage','Qué cubre *'],['exclusions','Qué no cubre *']]){const field=licenseField(form,label,name,'',{max:2000,wide:true,required:true}),area=el('textarea');area.name=name;area.rows=5;area.maxLength=2000;area.value=base[name];area.setAttribute('data-required','');field.replaceWith(area);}
  const box=el('label',undefined,'booking-consent wide'),ok=el('input');ok.type='checkbox';ok.name='confirm';box.append(ok,el('span','Confirmo que PC-DOCTOR S.A. ofrecerá esta garantía a sus clientes.'));const past=el('label',undefined,'booking-consent wide'),all=el('input');all.type='checkbox';all.name='covers_delivered';all.checked=w.policy?!!w.policy.covers_delivered:true;past.append(all,el('span','Cubrir también las licencias ya entregadas, desde su fecha de entrega o activación.'));form.append(past,box);},
 async(form,dialog)=>{const v=name=>form.querySelector('[name="'+name+'"]');await api('/api/licenses/warranty-policy',{months:v('months').value.trim(),coverage:v('coverage').value.trim(),exclusions:v('exclusions').value.trim(),covers_delivered:v('covers_delivered').checked,confirm:v('confirm').checked});dialog.dataset.dirty='';dialog.close();done();},'Publicar garantía');}
// License Management Pro 5.0 · una clave por ventana: repetir la misma solicitud no duplica ventas, entregas ni pagos.
function licenseRequestKey(){return 'lic-'+(crypto.randomUUID?.()||Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,14));}
// Consulta de credenciales con motivo obligatorio (se registra). El motivo se recuerda 5 minutos por licencia, solo en memoria.
const licenseRevealReasons=new Map();
async function licenseVaultReason(key,label='Mostrar'){const saved=licenseRevealReasons.get(key);if(saved&&saved.until>Date.now())return saved.reason;
 const reason=String(await askText('Consultar credenciales','Motivo de la consulta (mínimo 10 caracteres, sin claves)','',label,300)||'').trim();if(!reason)throw Object.assign(new Error('Consulta cancelada.'),{cancelled:true});return reason;}
function licenseVaultKeep(key,reason){licenseRevealReasons.set(key,{reason,until:Date.now()+300000});}
async function licenseReveal(unitId){const reason=await licenseVaultReason(unitId),result=await api('/api/licenses/units/'+unitId,{action:'reveal',reason});licenseVaultKeep(unitId,reason);return result.credentials;}
async function licenseFileDownload(unitId){try{const reason=await licenseVaultReason(unitId,'Descargar'),found=await api('/api/licenses/units/'+unitId,{action:'file',reason});licenseVaultKeep(unitId,reason);const bytes=Uint8Array.from(atob(found.data),ch=>ch.charCodeAt(0)),url=URL.createObjectURL(new Blob([bytes],{type:found.mime})),link=el('a');link.href=url;link.download=found.name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),4000);toast('Archivo descargado. La descarga queda registrada.','success');}catch(error){toast(error.message,'error');}}
const licenseToday=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'America/Guayaquil'}).format(new Date());
function licenseActivateDialog(row,refresh){licenseFormDialog('Confirmar activación de '+row.code,form=>{form.append(el('p','Registra la fecha real en que se activó la licencia. Órdenes Pro guarda el dato indicado; no lo verifica con los servidores del fabricante. Si la vigencia cuenta desde la activación, el vencimiento se calcula con meses de calendario.','license-hint wide'));
  const day=licenseField(form,'Fecha de activación *','activated_at',licenseToday(),{type:'date'});day.max=licenseToday();},
 async(form,dialog)=>{const result=await api('/api/licenses/units/'+row.id,{action:'activate',activated_at:form.elements.activated_at.value});dialog.close();toast('Activación registrada.'+(result.expires_at?' Vence el '+licenseDay(result.expires_at)+'.':' Sin vencimiento.'),'success');refresh&&refresh();licenseReloadAll();},'Confirmar activación');}
function licenseRenewDialog(row,refresh){const durations=licenseMeta?.durations||{mensual:'Mensual',anual:'Anual',bianual:'Bianual',trianual:'Trianual',personalizada:'Personalizada'};
 licenseFormDialog('Renovar licencia '+(row.code||''),form=>{form.append(el('p','La nueva vigencia empieza en la fecha efectiva que indiques según las condiciones del fabricante (no necesariamente el día del pago). La licencia anterior y su historial se conservan.','license-hint wide'));
  const duration=licenseField(form,'Nuevo período *','duration','anual',{select:Object.entries(durations).filter(([key])=>key!=='perpetua')}),months=licenseField(form,'Meses (personalizado)','duration_months','',{inputmode:'numeric',max:3});
  licenseField(form,'Inicio de la nueva vigencia *','starts_at',row.expires_at||'',{type:'date'});licenseField(form,'Vencimiento (solo si el proveedor fija otra fecha)','expires_at','',{type:'date'});
  licenseField(form,'Costo de la renovación (USD)','cost','',{inputmode:'decimal'});licenseField(form,'Precio de venta (USD)','price','',{inputmode:'decimal'});
  const keys=el('fieldset',undefined,'license-group wide');keys.append(el('legend','Nueva clave (solo si el fabricante entrega otra)'));licenseSecret(keys,'Clave de producto o serial','key');licenseField(keys,'Usuario (opcional)','username','',{max:300});licenseSecret(keys,'Contraseña (opcional)','password');form.append(keys);
  licenseField(form,'Observaciones','notes','',{max:300,wide:true});const paint=()=>{months.closest('label').hidden=duration.value!=='personalizada';};duration.addEventListener('change',paint);paint();},
 async(form,dialog)=>{const body={action:'renew'};for(const node of form.elements)if(node.name)body[node.name]=node.value;const result=await api('/api/licenses/units/'+row.id,body);dialog.close();toast('Licencia renovada hasta el '+licenseDay(result.expires_at)+'.','success');refresh&&refresh();licenseReloadAll();},'Renovar licencia');}
function licenseEditDialog(row,refresh){const stock=['disponible','vencida'].includes(row.status);licenseFormDialog('Editar '+row.code,form=>{const box=el('fieldset',undefined,'license-group wide');box.append(el('legend','Datos de la licencia'));form.append(box);
  if(stock&&(row.activated_at||row.activated))box.append(el('p','Esta licencia figura con activación estando en inventario (sin vender). Al guardar se retira ese dato; el cambio queda en el historial. La activación real se registra al entregarla o con «Confirmar activación».','license-alert wide'));
  for(const[key,label,type]of [['edition','Versión o edición'],['license_type','Tipo de licencia'],['manufacturer','Fabricante'],['version','Versión'],['devices','Dispositivos'],['purchased_at','Fecha de compra','date'],...(stock?[]:[['activated_at','Fecha de activación','date']]),['expires_at','Fecha de vencimiento (fecha fija)','date'],['download_url','Enlace de descarga o activación'],['instructions','Instrucciones de instalación']])
   licenseField(box,label,key,row[key]??'',{type:type||'text',textarea:key==='instructions',rows:3,max:key==='instructions'?2000:300,wide:['download_url','instructions'].includes(key)});
  // Credencial según el método del producto: solo lo que se escriba sustituye a lo guardado; el resto se conserva.
  const method=row.activation_method||'',fields=licenseMeta.activation_fields?.[method]||['key','username','password','license_code'];
  const keys=el('fieldset',undefined,'license-group wide');keys.append(el('legend','Actualizar credencial (opcional: lo que dejes vacío se conserva)'));if(method)keys.append(el('p','Método: '+licenseMeta.activation[method]+'.','license-hint wide'));
  for(const name of ['key','username','password','license_code'].filter(name=>fields.includes(name)))(['key','password','license_code'].includes(name)?licenseSecret:licenseField)(keys,licenseFieldLabels[name],name,...(name==='username'?['',{max:300}]:[]));
  if(method==='archivo')licenseField(keys,row.has_file?'Reemplazar archivo de licencia':'Archivo de licencia','file','',{type:'file',accept:(licenseMeta.file_types||[]).map(x=>'.'+x).join(','),help:'Se guarda cifrado. Si no eliges otro, se conserva el actual.'});form.append(keys);
  const why=licenseField(form,'Justificación de la coincidencia *','duplicate_reason','',{textarea:true,rows:2,max:300,wide:true,help:'Hay una posible licencia duplicada. Si es legítima, explica por qué; queda en el historial.'});why.closest('label').hidden=true;
  licenseField(form,'Observaciones','notes',row.notes||'',{max:500,wide:true});},
 async(form,dialog)=>{const body={action:'edit'};for(const node of form.elements)if(node.name&&node.type!=='file')body[node.name]=node.value;if(stock)body.activated_at='';
  const chosen=form.elements.file?.files?.[0];if(chosen){body.file=await licenseFile(chosen,licenseMeta.file_limit);body.file_name=chosen.name;}if(!String(body.duplicate_reason||'').trim())delete body.duplicate_reason;
  try{await api('/api/licenses/units/'+row.id,body);}catch(error){if(error.reason_required||error.duplicates?.level==='amber'){const label=form.elements.duplicate_reason.closest('label');label.hidden=false;form.elements.duplicate_reason.setAttribute('data-required','');const info=error.duplicates?.entries?.[0];if(info)label.querySelector('.license-field-help').textContent=Object.values(info.fields).filter(i=>i.level!=='green').map(i=>i.label+': '+i.message+(i.matches.length?' ('+i.matches.map(x=>x.code).join(', ')+')':'')).join(' ');}throw error;}
  dialog.dataset.dirty='';dialog.close();toast('Licencia actualizada.','success');refresh&&refresh();licenseReloadAll();}).classList.add('license-dialog-wide');}
async function licenseHistoryDialog(row){const dialog=smallDialog('Historial de '+row.code);dialog.classList.add('license-dialog');const wait=el('p','Cargando…','system-muted');dialog.append(wait);
 try{const data=await api('/api/licenses/history?unit='+row.id);wait.remove();if(data.renewals.length){const list=el('ul',undefined,'license-renewals');for(const r of data.renewals)list.append(el('li','Renovada por '+(r.by_name||'administración')+' el '+formatOrderDate(r.created_at)+': del '+licenseDay(r.starts_at)+' al '+licenseDay(r.expires_at)+(r.key_changed?' con clave nueva ('+(r.new_code||'')+')':'')));dialog.append(el('h3','Renovaciones'),list);}
  const events=el('ol',undefined,'license-history');for(const e of data.rows){const li=el('li');li.append(el('span',e.detail||e.event),el('small',formatOrderDate(e.created_at)+' · '+(e.actor||'Sistema')));events.append(li);}dialog.append(el('h3','Entregas, activaciones y cambios'),events);}
 catch(error){wait.textContent=error.message;}}
// Meses de calendario (31/01 + 1 mes = último día de febrero), igual que el servidor.
function licenseAddMonths(day,months){const[y,m,d]=day.split('-').map(Number),total=m-1+months,year=y+Math.floor(total/12),month=total%12+1,last=new Date(Date.UTC(year,month,0)).getUTCDate();return year+'-'+String(month).padStart(2,'0')+'-'+String(Math.min(d,last)).padStart(2,'0');}
const licenseMonths={mensual:1,anual:12,bianual:24,trianual:36};
// ---- Ventas de licencias (VLIC-AAAAMMDD-0001): independientes de las órdenes técnicas, con carrito, pagos y entrega ----------------
const licenseMethods={efectivo:'Efectivo',transferencia:'Transferencia',deposito:'Depósito',tarjeta:'Tarjeta',otro:'Otro'};
// Pago con tarjeta: crédito o débito. Con crédito, el servidor suma el recargo configurado si lo paga el cliente; aquí solo se avisa el importe.
function licenseCardKind(box,method,amount){const kind=licenseField(box,'Tipo de tarjeta *','card_kind','credito',{select:[['credito','Crédito'],['debito','Débito']]}),wrap=kind.closest('.license-field');
 const note=el('p','','license-hint wide license-surcharge');note.hidden=true;box.append(note);let sc=null;
 const paint=()=>{wrap.hidden=method.value!=='tarjeta';const today=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Guayaquil'}).format(new Date()),base=licenseCents(amount.value)||0;
  const on=!!(sc&&sc.active&&sc.payer==='cliente'&&sc.methods.includes('credito_corriente')&&(!sc.valid_from||today>=sc.valid_from)&&(!sc.valid_to||today<=sc.valid_to));
  const extra=on&&method.value==='tarjeta'&&kind.value==='credito'&&base>0?Math.round(base*sc.percent_bp/10000)+sc.fixed_cents:0;note.hidden=!extra;
  if(extra)note.textContent='Recargo por pago con tarjeta de crédito ('+(sc.percent_bp/100).toString().replace('.',',')+' %): '+licenseMoney(extra)+'. Cobra '+licenseMoney(base+extra)+' con la tarjeta; el total de la venta sube en ese valor y la factura lo incluye.';};
 method.addEventListener('change',paint);kind.addEventListener('change',paint);amount.addEventListener('input',paint);api('/api/payments/cards').then(d=>{sc=d.surcharge;paint();}).catch(()=>{});paint();return kind;}
const licenseCents=value=>{const text=String(value??'').trim().replace(',','.');return /^\d{1,7}(\.\d{1,2})?$/.test(text)?Math.round(parseFloat(text)*100):null;};
const licenseAmount=cents=>(cents/100).toFixed(2);
function licenseSaleBadge(kind,state,label){const badge=el('span',label,'license-sale-badge');badge.dataset.kind=kind;badge.dataset.state=state;return badge;}
function licenseDeliverDialog(preset){licenseAssignDialog(preset);}
// Buscador de clientes por nombre, cédula o RUC, teléfono o correo, con alta de un cliente nuevo sin salir de la venta.
function licenseClientPicker(box,onChange){let client=null;
 const pick=el('label',undefined,'license-field wide'),search=el('input'),results=el('div',undefined,'license-client-results'),card=el('div',undefined,'license-client-card'),add=button('+ Registrar nuevo cliente',()=>{
  if(typeof showClientForm!=='function')return;window.clientSavedHook=async id=>{try{const data=await api('/api/clients/'+id);choose({...data.client,id});}catch(error){toast(error.message,'error');}};showClientForm(null);},'text-action license-new-client');
 pick.append(el('span','Buscar cliente por nombre, cédula o RUC, teléfono o correo *'),search);search.type='search';search.autocomplete='off';search.placeholder='Escribe al menos 2 caracteres';search.name='client_search';
 results.setAttribute('role','listbox');results.setAttribute('aria-label','Clientes encontrados');card.hidden=true;box.append(pick,results,add,card);
 let timer=0,ask=0;search.oninput=()=>{clearTimeout(timer);const term=search.value.trim();if(term.length<2){results.replaceChildren();return;}const mine=++ask;
  timer=setTimeout(async()=>{try{const data=await api('/api/clients?size=10&q='+encodeURIComponent(term));if(mine!==ask)return;results.replaceChildren();
   for(const row of data.rows.slice(0,6)){const option=button('',()=>choose(row),'license-client-option');option.setAttribute('role','option');option.append(el('b',row.name),el('small',[row.identification,row.phone,row.email].filter(Boolean).join(' · ')));results.append(option);}
   if(!data.rows.length)results.append(el('p','Sin coincidencias. Puedes registrar un cliente nuevo.','license-hint'));}catch(error){results.replaceChildren(el('p',error.message,'license-hint'));}},250);};
 search.addEventListener('keydown',event=>{if(event.key==='ArrowDown'){const first=results.querySelector('button');if(first){event.preventDefault();first.focus();}}});
 results.addEventListener('keydown',event=>{const list=[...results.querySelectorAll('button')],at=list.indexOf(document.activeElement);if(at<0||!['ArrowDown','ArrowUp'].includes(event.key))return;event.preventDefault();(list[at+(event.key==='ArrowDown'?1:-1)]||search).focus();});
 function choose(row){client=row;results.replaceChildren();search.value='';pick.hidden=true;add.hidden=true;card.hidden=false;card.replaceChildren();const info=el('div');
  info.append(el('strong',row.name),el('small',[row.identification,row.phone].filter(Boolean).join(' · ')||'Sin identificación registrada'),el('small',row.email?'Correo: '+row.email:'Sin correo registrado: no podrá recibir el enlace privado por correo.'));
  card.append(info,button('Cambiar',()=>{client=null;card.hidden=true;pick.hidden=false;add.hidden=false;search.focus();onChange(null);},'text-action'));onChange(row);}
 return {get client(){return client;},choose,focus:()=>search.focus()};}
// «Asignar o entregar licencia»: entrega o asignación autorizada, sin venta ni cobro (las ventas se registran en el Centro de Ventas).
// El servidor elige la licencia disponible y vigente más próxima a vencer, salvo que se indique una; queda en el historial con el responsable.
function licenseAssignDialog(preset={}){const products=(licenseMeta?.products||[]).filter(item=>item.managed);let picker=null;
 const dialog=licenseFormDialog('Asignar o entregar licencia',(form,dialog,parts)=>{
  form.append(el('p','Entrega o asignación autorizada: no registra venta, precio ni cobro. Para vender una licencia usa Ventas → Nueva venta.','license-hint wide'));
  const s1=licenseSection(form,'1','Cliente');picker=licenseClientPicker(s1,()=>{parts.markDirty();paint();});
  if(preset.client)setTimeout(()=>{picker.choose(preset.client);delete dialog.dataset.dirty;},0);
  const s2=licenseSection(form,'2','Licencia');
  const product=licenseField(s2,'Producto *','product_id',String(preset.product_id||''),{select:[['','Selecciona el producto'],...products.map(item=>[String(item.id),item.name+' · '+(item.stock?.disponible||0)+' disponible'+((item.stock?.disponible||0)===1?'':'s')])],required:true,wide:true});
  if(preset.unit){product.disabled=true;s2.append(el('p','Licencia elegida: '+(preset.unit.code||'#'+preset.unit.id)+(preset.unit.expires_at?' · vence el '+licenseDay(preset.unit.expires_at):''),'license-hint wide'));}
  else s2.append(el('p','Se entrega la licencia disponible y vigente que vence primero. La clave no se muestra aquí.','license-hint wide'));
  const s3=licenseSection(form,'3','Entrega');
  const activeBox=el('label',undefined,'booking-consent wide'),active=el('input');active.type='checkbox';active.name='activated';activeBox.append(active,el('span','La licencia ya fue activada (fecha real de activación)'));s3.append(activeBox);
  const activatedAt=licenseField(s3,'Fecha de activación *','activated_at',licenseToday(),{type:'date'});activatedAt.max=licenseToday();
  const mailBox=el('label',undefined,'booking-consent wide'),send=el('input');send.type='checkbox';send.name='send_mail';send.checked=true;mailBox.append(send,el('span','Enviar al cliente el correo de entrega con su enlace privado e instrucciones'));s3.append(mailBox);
  const linkBox=el('label',undefined,'booking-consent wide'),link=el('input');link.type='checkbox';link.name='link_order';linkBox.append(link,el('span','Vincular a una orden técnica (opcional)'));s3.append(linkBox);
  const orderField=licenseField(s3,'Número de orden *','order_code','',{max:40,placeholder:'PCD-AAAAMMDD-0001',wide:true});
  const balanceBox=el('label',undefined,'booking-consent wide license-balance-accept'),balance=el('input');balance.type='checkbox';balance.name='accept_balance';balanceBox.append(balance,el('span','La orden tiene saldo pendiente: entregar igualmente (queda registrado).'));balanceBox.hidden=true;s3.append(balanceBox);
  licenseField(s3,'Observaciones','notes','',{max:300,wide:true});
  function paint(){activatedAt.closest('label').hidden=!active.checked;activatedAt.toggleAttribute('data-required',active.checked);orderField.closest('label').hidden=!link.checked;orderField.toggleAttribute('data-required',link.checked);parts.save.disabled=!picker.client;}
  for(const node of [active,link])node.addEventListener('change',paint);dialog.paint=paint;dialog.balanceBox=balanceBox;paint();setTimeout(()=>picker.focus(),0);},
 async(form,dialog)=>{const v=name=>form.elements[name],client=picker.client;if(!client)throw Object.assign(new Error('Selecciona el cliente que recibe la licencia.'),{fields:{}});
  const name=(products.find(item=>String(item.id)===v('product_id').value)||{}).name||'la licencia';
  const body={assign:true,request_key:dialog.dataset.requestKey||(dialog.dataset.requestKey=licenseRequestKey()),client_id:String(client.id),product_id:v('product_id').value,unit_id:preset.unit?String(preset.unit.id):'',order_code:v('link_order').checked?v('order_code').value.trim():'',activated:v('activated').checked,
   activated_at:v('activated').checked?v('activated_at').value:'',send_mail:v('send_mail').checked,accept_balance:v('accept_balance').checked,notes:v('notes').value.trim()};
  if(await confirmClose({title:'¿Confirmar la entrega?',text:'Se entregará '+name+' a '+client.name+' sin venta ni cobro. Quedará registrado con fecha, hora y responsable.',keep:'Revisar',discard:'Confirmar entrega'})!=='discard')throw Object.assign(new Error(''),{cancelled:true});
  let result;try{result=await api('/api/licenses/deliver',body);}catch(error){if(error.fields?.accept_balance){dialog.balanceBox.hidden=false;}throw error;}
  dialog.dataset.dirty='';dialog.close();toast('Licencia entregada a '+client.name+'.'+(body.send_mail&&result.mail!=='sent'?' El correo está pendiente: comparte el enlace desde la ventana siguiente.':''),'success');licenseShareLink(result);licenseReloadAll();},'Confirmar entrega');
 dialog.classList.add('license-dialog-wide','license-assign-dialog');return dialog;}
function licenseSaleDialog(preset={}){
 const products=(licenseMeta?.products||[]).filter(item=>item.managed);let picker=null;const cart=[];
 const dialog=licenseFormDialog('Venta de licencias',(form,dialog,parts)=>{
  form.classList.add('license-sale-form');const left=el('div',undefined,'license-sale-col'),right=el('div',undefined,'license-sale-col');form.append(left,right);
  form.append(el('p','Venta independiente: no necesita orden técnica ni datos del equipo. Las claves se reservan al registrar la venta y no se muestran aquí.','license-hint wide license-sale-intro'));
  form.prepend(form.lastChild);
  // 1. Cliente
  const s1=licenseSection(left,'1','Cliente');picker=licenseClientPicker(s1,()=>{parts.markDirty();paint();});
  if(preset.client)setTimeout(()=>{picker.choose(preset.client);delete dialog.dataset.dirty;},0);
  // 2. Productos: buscador y lista compacta con existencias
  const s2=licenseSection(left,'2','Productos'),filter=el('input'),list=el('div',undefined,'license-sale-products');filter.type='search';filter.placeholder='Filtrar productos';filter.setAttribute('aria-label','Filtrar productos');filter.name='product_filter';s2.append(filter,list);
  function paintProducts(){const term=filter.value.trim().toLowerCase();list.replaceChildren();const shown=products.filter(item=>!term||[item.name,item.brand,item.line_label].join(' ').toLowerCase().includes(term));
   if(!products.length)list.append(el('p','No hay productos de licencia configurados.','license-hint'));else if(!shown.length)list.append(el('p','Sin coincidencias.','license-hint'));
   for(const item of shown){const free=item.stock?.disponible||0,line=cart.find(row=>row.product.id===item.id),left=free-(line?line.quantity:0),row=el('div',undefined,'license-sale-product'),text=el('span');
    text.append(el('strong',item.name),el('small',[item.brand,item.duration_label,item.devices?item.devices+' disp.':''].filter(Boolean).join(' · ')),el('em',licenseMoney(item.price_cents)+' · '+(free?free+' disponible'+(free===1?'':'s'):'Agotado')));
    const plus=button(line?'+1':'Agregar',()=>addProduct(item),'secondary');plus.disabled=!item.available||left<=0;plus.setAttribute('aria-label',(line?'Sumar una unidad de ':'Agregar ')+item.name);row.append(catalogLogo(item,{},'catalog-logo license-logo'),text,plus);list.append(row);}}
  filter.addEventListener('input',paintProducts);
  // 3. Carrito y totales
  const s3=licenseSection(right,'3','Carrito'),lines=el('div',undefined,'license-cart'),totals=el('dl',undefined,'license-cart-totals');s3.append(lines,totals);
  function addProduct(item){parts.markDirty();const line=cart.find(row=>row.product.id===item.id);if(line)line.quantity=Math.min(line.quantity+1,item.stock?.disponible||1);else cart.push({product:item,quantity:1,price:licenseAmount(item.price_cents||0),discount:''});paint();}
  function paintCart(){lines.replaceChildren();if(!cart.length){lines.append(el('p','Agrega productos desde la lista.','license-hint'));return;}
   for(const line of cart){const row=el('div',undefined,'license-cart-line'),name=el('strong',line.product.name),qty=el('input'),price=el('input'),discount=el('input'),sub=el('span','','license-cart-sub'),remove=button('×',()=>{cart.splice(cart.indexOf(line),1);parts.markDirty();paint();},'icon-button license-cart-remove');
    qty.type='number';qty.min='1';qty.max=String(line.product.stock?.disponible||1);qty.value=String(line.quantity);qty.setAttribute('aria-label','Cantidad de '+line.product.name);
    price.inputMode='decimal';price.value=line.price;price.setAttribute('aria-label','Precio unitario de '+line.product.name);discount.inputMode='decimal';discount.placeholder='0,00';discount.value=line.discount;discount.setAttribute('aria-label','Descuento autorizado de '+line.product.name);remove.setAttribute('aria-label','Quitar '+line.product.name);
    const field=(label,node)=>{const box=el('label',undefined,'license-cart-field');box.append(el('small',label),node);return box;};
    qty.addEventListener('input',()=>{const n=parseInt(qty.value,10);line.quantity=Number.isFinite(n)?Math.max(1,Math.min(n,line.product.stock?.disponible||1)):1;paintTotals();paintProducts();});qty.addEventListener('change',()=>{qty.value=String(line.quantity);});
    price.addEventListener('input',()=>{line.price=price.value;paintTotals();});discount.addEventListener('input',()=>{line.discount=discount.value;paintTotals();});
    row.append(name,remove,field('Cant.',qty),field('Precio (USD)',price),field('Descuento',discount),sub);line.sub=sub;lines.append(row);}}
  // 4. Pago (opcional)
  const s4=licenseSection(right,'4','Pago','Solo los pagos confirmados cuentan para marcar la venta como pagada. Puedes registrar pagos después en Ventas → Ventas de licencias.');
  const payBox=el('label',undefined,'booking-consent wide'),payNow=el('input');payNow.type='checkbox';payNow.name='pay_now';payBox.append(payNow,el('span','Registrar un pago ahora'));s4.append(payBox);
  const payFields=el('div',undefined,'license-form-grid license-pay-fields wide');s4.append(payFields);
  const amount=licenseField(payFields,'Monto recibido (USD) *','amount','',{inputmode:'decimal'}),method=licenseField(payFields,'Método de pago *','method','efectivo',{select:Object.entries(licenseMethods)});
  licenseCardKind(payFields,method,amount);
  const paidOn=licenseField(payFields,'Fecha del pago','paid_on',licenseToday(),{type:'date'});paidOn.max=licenseToday();const reference=licenseField(payFields,'Referencia o n.º de transacción','reference','',{max:80});
  licenseField(payFields,'Adjuntar comprobante (JPG, PNG o PDF, máx. 1,5 MB)','receipt','',{type:'file',accept:'image/jpeg,image/png,application/pdf',wide:true});
  const okBox=el('label',undefined,'booking-consent wide'),confirmed=el('input');confirmed.type='checkbox';confirmed.name='confirmed';confirmed.checked=true;okBox.append(confirmed,el('span','Pago verificado (confirmado). Desmárcalo si la transferencia aún no se comprueba.'));payFields.append(okBox);
  method.addEventListener('change',()=>{confirmed.checked=!['transferencia','deposito'].includes(method.value);});
  // 5. Entrega
  const s5=licenseSection(right,'5','Entrega'),mode=el('div',undefined,'license-sale-mode wide');mode.setAttribute('role','radiogroup');mode.setAttribute('aria-label','Momento de la entrega');s5.append(mode);
  for(const[value,label]of [['now','Entregar ahora'],['later','Dejar pendiente de entrega']]){const box=el('label'),input=el('input');input.type='radio';input.name='deliver_mode';input.value=value;input.checked=value==='now';box.append(input,el('span',label));mode.append(box);}
  const deliverFields=el('div',undefined,'license-form-grid wide');s5.append(deliverFields);
  const activeBox=el('label',undefined,'booking-consent wide'),active=el('input');active.type='checkbox';active.name='activated';activeBox.append(active,el('span','Las licencias ya fueron activadas (fecha real de activación)'));deliverFields.append(activeBox);
  const activatedAt=licenseField(deliverFields,'Fecha de activación *','activated_at',licenseToday(),{type:'date'});activatedAt.max=licenseToday();
  const mailBox=el('label',undefined,'booking-consent wide'),send=el('input');send.type='checkbox';send.name='send_mail';send.checked=true;mailBox.append(send,el('span','Enviar al cliente el correo de entrega con su enlace privado e instrucciones (sin claves).'));deliverFields.append(mailBox);
  const balanceBox=el('label',undefined,'booking-consent wide license-balance-accept'),balance=el('input');balance.type='checkbox';balance.name='accept_balance';balanceBox.append(balance,el('span',''));deliverFields.append(balanceBox);
  const linkBox=el('label',undefined,'booking-consent wide'),link=el('input');link.type='checkbox';link.name='link_order';linkBox.append(link,el('span','Vincular a una orden técnica (opcional)'));s5.append(linkBox);
  const orderField=licenseField(s5,'Número de orden *','order_code','',{max:40,placeholder:'PCD-AAAAMMDD-0001',wide:true});licenseField(s5,'Observaciones','notes','',{max:300,wide:true});
  // Pie: total y saldo siempre visibles
  const summary=el('p','','license-sale-foot');parts.foot.prepend(summary);
  function totalsOf(){let subtotal=0,discounts=0,bad='';for(const line of cart){const price=licenseCents(line.price),discount=line.discount.trim()?licenseCents(line.discount):0;
    if(price===null){bad='Revisa el precio de '+line.product.name+'.';continue;}if(discount===null){bad='Revisa el descuento de '+line.product.name+'.';continue;}if(discount>price*line.quantity)bad='El descuento de '+line.product.name+' supera su subtotal.';
    subtotal+=price*line.quantity;discounts+=discount;if(line.sub)line.sub.textContent=licenseMoney(price*line.quantity-discount);}
   const total=subtotal-discounts,paid=payNow.checked?(licenseCents(amount.value)||0):0,counted=payNow.checked&&confirmed.checked?paid:0;return {subtotal,discounts,total,paid,counted,balance:Math.max(total-counted,0),bad,over:paid>total};}
  function paintTotals(){const t=totalsOf();totals.replaceChildren();for(const[label,value,cls]of [['Subtotal',licenseMoney(t.subtotal)],['Descuentos',t.discounts?'− '+licenseMoney(t.discounts):licenseMoney(0)],['Total',licenseMoney(t.total),'is-total'],['Saldo pendiente',licenseMoney(t.balance),t.balance?'is-due':'is-paid']]){const row=el('div',undefined,cls||'');row.append(el('dt',label),el('dd',value));totals.append(row);}
   const now=form.querySelector('[name=deliver_mode]:checked')?.value==='now';payFields.hidden=!payNow.checked;amount.toggleAttribute('data-required',payNow.checked);deliverFields.hidden=!now;
   activatedAt.closest('label').hidden=!now||!active.checked;activatedAt.toggleAttribute('data-required',now&&active.checked);orderField.closest('label').hidden=!link.checked;orderField.toggleAttribute('data-required',link.checked);
   balanceBox.hidden=!(now&&t.balance>0&&cart.length);balanceBox.lastChild.textContent='Entregar con saldo pendiente de '+licenseMoney(t.balance)+' (queda registrado).';
   summary.textContent=cart.length?cart.reduce((n,line)=>n+line.quantity,0)+' licencia(s) · Total '+licenseMoney(t.total)+(t.balance?' · Saldo '+licenseMoney(t.balance):' · Pagado'):'Carrito vacío';
   summary.dataset.warn=String(!!t.bad||t.over);if(t.bad||t.over)summary.textContent=t.bad||'El pago supera el total de la venta.';
   parts.save.textContent=now?'Registrar y entregar':'Registrar venta';parts.save.disabled=!picker.client||!cart.length||!!t.bad||t.over||(now&&t.balance>0&&!balance.checked);return t;}
  function paint(){paintProducts();paintCart();paintTotals();}
  for(const node of [payNow,amount,method,confirmed,active,activatedAt,send,balance,link,orderField,...mode.querySelectorAll('input')])node.addEventListener(node.type==='checkbox'||node.type==='radio'||node.tagName==='SELECT'||node.type==='date'?'change':'input',paintTotals);
  payNow.addEventListener('change',()=>{if(payNow.checked&&!amount.value){const t=totalsOf();amount.value=t.total?licenseAmount(t.total):'';paintTotals();}});
  dialog.paint=paintTotals;dialog.totals=totalsOf;dialog.cart=cart;
  if(preset.product_id){const item=products.find(row=>row.id===preset.product_id);if(item&&(item.stock?.disponible||0)>0)cart.push({product:item,quantity:1,price:licenseAmount(item.price_cents||0),discount:''});}
  // 1.5.292 · «Reservar» desde el catálogo: la misma venta, pendiente de entrega (las claves quedan reservadas al registrarla, con su cliente).
  if(preset.mode==='later'){const later=form.querySelector('input[name=deliver_mode][value=later]');if(later)later.checked=true;}
  paint();setTimeout(()=>picker.focus(),0);},
 async(form,dialog)=>{const t=dialog.totals(),client=picker.client,value=name=>form.querySelector('[name="'+name+'"]');
  if(!client)throw Object.assign(new Error('Selecciona el cliente de la venta.'),{fields:{}});if(!cart.length)throw Object.assign(new Error('Agrega al menos un producto.'),{fields:{}});
  const now=value('deliver_mode').form.querySelector('[name=deliver_mode]:checked').value==='now';
  const body={request_key:dialog.dataset.requestKey||(dialog.dataset.requestKey=licenseRequestKey()),client_id:String(client.id),items:cart.map(line=>({product_id:String(line.product.id),quantity:String(line.quantity),price:line.price,discount:line.discount})),notes:value('notes').value,link_order:value('link_order').checked,order_code:value('order_code').value.trim(),
   deliver:now,activated:now&&value('activated').checked,activated_at:now&&value('activated').checked?value('activated_at').value:'',send_mail:now&&value('send_mail').checked,accept_balance:now&&value('accept_balance').checked};
  if(value('pay_now').checked){const file=value('receipt').files?.[0];body.payment={amount:value('amount').value,method:value('method').value,card_kind:value('method').value==='tarjeta'?value('card_kind').value:'',paid_on:value('paid_on').value,reference:value('reference').value.trim(),confirmed:value('confirmed').checked};
   if(file){body.payment.receipt=await licenseFile(file,1500000,['image/jpeg','image/png','application/pdf']);body.payment.receipt_type=file.type;body.payment.receipt_name=file.name;}}
  const lines=[['Cliente',client.name],['Productos',cart.map(line=>line.quantity+' × '+line.product.name).join(', ')],['Total',licenseMoney(t.total)],['Pago',body.payment?licenseMoney(licenseCents(body.payment.amount)||0)+' · '+licenseMethods[body.payment.method]+(body.payment.confirmed?' (confirmado)':' (por confirmar)'):'Sin pago registrado'],['Saldo',licenseMoney(t.balance)],['Entrega',now?'Ahora'+(body.send_mail?', con correo al cliente':''):'Pendiente'],['Orden técnica',body.link_order?body.order_code:'Sin vincular']];
  if(await confirmClose({title:now?'¿Registrar y entregar la venta?':'¿Registrar la venta?',text:lines.map(([a,b])=>a+': '+b).join(' · ')+'. Quedará registrada con fecha, hora y responsable.',keep:'Revisar',discard:now?'Confirmar entrega':'Registrar venta'})!=='discard')throw Object.assign(new Error(''),{cancelled:true});
  const result=await api('/api/licenses/sales',body);dialog.dataset.dirty='';dialog.close();
  if(result.duplicate){toast('La venta '+result.code+' ya estaba registrada; no se duplicó.','info');licenseReloadAll();if(typeof salesReload==='function')salesReload();return;}
  const mailPending=now&&body.send_mail&&result.mail!=='sent';
  toast((now?'Venta '+result.code+' registrada y entregada.':'Venta '+result.code+' registrada. Las licencias quedan reservadas hasta su entrega.')+(mailPending?' El correo está pendiente: comparte el enlace desde la ventana siguiente.':''),mailPending?'warning':'success',typeof salesReceipt==='function'?{label:'Imprimir comprobante',run:()=>salesReceipt('licencia',result.sale)}:null,{title:now?'Venta entregada':'Venta registrada',duration:9000});
  if(now)licenseShareLink(result);licenseReloadAll();if(typeof salesReload==='function')salesReload();},'Registrar y entregar');
 dialog.classList.add('license-dialog-wide','license-sale-dialog');return dialog;}
function licensePayDialog(sale,done){const balance=Math.max(sale.total_cents-sale.paid_cents-(sale.pending_cents||0),0);
 licenseFormDialog('Registrar pago · '+sale.code,(form,dialog,parts)=>{if(typeof cashGuard==='function')cashGuard(form);form.append(el('p','Saldo pendiente: '+licenseMoney(balance)+'. Solo los pagos confirmados cuentan para marcar la venta como pagada.','license-hint wide'));
  const amount=licenseField(form,'Monto recibido (USD) *','amount',licenseAmount(balance),{inputmode:'decimal',required:true});const method=licenseField(form,'Método de pago *','method','efectivo',{select:Object.entries(licenseMethods)});licenseCardKind(form,method,amount);
  const day=licenseField(form,'Fecha del pago','paid_on',licenseToday(),{type:'date'});day.max=licenseToday();licenseField(form,'Referencia o n.º de transacción','reference','',{max:80});
  licenseField(form,'Adjuntar comprobante (JPG, PNG o PDF, máx. 1,5 MB)','receipt','',{type:'file',accept:'image/jpeg,image/png,application/pdf',wide:true});licenseField(form,'Nota','notes','',{max:200,wide:true});
  const box=el('label',undefined,'booking-consent wide'),ok=el('input');ok.type='checkbox';ok.name='confirmed';ok.checked=true;box.append(ok,el('span','Pago verificado (confirmado)'));form.append(box);method.addEventListener('change',()=>{ok.checked=!['transferencia','deposito'].includes(method.value);});},
 async(form,dialog)=>{const v=name=>form.elements[name],file=v('receipt').files?.[0],body={action:'pay',request_key:dialog.dataset.requestKey||(dialog.dataset.requestKey=licenseRequestKey()),amount:v('amount').value,method:v('method').value,card_kind:v('method').value==='tarjeta'?v('card_kind').value:'',paid_on:v('paid_on').value,reference:v('reference').value.trim(),notes:v('notes').value,confirmed:v('confirmed').checked};
  if(file){body.receipt=await licenseFile(file,1500000,['image/jpeg','image/png','application/pdf']);body.receipt_type=file.type;body.receipt_name=file.name;}
  const result=await api('/api/licenses/sales/'+sale.id,body);dialog.dataset.dirty='';dialog.close();toast('Pago registrado'+(body.confirmed?'':' como «Por confirmar»')+'. Estado: '+result.detail.payment_label+'.','success');done&&done();},'Registrar pago');}
function licenseSaleDeliverDialog(sale,done){const balance=Math.max(sale.total_cents-sale.paid_cents,0);
 licenseFormDialog('Entregar venta '+sale.code,(form,dialog,parts)=>{const summary=el('dl',undefined,'license-summary wide');for(const[label,value]of [['Cliente',sale.client],['Productos',sale.items.map(line=>line.quantity+' × '+line.product_name).join(', ')],['Total',licenseMoney(sale.total_cents)],['Pagado (confirmado)',licenseMoney(sale.paid_cents)],['Saldo',licenseMoney(balance)]]){const row=el('div');row.append(el('dt',label),el('dd',value));summary.append(row);}form.append(summary);
  const activeBox=el('label',undefined,'booking-consent wide'),active=el('input');active.type='checkbox';active.name='activated';activeBox.append(active,el('span','Las licencias ya fueron activadas (fecha real de activación)'));form.append(activeBox);
  const day=licenseField(form,'Fecha de activación *','activated_at',licenseToday(),{type:'date'});day.max=licenseToday();
  const mailBox=el('label',undefined,'booking-consent wide'),send=el('input');send.type='checkbox';send.name='send_mail';send.checked=true;mailBox.append(send,el('span','Enviar al cliente el correo de entrega con su enlace privado e instrucciones (sin claves).'));form.append(mailBox);
  const due=el('label',undefined,'booking-consent wide license-balance-accept'),accept=el('input');accept.type='checkbox';accept.name='accept_balance';due.append(accept,el('span','Entregar con saldo pendiente de '+licenseMoney(balance)+' (queda registrado).'));form.append(due);due.hidden=!balance;
  const paint=()=>{day.closest('label').hidden=!active.checked;day.toggleAttribute('data-required',active.checked);parts.save.disabled=balance>0&&!accept.checked;};active.addEventListener('change',paint);accept.addEventListener('change',paint);dialog.paint=paint;paint();},
 async(form,dialog)=>{const v=name=>form.elements[name];if(await confirmClose({title:'¿Confirmar la entrega de '+sale.code+'?',text:'Las licencias reservadas pasarán a «Entregada» a nombre de '+sale.client+'. Quedará registrado con fecha, hora y responsable.',keep:'Revisar',discard:'Confirmar entrega'})!=='discard')throw Object.assign(new Error(''),{cancelled:true});
  const result=await api('/api/licenses/sales/'+sale.id,{action:'deliver',activated:v('activated').checked,activated_at:v('activated').checked?v('activated_at').value:'',send_mail:v('send_mail').checked,accept_balance:v('accept_balance').checked});
  dialog.dataset.dirty='';dialog.close();const pending=v('send_mail').checked&&result.mail!=='sent';toast('Venta '+sale.code+' entregada correctamente.'+(pending?' El correo está pendiente: comparte el enlace desde la ventana siguiente.':''),pending?'warning':'success');licenseShareLink(result);done&&done();licenseReloadAll();},'Confirmar entrega');}
function licenseReasonDialog(title,text,label,run){licenseFormDialog(title,form=>{form.append(el('p',text,'license-hint wide'));licenseField(form,'Motivo *','reason','',{max:200,wide:true,required:true});},async(form,dialog)=>{await run(form.elements.reason.value.trim());dialog.dataset.dirty='';dialog.close();},label);}
// License Management Pro 5.0 · WhatsApp Business: avisos de la venta o la licencia con la plantilla aprobada que administración asignó
// a cada aviso (el operador no la elige), vista previa, confirmación, consentimiento del cliente, historial y sin duplicados.
// Se envía por la API oficial desde el servidor: no abre WhatsApp Web ni ventanas externas.
function lic5WhatsApp(kind,id){const box=el('section',undefined,'license-detail-section lic5-wa');box.append(el('h3','Avisos por WhatsApp Business'));const content=el('div');box.append(content);
 const q=(kind==='venta'?'venta=':'licencia=')+id;
 async function load(){content.replaceChildren(el('p','Cargando…','system-muted'));let data;try{data=await api('/api/licenses/whatsapp?'+q);}catch(error){content.replaceChildren(el('p',error.message,'license-hint'));return;}
  content.replaceChildren();
  const consent={aceptado:'Autorizó avisos por WhatsApp',rechazado:'Pidió no recibir avisos por WhatsApp',sin_numero:'Sin celular válido'}[data.consent.state]||'Sin autorización registrada';
  const facts=el('p',[data.number?'Celular '+data.number:'Sin celular válido',consent,data.ready?'':'WhatsApp Business no está configurado en el servidor'].filter(Boolean).join(' · '),'license-row-facts');content.append(facts);
  if(data.consent.state!=='aceptado'&&data.valid_number)content.append(el('p','La autorización se registra en la ficha del cliente; no se concede desde aquí.','license-hint'));
  const list=el('ul',undefined,'lic5-wa-list');
  for(const ev of data.events){const li=el('li',undefined,'lic5-wa-item');li.dataset.available=String(ev.available);const head=el('div',undefined,'lic5-wa-head');head.append(el('strong',ev.label));
   if(ev.available){const send=button('Enviar…',()=>{send.hidden=true;const ok=button('Confirmar envío',async()=>{ok.disabled=true;try{const r=await api('/api/licenses/whatsapp',{[kind==='venta'?'venta':'licencia']:String(id),event:ev.code,confirm:true});toast(r.item.status==='enviado'?'Aviso aceptado por WhatsApp Business.':'Aviso registrado: '+(r.item.status_label||r.item.status)+(r.item.detail?' · '+r.item.detail:''),r.item.status==='enviado'?'success':'warning');load();}catch(error){toast(error.message,'error');ok.disabled=false;}},'primary');
     const no=button('Cancelar',()=>{ok.remove();no.remove();send.hidden=false;send.focus();},'text-action');head.append(ok,no);ok.focus();},'secondary');head.append(send);}
   li.append(head);if(ev.preview)li.append(el('p','Vista previa: «'+ev.preview+'»','lic5-wa-preview'));if(ev.reason)li.append(el('small',ev.reason,'license-hint'));list.append(li);}
  content.append(list);
  if(data.items.length){const h=el('details',undefined,'license-sale-history');h.append(el('summary','Historial de WhatsApp ('+data.items.length+')'));for(const it of data.items)h.append(el('p',formatOrderDate(it.created_at)+' · '+it.label+' · '+it.status_label+(it.detail?' · '+it.detail:''),'license-row-facts'));content.append(h);}}
 load();return box;}
async function licenseSaleView(id,done){let sale;try{sale=await api('/api/licenses/sales/'+id);}catch(error){toast(error.message,'error');return;}
 const dialog=smallDialog('Venta '+sale.code);dialog.classList.add('license-dialog','license-dialog-wide','license-sale-view');const body=el('div',undefined,'license-sale-body');dialog.append(body);
 const refresh=async()=>{try{sale=await api('/api/licenses/sales/'+id);paint();}catch(error){toast(error.message,'error');}done&&done();};
 function paint(){body.replaceChildren();const head=el('div',undefined,'license-row-main');head.append(el('strong',sale.client),licenseSaleBadge('pago',sale.payment_status,sale.payment_label),licenseSaleBadge('entrega',sale.delivery_status,sale.delivery_label));
  body.append(head,el('p',[sale.identification,sale.phone,sale.email,sale.order_code?'Orden '+sale.order_code:'Sin orden técnica','Registrada el '+formatOrderDate(sale.created_at)+(sale.created_name?' por '+sale.created_name:'')].filter(Boolean).join(' · '),'license-row-facts'));
  if(sale.cancel_reason)body.append(el('p','Cancelada: '+sale.cancel_reason,'license-alert'));
  const items=el('table',undefined,'license-sale-table'),hr=el('tr');['Producto','Cant.','Precio','Descuento','Subtotal'].forEach(text=>hr.append(el('th',text)));items.append(hr);
  for(const line of sale.items){const tr=el('tr');[line.product_name,String(line.quantity),licenseMoney(line.unit_price_cents),licenseMoney(line.discount_cents),licenseMoney(line.unit_price_cents*line.quantity-line.discount_cents)].forEach(text=>tr.append(el('td',text)));items.append(tr);}
  const wrap=el('div',undefined,'table-wrap');wrap.append(items);body.append(el('h3','Productos','license-section-title'),wrap);
  const totals=el('dl',undefined,'license-cart-totals');for(const[label,value,cls]of [['Subtotal',licenseMoney(sale.subtotal_cents)],['Descuentos',licenseMoney(sale.discount_cents)],['Total',licenseMoney(sale.total_cents),'is-total'],['Pagado',licenseMoney(sale.paid_cents)],['Saldo',licenseMoney(sale.balance_cents),sale.balance_cents?'is-due':'is-paid']]){const row=el('div',undefined,cls||'');row.append(el('dt',label),el('dd',value));totals.append(row);}body.append(totals);
  if(sale.units.length){body.append(el('h3','Licencias asignadas','license-section-title'));const units=el('div',undefined,'license-sale-units');
   for(const unit of sale.units){const row=el('div',undefined,'license-sale-unit');row.append(el('strong',unit.code),el('span',unit.product),licenseBadge(unit.state,unit.state_label),el('small',[unit.activated_at?'Activada el '+licenseDay(unit.activated_at):'',unit.expires_at?'Vence el '+licenseDay(unit.expires_at):''].filter(Boolean).join(' · ')));
    if(unit.state==='pendiente_activacion')row.append(button('Confirmar activación',()=>licenseActivateDialog(unit,refresh),'text-action'));units.append(row);}body.append(units);}
  body.append(el('h3','Pagos','license-section-title'));if(!sale.payments.length)body.append(el('p','Sin pagos registrados.','license-hint'));
  for(const pay of sale.payments){const row=el('div',undefined,'license-delivery-step');row.dataset.state=pay.status;row.append(el('p',licenseMoney(pay.amount_cents)+' · '+pay.method_label+(pay.reference?' · Ref. '+pay.reference:'')+' · '+licenseDay(pay.paid_on)+' · '+pay.status_label),el('small',['Registrado por '+(pay.by_name||'administración')+' el '+formatOrderDate(pay.created_at),pay.notes,pay.void_reason?'Motivo de anulación: '+pay.void_reason:''].filter(Boolean).join(' · ')));
   const actions=el('div',undefined,'license-row-actions');if(pay.has_receipt)actions.append(button('Ver comprobante',async()=>{try{const blob=await fetchDocument('/api/licenses/payments/'+pay.id+'/receipt');const url=URL.createObjectURL(blob);window.open(url,'_blank','noopener');setTimeout(()=>URL.revokeObjectURL(url),60000);}catch(error){toast(error.message,'error');}},'text-action'));
   if(pay.status==='por_confirmar')actions.append(button('Confirmar pago',async()=>{if(await confirmClose({title:'¿Confirmar el pago de '+licenseMoney(pay.amount_cents)+'?',text:'Confírmalo solo si el dinero ya se recibió o la transferencia se verificó.',keep:'Volver',discard:'Confirmar pago'})!=='discard')return;try{await api('/api/licenses/sales/'+id,{action:'confirm_payment',payment_id:String(pay.id)});toast('Pago confirmado.','success');refresh();}catch(error){toast(error.message,'error');}},'text-action'));
   if(pay.status!=='anulado')actions.append(button('Anular pago',()=>licenseReasonDialog('Anular pago de '+licenseMoney(pay.amount_cents),'El pago no se borra: queda en el historial como anulado, con el motivo.','Anular pago',async reason=>{await api('/api/licenses/sales/'+id,{action:'void_payment',payment_id:String(pay.id),reason});toast('Pago anulado.','success');refresh();}),'text-action'));
   row.append(actions);body.append(row);}
  if(sale.payment_status!=='cancelado')body.append(lic5WhatsApp('venta',sale.id));
  const history=el('details',undefined,'license-sale-history');history.append(el('summary','Historial de la venta ('+sale.events.length+')'));for(const ev of sale.events)history.append(el('p',formatOrderDate(ev.created_at)+' · '+ev.actor+' · '+ev.detail,'license-row-facts'));body.append(history);
  const actions=el('div',undefined,'license-card-actions license-sale-actions'),open=sale.payment_status!=='cancelado';
  if(open&&sale.balance_cents>sale.pending_cents)actions.append(button('Registrar pago',()=>licensePayDialog(sale,refresh),'secondary'));
  if(sale.delivery_status==='pendiente')actions.append(button('Entregar',()=>licenseSaleDeliverDialog(sale,refresh),'primary'));
  if(sale.delivery_status==='entregado')actions.append(button(sale.link_active?'Nuevo enlace privado':'Enlace vencido: generar nuevo',async()=>{try{licenseShareLink(await api('/api/licenses/sales/'+id,{action:'link',send_mail:false}));}catch(error){toast(error.message,'error');}},'text-action'));
  actions.append(typeof salesReceipt==='function'?button('Imprimir comprobante',()=>salesReceipt('licencia',sale.id),'secondary'):button('Comprobante',()=>licenseSaleReceipt(sale),'secondary'));
  if(sale.delivery_status==='pendiente')actions.append(button('Cancelar venta',()=>licenseReasonDialog('Cancelar venta '+sale.code,'Las licencias reservadas vuelven al inventario. La venta no se borra: queda como «Cancelado» con el motivo. Si tiene pagos, anúlalos primero.','Cancelar venta',async reason=>{await api('/api/licenses/sales/'+id,{action:'cancel',reason});toast('Venta cancelada.','success');refresh();licenseReloadAll();}),'text-action license-danger'));
  body.append(actions);}
 paint();}
// Comprobante profesional sin claves, con el logotipo original. Se imprime en un marco aparte para no depender de la página.
function licenseSaleReceipt(sale){const dialog=smallDialog('Comprobante '+sale.code);dialog.classList.add('license-dialog','license-card-dialog');
 const sheet=el('div',undefined,'license-sheet license-sale-sheet'),top=el('header'),logo=new Image();logo.src='/static/logo-original.png';logo.alt='PC-DOCTOR S.A.';logo.className='license-brand';const title=el('div');title.append(el('strong','Comprobante de venta de licencias'),el('small','N.º '+sale.code+' · '+formatOrderDate(sale.created_at)));top.append(logo,title);sheet.append(top);
 const facts=el('dl',undefined,'license-sheet-facts');for(const[label,value]of [['Cliente',sale.client],['Identificación',sale.identification||'—'],['Estado del pago',sale.payment_label],['Estado de la entrega',sale.delivery_label+(sale.delivered_at?' · '+formatOrderDate(sale.delivered_at):'')],...(sale.order_code?[['Orden técnica',sale.order_code]]:[])]){const row=el('div');row.append(el('dt',label),el('dd',value));facts.append(row);}sheet.append(facts);
 const table=el('table',undefined,'license-sale-table'),hr=el('tr');['Producto','Cant.','Precio','Desc.','Subtotal'].forEach(text=>hr.append(el('th',text)));table.append(hr);
 for(const line of sale.items){const tr=el('tr');[line.product_name,String(line.quantity),licenseMoney(line.unit_price_cents),licenseMoney(line.discount_cents),licenseMoney(line.unit_price_cents*line.quantity-line.discount_cents)].forEach(text=>tr.append(el('td',text)));table.append(tr);}sheet.append(table);
 const totals=el('dl',undefined,'license-cart-totals');for(const[label,value]of [['Subtotal',licenseMoney(sale.subtotal_cents)],['Descuentos',licenseMoney(sale.discount_cents)],['Total',licenseMoney(sale.total_cents)],['Pagado',licenseMoney(sale.paid_cents)],['Saldo pendiente',licenseMoney(sale.balance_cents)]]){const row=el('div');row.append(el('dt',label),el('dd',value));totals.append(row);}sheet.append(totals);
 const paid=sale.payments.filter(pay=>pay.status!=='anulado');if(paid.length){sheet.append(el('strong','Pagos registrados'));for(const pay of paid)sheet.append(el('p',licenseDay(pay.paid_on)+' · '+pay.method_label+(pay.reference?' · Ref. '+pay.reference:'')+' · '+licenseMoney(pay.amount_cents)+' · '+pay.status_label,'license-row-facts'));}
 sheet.append(el('p','Este comprobante no incluye claves ni contraseñas: el cliente las consulta en su enlace privado con su identificación y un código enviado a su correo.','license-hint'),el('p','PC-DOCTOR S.A. · WhatsApp '+sale.contact.phone+' · '+sale.contact.email,'license-contact'));
 dialog.append(sheet,button('Imprimir',()=>licensePrint(sheet,'Comprobante '+sale.code),'secondary'));}
function licensePrint(node,title){const frame=el('iframe');frame.className='license-print-frame';frame.setAttribute('aria-hidden','true');frame.tabIndex=-1;document.body.append(frame);const doc=frame.contentDocument;
 doc.open();doc.write('<!doctype html><html lang="es"><head><meta charset="utf-8"><title></title><style>body{font:13px/1.45 system-ui,sans-serif;color:#1f2937;margin:16mm}header{display:flex;gap:14px;align-items:center;margin-bottom:12px}header img{width:120px}header small,dt{color:#5b6677}strong{display:block}dl{display:grid;grid-template-columns:repeat(2,1fr);gap:6px 18px;margin:10px 0}dl div{display:flex;justify-content:space-between;gap:10px;border-bottom:1px solid #e2e8f0;padding:3px 0}dd{margin:0;font-weight:600}table{width:100%;border-collapse:collapse;margin:10px 0}th,td{text-align:left;padding:6px;border-bottom:1px solid #d6deec}th{background:#eef3fb}p{margin:4px 0}.license-hint{color:#475569;font-size:12px;margin-top:12px}</style></head><body></body></html>');doc.close();
 doc.title=title;doc.body.append(doc.importNode(node,true));const img=doc.querySelector('img');const go=()=>{frame.contentWindow.focus();frame.contentWindow.print();setTimeout(()=>frame.remove(),1000);};if(img&&!img.complete){img.onload=go;img.onerror=go;}else go();}
// ---- Ventas y Entregas (tarjetas compactas, detalle desplegable, iconos con su nombre al pasar el cursor) ----------------------------
const licenseUiIcons={details:'m6 9 6 6 6-6',client:'M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',receipt:'M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z M14 2v4a2 2 0 0 0 2 2h4 M10 9H8 M16 13H8 M16 17H8',
 review:licenseActionIcons['Ver detalles'][1],deliver:'M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2 M15 18H9 M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14 M7 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M17 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4z',
 pay:'M2 6h20v12H2z M2 10h20 M6 15h4',card:'M3 5h18v14H3z M7 9h4 M7 13h10',link:'M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71 M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71',log:'M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8 M3 3v5h5 M12 7v5l4 2',
 order:'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z M14 2v6h6 M9 13h6 M9 17h6',empty:'M21 8 12 3 3 8v8l9 5 9-5z M3 8l9 5 9-5 M12 13v8'};
function licenseIconButton(label,glyph,run,kind='view'){const node=button('',run,'license-icon-btn');node.dataset.kind=kind;node.dataset.tip=label;node.setAttribute('aria-label',label);node.append(systemIcon(licenseUiIcons[glyph]||glyph));return node;}
function licenseLogo(id,name,hasLogo){return catalogLogo({id,image:hasLogo?'1':'',category:'licencia',name},{},'catalog-logo license-logo ls-logo');}
function licenseExpand(toggle,panel){const open=panel.hidden;panel.hidden=!open;toggle.setAttribute('aria-expanded',String(open));toggle.closest('article')?.classList.toggle('is-open',open);}
const licenseDeliveryView={entregado:['Entregado','entregado'],parcial:['Entrega parcial','parcial'],pendiente:['Pendiente de entrega','pendiente'],cancelado:['Cancelado','cancelado']};
async function licenseSales(panel){const head=el('div',undefined,'license-sale-tools ls-tools'),search=el('input'),pay=el('select'),give=el('select'),list=el('div',undefined,'ls-list'),count=el('p','','license-count ls-count');
 search.type='search';search.placeholder='Número de venta, cliente, cédula o RUC, o producto';search.setAttribute('aria-label','Buscar ventas');search.value=licenseState.saleQ||'';search.autocomplete='off';
 pay.setAttribute('aria-label','Estado del pago');give.setAttribute('aria-label','Estado de la entrega');
 for(const[node,options]of [[pay,[['','Todos los pagos'],['pagado','Pagado'],['parcial','Pago parcial'],['pendiente','Pendiente de pago'],['cancelado','Cancelado']]],[give,[['','Todas las entregas'],['entregado','Entregado'],['parcial','Entrega parcial'],['pendiente','Pendiente de entrega'],['cancelado','Cancelado']]]])for(const[key,text]of options)node.add(new Option(text,key));
 pay.value=licenseState.salePay||'';give.value=licenseState.saleGive||'';const add=button('+ Nueva venta',()=>licenseSaleDialog({}),'primary ls-new');head.append(search,pay,give,add);panel.replaceChildren(head,count,list);
 let timer=0,ask=0;const refresh=()=>load();
 const load=async()=>{licenseState.saleQ=search.value;licenseState.salePay=pay.value;licenseState.saleGive=give.value;const mine=++ask;list.setAttribute('aria-busy','true');
  try{// «Entrega parcial» es una vista de las ventas entregadas: se piden las entregadas y se filtra aquí.
   const delivery=give.value==='parcial'?'entregado':give.value,data=await api('/api/licenses/sales?'+new URLSearchParams({q:search.value.trim(),payment:pay.value,delivery}));if(mine!==ask)return;
   const rows=data.rows.filter(row=>give.value!=='parcial'||row.delivery_view==='parcial'),filtered=search.value.trim()||pay.value||give.value;list.replaceChildren();
   count.textContent=rows.length+(rows.length===1?' venta':' ventas')+(filtered?' con estos filtros':'');
   if(!rows.length){const empty=el('div',undefined,'ls-empty');empty.append(systemIcon(licenseUiIcons.empty),el('span',filtered?'Ninguna venta coincide con la búsqueda o los filtros.':'Todavía no hay ventas de licencias. Usa «+ Nueva venta».'));list.append(empty);return;}
   for(const row of rows)list.append(licenseSaleCard(row,refresh));}
  catch(error){if(mine===ask)list.replaceChildren(el('p',error.message,'empty-module'));}finally{if(mine===ask)list.removeAttribute('aria-busy');}};
 search.addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(load,250);});pay.addEventListener('change',load);give.addEventListener('change',load);await load();}
function licenseSaleCard(row,refresh){const card=el('article',undefined,'ls-card'),head=el('header',undefined,'ls-head'),id=el('div',undefined,'ls-id'),money=el('dl',undefined,'ls-money'),badges=el('div',undefined,'ls-badges'),actions=el('div',undefined,'license-actionbar ls-actions');
 card.dataset.payment=row.payment_status;card.dataset.delivery=row.delivery_view;
 id.append(el('strong',row.code),el('span',row.client,'ls-client'),el('small',formatOrderDate(row.created_at)+(row.order_code?' · Orden '+row.order_code:'')));
 const view=licenseDeliveryView[row.delivery_view]||[row.delivery_label,row.delivery_status];badges.append(licenseSaleBadge('pago',row.payment_status,row.payment_label),licenseSaleBadge('entrega',view[1],view[0]));
 for(const[label,value,cls]of [['Total',licenseMoney(row.total_cents),''],['Pagado',licenseMoney(row.paid_cents),'is-paid'],...(row.pending_cents>0?[['Por confirmar',licenseMoney(row.pending_cents),'is-due']]:[]),...(row.balance_cents&&row.payment_status!=='cancelado'?[['Saldo',licenseMoney(row.balance_cents),'is-due']]:[])]){const box=el('div',undefined,cls);box.append(el('dt',label),el('dd',value));money.append(box);}
 const detail=el('div',undefined,'ls-detail');detail.hidden=true;detail.id='ls-detail-'+row.id;
 const toggle=licenseIconButton('Ver detalles','details',()=>licenseExpand(toggle,detail),'view');toggle.classList.add('ls-toggle');toggle.setAttribute('aria-expanded','false');toggle.setAttribute('aria-controls',detail.id);
 actions.append(toggle,licenseIconButton('Ver cliente','client',()=>{if(typeof openClientQuick==='function')openClientQuick(row.client_id);else showClientDetail(row.client_id);},'edit'),
  licenseIconButton('Comprobante','receipt',async()=>{try{licenseSaleReceipt(await api('/api/licenses/sales/'+row.id));}catch(error){toast(error.message,'error');}},'send'),
  licenseIconButton('Revisar venta','review',()=>licenseSaleView(row.id,refresh),'view'));
 if(row.payment_status!=='cancelado'&&row.balance_cents>row.pending_cents)actions.append(licenseIconButton('Registrar pago','pay',()=>licensePayDialog(row,refresh),'renew'));
 if(row.delivery_status==='pendiente')actions.append(licenseIconButton('Gestionar entrega','deliver',()=>licenseSaleDeliverDialog(row,refresh),'renew'));
 else if(row.delivery_status==='entregado')actions.append(licenseIconButton('Gestionar entrega (enlace y activaciones)','deliver',()=>licenseSaleView(row.id,refresh),'renew'));
 // Productos de la venta: una fila por producto, sin repetir cliente ni fecha.
 const table=el('div',undefined,'ls-items');table.setAttribute('role','list');
 for(const item of row.items){const line=el('div',undefined,'ls-item');line.setAttribute('role','listitem');const name=el('div',undefined,'ls-item-name');name.append(el('strong',item.product_name),el('small',item.quantity+' × '+licenseMoney(item.unit_price_cents)+(item.discount_cents?' · descuento '+licenseMoney(item.discount_cents):'')));
  const state=licenseDeliveryView[item.delivery_state]||[item.delivery_state,item.delivery_state];const badge=licenseSaleBadge('entrega',state[1],state[0]+(item.delivery_state==='parcial'?' ('+item.delivered+'/'+item.quantity+')':''));
  line.append(licenseLogo(item.product_id,item.product_name,item.has_logo),name,el('span',licenseMoney(item.unit_price_cents*item.quantity-item.discount_cents),'ls-item-total'),badge);table.append(line);}
 detail.append(table);if(row.delivered_at)detail.append(el('p','Entregada el '+formatOrderDate(row.delivered_at)+(row.delivered_name?' por '+row.delivered_name:''),'license-hint'));if(row.notes)detail.append(el('p',row.notes,'license-hint'));
 head.append(id,badges);card.append(head,money,actions,detail);return card;}
async function licenseDeliveries(panel){const data=await api('/api/licenses/deliveries');panel.replaceChildren();const refresh=()=>{licenseReloadAll();};
 const section=(title,glyph,total)=>{const h=el('h2',undefined,'license-section-title ls-section');h.append(systemIcon(licenseUiIcons[glyph]),el('span',title),el('b',String(total),'ls-section-count'));panel.append(h);};
 const waiting=data.waiting.filter(row=>row.reserved.length||row.pending.length);section('Licencias reservadas por presupuestos aprobados','order',waiting.reduce((n,row)=>n+row.reserved.length,0));
 if(!waiting.length){const empty=el('div',undefined,'ls-empty');empty.append(systemIcon(licenseUiIcons.empty),el('span','No hay licencias reservadas pendientes de entrega.'));panel.append(empty);}
 const reserved=el('div',undefined,'ls-list');panel.append(reserved);
 for(const row of waiting){const card=el('article',undefined,'ls-card ls-reserve'),head=el('header',undefined,'ls-head'),id=el('div',undefined,'ls-id'),actions=el('div',undefined,'license-actionbar ls-actions');
  id.append(el('strong',row.client,'ls-client'),el('small','Orden '+row.order));const badges=el('div',undefined,'ls-badges');badges.append(licenseSaleBadge('pago',row.balance_cents>0?'pendiente':'pagado',row.balance_cents>0?'Saldo '+licenseMoney(row.balance_cents):'Sin saldo pendiente'));head.append(id,badges);
  const table=el('div',undefined,'ls-items');
  for(const g of row.groups||[]){const line=el('div',undefined,'ls-item ls-item-reserve');const name=el('div',undefined,'ls-item-name');name.append(el('strong',g.product),el('small',(g.quote?'Presupuesto '+g.quote+' · ':'')+'Reservada el '+licenseDay((g.reserved_at||'').slice(0,10))));
   line.append(licenseLogo(g.product_id,g.product,g.has_logo),name,el('span',g.quantity+(g.quantity===1?' licencia':' licencias'),'ls-item-total'),licenseSaleBadge('entrega','pendiente','Pendiente de entrega'));table.append(line);}
  for(const p of row.pending){const line=el('div',undefined,'ls-item ls-item-reserve');const name=el('div',undefined,'ls-item-name');name.append(el('strong',p.product),el('small','Presupuesto '+p.quote));
   line.append(licenseLogo(0,p.product,false),name,el('span',p.missing+(p.missing===1?' licencia':' licencias'),'ls-item-total'),licenseSaleBadge('entrega','cancelado','Sin existencias'));table.append(line);}
  actions.append(licenseIconButton('Ver presupuesto y orden','order',()=>go('orders',new URLSearchParams({id:String(row.order_id)})),'view'));
  if(row.client_id)actions.append(licenseIconButton('Ver cliente','client',()=>openClientQuick(row.client_id),'edit'));
  if(row.reserved.length)actions.append(licenseIconButton('Gestionar entrega','deliver',async()=>{const due=row.balance_cents>0;const choice=await confirmClose({title:'¿Confirmar la entrega?',text:'Las '+row.reserved.length+' licencias reservadas de la orden '+row.order+' quedarán entregadas a '+row.client+(due?'. La orden tiene un saldo pendiente de '+licenseMoney(row.balance_cents)+': al confirmar aceptas entregar igualmente y quedará registrado.':'.')+' Se generará su enlace privado.',keep:'Volver',discard:due?'Entregar con saldo pendiente':'Confirmar entrega'});if(choice!=='discard')return;
   try{licenseShareLink(await api('/api/licenses/deliver',{order_id:String(row.order_id),accept_balance:due,send_mail:true}));refresh();}catch(error){toast(error.message,'error');}},'renew'));
  card.append(head,table,actions);reserved.append(card);}
 section('Historial de entregas','log',data.history.length);
 if(!data.history.length){const empty=el('div',undefined,'ls-empty');empty.append(systemIcon(licenseUiIcons.empty),el('span','Todavía no hay entregas registradas.'));panel.append(empty);return;}
 const history=el('div',undefined,'ls-list');panel.append(history);
 for(const row of data.history){const card=el('article',undefined,'ls-card ls-history'),head=el('header',undefined,'ls-head'),id=el('div',undefined,'ls-id'),badges=el('div',undefined,'ls-badges'),actions=el('div',undefined,'license-actionbar ls-actions');card.dataset.state=row.status;
  id.append(el('strong',row.sale_code||(row.kind==='directa'?'Venta directa':'Desde presupuesto')+(row.order?' · Orden '+row.order:'')),el('span',row.client,'ls-client'),el('small',formatOrderDate(row.at)+' · Entregada por '+(row.by||'administración')));
  const returned=row.products.reduce((n,g)=>n+g.returned,0);badges.append(licenseSaleBadge('entrega',returned?'parcial':'entregado',returned?'Con devoluciones':'Entregado'));if(row.balance_cents>0)badges.append(licenseSaleBadge('pago','pendiente','Saldo aceptado '+licenseMoney(row.balance_cents)));head.append(id,badges);
  const groups=el('div',undefined,'ls-items');for(const g of row.products){const line=el('div',undefined,'ls-item');const name=el('div',undefined,'ls-item-name');name.append(el('strong',g.product),el('small',g.returned?g.delivered+' entregada(s) · '+g.returned+' devuelta(s)':'Entregada'+(g.count===1?'':'s')));line.append(licenseLogo(g.product_id,g.product,g.has_logo),name,el('span','× '+g.count,'ls-item-total'));groups.append(line);}
  const codes=el('div',undefined,'ls-detail ls-codes');codes.hidden=true;codes.id='ls-codes-'+row.id;for(const g of row.products){const block=el('p',undefined,'license-hint');block.append(el('b',g.product+': '),document.createTextNode(g.codes.join(', ')));codes.append(block);}
  codes.append(el('p','Son códigos internos de inventario (LIC-…), no claves. Las credenciales solo se ven con el enlace privado del cliente o desde el detalle de cada licencia (administración).','license-hint'));
  const toggle=licenseIconButton('Ver códigos de licencia','details',()=>licenseExpand(toggle,codes),'view');toggle.classList.add('ls-toggle');toggle.setAttribute('aria-expanded','false');toggle.setAttribute('aria-controls',codes.id);
  actions.append(toggle,licenseIconButton('Tarjeta digital (sin credenciales)','card',()=>licenseCard(row.id),'send'),
   licenseIconButton(row.link_active?'Generar nuevo enlace privado':'Enlace vencido: generar nuevo','link',async()=>{try{licenseShareLink(await api('/api/licenses/deliveries/'+row.id,{action:'renew',send_mail:false}));}catch(error){toast(error.message,'error');}},'renew'),
   licenseIconButton('Registro completo de la entrega','log',()=>licenseDeliveryLog(row),'edit'));
  if(row.client_id)actions.append(licenseIconButton('Ver cliente','client',()=>openClientQuick(row.client_id),'edit'));
  const meta=el('p',[row.reveal_count?'Consultada '+(row.reveal_count===1?'1 vez':row.reveal_count+' veces')+' por el cliente':'Aún no consultada por el cliente',row.link_active?'enlace vigente':'enlace vencido',row.notes].filter(Boolean).join(' · '),'license-hint ls-meta');
  card.append(head,groups,meta,actions,codes);history.append(card);}}
async function licenseDeliveryLog(row){const dialog=smallDialog('Registro de la entrega'+(row.sale_code?' · '+row.sale_code:''));dialog.classList.add('license-dialog','license-dialog-wide');const list=el('ol',undefined,'license-detail-history ls-log');dialog.append(el('p',row.client+' · '+formatOrderDate(row.at)+' · entregada por '+(row.by||'administración'),'license-hint'),list);list.append(el('li','Cargando…'));
 try{const data=await api('/api/licenses/deliveries/'+row.id+'/events');list.replaceChildren();if(!data.rows.length)list.append(el('li','Sin movimientos registrados.'));for(const ev of data.rows)list.append(el('li',formatOrderDate(ev.created_at)+' · '+(ev.actor||'Sistema')+(ev.unit_code?' · '+ev.unit_code:'')+' · '+ev.detail));}catch(error){list.replaceChildren(el('li',error.message));}}
function licenseShareLink(result){const dialog=smallDialog('Entrega confirmada');dialog.classList.add('license-dialog');const field=el('input');field.readOnly=true;field.value=result.link;field.setAttribute('aria-label','Enlace privado');
 const mail={sent:'Enlace enviado al correo registrado del cliente (sin credenciales).',failed:'No se pudo enviar el correo: comparte el enlace por otro medio.',not_configured:'El correo del sistema no está configurado: comparte el enlace por otro medio.',no_email:'El cliente no tiene correo registrado: para abrir el enlace necesita recibir un código por correo; registra su correo o entrega las credenciales en el taller.',not_requested:'No se envió correo.'}[result.mail]||'';
 dialog.append(el('p',mail,'license-hint'),field,el('p','Válido hasta '+formatOrderDate(result.expires_at)+'. El cliente deberá escribir su identificación y un código enviado a su correo.','license-hint'),button('Copiar enlace',async()=>{try{await navigator.clipboard.writeText(result.link);toast('Enlace copiado.','success');}catch{field.select();}},'primary'));field.focus();field.select();}
// Tarjeta de Licencias Digitales (administración): una tarjeta por licencia —cinco iguales son cinco registros, cada uno con su LIC-…—,
// barra de vigencia calculada con las fechas reales, método de activación con los campos que correspondan (ocultos) y herramientas.
// Las credenciales nunca vienen en la tarjeta: «Mostrar» y «Copiar» las piden al servidor (solo administración, cada consulta queda registrada).
const lcardGlyphs={search:'M21 21l-4.34-4.34 M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z',key:'M15.5 7.5 19 4 M21 2l-9.6 9.6 M15.5 7.5l3 3L22 7l-3-3 M7.5 21a5.5 5.5 0 1 0 0-11 5.5 5.5 0 0 0 0 11z',user:'M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
 lock:'M7 11V7a5 5 0 0 1 10 0v4 M5 11h14v10H5z',eye:'M2.06 12.35a1 1 0 0 1 0-.7 10.75 10.75 0 0 1 19.88 0 1 1 0 0 1 0 .7 10.75 10.75 0 0 1-19.88 0 M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6',copy:'M8 8h12v12H8z M4 16V4h12',info:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 16v-4 M12 8h.01',
 send:'M22 2 11 13 M22 2l-7 20-4-9-9-4z',print:'M6 9V2h12v7 M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2 M6 14h12v8H6z',pdf:'M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z M14 2v4a2 2 0 0 0 2 2h4 M12 18v-6 M9 15l3 3 3-3',shield:'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z',
 devices:'M4 5h12v9H4z M2 18h16 M18 8h4v10h-4z',calendar:'M8 2v4 M16 2v4 M3 10h18 M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z'};
// Copia al portapapeles; si la API moderna no está disponible (o el documento no tiene el foco), usa un campo temporal.
async function lcardCopy(value){try{await navigator.clipboard.writeText(value);return;}catch{}const area=el('textarea');area.value=value;area.setAttribute('readonly','');area.style.position='fixed';area.style.opacity='0';(document.querySelector('dialog[open]')||document.body).append(area);area.select();const ok=document.execCommand('copy');area.remove();if(!ok)throw new Error('El navegador no permitió copiar. Usa «Mostrar» y copia el texto.');}
function lcardTone(item){const d=item.days_left;if(item.state==='vencida'||(d!==null&&d!==undefined&&d<0))return 'rojo';if(d===null||d===undefined||!item.activated_at)return 'gris';return d<=7?'rojo':d<=15?'naranja':d<=30?'amarillo':'verde';}
async function licenseCard(id){let card;try{card=await api('/api/licenses/deliveries/'+id+'/card');}catch(error){toast(error.message,'error');return;}
 const dialog=smallDialog('Tarjeta de Licencias Digitales');dialog.classList.add('license-dialog','lcard-dialog');dialog.querySelector('.dialog-heading h2').after(el('p','Información de productos, activaciones y vigencias.','lcard-sub'));
 const head=el('header',undefined,'lcard-head'),brand=new Image();brand.src='/static/logo-original.png';brand.alt='PC-DOCTOR S.A.';brand.className='lcard-brand';const who=el('div',undefined,'lcard-who');
 who.append(el('strong',card.client||'Cliente'),el('small',['PC-DOCTOR S.A.',card.order?'Orden '+card.order:'',card.delivered_at?'Entregada el '+formatOrderDate(card.delivered_at):''].filter(Boolean).join(' · ')));
 const counts=el('div',undefined,'lcard-counts'),tally=key=>card.items.filter(i=>key==='vigentes'?['activa','por_vencer'].includes(i.state):i.state===key).length;
 for(const[key,label]of [['vigentes','Vigentes'],['por_vencer','Por vencer'],['pendiente_activacion','Sin activar'],['vencida','Vencidas']]){const chip=el('span',undefined,'lcard-count');chip.dataset.key=key;chip.append(el('b',String(tally(key))),el('span',label));counts.append(chip);}
 head.append(brand,who,counts);
 const tools=el('div',undefined,'lcard-tools'),search=el('input'),filter=el('select'),shown=el('span','','lcard-shown');search.type='search';search.placeholder='Producto, cliente o identificador (LIC-…)';search.setAttribute('aria-label','Buscar licencias');filter.setAttribute('aria-label','Filtrar por estado');
 for(const[v,l]of [['','Todos los estados'],['activa','Activa'],['por_vencer','Próxima a vencer'],['pendiente_activacion','Pendiente de activación'],['vencida','Vencida']])filter.add(new Option(l,v));tools.append(search,filter,shown);
 const list=el('div',undefined,'lcard-list');list.setAttribute('role','list');
 const credentialRow=(item,label)=>{const row=el('div',undefined,'lcard-cred'),value=el('code','••••••••••','lcard-secret');row.append(el('span',label,'lcard-cred-label'),value);return {row,value,label};};
 for(const item of card.items){const box=el('article',undefined,'lcard-item');box.setAttribute('role','listitem');box.dataset.state=item.state;box.dataset.search=[item.product,item.unit_code,card.client,item.kind,item.manufacturer].join(' ').toLowerCase();
  const top=el('div',undefined,'lcard-item-top'),name=el('div',undefined,'lcard-name');name.append(el('strong',item.product),el('small',[item.kind,item.method_label].filter(Boolean).join(' · ')));
  top.append(catalogLogo({id:item.product_id,image:item.has_logo?'1':'',category:'licencia',name:item.product},{},'catalog-logo license-logo lcard-logo'),name,licenseBadge(item.state,item.state_label));
  const facts=el('dl',undefined,'lcard-facts'),fact=(label,value,glyph)=>{const d=el('div');const dt=el('dt');if(glyph)dt.append(systemIcon(lcardGlyphs[glyph]));dt.append(el('span',label));d.append(dt,el('dd',value));facts.append(d);};
  fact('Dispositivos',item.devices?String(item.devices)+(item.devices===1?' autorizado':' autorizados'):'No indicado','devices');fact('Duración',item.term||'No indicada');
  fact('Activación',item.activated_at?licenseDay(item.activated_at.slice(0,10)):'Pendiente','calendar');fact('Vencimiento',item.expires_at?licenseDay(item.expires_at):'Sin vencimiento','calendar');
  const tone=lcardTone(item),part=item.days_left!==null&&item.days_left!==undefined&&item.period_days?Math.max(0,Math.min(1,item.days_left/item.period_days)):null;
  const bar=el('div',undefined,'lcard-bar'),fillBar=el('i'),daysText=el('span',item.days_left===null||item.days_left===undefined?(item.activated_at?'Sin vencimiento':'La vigencia empieza al activarla'):item.days_left<0?'Vencida hace '+Math.abs(item.days_left)+(Math.abs(item.days_left)===1?' día':' días'):item.days_left+(item.days_left===1?' día restante':' días restantes'),'lcard-days');
  bar.dataset.tone=tone;bar.setAttribute('role','meter');bar.setAttribute('aria-label','Vigencia restante');bar.setAttribute('aria-valuemin','0');bar.setAttribute('aria-valuemax','100');bar.setAttribute('aria-valuenow',String(part===null?0:Math.round(part*100)));fillBar.style.setProperty('--part',String(part===null?0:part));bar.append(fillBar);
  const vig=el('div',undefined,'lcard-vigencia');vig.append(bar,daysText);
  // Credenciales: solo los campos del método configurado, ocultos. «Mostrar» y «Copiar» consultan al servidor (registrado).
  const creds=el('div',undefined,'lcard-creds'),rows=(item.fields||[]).map(label=>credentialRow(item,label));
  if(rows.length){const title=el('p',undefined,'lcard-creds-title');title.append(systemIcon(lcardGlyphs.lock),el('span','Credenciales protegidas · '+(item.method_label||'')));creds.append(title);for(const r of rows)creds.append(r.row);}
  else creds.append(el('p','Sin credenciales registradas para esta licencia.','license-hint'));
  let revealed=null,timer=0;const hide=()=>{revealed=null;for(const r of rows)r.value.textContent='••••••••••';showB.lastChild.textContent='Mostrar';};
  const reveal=async()=>{revealed=await licenseReveal(item.unit_id);clearTimeout(timer);timer=setTimeout(()=>{if(box.isConnected)hide();},60000);return revealed;};
  const showB=button('',async()=>{if(revealed){hide();return;}showB.disabled=true;try{const values=await reveal();for(const r of rows){const found=values.find(v=>v.label===r.label);r.value.textContent=found?found.value:'—';}showB.lastChild.textContent='Ocultar';}catch(error){toast(error.message,'error');}finally{showB.disabled=false;}},'license-icon-btn lcard-act');
  showB.dataset.kind='view';showB.dataset.tip='Mostrar credenciales (se registra)';showB.setAttribute('aria-label','Mostrar las credenciales de '+item.unit_code);showB.append(systemIcon(lcardGlyphs.eye),el('span','Mostrar','sr-only'));
  const copyB=button('',async()=>{copyB.disabled=true;try{const values=revealed||await reveal();const main=values.find(v=>['key','serial','license_code'].includes(v.key))||values.find(v=>!v.file);if(!main){toast('No hay credenciales para copiar.','info');return;}await lcardCopy(main.value);toast(main.label+' copiado. La consulta quedó registrada.','success');}catch(error){toast(error.message||'No se pudo copiar.','error');}finally{copyB.disabled=false;}},'license-icon-btn lcard-act');
  copyB.dataset.kind='send';copyB.dataset.tip='Copiar clave o usuario (se registra)';copyB.setAttribute('aria-label','Copiar la credencial principal de '+item.unit_code);copyB.append(systemIcon(lcardGlyphs.copy));
  const detail=button('',()=>licenseView(item.unit_id),'license-icon-btn lcard-act');detail.dataset.kind='edit';detail.dataset.tip='Ver detalles y editar';detail.setAttribute('aria-label','Detalles de '+item.unit_code);detail.append(systemIcon(lcardGlyphs.info));
  const foot=el('div',undefined,'lcard-item-foot'),code=el('span',item.unit_code,'lcard-code');code.title='Identificador interno único';const acts=el('div',undefined,'license-actionbar lcard-acts');if(rows.length)acts.append(showB,copyB);acts.append(detail);foot.append(code,acts);
  box.append(top,facts,vig,creds,foot);list.append(box);}
 const empty=el('p','Ninguna licencia coincide con la búsqueda o el filtro.','lcard-empty');empty.hidden=true;list.append(empty);
 const apply=()=>{const q=search.value.trim().toLowerCase(),st=filter.value;let n=0;for(const box of list.querySelectorAll('.lcard-item')){const ok=(!q||box.dataset.search.includes(q))&&(!st||box.dataset.state===st);box.hidden=!ok;n+=ok?1:0;}empty.hidden=n>0;shown.textContent=n+' de '+card.items.length+(card.items.length===1?' licencia':' licencias');};
 search.addEventListener('input',apply);filter.addEventListener('change',apply);
 // Pie fijo: soporte de PC-DOCTOR S.A., aviso de protección y acciones (enlace seguro, impresión y PDF públicos, documento privado autorizado).
 const foot=el('footer',undefined,'lcard-foot'),contact=el('div',undefined,'lcard-contact');const line=el('span',undefined,'lcard-contact-line');for(const part of ['Teléfono: '+card.contact.phone,'Correo: '+card.contact.email,'Sitio web: ecuadorpcdoctor.com'])line.append(el('span',part,'lcard-nowrap'));contact.append(el('strong','PC-DOCTOR S.A.'),line,el('small','Las credenciales son personales y deben mantenerse protegidas. La versión pública no incluye claves, usuarios ni contraseñas.'));
 const actions=el('div',undefined,'lcard-actions'),act=(label,glyph,run,cls='secondary')=>{const b=button('',run,cls+' lcard-btn');b.append(systemIcon(lcardGlyphs[glyph]),el('span',label));actions.append(b);return b;};
 act('Enviar acceso seguro','send',async event=>{const b=event.currentTarget;if(await confirmClose({title:'¿Enviar un acceso seguro al cliente?',text:'Se generará un enlace privado nuevo (el anterior deja de servir) y se enviará al correo registrado del cliente. Para ver sus credenciales deberá identificarse e ingresar un código.',keep:'Volver',discard:'Generar y enviar',plain:true})!=='discard')return;b.disabled=true;try{licenseShareLink(await api('/api/licenses/deliveries/'+id,{action:'renew',send_mail:true}));}catch(error){toast(error.message,'error');}finally{b.disabled=false;}});
 act('Imprimir','print',()=>{const frame=el('iframe');frame.className='lcard-print-frame';frame.title='Impresión de la tarjeta pública';frame.src='/api/licenses/deliveries/'+id+'/card.pdf';frame.addEventListener('load',()=>{try{frame.contentWindow.focus();frame.contentWindow.print();}catch{window.open(frame.src,'_blank','noopener');}setTimeout(()=>frame.remove(),60000);});document.body.append(frame);});
 {const pdf=el('a',undefined,'secondary lcard-btn');pdf.href='/api/licenses/deliveries/'+id+'/card.pdf';pdf.target='_blank';pdf.rel='noopener';pdf.append(systemIcon(lcardGlyphs.pdf),el('span','PDF público'));actions.append(pdf);}
 act('Documento privado','shield',async event=>{const b=event.currentTarget;if(await confirmClose({title:'¿Generar el documento privado con credenciales?',text:'El PDF incluirá las claves, usuarios y contraseñas de estas licencias. Hazlo solo si estás autorizado y entrégalo únicamente al cliente. Cada licencia registrará la consulta a tu nombre.',keep:'Cancelar',discard:'Generar documento privado',danger:true})!=='discard')return;
  b.disabled=true;try{const reason=await licenseVaultReason('entrega-'+id,'Generar documento'),result=await api('/api/licenses/deliveries/'+id+'/private-pdf',{confirm:true,reason});licenseVaultKeep('entrega-'+id,reason);const bytes=Uint8Array.from(atob(result.pdf),ch=>ch.charCodeAt(0)),url=URL.createObjectURL(new Blob([bytes],{type:'application/pdf'})),a=el('a');a.href=url;a.download=result.name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);toast('Documento privado generado. La consulta quedó registrada.','success');}catch(error){toast(error.message,'error');}finally{b.disabled=false;}},'secondary lcard-private');
 foot.append(contact,actions);dialog.append(head,tools,list,foot);apply();}
// Smart Renewal Center (License Management Pro 5.0, Fase 4): estado real de los recordatorios por etapa y canal y próximos avisos.
function lic5RenewalCenter(rc,mailReady){const box=el('section',undefined,'lic5-src');box.setAttribute('aria-labelledby','lic5-src-title');
 const head=el('header',undefined,'lic5-src-head'),title=el('h2','Smart Renewal Center','lic5-src-title');title.id='lic5-src-title';
 const state=el('span',rc.enabled?(mailReady?'Automatización activa':'Activa, pero falta configurar el correo'):'Automatización desactivada','lic5-src-state');state.dataset.state=rc.enabled&&mailReady?'on':'off';
 head.append(title,state);box.append(head,el('p','Recordatorios por correo que la tarea diaria del servidor genera en cada etapa (hora de Ecuador). Un solo aviso por licencia, vencimiento y etapa. Las cifras salen de los avisos registrados.','license-hint'));
 const tones=['first','second','third','fourth','last'],grid=el('ol',undefined,'lic5-src-stages');
 rc.stages.forEach((st,i)=>{const li=el('li',undefined,'lic5-src-stage');li.dataset.tone=tones[Math.min(i,tones.length-1)];
  li.append(el('strong',st.days===0?'Día del vencimiento':st.days===1?'1 día antes':st.days+' días antes'),el('span',st.label,'lic5-src-label'),el('b',String(st.current)),el('small',st.current===1?'licencia en esta etapa':'licencias en esta etapa'));
  const facts=el('ul',undefined,'lic5-src-facts');for(const[n,label,tone]of [[st.sent,'enviados','ok'],[st.pending,'pendientes','wait'],[st.error,'con error','bad'],[st.skipped,'no enviados','muted']]){const f=el('li',n+' '+label);f.dataset.tone=tone;if(!n)f.dataset.zero='true';facts.append(f);}
  li.append(facts);grid.append(li);});
 box.append(grid);
 const sub=el('h3','Próximos avisos ('+rc.horizon+' días)','lic5-src-sub');box.append(sub);
 if(!rc.upcoming.length){const ok=el('p',undefined,'lic5-src-empty');ok.append(systemIcon('M20 6 9 17l-5-5'),el('span','No hay recordatorios programados para los próximos '+rc.horizon+' días.'));box.append(ok);}
 else{if(rc.unreachable)box.append(el('p',rc.unreachable+(rc.unreachable===1?' aviso no se podrá enviar por correo':' avisos no se podrán enviar por correo')+': revisa el dato del cliente.','license-alert'));
  const wrap=el('div',undefined,'lic5-src-table'),table=el('table'),thead=el('thead'),tr=el('tr');for(const label of ['Fecha','Licencia','Cliente','Etapa','Correo','WhatsApp']){const th=el('th',label);th.scope='col';tr.append(th);}thead.append(tr);table.append(thead);const tb=el('tbody');
  for(const u of rc.upcoming){const line=el('tr');const lic=el('td');lic.append(el('strong',u.code),el('small',u.product));const mail=el('td');const tag=el('span',u.mail==='listo'?'Listo':u.mail,'lic5-src-tag');tag.dataset.ok=String(u.mail==='listo');mail.append(tag);
   line.append(el('td',u.date===new Date().toLocaleDateString('en-CA',{timeZone:'America/Guayaquil'})?'Hoy':licenseDay(u.date)),lic,el('td',u.client||'—'),el('td',u.stage_label+' · vence '+licenseDay(u.expires_at)),mail,el('td',u.phone?'Teléfono registrado':'Sin teléfono'));mail.dataset.label='Correo';line.lastChild.dataset.label='WhatsApp';
   line.tabIndex=0;line.classList.add('license-report-link');line.title='Abrir el expediente';line.onclick=()=>licenseView(u.id,null,()=>window.licenseReload());line.onkeydown=e=>{if(e.key==='Enter')line.click();};tb.append(line);}
  table.append(tb);wrap.append(table);box.append(wrap);if(rc.upcoming_total>rc.upcoming.length)box.append(el('p','Se muestran '+rc.upcoming.length+' de '+rc.upcoming_total+'.','license-hint'));}
 if(rc.expired)box.append(el('p',rc.expired+(rc.expired===1?' licencia vencida sin renovar':' licencias vencidas sin renovar')+': se gestionan en la pestaña Renovaciones.','license-hint'));
 return box;}
async function licenseNotices(panel){const[data,rc]=await Promise.all([api('/api/licenses/notices'),api('/api/licenses/renewal-center').catch(()=>null)]);panel.replaceChildren();const s=data.settings;
 if(rc)panel.append(lic5RenewalCenter(rc,data.mail_ready));
 panel.append(el('h2','Configuración de los recordatorios','license-section-title'),el('p','Correos automáticos a los clientes antes del vencimiento, enviados por la tarea diaria del servidor (hora de Ecuador) con el correo autorizado de PC-DOCTOR S.A. Nunca incluyen claves, seriales ni contraseñas. No se avisa de licencias perpetuas ni sin activar.','license-hint'));
 if(!data.mail_ready)panel.append(el('p','El correo del sistema no está configurado: los avisos no se enviarán hasta configurarlo.','license-alert'));
 const form=el('form',undefined,'license-form-grid license-notices-form'),message=el('p','','form-message');message.setAttribute('role','alert');
 const on=el('label',undefined,'booking-consent wide'),enabled=el('input');asSwitch(enabled).type='checkbox';enabled.name='enabled';enabled.checked=!!s.enabled;on.append(enabled,el('span','Enviar avisos automáticos de renovación a los clientes'));form.append(on);
 licenseField(form,'Días de anticipación','days',s.days.join(', '),{max:40,help:'Por ejemplo: 30, 15, 7, 1, 0 (0 = el día del vencimiento).'});licenseField(form,'Asunto','subject',s.subject,{max:150,help:'Puedes usar {cliente}, {producto}, {fecha} y {dias}.'});
 licenseField(form,'Mensaje principal','intro',s.intro,{textarea:true,rows:4,max:1500,wide:true,help:'Separa los párrafos con una línea vacía. La ficha de la licencia, el botón «SOLICITAR RENOVACIÓN» y la firma se añaden solos.'});
 const save=el('button','Guardar configuración','primary');save.type='submit';const test=el('input');test.type='email';test.placeholder='Correo para la prueba';test.setAttribute('aria-label','Correo para la prueba');test.value=(typeof currentUser!=='undefined'&&currentUser?.email)||'';
 const testButton=button('Enviar correo de prueba',async()=>{testButton.disabled=true;try{const result=await api('/api/licenses/notices/test',{email:test.value.trim()});toast(result.ok?'Correo de prueba aceptado por el servidor de correo.':'No se pudo enviar: '+(result.result?.error||''),result.ok?'success':'error');}catch(error){toast(error.message,'error');}finally{testButton.disabled=false;}},'secondary');
 const foot=el('div',undefined,'license-dialog-actions');foot.append(test,testButton,save);form.append(message,foot);panel.append(form);
 form.onsubmit=async event=>{event.preventDefault();save.disabled=true;message.textContent='';try{await api('/api/licenses/notices',{enabled:enabled.checked,days:form.elements.days.value,subject:form.elements.subject.value,intro:form.elements.intro.value});toast('Configuración guardada.','success');}catch(error){licenseErrors(form,error,message);}finally{save.disabled=false;}};
 panel.append(el('h3','Correos registrados'));if(!data.rows.length)panel.append(el('p','Todavía no se registraron avisos.','empty-module'));
 else{const list=el('div',undefined,'license-table');for(const row of data.rows){const item=el('article',undefined,'license-row'),head=el('div',undefined,'license-row-main'),badge=el('span',row.result,'license-badge');badge.dataset.state=row.status==='enviado'?(['entregado','abierto'].includes(row.delivery)?'activa':['rebotado','fallido'].includes(row.delivery)?'vencida':'disponible'):row.status==='error'?'vencida':'anulada';
  head.append(el('strong',row.client||'Sin cliente'),el('span',row.product+' · '+row.unit_code),badge);item.append(head,el('p',[(data.stages&&data.stages[row.days])||(row.days+' días antes'),'Vence '+licenseDay(row.expires_at),row.recipient,row.sent_at?'Enviado '+formatOrderDate(row.sent_at):'',row.attempts>1?row.attempts+' intentos':'',row.last_error,row.manual?'Reenvío manual':''].filter(Boolean).join(' · '),'license-row-facts'));
  if(['enviado','error'].includes(row.status)){const actions=el('div',undefined,'license-row-actions');actions.append(button('Reenviar',async()=>{try{const result=await api('/api/licenses/notices/'+row.id+'/resend',{});toast(result.ok?'Aviso reenviado.':'No se pudo enviar: '+(result.result?.error||''),result.ok?'success':'error');licenseNotices(panel);}catch(error){toast(error.message,'error');}},'text-action'));item.append(actions);}list.append(item);}panel.append(list);}
 panel.append(el('h3','Clientes que no reciben avisos'));if(!data.optout.length)panel.append(el('p','Ninguno. Se gestiona desde «Mis licencias» en la ficha de cada cliente.','license-hint'));else{const list=el('ul',undefined,'license-renewals');for(const row of data.optout)list.append(el('li',row.name+' · desde '+formatOrderDate(row.created_at)));panel.append(list);}}
async function licenseHistory(panel){const result=await api('/api/licenses/history');panel.replaceChildren();if(!result.rows.length){panel.append(el('p','Sin movimientos todavía.','empty-module'));return;}
 const list=el('ol',undefined,'license-history');for(const row of result.rows){const item=el('li');item.append(el('span',row.detail||row.event),el('small',[formatOrderDate(row.created_at),row.actor||'Sistema',row.unit_code,row.product,row.order_code?'Orden '+row.order_code:'',row.client].filter(Boolean).join(' · ')));list.append(item);}panel.append(list);}
// «Mis licencias» en la ficha del cliente: tarjetas compactas con logo, fechas, contador de vigencia y acciones de administración.
async function renderClientLicenses(container,clientId){const box=el('section',undefined,'workspace-section client-licenses');container.append(box);
 async function paint(){box.replaceChildren(el('h2','Mis licencias'),el('p','Cargando…','system-muted'));let data;try{data=await api('/api/clients/'+clientId+'/licenses');}catch(error){box.lastChild.textContent=error.message;return;}
  if(data.can_manage&&!licenseMeta){try{await licenseLoadMeta();}catch{}}
  box.lastChild.remove();const head=box.firstChild;if(data.can_manage){const optout=el('label',undefined,'booking-consent client-licenses-optout'),check=el('input');asSwitch(check).type='checkbox';check.checked=!data.notices_off;optout.append(check,el('span','Recibe avisos de renovación por correo'));check.onchange=async()=>{try{await api('/api/licenses/optout',{client_id:String(clientId),off:!check.checked});toast(check.checked?'El cliente recibirá avisos de renovación.':'El cliente no recibirá avisos de renovación.','success');}catch(error){check.checked=!check.checked;toast(error.message,'error');}};head.after(optout);}
  if(!data.rows.length){box.append(el('p','Este cliente todavía no tiene licencias.','license-hint'));return;}
  const grid=el('div',undefined,'client-license-grid');for(const row of data.rows){const card=el('article',undefined,'client-license'),top=el('header'),title=el('div');title.append(el('strong',row.product),el('small',[row.manufacturer||row.brand,row.kind_label,row.devices?row.devices+' dispositivo'+(row.devices===1?'':'s'):''].filter(Boolean).join(' · ')));
   card.dataset.state=row.state;top.append(catalogLogo({id:row.product_id,image:'1',category:'licencia',name:row.product},{},'catalog-logo license-logo'),title,licenseBadge(row.state,row.state_label));card.append(top);
   const facts=el('dl',undefined,'client-license-facts'),fact=(label,value)=>{const b=el('div');b.append(el('dt',label),el('dd',value||'—'));facts.append(b);};
   fact('Entrega',row.delivered_at?licenseDay(row.delivered_at.slice(0,10)):'');fact('Activación',licenseDay(row.activated_at));fact('Vencimiento',row.expires_at?licenseDay(row.expires_at):(row.state==='pendiente_activacion'?'Al activarse':'Sin vencimiento'));fact('Días restantes',row.days_left===null?'—':String(Math.max(row.days_left,0)));
   fact('Orden',row.order_code);fact('Presupuesto',row.quote_code);card.append(facts,licenseMeter(row));
   if(row.renewal_history.length)card.append(el('p','Renovaciones: '+row.renewal_history.map(r=>licenseDay(r.starts_at)+' → '+licenseDay(r.expires_at)).join(' · '),'license-row-facts'));
   if(data.can_manage)card.append(licenseActionMenu(row,paint));else card.append(el('p','Las acciones y credenciales son de administración.','license-hint'));grid.append(card);}
  box.append(grid);}
 window.clientLicensesReload=paint;await paint();}
// ===== 1.5.290 · Licencias Pro Premium 4.0: Renovaciones (seguimiento comercial) y Reportes =====
const licenseFollowState={status:''};
async function licenseRenewals(panel){const data=await api('/api/licenses/renewals');panel.replaceChildren();
 const head=el('div',undefined,'license-renew-head');head.append(el('h2','Renovaciones','license-section-title'),el('p','Licencias entregadas que vencen en los próximos meses o ya vencieron, con su seguimiento comercial. Aceptar no cambia la vigencia: se actualiza solo al registrar la renovación con su fecha efectiva.','license-hint'));panel.append(head);
 // Contadores por estado (filtran la lista).
 const chips=el('div',undefined,'license-follow-chips');chips.setAttribute('role','group');chips.setAttribute('aria-label','Filtrar por estado del seguimiento');
 const order=['','sin_contactar','contactado','esperando_respuesta','aceptado','rechazado','completado'];
 for(const key of order){const n=key?data.counts[key]:data.rows.length,b=button('',()=>{licenseFollowState.status=key;paintList();chips.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.status===key)));},'license-follow-chip');b.dataset.status=key;b.setAttribute('aria-pressed',String(licenseFollowState.status===key));b.append(el('span',key?data.statuses[key]:'Todas'),el('b',String(n)));chips.append(b);}
 panel.append(chips);
 // Avisos internos configurables (sin duplicados: uno por licencia, vencimiento y anticipación).
 const cfg=el('form',undefined,'license-alert-days'),msg=el('p','','license-form-error');cfg.append(el('span','Avisos internos de vencimiento:'));
 for(const d of data.allowed_days){const box=el('label',undefined,'license-day'),cb=el('input');cb.type='checkbox';cb.value=String(d);cb.checked=data.alert_days.includes(d);box.append(cb,el('span',d===0?'El día':d+' d'));cfg.append(box);}
 const save=el('button','Guardar avisos','secondary');save.type='submit';cfg.append(save,msg);
 cfg.onsubmit=async event=>{event.preventDefault();if(save.disabled)return;save.disabled=true;msg.textContent='';try{const days=[...cfg.querySelectorAll('input:checked')].map(x=>x.value).join(',');await api('/api/licenses/alert-days',{days});toast('Avisos guardados.','success');}catch(error){msg.textContent=error.message;}finally{save.disabled=false;}};
 panel.append(cfg);
 if(!data.ready)panel.append(el('p','El seguimiento comercial estará disponible cuando se aplique la actualización de la base de datos.','license-alert'));
 const list=el('div',undefined,'license-renew-list');panel.append(list);
 function paintList(){list.replaceChildren();const rows=data.rows.filter(r=>!licenseFollowState.status||r.cycle.status===licenseFollowState.status);
  if(!rows.length){const empty=el('div',undefined,'license-empty');empty.append(systemIcon(licenseIcons.renew),el('strong',data.rows.length?'Nada con este filtro':'No hay renovaciones pendientes'),
    el('p',data.rows.length?'Cambia el filtro para ver el resto.':'Ninguna licencia entregada vence en los próximos '+Math.max(90,data.soon_days)+' días. Los avisos internos están configurados para '+data.alert_days.map(d=>d===0?'el día del vencimiento':d+' días antes').join(', ')+'.'));
   const go=el('div',undefined,'license-empty-actions');go.append(button('Ver inventario',()=>{licenseState.tab='inventario';licenseState.state='';window.licenseReload();},'secondary'),button('Registrar nueva licencia',()=>licenseNewDialog(null),'secondary'),button('Ver reportes',()=>{licenseState.tab='reportes';window.licenseReload();},'secondary'));empty.append(go);list.append(empty);return;}
  for(const r of rows){const item=el('article',undefined,'license-renew-row'),main=el('div',undefined,'license-renew-main'),side=el('div',undefined,'license-renew-side');item.dataset.status=r.cycle.status;
   const title=el('div',undefined,'license-renew-title');title.append(licenseLight(r.axes),el('strong',r.product),el('span',r.code,'license-code'));
   const badge=el('span',r.cycle.status_label,'license-follow');badge.dataset.status=r.cycle.status;title.append(badge);
   const when=r.cycle.status==='completado'?'Renovada el '+formatOrderDate(r.cycle.completed.created_at)+(r.cycle.completed.actor?' por '+r.cycle.completed.actor:''):r.axes.days_left<0?'Vencida hace '+(-r.axes.days_left)+' días ('+licenseDay(r.expires_at)+')':r.axes.days_left===0?'Vence hoy':'Vence el '+licenseDay(r.expires_at)+' · '+r.axes.days_left+' días';
   const facts=el('p',undefined,'license-renew-facts');facts.append(el('span',r.client||'Sin cliente'),el('span',when));
   if(r.cycle.last)facts.append(el('span','Último: '+r.cycle.last.status_label+(r.cycle.last.channel_label?' por '+r.cycle.last.channel_label.toLowerCase():'')+' · '+formatOrderDate(r.cycle.last.created_at)));
   if(r.cycle.next_contact)facts.append(el('span','Próximo contacto: '+licenseDay(r.cycle.next_contact),'license-next'));
   main.append(title,facts);
   side.append(button('Gestionar renovación',()=>licenseView(r.id,null,()=>window.licenseReload()),'primary'));
   if(r.cycle.status!=='completado'&&r.cycle.status!=='rechazado')side.append(button('Renovar',()=>licenseRenewDialog({id:r.id,code:r.code,expires_at:r.expires_at},()=>window.licenseReload()),'secondary'));
   item.append(main,side);list.append(item);}}
 paintList();}
const licenseReportState={kind:'proximas',from:'',to:''};
function licenseReports(panel){panel.replaceChildren();const kinds={disponibles:'Disponibles',asignadas:'Asignadas',activas:'Activas',proximas:'Próximos vencimientos',vencidas:'Vencidas',renovaciones:'Renovaciones realizadas',pendientes:'Renovaciones pendientes',vendidos:'Más vendidos',ingresos:'Ingresos por renovaciones',multiples:'Clientes con varias licencias',ventas:'Ventas',margenes:'Costos y márgenes',rotacion:'Rotación de inventario'};
 const dated=['renovaciones','vendidos','ingresos','ventas','margenes','rotacion'];
 const bar=el('div',undefined,'license-report-kinds');bar.setAttribute('role','group');bar.setAttribute('aria-label','Tipo de reporte');
 for(const[key,label]of Object.entries(kinds)){const b=button(label,()=>{licenseReportState.kind=key;f.estado='';bar.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.kind===key)));dates.hidden=!dated.includes(key);load();},'license-report-kind');b.dataset.kind=key;b.setAttribute('aria-pressed',String(licenseReportState.kind===key));bar.append(b);}
 const dates=el('form',undefined,'license-report-dates'),from=el('input'),to=el('input');from.type=to.type='date';from.value=licenseReportState.from;to.value=licenseReportState.to;from.setAttribute('aria-label','Desde');to.setAttribute('aria-label','Hasta');
 const apply=el('button','Aplicar','secondary');apply.type='submit';dates.append(el('span','Desde'),from,el('span','Hasta'),to,apply);dates.hidden=!dated.includes(licenseReportState.kind);dates.onsubmit=event=>{event.preventDefault();licenseReportState.from=from.value;licenseReportState.to=to.value;load();};
 // License Analytics 5.0: filtros por cliente, producto, proveedor y estado (el servidor indica cuáles aplican a cada reporte).
 const f=licenseReportState.filters||(licenseReportState.filters={cliente:'',producto:'',proveedor:'',estado:''});
 const filters=el('form',undefined,'license-report-filters lic5-filters');filters.setAttribute('aria-label','Filtros del reporte');
 const field=(key,label,node)=>{const box=el('label',undefined,'lic5-filter');box.dataset.key=key;node.name=key;node.value=f[key]||'';box.append(el('span',label),node);return box;};
 const fClient=el('input'),fProduct=el('input'),fSupplier=el('input'),fState=el('select'),suppliers=el('datalist');suppliers.id='lic5-suppliers';fSupplier.setAttribute('list',suppliers.id);
 fClient.placeholder='Nombre, cédula o RUC';fProduct.placeholder='Nombre';fSupplier.placeholder='Proveedor';for(const n of [fClient,fProduct,fSupplier]){n.type='search';n.maxLength=60;n.autocomplete='off';}
 const boxes={cliente:field('cliente','Cliente',fClient),producto:field('producto','Producto',fProduct),proveedor:field('proveedor','Proveedor',fSupplier),estado:field('estado','Estado',fState)};
 const applyF=el('button','Filtrar','secondary'),clearF=el('button','Limpiar','text-action');applyF.type='submit';clearF.type='button';
 filters.append(...Object.values(boxes),suppliers,applyF,clearF);
 filters.onsubmit=event=>{event.preventDefault();f.cliente=fClient.value.trim();f.producto=fProduct.value.trim();f.proveedor=fSupplier.value.trim();f.estado=fState.value;load();};
 clearF.onclick=()=>{f.cliente=f.producto=f.proveedor=f.estado='';fClient.value=fProduct.value=fSupplier.value='';fState.value='';load();};
 const paintFilters=meta=>{if(!meta){filters.hidden=true;return;}filters.hidden=false;boxes.cliente.hidden=!meta.client;boxes.proveedor.hidden=!meta.supplier;boxes.estado.hidden=!meta.status;
  fState.replaceChildren(new Option('Todos',''),...meta.status_options.map(o=>new Option(o,o)));fState.value=meta.status_options.includes(f.estado)?f.estado:'';suppliers.replaceChildren(...meta.suppliers.map(o=>new Option(o)));
  clearF.hidden=!(f.cliente||f.producto||f.proveedor||f.estado);};
 const tools=el('div',undefined,'license-report-tools'),csv=el('a',undefined,'secondary license-report-csv'),print=button('',()=>{document.body.classList.add('license-printing');const done=()=>{document.body.classList.remove('license-printing');removeEventListener('afterprint',done);};addEventListener('afterprint',done);window.print();setTimeout(done,1500);},'secondary');
 csv.append(systemIcon('M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4 M7 10l5 5 5-5 M12 15V3'),el('span','Exportar CSV'));csv.setAttribute('download','');print.append(systemIcon(licenseIcons.print),el('span','Imprimir A4'));tools.append(csv,print);
 const sheet=el('section',undefined,'license-report-sheet');sheet.setAttribute('aria-live','polite');
 panel.append(bar,dates,filters,tools,sheet);
 let seq=0;
 async function load(){const mine=++seq,kind=licenseReportState.kind,q=new URLSearchParams();if(dated.includes(kind)){if(licenseReportState.from)q.set('from',licenseReportState.from);if(licenseReportState.to)q.set('to',licenseReportState.to);}
  for(const key of ['cliente','producto','proveedor','estado'])if(f[key])q.set(key,f[key]);
  if(kind==='margenes'&&!licenseShowCosts){csv.hidden=true;filters.hidden=true;sheet.replaceChildren();const box=el('div',undefined,'license-empty');box.append(systemIcon(licenseEye.off),el('strong','Este reporte muestra costos y márgenes'),el('p','El costo de compra está oculto. Solo el personal autorizado puede mostrarlo, y la consulta queda registrada.'));if(licenseMeta?.can_view_costs)box.append(licenseEyeButton(false));sheet.append(box);return;}
  csv.hidden=false;const query=q.toString()?'?'+q.toString():'';csv.href=licenseCostQ('/api/licenses/reports/'+kind+'.csv'+query);sheet.replaceChildren(el('p','Cargando reporte…','system-muted'));
  try{const data=await api(licenseCostQ('/api/licenses/reports/'+kind+query));if(mine!==seq)return;sheet.replaceChildren();paintFilters(data.filters);
   const top=el('header',undefined,'license-report-head');top.append(el('img'),el('div'));top.firstChild.src='/static/logo-original.png';top.firstChild.alt='PC-DOCTOR S.A.';top.lastChild.append(el('strong',data.title),el('small','Licencias Pro · Órdenes Pro · '+formatOrderDate(data.generated_at)+(data.from?' · del '+licenseDay(data.from)+' al '+licenseDay(data.to):'')));sheet.append(top);
   const totals=el('dl',undefined,'license-report-totals');for(const[label,value]of Object.entries(data.totals)){const box=el('div');box.append(el('dt',label),el('dd',String(value)));totals.append(box);}sheet.append(totals);
   if(!data.rows.length){sheet.append(el('p','Sin datos para este reporte.','license-empty-line'));return;}
   const wrap=el('div',undefined,'license-report-table'),table=el('table'),thead=el('thead'),tr=el('tr');for(const[,label]of data.columns)tr.append(el('th',label));thead.append(tr);table.append(thead);const tb=el('tbody');
   for(const row of data.rows){const line=el('tr');for(const[key]of data.columns){const td=el('td',row[key]===undefined||row[key]===null?'':String(row[key]));if(key==='code'&&row.light){td.prepend(licenseLight({light:row.light}));}line.append(td);}
    if(row.id){line.tabIndex=0;line.classList.add('license-report-link');line.title='Abrir el expediente';line.onclick=()=>licenseView(row.id,null,()=>window.licenseReload());line.onkeydown=e=>{if(e.key==='Enter')line.click();};}tb.append(line);}
   table.append(tb);wrap.append(table);sheet.append(wrap);}
  catch(error){if(mine===seq)sheet.replaceChildren(el('p',error.message,'empty-module'));}}
 load();}
