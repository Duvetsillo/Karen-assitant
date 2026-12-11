// Geometry is shared by drawing, movement and QA. No tools or model calls.
export const WIDTH = 768, HEIGHT = 544;
export const ROOMS = [
  {id:'karen', name:'Karen', x:24,y:32,w:224,h:192, color:'#ba7953', floor:'#875233'},
  {id:'aqua', name:'Aqua', x:272,y:32,w:224,h:192, color:'#b45ae2', floor:'#55326c'},
  {id:'rebecca', name:'Rebecca', x:520,y:32,w:224,h:192, color:'#6bb5e4', floor:'#2b4a61'},
  {id:'office', name:'Mi oficina', x:24,y:320,w:224,h:200, color:'#6cbbae', floor:'#80563e'},
  {id:'servers', name:'Servidores', x:272,y:320,w:224,h:200, color:'#56bccc', floor:'#2b3d4a'},
  {id:'meetings', name:'Reuniones', x:520,y:320,w:224,h:200, color:'#dc9864', floor:'#85563a'},
];
export const SPAWN = Object.freeze({x:118,y:452});
export const HALL = {x:24,y:232,w:720,h:80};
export const FURNITURE = [
  {x:38,y:48,w:88,h:47}, {x:187,y:48,w:43,h:47}, {x:154,y:130,w:70,h:36},
  {x:286,y:48,w:40,h:84}, {x:340,y:48,w:136,h:44}, {x:442,y:146,w:36,h:42},
  {x:536,y:48,w:192,h:48}, {x:688,y:105,w:40,h:92},
  {x:38,y:340,w:44,h:86}, {x:150,y:402,w:80,h:38},
  {x:284,y:340,w:44,h:160}, {x:440,y:340,w:44,h:160},
  {x:538,y:340,w:42,h:54}, {x:564,y:438,w:136,h:48},
];
export function contains(r,x,y,pad=0) {
  return x>=r.x+pad && x<=r.x+r.w-pad && y>=r.y+pad && y<=r.y+r.h-pad;
}
export function roomAt(x,y) { return ROOMS.find(r=>contains(r,x,y,6))?.id ?? 'hall'; }
export function door(room) {
  return {x:room.x+room.w/2-24,y:room.y<232?room.y+room.h-12:300,w:48,h:32};
}
export function walkable(x,y,from,presence) {
  const inside = ROOMS.some(r=>contains(r,x,y,8)) || contains(HALL,x,y,6) ||
    ROOMS.some(r=>contains(door(r),x,y,4));
  if (!inside || FURNITURE.some(r=>contains({x:r.x-4,y:r.y-4,w:r.w+8,h:r.h+8},x,y))) return false;
  // Closing admission never traps an occupant or teleports them away.
  if (!presence.serverOpen && roomAt(x,y)==='servers' && roomAt(from.x,from.y)!=='servers') return false;
  return true;
}
export function movePlayer(player,dx,dy,seconds,presence) {
  const distance = Math.hypot(dx,dy);
  if (!distance) return false;
  const amount=76*Math.min(Math.max(seconds,0),.05)/distance;
  const steps=Math.max(1,Math.ceil(Math.max(Math.abs(dx*amount),Math.abs(dy*amount))/2));
  let moved=false;
  for(let i=0;i<steps;i++) {
    const x=player.x+dx*amount/steps, y=player.y+dy*amount/steps;
    if(walkable(x,player.y,player,presence)){moved ||= x!==player.x;player.x=x;}
    if(walkable(player.x,y,player,presence)){moved ||= y!==player.y;player.y=y;}
  }
  player.facing=Math.abs(dx)>Math.abs(dy)?(dx<0?'left':'right'):(dy<0?'up':'down');
  return moved;
}

const founders=new Set(['karen','aqua','rebecca']);
export function projectPresence(snapshot) {
  const guardian=snapshot?.guardian;
  const reliable=guardian?.online===true && guardian.stopped===false;
  const active=new Set(reliable && Array.isArray(guardian.active)?guardian.active:[]);
  const agents=new Map((snapshot?.agents??[]).filter(a=>founders.has(a.id)).map(a=>[a.id,a]));
  const jobs=(snapshot?.active_jobs??[]).filter(j=>active.has(j.id) && j.state==='running' &&
    founders.has(j.agent) && agents.get(j.agent)?.state==='configured' &&
    !guardian.suspended?.includes(j.agent));
  const meetings=[], grouped=new Set();
  // Current Core has no collaboration producer. This strict optional contract is
  // exercised with isolated QA data only; concurrent jobs/events are NOT proof.
  for(const group of snapshot?.collaborations??[]) {
    if(group.confirmed!==true || group.state!=='running' || typeof group.task_id!=='string' ||
       !Array.isArray(group.job_ids) || !Array.isArray(group.agents) || group.agents.length<2 ||
       new Set(group.agents).size!==group.agents.length || group.agents.some(a=>!founders.has(a)||grouped.has(a))) continue;
    const members=jobs.filter(j=>group.job_ids.includes(j.id) && j.task_id===group.task_id);
    if(members.length!==group.agents.length || group.job_ids.length!==members.length ||
       group.agents.some(a=>members.filter(j=>j.agent===a).length!==1)) continue;
    meetings.push(...group.agents);group.agents.forEach(a=>grouped.add(a));
  }
  const individual=[...new Set(jobs.map(j=>j.agent).filter(a=>!grouped.has(a)))];
  return {reliable,serverOpen:individual.length>0,individual,meetings,
    agents:[...agents.values()].map(agent=>({...agent,
      location:grouped.has(agent.id)?'meetings':individual.includes(agent.id)?'servers':agent.id}))};
}
