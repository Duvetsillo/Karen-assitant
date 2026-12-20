import {WIDTH,HEIGHT,ROOMS,roomAt,movePlayer} from './v4-world.mjs';
import {visualState} from './v4-visuals.mjs';
import {drawLibrary} from './v4-library-art.mjs';
let environment,atlas,expressionAtlas,frames,expressionFrames,walkHeight;
const columns={user:0,karen:1,aqua:2,rebecca:3};
const residents=new Map();
export function resetResidents(){residents.clear();}
function image(url){return new Promise((resolve,reject)=>{
  const img=new Image();img.onload=()=>resolve(img);img.onerror=()=>reject(new Error('No se pudo cargar el arte local. Recarga la pagina.'));img.src=url;
});}
function textureFrames(img,rows){
  const scratch=document.createElement('canvas');scratch.width=img.width;scratch.height=img.height;
  const c=scratch.getContext('2d',{willReadFrequently:true});c.drawImage(img,0,0);
  const pixels=c.getImageData(0,0,img.width,img.height).data,result=[];
  for(let row=0;row<rows;row++)for(let col=0;col<4;col++){
    // Generated PNGs can have rounded dimensions; slice on integer pixel edges.
    const originX=Math.round(col*img.width/4),originY=Math.round(row*img.height/rows);
    const cw=Math.round((col+1)*img.width/4)-originX,ch=Math.round((row+1)*img.height/rows)-originY;
    let left=cw,top=ch,right=0,bottom=0;
    for(let y=0;y<ch;y++)for(let x=0;x<cw;x++){
      if(pixels[((originY+y)*img.width+originX+x)*4+3]>180){left=Math.min(left,x);top=Math.min(top,y);right=Math.max(right,x);bottom=Math.max(bottom,y);}
    }
    if(right<=left||bottom<=top)throw new Error('Atlas de personajes invalido.');
    const anchorX=originX+cw/2,anchorY=originY+bottom;
    left=Math.max(0,left-8);top=Math.max(0,top-8);right=Math.min(cw,right+8);bottom=Math.min(ch,bottom+8);
    result.push({x:originX+left,y:originY+top,w:right-left,h:bottom-top,anchorX,anchorY});
  }
  return result;
}
export async function loadArt(){
  [environment,atlas,expressionAtlas]=await Promise.all([image('/art/residence-v4.png'),image('/art/characters-v4.png'),image('/art/expressions-v4.png')]);
  frames=textureFrames(atlas,4);walkHeight=Math.max(...frames.map(f=>f.h));expressionFrames=textureFrames(expressionAtlas,8);
}
export function walkFrame(facing,walking,distance){
  const row={down:0,left:1,right:2,up:3}[facing]??0;
  return row*4+(walking?[1,2,3,2][Math.floor(Math.max(0,distance)/8)%4]:0);
}
export function residentRoute(from,to){
  const start=ROOMS.find(r=>r.id===roomAt(from.x,from.y)),end=ROOMS.find(r=>r.id===roomAt(to.x,to.y));
  const points=[];
  if(start?.id===end?.id)return [{...to}];
  const corridorY=start?.id==='library'||end?.id==='library'?280:290;
  if(start){points.push({x:start.entry,y:from.y},{x:start.entry,y:corridorY});}
  else if(Math.abs(from.y-corridorY)>1)points.push({x:from.x,y:corridorY});
  if(end)points.push({x:end.entry,y:corridorY},{x:end.entry,y:to.y});
  points.push({...to});return points;
}
export function advanceResident(state,seconds,presence){
  const before={x:state.x,y:state.y};let budget=Math.min(.25,Math.max(0,seconds));
  while(budget>0&&state.path.length){
    const next=state.path[0],dx=next.x-state.x,dy=next.y-state.y,distance=Math.hypot(dx,dy);
    if(distance<1){state.path.shift();continue;}
    const dt=Math.min(.05,budget,distance/76);
    if(!movePlayer(state,dx,dy,dt,presence))break;
    budget-=dt;
  }
  state.moving=Math.hypot(state.x-before.x,state.y-before.y)>.01;
}
export function residentFacing(actor,player){
  const dx=player.x-actor.x,dy=player.y-actor.y;
  if(Math.hypot(dx,dy)>60||roomAt(actor.x,actor.y)!==roomAt(player.x,player.y))return actor.facing??'down';
  return Math.abs(dx)>Math.abs(dy)?(dx<0?'left':'right'):(dy<0?'up':'down');
}
export function residentGesture(seconds,reduced=false,seed=0){
  return reduced?{blink:false,tilt:0}:{blink:(seconds+seed)%7.5>7.26,tilt:Math.sin(seconds*.7+seed)*.008};
}
export function drawMap(canvas,presence){
  const c=canvas.getContext('2d');c.imageSmoothingEnabled=false;c.clearRect(0,0,WIDTH,HEIGHT);
  if(!environment)return;c.drawImage(environment,0,0,768,512);drawLibrary(c);
  c.fillStyle=presence.serverOpen?'#7be7a3':'#e1a365';c.fillRect(372,340,3,6);c.fillRect(416,340,3,6);
  if(!presence.serverOpen){c.fillStyle='#dea25faa';c.fillRect(380,348,28,2);}
}
function sprite(c,actor,step,height){
  if(!frames)return;
  let img=atlas,frame=frames[walkFrame(actor.facing,actor.walking,actor.distance??0)];
  if(actor.id!=='user'){
    img=expressionAtlas;
    const col=actor.id==='karen'?(actor.visual.hair==='loose'?0:1):columns[actor.id];
    const row={neutral:0,happy:1,curious:2,focused:3}[actor.visual.expression];
    const facingRow={left:4,right:5,up:6}[actor.facing];
    frame=expressionFrames[(facingRow??(actor.blink&&row===0?7:row))*4+col];
  }
  const h=height??(actor.id==='user'?64:49),w=Math.round(h*frame.w/frame.h);
  c.save();c.translate(Math.round(actor.x),Math.round(actor.y));
  if(actor.id!=='user'&&actor.tilt)c.rotate(actor.tilt);
  if(actor.visual?.style==='hologram'){c.filter='grayscale(1) sepia(1) saturate(4) hue-rotate(125deg)';c.globalAlpha=.76;}
  if(actor.visual?.style==='mono')c.filter='grayscale(1)';
  if(actor.id==='user'){
    const scale=h/walkHeight;
    c.drawImage(img,frame.x,frame.y,frame.w,frame.h,-(frame.anchorX-frame.x)*scale,-(frame.anchorY-frame.y)*scale,frame.w*scale,frame.h*scale);
  } else c.drawImage(img,frame.x,frame.y,frame.w,frame.h,-w/2,-h,w,h);
  c.restore();
}
export function drawActors(canvas,player,presence,step=0,preferences={},seconds=0,reduced=false){
  const c=canvas.getContext('2d');c.clearRect(0,0,WIDTH,HEIGHT);c.imageSmoothingEnabled=false;
  const home={karen:[168,193],aqua:[378,191],rebecca:[614,194]};let server=0,meeting=0;
  const actors=presence.agents.map(agent=>{
    const pos=agent.location==='servers'?[376+server++*20,448]:agent.location==='meetings'?[584+meeting++*34,407]:
      agent.location==='library'?[938,290]:home[agent.id];
    const target={x:pos[0],y:pos[1]},key=agent.location;
    let state=residents.get(agent.id);
    if(!state){state={...target,key,path:[],facing:'down',time:seconds,moving:false};residents.set(agent.id,state);}
    const elapsed=Math.max(0,seconds-state.time);state.time=seconds;
    if(agent.state==='configured'&&presence.reliable){
      if(key!==state.key||(!state.path.length&&Math.hypot(state.x-target.x,state.y-target.y)>1)){
        state.path=residentRoute(state,target);state.key=key;
      }
      if(reduced){
        for(let i=0;i<400&&state.path.length;i++){advanceResident(state,.25,presence);if(!state.moving)break;}
        state.moving=false;
      } else advanceResident(state,elapsed,presence);
    } else {state.path=[];state.moving=false;}
    if(!state.moving)state.facing=residentFacing(state,player);
    const gesture=residentGesture(seconds,reduced,columns[agent.id]*1.7);
    return {...agent,x:state.x,y:state.y,facing:state.facing,moving:state.moving,
      blink:gesture.blink,tilt:gesture.tilt,visual:visualState(agent,presence,preferences)};
  });
  let dayverDraws=0;
  for(const actor of [...actors,{...player,id:'user'}].sort((a,b)=>a.y-b.y)){
    if(actor.id==='user')dayverDraws++;
    sprite(c,actor,actor.id==='user'?step:0);
  }
  if(canvas.dataset){canvas.dataset.dayverDraws=String(dayverDraws);canvas.dataset.residentDraws=String(actors.length);}
  for(const actor of actors)if(presence.reliable&&actor.state==='configured'&&
      (presence.individual.includes(actor.id)||presence.meetings.includes(actor.id))){
    c.fillStyle='#211c32';c.fillRect(actor.x-14,actor.y+3,28,9);c.fillStyle='#e9d3ae';c.font='6px monospace';c.textAlign='center';
    c.fillText(actor.location==='servers'?'TAREA':'GRUPO',actor.x,actor.y+10);
  }
  return actors;
}
export function drawPortrait(canvas,agent,presence,preferences){
  const c=canvas.getContext('2d');c.clearRect(0,0,canvas.width,canvas.height);c.imageSmoothingEnabled=false;
  if(agent)sprite(c,{...agent,x:canvas.width/2,y:canvas.height-16,visual:visualState(agent,presence,preferences)},0,canvas.height-32);
}
export function environmentPhase(seconds,reduced=false){
  if(reduced)return null;
  const t=Math.max(0,Number.isFinite(seconds)?seconds:0);
  return {steam:t%5/5,cursor:Math.floor(t/1.2)%2===0,racks:Math.floor(t/1.75)%4};
}
export function drawEnvironment(canvas,player,seconds,reduced=false){
  const c=canvas.getContext('2d');c.clearRect(0,0,WIDTH,HEIGHT);
  const phase=environmentPhase(seconds,reduced);if(!phase)return;
  c.imageSmoothingEnabled=false;
  const side=player.facing==='left'?-12:13;
  for(let i=0;i<3;i++){
    const p=(phase.steam+i/3)%1;
    c.globalAlpha=(1-p)*.35;c.fillStyle='#f4ead6';
    c.fillRect(Math.round(player.x+side+Math.sin(p*Math.PI*2)),Math.round(player.y-28-p*10),1,2);
  }
  c.globalAlpha=1;
  // Decorative pixels only: none of these are live hardware metrics or task signals.
  if(phase.cursor){
    c.fillStyle='#b4e9d5';
    for(const [x,y] of [[183,393],[218,393],[446,453],[465,451],[550,109]])c.fillRect(x,y,3,1);
  }
  const lights=[[335,397],[344,423],[330,447],[450,386],[458,410],[675,115],[675,135]];
  lights.forEach(([x,y],index)=>{c.globalAlpha=(index+phase.racks)%4===0?.55:.12;c.fillStyle='#7ddca9';c.fillRect(x,y,2,1);});
  c.globalAlpha=1;
}
