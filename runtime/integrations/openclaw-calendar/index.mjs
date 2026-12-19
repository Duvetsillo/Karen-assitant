import net from 'node:net';
import {execFile} from 'node:child_process';
import {createHash, randomUUID} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {promisify} from 'node:util';

const exec = promisify(execFile);
const unavailable = 'No pude consultar la agenda de iCloud ahora.';

function phone(value) {
  return /^(?:whatsapp:)?\+?(\d{7,15})(?::\d+)?(?:@s\.whatsapp\.net)?$/i.exec(value ?? '')?.[1];
}

async function readOwnerPolicy() {
  return JSON.parse(await readFile('/etc/karen-browser/policy.json', 'utf8'));
}

async function readAgenda(period) {
  const {stdout} = await exec('/opt/karen-tools/bin/karen-read', ['agenda-read', period], {
    encoding: 'utf8', timeout: 8000, killSignal: 'SIGKILL', maxBuffer: 65536,
  });
  return JSON.parse(stdout);
}

export function agendaHandler(read = readAgenda, policy = readOwnerPolicy) {
  return ownerReadHandler(async content => {
    const match = /^¿?\s*qu[eé] tengo (hoy|mañana)\s*\??$/iu.exec(content.trim());
    if (!match) return;
    return (await read(match[1].toLowerCase() === 'hoy' ? 'today' : 'tomorrow')) ?? {text: unavailable};
  }, policy, () => unavailable);
}

// Reuse the same live sender checks for a single terminal read hook.
export function ownerReadHandler(resolve, policy, failure) {
  return async (event, ctx) => {
    if (typeof event?.content !== 'string' || event.channel !== 'whatsapp' || ctx?.channelId !== 'whatsapp' ||
        event.isGroup !== false || event.replyToId || event.replyToIdFull || event.replyToIsQuote ||
        !/^agent:main:(?:main|whatsapp:(?:[^:]+:)?direct:[^:]+)$/u.test(ctx.sessionKey ?? '')) return;
    const sender = phone(ctx.senderId);
    if (!sender || sender !== phone(event.senderId) || sender !== phone(ctx.conversationId)) return;
    const hash = createHash('sha256').update(sender).digest('hex');
    const allowed = async () => {
      try {
        const hashes = (await policy())?.requester_hashes;
        return Array.isArray(hashes) && hashes.includes(hash);
      } catch {
        return false;
      }
    };
    if (!await allowed()) return;
    let text;
    try {
      const result = await resolve(event.content);
      if (result === undefined) return await allowed() ? undefined : {handled: true};
      text = typeof result?.text === 'string' && result.text.trim() ? result.text : failure();
    } catch {
      text = failure();
    }
    if (await allowed()) return {handled: true, text};
    return {handled: true};
  };
}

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
    if (api.pluginConfig?.directAgendaRead === true) api.on('before_dispatch', agendaHandler());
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
