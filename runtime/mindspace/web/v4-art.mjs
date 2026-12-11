import {WIDTH,HEIGHT,ROOMS,HALL,FURNITURE,door} from './v4-world.mjs';

const rect=(c,x,y,w,h,color)=>{c.fillStyle=color;c.fillRect(Math.round(x),Math.round(y),w,h);};
function panel(c,x,y,w,h,face,edge='#271e32') {
  rect(c,x+3,y+4,w,h,'#151523');rect(c,x,y,w,h,edge);
  rect(c,x+3,y+3,w-6,h-6,face);rect(c,x+3,y+3,w-6,2,'#ffffff22');
}
function plant(c,x,y) {
  panel(c,x-7,y-5,14,15,'#997558');
  for(const [dx,dy,w,h,color] of [[-3,-24,6,22,'#569867'],[-16,-19,15,6,'#3b7756'],[1,-22,15,6,'#65ae68'],[-12,-28,10,6,'#83b875'],[2,-33,7,16,'#5b9459']]) rect(c,x+dx,y+dy,w,h,color);
}
function bookshelf(c,r) {
  panel(c,r.x,r.y,r.w,r.h,'#69433c');
  const colors=['#d48a69','#6f81a5','#c4ac6d','#657e63','#926496'];
  for(let y=r.y+8;y<r.y+r.h-8;y+=18){rect(c,r.x+5,y+12,r.w-10,3,'#b77d56');
    for(let x=r.x+7;x<r.x+r.w-8;x+=7)rect(c,x,y,4,11,colors[(Math.floor(x/7)+y)%colors.length]);}
}
function monitor(c,x,y,w=34,h=23) {
  panel(c,x,y,w,h,'#123440','#14232e');rect(c,x+4,y+4,w-8,2,'#59d0c1');
  for(let i=0;i<3;i++)rect(c,x+5,y+9+i*4,w-16-i*3,1,'#4299a2');
  rect(c,x+w/2-2,y+h,4,6,'#24303b');rect(c,x+w/2-8,y+h+5,16,3,'#18232e');
}
function lamp(c,x,y) {
  rect(c,x-2,y,4,27,'#d69b55');rect(c,x-7,y+26,14,3,'#7c4f39');
  panel(c,x-9,y-9,18,15,'#ffd98e','#815137');rect(c,x-5,y-5,10,7,'#ffe8ae');
}
function rack(c,r) {
  panel(c,r.x,r.y,r.w,r.h,'#1b303d','#0e1d2b');rect(c,r.x+3,r.y+5,3,r.h-10,'#3c7581');
  for(let y=r.y+8;y<r.y+r.h-9;y+=13){rect(c,r.x+10,y,r.w-17,9,'#101d2a');
    rect(c,r.x+13,y+3,5,2,'#5cd9ab');rect(c,r.x+r.w-13,y+3,3,2,'#7196bc');}
}
function rug(c,x,y,w,h,color) {
  panel(c,x,y,w,h,color,'#3c2c3d');c.strokeStyle='#dfb286';c.lineWidth=2;c.setLineDash([4,3]);
  c.strokeRect(x+7,y+6,w-14,h-12);c.setLineDash([]);
}
function roomArt(c,room) {
  const r=FURNITURE;
  if(room.id==='karen') {
    bookshelf(c,r[0]);bookshelf(c,r[1]);panel(c,148,52,30,28,'#dfaa68');
    rect(c,153,68,20,7,'#87554c');rug(c,64,115,156,87,'#8c474a');
    panel(c,154,130,70,36,'#b68350');rect(c,163,138,20,13,'#ead6ac');lamp(c,207,124);plant(c,47,117);
  } else if(room.id==='aqua') {
    panel(c,r[3].x,r[3].y,r[3].w,r[3].h,'#543452');panel(c,340,48,136,44,'#664576');
    for(let x=350;x<474;x+=16){rect(c,x,57,4,21,'#b398be');rect(c,x-3,55,10,4,'#302c42');}
    rect(c,348,39,118,4,'#e69cff');rug(c,330,132,109,65,'#663b86');
    panel(c,442,146,36,42,'#695076');monitor(c,444,130,28,22);plant(c,310,185);
  } else if(room.id==='rebecca') {
    panel(c,536,48,192,48,'#3f5877');for(let i=0;i<3;i++)monitor(c,548+i*55,54,43,25);
    rack(c,r[8]);rect(c,550,39,158,4,'#6be0ed');rug(c,548,133,124,66,'#344c68');plant(c,548,119);
  } else if(room.id==='office') {
    bookshelf(c,r[9]);rug(c,94,434,139,66,'#37685f');panel(c,150,402,80,38,'#b58155');
    monitor(c,155,376,32,23);monitor(c,191,376,32,23);
    panel(c,218,367,17,32,'#233f49');rect(c,223,375,7,7,'#6ae0d4');
    panel(c,170,445,30,26,'#304451');rect(c,179,470,11,6,'#202936');lamp(c,218,355);plant(c,52,480);
  } else if(room.id==='servers') {rack(c,r[11]);rack(c,r[12]);rect(c,336,337,95,3,'#5caabd');}
  else {
    bookshelf(c,r[13]);panel(c,652,345,73,37,'#d5bc94');rect(c,661,354,54,2,'#8c7a79');
    rect(c,670,363,36,2,'#987f80');plant(c,548,420);lamp(c,591,376);
    rug(c,546,425,175,75,'#905149');panel(c,564,438,136,48,'#b98251');
    for(const x of [582,633,677]){panel(c,x,423,19,12,'#a85a5b');panel(c,x,489,19,12,'#a85a5b');}
    plant(c,635,466);for(const x of [580,680]){rect(c,x,453,7,6,'#eee3c0');rect(c,x+6,454,3,4,'#eee3c0');}
  }
}
export function drawMap(canvas,presence) {
  const c=canvas.getContext('2d');c.imageSmoothingEnabled=false;
  rect(c,0,0,WIDTH,HEIGHT,'#171525');
  rect(c,15,24,738,506,'#30263d');rect(c,HALL.x,HALL.y,HALL.w,HALL.h,'#bc9680');
  for(let x=HALL.x;x<744;x+=24)for(let y=232;y<312;y+=24){rect(c,x,y,23,23,(x+y)%48?'#b8947e':'#c5a18b');}
  rug(c,274,255,220,30,'#8a4c57');
  c.textAlign='center';c.font='bold 14px monospace';c.fillStyle='#e9d4bc';c.fillText('M I N D S P A C E',384,18);
  for(const room of ROOMS) {
    panel(c,room.x-5,room.y-5,room.w+10,room.h+10,'#3a3147','#151727');
    rect(c,room.x,room.y,room.w,room.h,room.floor);
    for(let y=room.y+6;y<room.y+room.h;y+=16){rect(c,room.x+5,y,room.w-10,1,'#ffffff12');
      for(let x=room.x+8+(y%32?0:24);x<room.x+room.w;x+=48)rect(c,x,y,1,15,'#15192522');}
    rect(c,room.x+3,room.y+4,room.w-6,6,'#17172266');
    roomArt(c,room);
    const entry=door(room);rect(c,entry.x,entry.y,entry.w,entry.h,room.floor);
    rect(c,entry.x+5,entry.y+6,entry.w-10,entry.h-12,'#ffffff0b');
    const bottom=room.y>232, signX=entry.x-75, signY=bottom?room.y-15:room.y+room.h-11;
    panel(c,signX,signY,68,18,'#282333',room.color);c.fillStyle='#f4dfc5';c.font='8px monospace';
    c.fillText(room.name.toUpperCase(),signX+34,signY+12);
    rect(c,entry.x+entry.w+5,signY+4,5,9,room.id==='servers'&&!presence.serverOpen?'#e29b67':'#7bc6a4');
    if(room.id==='servers'&&!presence.serverOpen){rect(c,entry.x+3,entry.y+13,entry.w-6,3,'#c58c60');}
  }
}

export function drawCharacter(c,actor,step=0) {
  const x=Math.round(actor.x), y=Math.round(actor.y), id=actor.id;
  rect(c,x-9,y-1,18,4,'#0e11265c');
  const gait=Math.sin(step)*2;
  if(id==='karen') {
    rect(c,x-7,y-23,14,21,'#68b8d1');rect(c,x-10,y-20,20,14,'#87cae3');
    rect(c,x-9,y-28,5,9,'#a5daf1');rect(c,x+4,y-28,5,9,'#a5daf1');
    rect(c,x-7,y-19,14,9,'#153748');rect(c,x-4,y-17,3,4,'#b5f6ff');rect(c,x+2,y-17,3,4,'#b5f6ff');
  } else {
    const skin=id==='user'?'#aa7150':id==='aqua'?'#111b29':'#d3e5d4';
    rect(c,x-6,y-11,5,10+Math.round(gait),'#151926');rect(c,x+1,y-11,5,10-Math.round(gait),'#151926');
    rect(c,x-8,y-17,16,10,id==='aqua'?'#c7c7cb':'#24232f');
    rect(c,x-7,y-29,14,14,skin);rect(c,x-9,y-26,18,7,skin);
    if(id==='user') {
      for(const [dx,dy] of [[-7,-29],[-3,-31],[2,-32],[6,-29],[-9,-25]])rect(c,x+dx,y+dy,5,5,'#28222b');
      rect(c,x-4,y-22,2,2,'#211e29');rect(c,x+3,y-22,2,2,'#211e29');
      rect(c,x+8,y-17,6,7,'#f0d1a0');rect(c,x+13,y-16,3,4,'#edcda1');rect(c,x+9,y-16,4,2,'#684333');
    } else if(id==='aqua') {
      for(const [dx,dy] of [[-10,-33],[-5,-37],[0,-34],[5,-39],[8,-30]])rect(c,x+dx,y+dy,5,13,'#ed3ba0');
      rect(c,x-6,y-25,5,5,'#37e4ef');rect(c,x+2,y-25,5,5,'#37e4ef');rect(c,x-3,y-18,7,2,'#f7e1eb');
      rect(c,x-6,y-14,4,7,'#162536');rect(c,x+2,y-14,4,7,'#ec4b9f');
    } else {
      rect(c,x-8,y-31,16,7,'#7be4c1');rect(c,x-12,y-29,4,15,'#73caac');rect(c,x+8,y-29,4,15,'#73caac');
      rect(c,x-5,y-22,3,2,'#e25683');rect(c,x+3,y-22,3,2,'#e25683');rect(c,x-5,y-14,11,3,'#d88194');
    }
  }
}
export function drawActors(canvas,player,presence,step=0) {
  const c=canvas.getContext('2d');c.clearRect(0,0,WIDTH,HEIGHT);c.imageSmoothingEnabled=false;
  const home={karen:[136,184],aqua:[384,184],rebecca:[632,184]};
  let server=0, meeting=0;
  const actors=presence.agents.map(agent=>{
    const pos=agent.location==='servers'?[354+server++*30,430]:agent.location==='meetings'?[590+meeting++*40,414]:home[agent.id];
    return {id:agent.id,x:pos[0],y:pos[1],state:agent.state,name:agent.name};
  });
  for(const actor of [...actors,{...player,id:'user'}].sort((a,b)=>a.y-b.y))drawCharacter(c,actor,actor.id==='user'?step:0);
  for(const actor of actors){c.font='8px monospace';c.textAlign='center';c.fillStyle='#e6d8db';
    c.fillText(actor.name,actor.x,actor.y+13);c.fillStyle=actor.state==='configured'?'#87d6c1':'#e0a08c';
    c.fillText(actor.state==='configured'?'CONECTADA':'SIN CONEXION',actor.x,actor.y+23);}
  return actors;
}
