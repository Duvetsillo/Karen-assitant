export const AGENTS=['karen','aqua','rebecca'];
export const STYLES=['pixel','hologram','mono'];
export const EXPRESSIONS=['auto','neutral','happy','curious','focused'];
export const EXPRESSION_NAMES={auto:'Automática',neutral:'Neutral',happy:'Feliz',curious:'Curiosa',focused:'Concentrada'};
export function visualPreferences(raw){
  return Object.fromEntries(AGENTS.map(id=>{const p=raw?.[id]??{};return [id,{
    style:STYLES.includes(p.style)?p.style:'pixel',
    hair:id==='karen'&&p.hair==='loose'?'loose':'ponytail',
    expression:EXPRESSIONS.includes(p.expression)?p.expression:'auto',
  }];}));
}
export function visualState(agent,presence,preferences){
  const preference=preferences?.[agent.id]??{style:'pixel',hair:'ponytail',expression:'auto'};
  const active=presence.reliable && (presence.individual.includes(agent.id)||presence.meetings.includes(agent.id));
  const activity=!presence.reliable?'Estado no disponible':agent.state==='suspended'?'Suspendida':
    active?(presence.meetings.includes(agent.id)?'Colaboración confirmada':'Procesando tarea confirmada'):
    agent.state==='configured'?'Sin tarea activa confirmada':'Sin conexión';
  const expression=preference.expression==='auto'?(active?'focused':'neutral'):preference.expression;
  const source=preference.expression!=='auto'?'user':active?'activity':'none';
  const note=source==='user'?'Expresión elegida por ti: '+EXPRESSION_NAMES[expression]:
    source==='activity'?'Pose de procesamiento; no emoción detectada':'Sin señal emocional';
  return {...preference,activity,expression,source,note};
}
