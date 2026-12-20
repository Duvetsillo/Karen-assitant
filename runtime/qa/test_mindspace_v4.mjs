import test from 'node:test';
import assert from 'node:assert/strict';
import {ROOMS,SPAWN,FURNITURE,roomAt,walkable,movePlayer,projectPresence} from '../mindspace/web/v4-world.mjs';
import {visualPreferences,visualState} from '../mindspace/web/v4-visuals.mjs';
import {walkFrame,environmentPhase,residentRoute,advanceResident,residentFacing,residentGesture,drawActors,resetResidents} from '../mindspace/web/v4-art.mjs';

const idle={serverOpen:false};
function route(player,points,presence) {
  for(const target of points) {
    let ticks=0;
    while(Math.hypot(target.x-player.x,target.y-player.y)>1.4 && ticks++<2000)
      movePlayer(player,Math.sign(target.x-player.x),Math.sign(target.y-player.y),1/60,presence);
    assert.ok(ticks<2000,`Blocked route ${JSON.stringify(target)} at ${JSON.stringify(player)}`);
  }
}
test('office spawn, six rooms, all entrances and full return route',()=>{
  assert.equal(ROOMS.length,7);const player={...SPAWN};assert.equal(roomAt(player.x,player.y),'office');
  route(player,[{x:134,y:456},{x:134,y:290}],idle);
  for(const [x,y,id] of [[177,194,'karen'],[383,194,'aqua'],[584,194,'rebecca'],[618,401,'meetings'],[134,456,'office']]) {
    route(player,[{x,y:290},{x,y}],idle);assert.equal(roomAt(player.x,player.y),id);
    route(player,[{x,y:290}],idle);
  }
  route(player,[{x:394,y:290},{x:394,y:420}],{serverOpen:true});
  assert.equal(roomAt(player.x,player.y),'servers');
  route(player,[{x:394,y:290}],idle);assert.equal(roomAt(player.x,player.y),'hall');
  assert.equal(walkable(394,358,{x:394,y:357},idle),false);
});

test('library extends the hall without changing original rooms; catalogue and return are reachable',()=>{
  const player={...SPAWN};
  route(player,[{x:134,y:456},{x:134,y:280},{x:790,y:280},{x:1008,y:280}],idle);
  assert.equal(roomAt(player.x,player.y),'library');
  assert.ok(Math.hypot(player.x-1036,player.y-286)<42);
  route(player,[{x:790,y:280},{x:134,y:280},{x:134,y:456}],idle);
  assert.equal(roomAt(player.x,player.y),'office');
  assert.deepEqual(ROOMS.slice(0,6).map(r=>[r.id,r.x,r.y,r.w,r.h,r.entry]),[
    ['karen',86,60,192,166,177],['aqua',294,60,180,166,383],['rebecca',492,60,192,166,584],
    ['office',54,352,230,132,134],['servers',298,352,184,132,394],['meetings',506,352,204,132,618]]);
});
test('walls, furniture, frame clamp and diagonal normalization',()=>{
  assert.equal(walkable(5,270,SPAWN,idle),false);
  for(const r of FURNITURE)assert.equal(walkable(r.x+5,r.y+5,SPAWN,{serverOpen:true}),false);
  const a={x:380,y:290},b={...a};movePlayer(a,1,0,1,{serverOpen:true});movePlayer(b,1,1,1,{serverOpen:true});
  assert.ok(Math.abs(Math.hypot(a.x-380,a.y-290)-Math.hypot(b.x-380,b.y-290))<.001);
  assert.ok(a.x-380<=3.8+.001);
});
export function fixture(group=false) {
  const ids=['karen','aqua'];
  return {guardian:{online:true,stopped:false,active:['j1','j2'],suspended:[]},
    agents:ids.concat('rebecca').map(id=>({id,name:id,state:'configured'})),
    active_jobs:ids.map((agent,i)=>({id:'j'+(i+1),agent,state:'running',task_id:group?'shared':'j'+(i+1)})),
    collaborations:group?[{confirmed:true,state:'running',task_id:'shared',agents:ids,job_ids:['j1','j2']}]:[]};
}
test('individual jobs, unrelated concurrency and missing evidence never create a meeting',()=>{
  const p=projectPresence(fixture());assert.equal(p.serverOpen,true);assert.deepEqual(p.meetings,[]);
  assert.deepEqual(p.individual,['karen','aqua']);
  const s=fixture();s.guardian.active=[];assert.equal(projectPresence(s).serverOpen,false);
  assert.equal(projectPresence({}).serverOpen,false);
});
test('verified project work maps to the resident context and exposes the real node',()=>{
  const snapshot=fixture();
  for (const job of snapshot.active_jobs) Object.assign(job,{
    activity:'resident.text',node:'ct101',task:'Review capacity',project:'Infrastructure'
  });
  const presence=projectPresence(snapshot);
  assert.equal(presence.serverOpen,false);
  assert.equal(presence.agents[0].location,'library');
  assert.equal(presence.agents[0].work.node,'ct101');
  assert.equal(presence.agents[1].location,'aqua');
  assert.deepEqual(presence.meetings,[]);
  snapshot.active_jobs[0].space='meetings';
  assert.equal(projectPresence(snapshot).agents[0].location,'meetings');
  snapshot.guardian.active=[];
  assert.equal(projectPresence(snapshot).agents[0].work,undefined);
  const from={x:168,y:193},to={x:938,y:290};
  const actor={...from,path:residentRoute(from,to)};
  for(let i=0;i<2000&&actor.path.length;i++){
    const before={x:actor.x,y:actor.y};
    advanceResident(actor,1/60,idle);
    assert.ok(walkable(actor.x,actor.y,before,idle));
  }
  assert.equal(roomAt(actor.x,actor.y),'library');
  assert.ok(Math.hypot(actor.x-to.x,actor.y-to.y)<1);
});
test('only confirmed same-task members in live jobs form a meeting; no inferred correlation',()=>{
  const s=fixture(true);assert.deepEqual(projectPresence(s).meetings,['karen','aqua']);
  assert.equal(projectPresence(s).serverOpen,false);
  for(const mutate of [x=>x.collaborations[0].confirmed=false,x=>x.active_jobs[1].task_id='different',
    x=>x.collaborations[0].agents=['karen','karen'],x=>x.active_jobs[1].state='complete',
    x=>x.guardian.online=false,x=>x.guardian.stopped=true,x=>x.guardian.suspended=['aqua']]){
    const copy=structuredClone(s);mutate(copy);assert.deepEqual(projectPresence(copy).meetings,[]);
  }
});
test('task completion, cancellation and missing guardian immediately close admission',()=>{
  for(const state of ['complete','cancelled','failed','queued']){
    const s=fixture();s.active_jobs.forEach(j=>j.state=state);assert.equal(projectPresence(s).serverOpen,false);
  }
  const s=fixture();s.guardian.online=false;assert.equal(projectPresence(s).reliable,false);
});
test('appearance stays independent; no activity or emotions invented by a chosen expression',()=>{
  const prefs=visualPreferences({karen:{style:'hologram',hair:'loose',expression:'happy'},aqua:{style:'invalid',hair:'loose',expression:'unknown'}});
  assert.equal(prefs.karen.hair,'loose');assert.equal(prefs.aqua.style,'pixel');assert.equal(prefs.aqua.hair,'ponytail');
  const idle=projectPresence({guardian:{online:true,stopped:false,active:[]},agents:[{id:'karen',state:'configured'}]});
  const chosen=visualState(idle.agents[0],idle,prefs);
  assert.equal(chosen.source,'user');assert.equal(chosen.expression,'happy');assert.equal(idle.serverOpen,false);
  const active=projectPresence(fixture());const auto=visualPreferences({});
  const working=visualState(active.agents[0],active,auto);
  assert.equal(working.expression,'focused');assert.equal(working.source,'activity');
  const offline=projectPresence({agents:[{id:'karen',state:'disconnected'}]});
  assert.equal(visualState(offline.agents[0],offline,auto).note,'Sin señal emocional');
});
test('four directional walk cycles use travelled distance and settle in last facing',()=>{
  for(const [direction,row] of [['down',0],['left',1],['right',2],['up',3]]){
    assert.equal(walkFrame(direction,false,999),row*4);
    assert.deepEqual([0,8,16,24,32].map(d=>walkFrame(direction,true,d)),[1,2,3,2,1].map(f=>row*4+f));
  }
  const player={x:142,y:456,facing:'down'};
  movePlayer(player,1,0,1/60,{serverOpen:false});const facing=player.facing;
  movePlayer(player,0,0,1/60,{serverOpen:false});assert.equal(player.facing,facing);
});
test('ambient clocks are slow, deterministic, decorative and disabled by reduced motion',()=>{
  assert.equal(environmentPhase(40,true),null);
  assert.equal(environmentPhase(0).cursor,environmentPhase(1).cursor);
  assert.equal(environmentPhase(0).racks,environmentPhase(1).racks);
  assert.notEqual(environmentPhase(0).racks,environmentPhase(1.8).racks);
  assert.deepEqual(environmentPhase(5),environmentPhase(5));
  assert.equal(environmentPhase(5).steam,0);
});
test('resident transfers traverse doorways and preserve collision rules when Servers closes',()=>{
  for(const [from,to] of [[{x:168,y:193},{x:376,y:448}],[{x:378,y:191},{x:618,y:407}],[{x:614,y:194},{x:584,y:407}]]){
    const actor={...from,path:residentRoute(from,to)};let frames=0;
    while(actor.path.length&&frames++<2000){
      const before={x:actor.x,y:actor.y};advanceResident(actor,1/60,{serverOpen:true});
      assert.ok(walkable(actor.x,actor.y,before,{serverOpen:true}));
    }
    assert.ok(frames<2000);assert.ok(Math.hypot(actor.x-to.x,actor.y-to.y)<1);
    actor.path=residentRoute(actor,from);frames=0;
    while(actor.path.length&&frames++<2000)advanceResident(actor,1/60,{serverOpen:false});
    assert.ok(frames<2000);assert.ok(Math.hypot(actor.x-from.x,actor.y-from.y)<1);
  }
});
test('disconnected residents remain stationary even when a visual location changes',()=>{
  resetResidents();const labels=[];const context={clearRect(){},fillRect(){},fillText(text){labels.push(text);}};const canvas={getContext:()=>context};
  const presence={reliable:true,individual:[],meetings:[],agents:[{id:'karen',name:'Karen',state:'disconnected',location:'karen'}]};
  const first=drawActors(canvas,{x:142,y:456},presence,0,{},0)[0];
  presence.agents[0].location='servers';presence.individual=['karen'];presence.serverOpen=true;
  const later=drawActors(canvas,{x:142,y:456},presence,0,{},10)[0];
  assert.equal(later.x,first.x);assert.equal(later.y,first.y);assert.equal(later.moving,false);
  assert.deepEqual(labels,[]);
  resetResidents();
});
test('nearby residents face Dayver and keep ambient gestures separate from work',()=>{
  const resident={x:168,y:193,facing:'down'};
  assert.equal(residentFacing(resident,{x:145,y:193}),'left');
  assert.equal(residentFacing(resident,{x:168,y:170}),'up');
  assert.equal(residentFacing(resident,{x:400,y:290}),'down');
  assert.deepEqual(residentGesture(7.3,true),{blink:false,tilt:0});
  assert.equal(residentGesture(7.3).blink,true);
});
