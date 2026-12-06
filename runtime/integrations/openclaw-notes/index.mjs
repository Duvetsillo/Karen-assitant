import net from 'node:net';
import { randomUUID } from 'node:crypto';

export function propose(content, id = randomUUID()) {
  if (typeof content !== 'string' || !content.trim() || content.length > 4000 ||
      typeof id !== 'string' || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id)) {
    return Promise.reject(new Error('Invalid note proposal'));
  }
  return new Promise((resolve, reject) => {
    let response = '', settled = false;
    const socket = net.createConnection('/run/karen-notes/broker.sock');
    const finish = (error, value) => {
      if (settled) return;
      settled = true; socket.destroy();
      if (error) reject(error); else resolve(value);
    };
    socket.setTimeout(5000, () => finish(new Error('Note broker timeout')));
    socket.on('error', () => finish(new Error('Note broker unavailable')));
    socket.on('connect', () => socket.write(JSON.stringify({operation:'propose', id, content})+'\n'));
    socket.on('data', chunk => {
      response += chunk.toString('utf8');
      if (response.length > 16000) return finish(new Error('Excessive broker response'));
      if (!response.includes('\n')) return;
      try {
        const data = JSON.parse(response.slice(0,response.indexOf('\n')));
        if (data.ok !== true) return finish(new Error('Note proposal denied'));
        finish(null, data.result);
      } catch { finish(new Error('Invalid broker response')); }
    });
    socket.on('end', () => { if (!settled) finish(new Error('Incomplete broker response')); });
  });
}

export default {
  id:'karen-obsidian-notes', name:'Karen Obsidian Notes',
  register(api) {
    api.registerTool({
      name:'obsidian_note_propose',
      description:'Propone una nota en Karen Inbox. Requiere aprobación administrativa exacta antes de escribir. No anuncies guardado mientras written sea false. No incluye editar, borrar ni aprobar.',
      parameters:{type:'object', additionalProperties:false, required:['content'], properties:{
        content:{type:'string', minLength:1, maxLength:4000}, id:{type:'string', format:'uuid'}}},
      async execute(_id, params) {
        if (!params || Object.keys(params).some(key => !['id','content'].includes(key))) throw new Error('Invalid fields');
        const result = await propose(params.content, params.id);
        return {content:[{type:'text',text:JSON.stringify(result)}],details:result};
      },
    });
  },
};
