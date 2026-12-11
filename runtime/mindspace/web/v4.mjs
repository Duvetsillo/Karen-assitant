import {SPAWN,ROOMS,roomAt,movePlayer,projectPresence,WIDTH,HEIGHT} from './v4-world.mjs';
import {drawMap,drawActors} from './v4-art.mjs';
const stage=document.getElementById('world-stage'),map=document.getElementById('world-map'),canvas=document.getElementById('world-actors');
const location=document.getElementById('v4-location'),work=document.getElementById('v4-work'),list=document.getElementById('v4-presence');
const interact=document.getElementById('v4-interact');
const player={...SPAWN,facing:'down'},keys=new Set(),pointers=new Map();
const directions={up:[0,-1],down:[0,1],left:[-1,0],right:[1,0]};
const bindings={ArrowUp:'up',ArrowDown:'down',ArrowLeft:'left',ArrowRight:'right',w:'up',s:'down',a:'left',d:'right'};
let presence=projectPresence(null),actors=[],frame=0,lastTime=0,step=0,loggedIn=false,lastSnapshot=0,lastRoom='';
function nearby(){return actors.find(a=>Math.hypot(player.x-a.x,player.y-a.y)<45);}
function render() {
  actors=drawActors(canvas,player,presence,step);
  stage.dataset.playerX=player.x.toFixed(2);stage.dataset.playerY=player.y.toFixed(2);
  stage.dataset.room=roomAt(player.x,player.y);stage.dataset.serverOpen=String(presence.serverOpen);
  if(lastRoom!==stage.dataset.room){lastRoom=stage.dataset.room;
    location.textContent='Estás en '+(ROOMS.find(r=>r.id===lastRoom)?.name??'el pasillo')+'.';}
  interact.disabled=!nearby();
}
function clearInput(){keys.clear();pointers.clear();for(const b of document.querySelectorAll('[data-direction]'))b.setAttribute('aria-pressed','false');cancelAnimationFrame(frame);frame=0;lastTime=0;render();}
function vector(){let x=0,y=0;for(const direction of [...keys,...pointers.values()]){const d=directions[direction];x+=d[0];y+=d[1];}return [Math.sign(x),Math.sign(y)];}
function tick(time){frame=0;if(!loggedIn||document.hidden)return;const [dx,dy]=vector();
  const dt=lastTime?(time-lastTime)/1000:1/60;lastTime=time;
  if(movePlayer(player,dx,dy,dt,presence))step+=dt*12;render();
  if(dx||dy)frame=requestAnimationFrame(tick);else lastTime=0;
}
function start(){if(!frame&&loggedIn&&!document.hidden)frame=requestAnimationFrame(tick);}
function select(actor){if(actor)document.querySelector(`[data-agent="${actor.id}"]`)?.click();}
function typing(target){return target.closest?.('input,textarea,select,[contenteditable="true"]');}
document.addEventListener('keydown',event=>{
  if(!loggedIn||typing(event.target)||event.altKey||event.ctrlKey||event.metaKey)return;
  const direction=bindings[event.key]??bindings[event.key.toLowerCase()];
  if(direction){event.preventDefault();keys.add(direction);start();}
  else if(event.key.toLowerCase()==='e'&&!event.repeat)select(nearby());
});
document.addEventListener('keyup',event=>{const d=bindings[event.key]??bindings[event.key.toLowerCase()];if(d)keys.delete(d);});
for(const button of document.querySelectorAll('[data-direction]')){
  button.addEventListener('pointerdown',event=>{if(!loggedIn)return;event.preventDefault();button.setPointerCapture(event.pointerId);pointers.set(event.pointerId,button.dataset.direction);button.setAttribute('aria-pressed','true');start();});
  const release=event=>{pointers.delete(event.pointerId);button.setAttribute('aria-pressed','false');};
  for(const name of ['pointerup','pointercancel','lostpointercapture'])button.addEventListener(name,release);
}
canvas.addEventListener('pointerdown',event=>{canvas.focus();const r=canvas.getBoundingClientRect();
  const x=(event.clientX-r.left)*WIDTH/r.width,y=(event.clientY-r.top)*HEIGHT/r.height;
  select(actors.find(a=>Math.abs(a.x-x)<16&&y>a.y-40&&y<a.y+10));
});
interact.onclick=()=>select(nearby());
function apply(snapshot){presence=projectPresence(snapshot);drawMap(map,presence);render();
  work.textContent=!presence.reliable?'Estado de trabajo no disponible. Servidores sin admisión; salida libre.':
    presence.serverOpen?'Trabajo individual confirmado: '+presence.individual.join(', ')+'. Servidores abierto; salida libre.':
    'Sin trabajo individual activo confirmado. Servidores cerrado a nuevas entradas; salida libre.';
  list.replaceChildren(...presence.agents.map(a=>{const li=document.createElement('li');li.dataset.agentLocation=a.id;li.dataset.location=a.location;
    li.textContent=a.name+' · '+(ROOMS.find(r=>r.id===a.location)?.name??a.location)+' · '+(a.state==='configured'?'Conectada':'Sin conexión');return li;}));
}
window.addEventListener('mindspace:snapshot',event=>{const first=!loggedIn;loggedIn=true;lastSnapshot=performance.now();apply(event.detail);if(first)canvas.focus({preventScroll:true});});
window.addEventListener('mindspace:logout',()=>{loggedIn=false;Object.assign(player,SPAWN);clearInput();apply(null);});
window.addEventListener('blur',clearInput);
document.addEventListener('visibilitychange',()=>{clearInput();if(!document.hidden&&performance.now()-lastSnapshot>8000)apply(null);});
// Expire stale evidence even when fetch fails; no stale admission or fake work.
setInterval(()=>{if(loggedIn&&performance.now()-lastSnapshot>8000&&presence.reliable)apply(null);},1000);
drawMap(map,presence);render();
