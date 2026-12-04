import * as THREE from 'three';

const $ = id => document.getElementById(id);
const colors = {idle:0x72b7c9,routing:0xc4a0ff,processing:0xe3bb73,generating:0x6ce5ef,memory:0x91d4ae,tools:0x82a7ff,error:0xff8794,disconnected:0x687481};
const names = {idle:'En reposo',routing:'Seleccionando modelo',processing:'Procesando',generating:'Generando',memory:'Acceso a memoria',tools:'Resultado de herramienta',error:'Error de petición',disconnected:'Desconectado'};
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const mobile = matchMedia('(pointer: coarse)').matches || innerWidth < 760;
const constrained = mobile || (navigator.hardwareConcurrency || 4) <= 4;
const count = constrained ? 150 : 280;
const fps = constrained ? 24 : 30;
let state = 'disconnected', pulse = 0, angle = 0, tilt = .12, paused = reduced.matches;
let renderer, scene, camera, group, pointsMaterial, lineMaterial, pulseMaterial, pulseGeometry;
let frame = 0, previousTime = 0, lastData = 0, source, reconnectTimer, staleTimer, attempt = 0;
let epoch, cursor = 0, pulseIndex = 0, drag;
const coordinates = [], edges = [];

function setState(next) {
  state = next in colors ? next : 'disconnected';
  $('state').textContent = names[state];
  $('state').style.color = '#' + colors[state].toString(16).padStart(6,'0');
  if (pointsMaterial) {
    pointsMaterial.color.setHex(colors[state]);
    lineMaterial.color.setHex(colors[state]);
    pulseMaterial.color.setHex(colors[state]);
  }
}

function initializeGraphics() {
  try {
    renderer = new THREE.WebGLRenderer({alpha:true,antialias:!constrained,powerPreference:'low-power'});
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, constrained ? 1.25 : 1.5));
    $('viewport').append(renderer.domElement);
    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(42,1,.1,30);camera.position.z=5.9;
    group = new THREE.Group();scene.add(group);
    for(let i=0;i<count;i++) {
      const y=1-2*(i+.5)/count, r=Math.sqrt(1-y*y), a=i*Math.PI*(3-Math.sqrt(5));
      coordinates.push(new THREE.Vector3(Math.cos(a)*r*1.65,y*1.65,Math.sin(a)*r*1.65));
    }
    const geometry=new THREE.BufferGeometry().setFromPoints(coordinates);
    // Soft circular points, without external textures or post-processing.
    const canvas=document.createElement('canvas');canvas.width=canvas.height=32;
    const ctx=canvas.getContext('2d'),gradient=ctx.createRadialGradient(16,16,0,16,16,16);
    gradient.addColorStop(0,'white');gradient.addColorStop(.2,'#ffffffdd');gradient.addColorStop(1,'#ffffff00');
    ctx.fillStyle=gradient;ctx.fillRect(0,0,32,32);
    pointsMaterial=new THREE.PointsMaterial({color:colors.idle,size:.065,map:new THREE.CanvasTexture(canvas),transparent:true,depthWrite:false,blending:THREE.AdditiveBlending});
    group.add(new THREE.Points(geometry,pointsMaterial));
    const lines=[];
    for(let i=0;i<count;i++) for(let j=i+1;j<count;j++) {
      if(coordinates[i].distanceToSquared(coordinates[j])< (constrained ? .43 : .31)) {
        lines.push(coordinates[i],coordinates[j]);edges.push([i,j]);
      }
    }
    lineMaterial=new THREE.LineBasicMaterial({color:colors.idle,transparent:true,opacity:.15,depthWrite:false,blending:THREE.AdditiveBlending});
    group.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(lines),lineMaterial));
    pulseGeometry=new THREE.BufferGeometry();pulseGeometry.setAttribute('position',new THREE.BufferAttribute(new Float32Array(36),3));
    pulseMaterial=new THREE.LineBasicMaterial({color:colors.generating,transparent:true,opacity:0,depthWrite:false,blending:THREE.AdditiveBlending});
    group.add(new THREE.LineSegments(pulseGeometry,pulseMaterial));
    const shell=new THREE.LineSegments(new THREE.WireframeGeometry(new THREE.IcosahedronGeometry(1.68,1)),new THREE.LineBasicMaterial({color:0x346780,transparent:true,opacity:.045}));
    group.add(shell);
    new ResizeObserver(resize).observe($('viewport'));resize();
    renderer.domElement.addEventListener('webglcontextlost',event=>{event.preventDefault();cancelAnimationFrame(frame);$('graphics-error').hidden=false;});
    renderer.domElement.addEventListener('webglcontextrestored',()=>{$('graphics-error').hidden=true;schedule();});
    $('render-info').textContent=`Renderizado en este dispositivo · ${count} nodos · máximo ${fps} FPS`;
    schedule();
  } catch {
    $('graphics-error').hidden=false;$('render-info').textContent='Modo de telemetría sin WebGL';
  }
}

function resize(){if(!renderer)return;const rect=$('viewport').getBoundingClientRect();renderer.setSize(rect.width,rect.height,false);camera.aspect=rect.width/rect.height;camera.updateProjectionMatrix();}
function schedule(){cancelAnimationFrame(frame);previousTime=0;if(!document.hidden && renderer)frame=requestAnimationFrame(render);}
function render(now){
  if(document.hidden)return;
  frame=requestAnimationFrame(render);
  if(previousTime && now-previousTime<1000/fps)return;
  const delta=previousTime ? Math.min((now-previousTime)/1000,.1) : 0;previousTime=now;
  if(!paused && !reduced.matches)angle+=delta*.085;
  group.rotation.set(tilt,angle,0);
  pulse=Math.max(0,pulse-delta*1.8);
  pulseMaterial.opacity=reduced.matches ? 0 : pulse*.95;
  pointsMaterial.size=.065+(reduced.matches ? 0 : pulse*.035);
  renderer.render(scene,camera);
}

function activate(event){
  if(!pointsMaterial || reduced.matches)return;
  pulse=1;pulseIndex=(pulseIndex+17)%coordinates.length;
  const positions=pulseGeometry.attributes.position.array;
  let current=pulseIndex;
  for(let i=0;i<6;i++) {
    const neighbors=edges.filter(edge=>edge.includes(current));
    const edge=neighbors[(event.id+i)%neighbors.length];
    const next=edge ? (edge[0]===current ? edge[1] : edge[0]) : (current+1)%count;
    coordinates[current].toArray(positions,i*6);coordinates[next].toArray(positions,i*6+3);current=next;
  }
  pulseGeometry.attributes.position.needsUpdate=true;
}

function number(value, digits=0){return typeof value==='number' && Number.isFinite(value) ? value.toLocaleString('es',{maximumFractionDigits:digits}) : '—';}
function clearConnection(text){
  $('connection').textContent=text;$('connection').dataset.online='false';setState('disconnected');
  for(const id of ['model','speed','latency','cpu','ram'])$(id).firstChild.textContent='—';
  for(const id of ['ollama','gateway','servers','home_assistant']){$(id).textContent='Sin datos';$(id).dataset.ok='false';}
  $('cpu-meter').hidden=$('ram-meter').hidden=true;
  $('detail').textContent='Esperando eventos reales';$('residents').textContent='Sin telemetría vigente';
}

function update(value){
  lastData=Date.now();attempt=0;
  const connected=value.backend==='connected';
  if(!connected){clearConnection('Backend desconectado');$('freshness').textContent='Proxy no disponible; reconexión automática';return;}
  $('connection').textContent='Conectado';$('connection').dataset.online='true';
  if(epoch!==value.epoch || value.reset_required){epoch=value.epoch;cursor=0;}
  let latestEvent;
  for(const event of value.events || [])if(event.id>cursor){cursor=event.id;latestEvent=event;if(event.state!=='idle')activate(event);}
  const active=value.active || [], last=value.last, t=value.telemetry || {};
  const current=active.at(-1);
  setState(current?.state || (last?.error ? 'error' : 'idle'));
  $('model').textContent=current?.model || 'En reposo';
  $('residents').textContent=t.resident_models?.length ? `Residentes: ${t.resident_models.join(' / ')}` : 'Sin modelos residentes reportados';
  $('speed').firstChild.textContent=number(last?.tokens_per_second,1);
  $('latency').firstChild.textContent=number(last?.total_ms);
  $('detail').textContent=active.length ? `${active.length} petición${active.length===1?'':'es'} en curso` : last ? `Última petición · ${new Date(last.at*1000).toLocaleTimeString('es')} · ${last.model || 'sin LLM'}` : 'Sin peticiones observadas';
  $('cpu').textContent=t.cpu_percent==null ? '—' : `${number(t.cpu_percent,1)} %`;
  $('cpu-label').textContent=`CPU · ${t.cpu_scope==='container'?'CT101':'host / vista del SO'}`;
  $('ram').textContent=t.ram_used_bytes==null ? '—' : `${number(t.ram_used_bytes/2**30,1)} / ${number(t.ram_total_bytes/2**30,1)} GB`;
  $('ram-label').textContent=`RAM · ${t.ram_scope==='container'?'CT101':'vista del SO'}`;
  for(const [id,v] of [['cpu-meter',t.cpu_percent],['ram-meter',t.ram_total_bytes ? t.ram_used_bytes/t.ram_total_bytes*100:null]]){$(id).hidden=v==null;if(v!=null)$(id).value=v;}
  for(const id of ['ollama','gateway','servers','home_assistant']){
    const ok=['connected','reachable'].includes(t[id]);$(id).dataset.ok=String(ok);
    $(id).textContent=ok ? (id==='gateway'?'Puerto accesible':'Conectado') : t[id]==='unknown'?'Sin datos':'Desconectado';
  }
  $('freshness').textContent=`Muestra ${new Date(value.sampled_at*1000).toLocaleTimeString('es')} · recursos cada 5 s`;
  window.dispatchEvent(new CustomEvent('karen:neural',{detail:value}));
}

function connect(){
  clearTimeout(reconnectTimer);source?.close();if(document.hidden || !navigator.onLine)return;
  source=new EventSource('/events');
  source.addEventListener('snapshot',event=>{try{update(JSON.parse(event.data));}catch{clearConnection('Datos no válidos');}});
  source.onerror=()=>{source.close();clearConnection('Reconectando');reconnectTimer=setTimeout(connect,Math.min(30000,1000*2**Math.min(attempt++,5))*(.8+Math.random()*.4));};
}

$('rotation').setAttribute('aria-pressed',String(paused));
$('rotation').textContent=paused?'Activar rotación':'Pausar rotación';
$('rotation').onclick=()=>{paused=!paused;$('rotation').setAttribute('aria-pressed',String(paused));$('rotation').textContent=paused?'Activar rotación':'Pausar rotación';};
$('reset').onclick=()=>{angle=0;tilt=.12;if(camera)camera.position.z=5.9;};
$('viewport').addEventListener('pointerdown',event=>{drag={x:event.clientX,y:event.clientY};$('viewport').setPointerCapture(event.pointerId);});
$('viewport').addEventListener('pointermove',event=>{if(!drag)return;angle+=(event.clientX-drag.x)*.008;tilt=Math.max(-1,Math.min(1,tilt+(event.clientY-drag.y)*.005));drag={x:event.clientX,y:event.clientY};});
for(const event of ['pointerup','pointercancel','lostpointercapture'])$('viewport').addEventListener(event,()=>drag=null);
$('viewport').addEventListener('keydown',event=>{if(!camera)return;if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','+','-'].includes(event.key)){event.preventDefault();angle+=event.key==='ArrowLeft'?-.1:event.key==='ArrowRight'?.1:0;tilt+=event.key==='ArrowUp'?-.1:event.key==='ArrowDown'?.1:0;if(event.key==='+'||event.key==='-')camera.position.z=Math.max(4,Math.min(8,camera.position.z+(event.key==='+'?-.2:.2)));}});
$('viewport').addEventListener('wheel',event=>{if(!camera || !event.ctrlKey)return;event.preventDefault();camera.position.z=Math.max(4,Math.min(8,camera.position.z+event.deltaY*.005));},{passive:false});
document.addEventListener('visibilitychange',()=>{if(document.hidden){cancelAnimationFrame(frame);clearTimeout(reconnectTimer);source?.close();}else{clearConnection('Reconectando');schedule();connect();}});
reduced.addEventListener('change',()=>{paused=reduced.matches;});
window.addEventListener('offline',()=>{source?.close();clearTimeout(reconnectTimer);clearConnection('Sin red');});
window.addEventListener('online',()=>{clearConnection('Reconectando');connect();});
staleTimer=setInterval(()=>{if(!document.hidden && lastData && Date.now()-lastData>8000){clearConnection('Datos caducados');source?.close();connect();}},3000);
initializeGraphics();connect();
