import net from 'node:net';
import {randomUUID} from 'node:crypto';

export function propose(event, id = randomUUID()) {
  if (!event || Object.keys(event).sort().join(',') !== 'calendar,end,start,title' ||
      Object.values(event).some(value => typeof value !== 'string' || !value.trim() || value.length > 300) ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id)) {
    return Promise.reject(new Error('Invalid event proposal'));
  }
  return new Promise((resolve, reject) => {
    let response = '', settled = false;
    const socket = net.createConnection('/run/karen-calendar/broker.sock');
    const finish = (error, result) => {
      if (settled) return;
      settled = true; socket.destroy();
      if (error) reject(error); else resolve(result);
    };
    socket.setTimeout(5000, () => finish(new Error('Calendar broker timeout')));
    socket.on('error', () => finish(new Error('Calendar broker unavailable')));
    socket.on('connect', () => socket.write(JSON.stringify({operation:'propose',id,content:JSON.stringify(event)})+'\n'));
    socket.on('data', chunk => {
      response += chunk.toString('utf8');
      if (response.length > 16000) return finish(new Error('Excessive broker response'));
      if (!response.includes('\n')) return;
      try {
        const data = JSON.parse(response.slice(0,response.indexOf('\n')));
        if (data.ok !== true) return finish(new Error('Event proposal denied'));
        finish(null,data.result);
      } catch { finish(new Error('Invalid broker response')); }
    });
    socket.on('end', () => finish(new Error('Incomplete broker response')));
  });
}

export default {
  id:'karen-calendar-approval', name:'Karen Calendar Approval',
  register(api) {
    api.registerTool({
      name:'calendar_event_propose',
      description:'Propone crear un evento iCloud. Consulta primero el nombre real del calendario. start/end ISO con zona horaria explícita. Requiere aprobación administrativa exacta de cinco minutos. written=false NO significa creado. No permite editar, borrar, invitar ni aprobar.',
      parameters:{type:'object',additionalProperties:false,required:['calendar','title','start','end'],properties:{
        calendar:{type:'string',minLength:1,maxLength:200},title:{type:'string',minLength:1,maxLength:300},
        start:{type:'string',maxLength:64},end:{type:'string',maxLength:64},id:{type:'string',format:'uuid'}}},
      async execute(_id,params) {
        if (!params || Object.keys(params).some(key => !['id','calendar','title','start','end'].includes(key))) throw new Error('Invalid fields');
        const {id,...event} = params;
        const result = await propose(event,id);
        return {content:[{type:'text',text:JSON.stringify(result)}],details:result};
      },
    });
  },
};
