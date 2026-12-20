// Geometry is shared by drawing, movement and QA. No tools or model calls.
export const WIDTH = 1104, HEIGHT = 512;
export const ROOMS = [
  {id:'karen', name:'Karen', x:86,y:60,w:192,h:166,entry:177},
  {id:'aqua', name:'Aqua', x:294,y:60,w:180,h:166,entry:383},
  {id:'rebecca', name:'Rebecca', x:492,y:60,w:192,h:166,entry:584},
  {id:'office', name:'Mi oficina', x:54,y:352,w:230,h:132,entry:134},
  {id:'servers', name:'Servidores', x:298,y:352,w:184,h:132,entry:394},
  {id:'meetings', name:'Reuniones', x:506,y:352,w:204,h:132,entry:618},
  {id:'library', name:'Biblioteca', x:780,y:60,w:288,h:424,entry:790},
];
export const SPAWN = Object.freeze({x:142,y:456});
export const HALL = {x:36,y:252,w:696,h:76};
export const LIBRARY_PASSAGE = {x:720,y:264,w:90,h:52};
export const CATALOG = Object.freeze({x:1036,y:286});
export const FURNITURE = [
  {x:800,y:76,w:108,h:78},{x:936,y:76,w:108,h:78},
  {x:1018,y:174,w:34,h:74},{x:1018,y:334,w:34,h:132},
  {x:846,y:368,w:130,h:48},{x:880,y:425,w:34,h:25},
  {x:110,y:68,w:92,h:80},{x:244,y:68,w:32,h:80},{x:186,y:158,w:70,h:38},
  {x:213,y:190,w:20,h:24},{x:88,y:140,w:25,h:26},
  {x:296,y:70,w:40,h:90},{x:341,y:75,w:124,h:56},{x:407,y:128,w:64,h:32},
  {x:427,y:157,w:22,h:24},{x:296,y:193,w:48,h:32},{x:445,y:195,w:29,h:30},
  {x:532,y:83,w:123,h:84},{x:572,y:162,w:18,h:21},{x:657,y:96,w:28,h:74},
  {x:493,y:157,w:36,h:68},{x:663,y:177,w:20,h:48},
  {x:59,y:352,w:53,h:88},{x:174,y:375,w:108,h:49},{x:203,y:424,w:38,h:36},
  {x:311,y:372,w:50,h:104},{x:425,y:365,w:47,h:65},{x:438,y:439,w:43,h:39},
  {x:515,y:367,w:32,h:50},{x:557,y:375,w:18,h:42},{x:547,y:429,w:145,h:45},
  {x:568,y:415,w:28,h:19},{x:636,y:415,w:28,h:19},{x:566,y:467,w:30,h:13},{x:639,y:467,w:30,h:13},
  {x:78,y:293,w:24,h:35},{x:668,y:293,w:24,h:35},
];
export function contains(r,x,y,pad=0) {
  return x>=r.x+pad && x<=r.x+r.w-pad && y>=r.y+pad && y<=r.y+r.h-pad;
}
export function roomAt(x,y) { return ROOMS.find(r=>contains(r,x,y,6))?.id ?? 'hall'; }
export function door(room) {
  if(room.id==='library')return LIBRARY_PASSAGE;
  return {x:room.entry-16,y:room.y<252?room.y+room.h-10:316,w:32,h:room.y<252?48:46};
}
export function walkable(x,y,from,presence) {
  const inside = ROOMS.some(r=>contains(r,x,y,6)) || contains(HALL,x,y,6) || contains(LIBRARY_PASSAGE,x,y,4) ||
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
  const projectJobs=new Map(jobs.filter(job=>job.activity==='resident.text' &&
    [job.node,job.task,job.project].every(value=>typeof value==='string' && value.length>0))
    .map(job=>[job.agent,job]));
  const legacy=individual.filter(agent=>!projectJobs.has(agent));
  return {reliable,serverOpen:legacy.length>0,individual,meetings,
    agents:[...agents.values()].map(agent=>({...agent,
      work:projectJobs.get(agent.id),
      location:grouped.has(agent.id)||projectJobs.get(agent.id)?.space==='meetings'?'meetings':
        projectJobs.has(agent.id)?(agent.id==='karen'?'library':agent.id):
        legacy.includes(agent.id)?'servers':agent.id}))};
}
