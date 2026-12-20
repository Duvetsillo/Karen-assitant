import {SPAWN,ROOMS,roomAt,movePlayer,projectPresence,WIDTH,HEIGHT,CATALOG} from './v4-world.mjs';
import {drawMap,drawActors,drawPortrait,loadArt,walkFrame,drawEnvironment,environmentPhase,resetResidents} from './v4-art.mjs';
import {visualPreferences,visualState} from './v4-visuals.mjs';
const stage=document.getElementById('world-stage'),map=document.getElementById('world-map'),canvas=document.getElementById('world-actors');
const location=document.getElementById('v4-location'),work=document.getElementById('v4-work'),list=document.getElementById('v4-presence');
const interact=document.getElementById('v4-interact');
const environmentCanvas=document.createElement('canvas');environmentCanvas.id='world-ambient';
environmentCanvas.width=WIDTH;environmentCanvas.height=HEIGHT;environmentCanvas.setAttribute('aria-hidden','true');stage.append(environmentCanvas);
const player={...SPAWN,facing:'down',walking:false,distance:0},keys=new Set(),pointers=new Map();
const preferenceKey='mindspace.v4.visual.v1';
let saved;try{saved=JSON.parse(localStorage.getItem(preferenceKey));}catch{}
const preferences=visualPreferences(saved);
const visualAgent=document.getElementById('visual-agent'),style=document.getElementById('visual-style'),hair=document.getElementById('visual-hair'),expression=document.getElementById('visual-expression');
const reducedMotion=matchMedia('(prefers-reduced-motion: reduce)');
const directions={up:[0,-1],down:[0,1],left:[-1,0],right:[1,0]};
const bindings={ArrowUp:'up',ArrowDown:'down',ArrowLeft:'left',ArrowRight:'right',w:'up',s:'down',a:'left',d:'right'};
let presence=projectPresence(null),actors=[],frame=0,lastTime=0,step=0,loggedIn=false,lastSnapshot=0,lastRoom='',artReady=false,ambientTimer=0;
function nearby(){return actors.find(a=>Math.hypot(player.x-a.x,player.y-a.y)<45);}
function render() {
  const seconds=performance.now()/1000;
  const [dx,dy]=vector();actors=drawActors(canvas,player,presence,!reducedMotion.matches&&(dx||dy)?step:0,preferences,seconds,reducedMotion.matches);
  stage.dataset.playerX=player.x.toFixed(2);stage.dataset.playerY=player.y.toFixed(2);
  stage.dataset.facing=player.facing;stage.dataset.walking=String(player.walking);
  stage.dataset.walkFrame=String(walkFrame(player.facing,player.walking,player.distance));
  stage.dataset.residents=JSON.stringify(actors.map(({id,x,y,facing,moving,location})=>({id,x,y,facing,moving,location})));
  stage.dataset.room=roomAt(player.x,player.y);stage.dataset.serverOpen=String(presence.serverOpen);
  if(lastRoom!==stage.dataset.room){lastRoom=stage.dataset.room;
    location.textContent='Estás en '+(ROOMS.find(r=>r.id===lastRoom)?.name??'el pasillo')+'.';}
  interact.disabled=!nearby()&&!nearCatalog();
  interact.textContent=nearCatalog()?'Abrir catálogo (E)':'Seleccionar personaje cercano';
  drawEnvironment(environmentCanvas,player,seconds,reducedMotion.matches||!loggedIn||!artReady);
  const ambient=environmentPhase(seconds,reducedMotion.matches||!loggedIn||!artReady);
  stage.dataset.ambient=ambient?JSON.stringify(ambient):'paused';
}
function syncAmbient(){
  clearInterval(ambientTimer);ambientTimer=0;
  if(loggedIn&&artReady&&!document.hidden&&!reducedMotion.matches)
    ambientTimer=setInterval(()=>{if(!frame)render();},125);
  render();
}
function clearInput(){keys.clear();pointers.clear();player.walking=false;for(const b of document.querySelectorAll('[data-direction]'))b.setAttribute('aria-pressed','false');cancelAnimationFrame(frame);frame=0;lastTime=0;render();}
function settle(){const [dx,dy]=vector();if(!dx&&!dy){player.walking=false;render();}}
function vector(){let x=0,y=0;for(const direction of [...keys,...pointers.values()]){const d=directions[direction];x+=d[0];y+=d[1];}return [Math.sign(x),Math.sign(y)];}
function tick(time){frame=0;if(!loggedIn||document.hidden)return;const [dx,dy]=vector();
  const dt=lastTime?(time-lastTime)/1000:1/60;lastTime=time;
  const beforeX=player.x,beforeY=player.y;
  movePlayer(player,dx,dy,dt,presence);
  const distance=Math.hypot(player.x-beforeX,player.y-beforeY);
  player.walking=distance>0;player.distance+=distance;
  if(player.walking)step+=dt*12;render();
  if(dx||dy)frame=requestAnimationFrame(tick);else lastTime=0;
}
function start(){if(!frame&&loggedIn&&artReady&&!document.hidden)frame=requestAnimationFrame(tick);}
function select(actor){if(actor)document.querySelector(`[data-agent="${actor.id}"]`)?.click();}
function nearCatalog(){return roomAt(player.x,player.y)==='library'&&Math.hypot(player.x-CATALOG.x,player.y-CATALOG.y)<42;}
function interactNearby(){if(nearCatalog()){clearInput();window.dispatchEvent(new Event('mindspace:library-open'));}else select(nearby());}
function typing(target){return target.closest?.('input,textarea,select,[contenteditable="true"]');}
document.addEventListener('keydown',event=>{
  if(!loggedIn||document.getElementById('library-dialog')?.open||typing(event.target)||event.altKey||event.ctrlKey||event.metaKey)return;
  const direction=bindings[event.key]??bindings[event.key.toLowerCase()];
  if(direction){event.preventDefault();keys.add(direction);start();}
  else if(event.key.toLowerCase()==='e'&&!event.repeat)interactNearby();
});
document.addEventListener('keyup',event=>{const d=bindings[event.key]??bindings[event.key.toLowerCase()];if(d)keys.delete(d);settle();});
for(const button of document.querySelectorAll('[data-direction]')){
  button.addEventListener('pointerdown',event=>{if(!loggedIn||document.getElementById('library-dialog')?.open)return;event.preventDefault();button.setPointerCapture(event.pointerId);pointers.set(event.pointerId,button.dataset.direction);button.setAttribute('aria-pressed','true');start();});
  const release=event=>{pointers.delete(event.pointerId);button.setAttribute('aria-pressed','false');settle();};
  for(const name of ['pointerup','pointercancel','lostpointercapture'])button.addEventListener(name,release);
}
canvas.addEventListener('pointerdown',event=>{canvas.focus();const r=canvas.getBoundingClientRect();
  const x=(event.clientX-r.left)*WIDTH/r.width,y=(event.clientY-r.top)*HEIGHT/r.height;
  select(actors.find(a=>Math.abs(a.x-x)<16&&y>a.y-40&&y<a.y+10));
});
interact.onclick=interactNearby;
function apply(snapshot){presence=projectPresence(snapshot);drawMap(map,presence);render();
  work.textContent=!presence.reliable?'Estado de trabajo no disponible. Servidores sin admisión; salida libre.':
    presence.serverOpen?'Trabajo individual confirmado: '+presence.individual.join(', ')+'. Servidores abierto; salida libre.':
    presence.individual.length?'Trabajo de proyecto confirmado. Consulta el detalle en el equipo.':
    'Sin trabajo individual activo confirmado. Servidores cerrado a nuevas entradas; salida libre.';
  updateVisuals();
}
function updateVisuals(){
  list.replaceChildren(...presence.agents.map(a=>{const v=visualState(a,presence,preferences),li=document.createElement('li');
    li.dataset.agentLocation=a.id;li.dataset.location=a.location;li.dataset.expression=v.expression;li.dataset.expressionSource=v.source;
    li.textContent=a.name+' · '+(ROOMS.find(r=>r.id===a.location)?.name??a.location)+' · '+v.activity+' · '+v.note;
    if(a.work)li.append(document.createTextNode(' · '+a.work.task+' · '+a.work.project+' · Nodo '+a.work.node));
    return li;
  }));
  const agent=presence.agents.find(a=>a.id===visualAgent.value);
  drawPortrait(document.getElementById('visual-preview'),agent,presence,preferences);
  document.getElementById('visual-note').textContent=agent?visualState(agent,presence,preferences).note:'Sin estado conectado; apariencia guardada localmente.';
}
function syncFields(){const p=preferences[visualAgent.value];style.value=p.style;hair.value=p.hair;hair.disabled=visualAgent.value!=='karen';expression.value=p.expression;updateVisuals();}
visualAgent.onchange=syncFields;
for(const field of [style,hair,expression])field.onchange=()=>{
  preferences[visualAgent.value]={style:style.value,hair:hair.value,expression:expression.value};
  updateVisuals();render();
  try{localStorage.setItem(preferenceKey,JSON.stringify(visualPreferences(preferences)));}catch{document.getElementById('visual-note').textContent+=' No se pudo guardar: cambios solo durante esta sesión.';}
};
window.addEventListener('mindspace:snapshot',event=>{const first=!loggedIn;loggedIn=true;lastSnapshot=performance.now();apply(event.detail);if(first){syncAmbient();canvas.focus({preventScroll:true});}});
window.addEventListener('mindspace:logout',()=>{loggedIn=false;resetResidents();Object.assign(player,SPAWN);clearInput();apply(null);syncAmbient();});
window.addEventListener('blur',clearInput);
document.addEventListener('visibilitychange',()=>{clearInput();if(!document.hidden&&performance.now()-lastSnapshot>8000)apply(null);syncAmbient();});
reducedMotion.addEventListener('change',syncAmbient);
// Expire stale evidence even when fetch fails; no stale admission or fake work.
setInterval(()=>{if(loggedIn&&performance.now()-lastSnapshot>8000&&presence.reliable)apply(null);},1000);
drawMap(map,presence);render();
loadArt().then(()=>{artReady=true;stage.dataset.artReady='true';document.getElementById('v4-art-state').hidden=true;drawMap(map,presence);render();syncFields();syncAmbient();})
  .catch(error=>{clearInput();document.getElementById('v4-art-state').textContent=error.message;});
