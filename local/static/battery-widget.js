'use strict';
const BatteryWidget=(()=>{
const VERSION='7.1';
const el=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
const BATTERY_STATES={pendiente:'Pendiente de diagnóstico',evaluada:'Evaluada',no_evaluada:'No se pudo evaluar'};
const batteryNumber=new Intl.NumberFormat('es-EC',{maximumFractionDigits:2});
function batteryValue(record){return record.status==='evaluada'?batteryNumber.format(record.percent)+' %':BATTERY_STATES[record.status];}
const batteryConditions=[
 [90,'esmeralda','Excelente'],[80,'verde','Buen estado'],[60,'amarillo','Desgaste moderado'],
 [40,'naranja','Desgaste elevado'],[0,'rojo','Estado crítico'],
];
function batteryBasisPoints(value){
 const match=/^([0-9]{1,3})(?:[.,]([0-9]{1,2}))?$/.exec(value);
 if(!match)return null;
 const points=Number(match[1])*100+Number((match[2]||'').padEnd(2,'0'));
 return points<=10000?points:null;
}
const batteryMotionKey='ordenes-pro:bateria-sin-animaciones';
const batteryWidgetSelector='.equip-battery-widget';
const SEGMENT_COUNT=5;
let batteryObserver,motionInitialized=false;
const mountedWidgets=new WeakMap();
function setBatteryMotionDisabled(disabled){
 document.documentElement.toggleAttribute('data-battery-motion-disabled',disabled);
}
function readMotionPreference(){
 try{setBatteryMotionDisabled(localStorage.getItem(batteryMotionKey)==='1');}catch{}
}
function syncPageMotion(){
 document.documentElement.toggleAttribute('data-battery-page-hidden',document.hidden);
 if(document.hidden)return;
 readMotionPreference();
 if(!batteryObserver)return;
 for(const widget of document.querySelectorAll(batteryWidgetSelector)){
  batteryObserver.unobserve(widget);
  batteryObserver.observe(widget);
 }
}
function initBatteryMotion(){
 if(motionInitialized)return;
 motionInitialized=true;
 document.addEventListener('visibilitychange',syncPageMotion);
 // Algunos navegadores restauran la ventana sin emitir visibilitychange: el foco y pageshow vuelven a sincronizar.
 window.addEventListener('pageshow',syncPageMotion);
 window.addEventListener('focus',syncPageMotion);
 window.addEventListener('storage',event=>{
  if(event.key===null||event.key===batteryMotionKey)readMotionPreference();
 });
 if('IntersectionObserver' in window){
  batteryObserver=new IntersectionObserver(entries=>{
   for(const entry of entries){
    if(entry.target.isConnected)entry.target.toggleAttribute('data-battery-visible',entry.isIntersecting);
   }
  });
  new MutationObserver(records=>{
   for(const record of records)for(const removed of record.removedNodes){
    if(removed.nodeType!==1||removed.isConnected)continue;
    if(removed.matches(batteryWidgetSelector))batteryObserver.unobserve(removed);
    for(const widget of removed.querySelectorAll(batteryWidgetSelector))batteryObserver.unobserve(widget);
   }
   for(const record of records)for(const added of record.addedNodes){
    if(added.nodeType!==1||!added.isConnected)continue;
    if(added.matches(batteryWidgetSelector))batteryObserver.observe(added);
    for(const widget of added.querySelectorAll(batteryWidgetSelector))batteryObserver.observe(widget);
   }
  }).observe(document.body,{childList:true,subtree:true});
 }
 syncPageMotion();
 if(document.hidden)readMotionPreference();
}
function batteryToneMeta(points,status,absent){
 if(points===null){
  const key=status==='no_evaluada'?'no_evaluada':'pendiente';
  return {tone:'pendiente',label:absent?'Batería no instalada':BATTERY_STATES[key],health:null,wear:null};
 }
 const [,tone,label]=batteryConditions.find(([min])=>points>=min*100);
 return {
  tone,
  label,
  health:points/100,
  wear:(10000-points)/100,
 };
}
function buildBatteryIcon(){
 // Motor 7.x: carcasa HTML/CSS con profundidad 3D. Sin defs SVG compartidos.
 const icon=el('span',undefined,'equip-battery-icon');
 icon.setAttribute('aria-hidden','true');
 icon.setAttribute('focusable','false');
 const shell=el('span',undefined,'equip-battery-shell');
 const caseNode=el('span',undefined,'equip-battery-case');
 const rim=el('span',undefined,'equip-battery-rim');
 const chamber=el('span',undefined,'equip-battery-chamber');
 const glass=el('span',undefined,'equip-battery-glass');
 const shine=el('span',undefined,'equip-battery-slot-shine');
 const terminal=el('span',undefined,'equip-battery-terminal');
 const levels=[];
 const lights=[];
 for(let i=0;i<SEGMENT_COUNT;i++){
  const segment=el('span',undefined,'equip-battery-segment');
  segment.dataset.segment=String(i);
  const slot=el('span',undefined,'equip-battery-slot');
  const level=el('span',undefined,'equip-battery-level');
  level.style.setProperty('--battery-fill','0');
  const fill=el('span',undefined,'equip-battery-fill');
  const sheen=el('span',undefined,'equip-battery-sheen');
  level.append(fill,sheen);
  const light=el('span',undefined,'equip-battery-light');
  light.style.setProperty('--battery-fill','0');
  const glow=el('span',undefined,'equip-battery-glow');
  glow.style.setProperty('--battery-segment',String(i));
  light.append(glow);
  segment.append(slot,level,light);
  chamber.append(segment);
  levels.push(level);
  lights.push(light);
 }
 rim.append(chamber,shine);
 shell.append(caseNode,rim,glass);
 icon.append(shell,terminal);
 return {icon,levels,lights,caseNode,terminal};
}
function batteryHealthPremium(node,formatOrderDate){
 if(mountedWidgets.has(node))return mountedWidgets.get(node);
 initBatteryMotion();
 node.classList.add('equip-battery-widget');
 node.dataset.batteryEngine=VERSION;
 // El portal monta el indicador en un nodo que ya está en el documento.
 if(!batteryObserver)node.setAttribute('data-battery-visible','');
 else if(node.isConnected)batteryObserver.observe(node);
 const {icon,levels,lights}=buildBatteryIcon();
 const visual=el('span',undefined,'equip-battery-visual');
 const condition=el('span',undefined,'equip-battery-condition');
 const copy=el('span',undefined,'equip-battery-copy');
 const title=el('span','SALUD DE BATERÍA','equip-battery-title');
 const status=el('span',undefined,'equip-battery-status');
 const percent=el('strong',undefined,'equip-battery-percent');
 const wear=el('span',undefined,'equip-battery-wear');
 const reviewed=el('time',undefined,'sr-only');
 visual.append(icon,condition);copy.append(title,status,percent,wear,reviewed);node.append(visual,copy);
 let previousPoints,previousStatus,previousDate,previousSafety,previousWear,previousAbsent;
 const applyFills=points=>{
  const measured=points!==null;
  levels.forEach((level,i)=>{
   const fill=measured?Math.max(0,Math.min(1,(points-i*2000)/2000)):0;
   const next=String(fill);
   if(level.style.getPropertyValue('--battery-fill')!==next){
    level.style.setProperty('--battery-fill',next);
    lights[i].style.setProperty('--battery-fill',next);
   }
   level.toggleAttribute('data-battery-filled',fill>0);
   lights[i].toggleAttribute('data-battery-filled',fill>0);
  });
 };
 // Cancela onda, pulso y transiciones al pasar a pendiente/no evaluada/no instalada.
 const stopResidualMotion=()=>{
  for(const animation of node.getAnimations({subtree:true})){
   try{animation.cancel();}catch{}
  }
 };
 const paint=record=>{
  const absent=record.condition==='absent'||record.advanced?.condition==='absent';
  const points=record.status==='evaluada'&&!absent?batteryBasisPoints(record.percent):null;
  const measured=points!==null;
  const safety=record.safety===true||!!record.advanced?.hazards?.length;
  const showWear=record.showWear!==false;
  if(points!==previousPoints||record.status!==previousStatus||safety!==previousSafety||showWear!==previousWear||absent!==previousAbsent){
   const meta=batteryToneMeta(points,record.status,absent);
   // Salud, desgaste, porcentaje y tono se escriben juntos para no desincronizar la UI.
   node.dataset.tone=meta.tone;
   node.toggleAttribute('data-battery-safety',safety&&measured);
   title.textContent=safety&&measured?'Riesgo crítico':'SALUD DE BATERÍA';
   status.hidden=measured;
   status.textContent=measured?'':meta.label;
   percent.hidden=!measured;
   percent.textContent=measured?batteryNumber.format(meta.health)+' %':'';
   condition.hidden=!measured;
   condition.textContent=measured?meta.label:'';
   wear.hidden=!measured||!showWear;
   wear.textContent=wear.hidden?'':'Desgaste: '+batteryNumber.format(meta.wear)+' %';
   if(points!==previousPoints)applyFills(points);
   if(!measured)stopResidualMotion();
   const summary=[
    safety&&measured?'Riesgo crítico':null,
    measured?meta.label+' · Salud '+batteryNumber.format(meta.health)+' %':meta.label,
    measured&&showWear?'Desgaste '+batteryNumber.format(meta.wear)+' %':null,
   ].filter(Boolean).join(' · ');
   node.setAttribute('aria-label',summary);
   previousPoints=points;previousStatus=record.status;previousSafety=safety;previousWear=showWear;previousAbsent=absent;
  }
  const date=record.created_at||'';
  if(date!==previousDate){
   reviewed.hidden=!date;
   reviewed.dateTime=date;
   reviewed.textContent=date?'Última revisión · '+formatOrderDate(date):'';
   node.title=[node.matches('button')?'Abrir diagnóstico de batería':'',reviewed.textContent].filter(Boolean).join(' · ');
   previousDate=date;
  }
 };
 mountedWidgets.set(node,paint);
 return paint;
}
// Al sustituir el contenido circundante, algunos navegadores recrean las
// animaciones CSS aunque se reutilice el mismo nodo. Conserva su fase visual.
function preserveMotion(widgets,replace){
 const frames=[];
 for(const widget of widgets){
  for(const animation of widget.getAnimations({subtree:true})){
   if(animation.animationName&&typeof animation.currentTime==='number'){
    frames.push([animation.effect.target,animation.animationName,animation.currentTime]);
   }
  }
 }
 replace();
 for(const [target,name,time] of frames){
  if(!target.isConnected)continue;
  const animation=target.getAnimations().find(item=>item.animationName===name);
  if(animation&&animation.currentTime<time)animation.currentTime=time;
 }
}
return {
 version:VERSION,
 preserveMotion,
 states:BATTERY_STATES,
 number:batteryNumber,
 value:batteryValue,
 basisPoints:batteryBasisPoints,
 motionKey:batteryMotionKey,
 setMotionDisabled:setBatteryMotionDisabled,
 render:batteryHealthPremium,
 conditions:batteryConditions,
 toneMeta:batteryToneMeta,
};
})();
