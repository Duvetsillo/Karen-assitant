import test from 'node:test';
import assert from 'node:assert/strict';
import {ROOMS,SPAWN,FURNITURE,roomAt,walkable,movePlayer,projectPresence} from '../mindspace/web/v4-world.mjs';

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
  assert.equal(ROOMS.length,6);const player={...SPAWN};assert.equal(roomAt(player.x,player.y),'office');
  route(player,[{x:136,y:452},{x:136,y:270}],idle);
  for(const [x,y,id] of [[136,184,'karen'],[384,184,'aqua'],[632,184,'rebecca'],[632,404,'meetings'],[136,452,'office']]) {
    route(player,[{x,y:270},{x,y}],idle);assert.equal(roomAt(player.x,player.y),id);
    route(player,[{x,y:270}],idle);
  }
  route(player,[{x:384,y:270},{x:384,y:430}],{serverOpen:true});
  assert.equal(roomAt(player.x,player.y),'servers');
  route(player,[{x:384,y:270}],idle);assert.equal(roomAt(player.x,player.y),'hall');
  assert.equal(walkable(384,326,{x:384,y:325},idle),false);
});
test('walls, furniture, frame clamp and diagonal normalization',()=>{
  assert.equal(walkable(5,270,SPAWN,idle),false);
  for(const r of FURNITURE)assert.equal(walkable(r.x+5,r.y+5,SPAWN,{serverOpen:true}),false);
  const a={x:380,y:270},b={...a};movePlayer(a,1,0,1,{serverOpen:true});movePlayer(b,1,1,1,{serverOpen:true});
  assert.ok(Math.abs(Math.hypot(a.x-380,a.y-270)-Math.hypot(b.x-380,b.y-270))<.001);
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
