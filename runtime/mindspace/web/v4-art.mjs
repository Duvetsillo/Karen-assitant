import {WIDTH,HEIGHT} from './v4-world.mjs';
import {visualState} from './v4-visuals.mjs';
let environment,atlas,expressionAtlas,frames,expressionFrames,walkHeight;
const columns={user:0,karen:1,aqua:2,rebecca:3};
function image(url){return new Promise((resolve,reject)=>{
  const img=new Image();img.onload=()=>resolve(img);img.onerror=()=>reject(new Error('No se pudo cargar el arte local. Recarga la pagina.'));img.src=url;
});}
function textureFrames(img,rows){
  const scratch=document.createElement('canvas');scratch.width=img.width;scratch.height=img.height;
  const c=scratch.getContext('2d',{willReadFrequently:true});c.drawImage(img,0,0);
  const pixels=c.getImageData(0,0,img.width,img.height).data,cw=img.width/4,ch=img.height/rows,result=[];
  for(let row=0;row<rows;row++)for(let col=0;col<4;col++){
    let left=cw,top=ch,right=0,bottom=0;
    for(let y=0;y<ch;y++)for(let x=0;x<cw;x++){
      if(pixels[((row*ch+y)*img.width+col*cw+x)*4+3]>180){left=Math.min(left,x);top=Math.min(top,y);right=Math.max(right,x);bottom=Math.max(bottom,y);}
    }
    if(right<=left||bottom<=top)throw new Error('Atlas de personajes invalido.');
    const anchorX=col*cw+cw/2,anchorY=row*ch+bottom;
    left=Math.max(0,left-8);top=Math.max(0,top-8);right=Math.min(cw,right+8);bottom=Math.min(ch,bottom+8);
    result.push({x:col*cw+left,y:row*ch+top,w:right-left,h:bottom-top,anchorX,anchorY});
  }
  return result;
}
export async function loadArt(){
  [environment,atlas,expressionAtlas]=await Promise.all([image('/art/residence-v4.png'),image('/art/characters-v4.png'),image('/art/expressions-v4.png')]);
  frames=textureFrames(atlas,4);walkHeight=Math.max(...frames.map(f=>f.h));expressionFrames=textureFrames(expressionAtlas,4);
}
export function walkFrame(facing,walking,distance){
  const row={down:0,left:1,right:2,up:3}[facing]??0;
  return row*4+(walking?[1,2,3,2][Math.floor(Math.max(0,distance)/8)%4]:0);
}
export function drawMap(canvas,presence){
  const c=canvas.getContext('2d');c.imageSmoothingEnabled=false;c.clearRect(0,0,WIDTH,HEIGHT);
  if(!environment)return;c.drawImage(environment,0,0,WIDTH,HEIGHT);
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
    frame=expressionFrames[row*4+col];
  }
  const h=height??(actor.id==='user'?64:49),w=Math.round(h*frame.w/frame.h);
  c.save();c.translate(Math.round(actor.x),Math.round(actor.y));
  if(actor.visual?.style==='hologram'){c.filter='grayscale(1) sepia(1) saturate(4) hue-rotate(125deg)';c.globalAlpha=.76;}
  if(actor.visual?.style==='mono')c.filter='grayscale(1)';
  if(actor.id==='user'){
    const scale=h/walkHeight;
    c.drawImage(img,frame.x,frame.y,frame.w,frame.h,-(frame.anchorX-frame.x)*scale,-(frame.anchorY-frame.y)*scale,frame.w*scale,frame.h*scale);
  } else c.drawImage(img,frame.x,frame.y,frame.w,frame.h,-w/2,-h,w,h);
  c.restore();
}
export function drawActors(canvas,player,presence,step=0,preferences={}){
  const c=canvas.getContext('2d');c.clearRect(0,0,WIDTH,HEIGHT);c.imageSmoothingEnabled=false;
  const home={karen:[168,193],aqua:[378,191],rebecca:[614,194]};let server=0,meeting=0;
  const actors=presence.agents.map(agent=>{
    const pos=agent.location==='servers'?[376+server++*20,448]:agent.location==='meetings'?[584+meeting++*34,407]:home[agent.id];
    return {...agent,x:pos[0],y:pos[1],visual:visualState(agent,presence,preferences)};
  });
  for(const actor of [...actors,{...player,id:'user'}].sort((a,b)=>a.y-b.y))sprite(c,actor,actor.id==='user'?step:0);
  for(const actor of actors)if(['servers','meetings'].includes(actor.location)){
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
