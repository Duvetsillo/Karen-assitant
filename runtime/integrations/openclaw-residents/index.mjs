import {createHash} from 'node:crypto';
import {createConnection} from 'node:net';
import {readFileSync} from 'node:fs';

const names = Object.freeze({aqua: 'Aqua', rebecca: 'Rebecca'});
const endpoint = '/run/karen-resident-relay/relay.sock';
const ownerPolicy = '/etc/karen-browser/policy.json';

function phone(value) {
  const match = /^(?:whatsapp:)?\+?(\d{7,15})(?::\d+)?(?:@s\.whatsapp\.net)?$/i.exec(String(value || ''));
  return match?.[1];
}
const hash = number => createHash('sha256').update(number).digest('hex');

export function allowed(ctx, policy) {
  const owner = phone(ctx?.senderId), from = phone(ctx?.from);
  return Boolean(owner && owner === from && ctx.channel === 'whatsapp' && ctx.agentId === 'main' &&
    ctx.isAuthorizedSender === true && ctx.senderIsOwner !== false &&
    ctx.messageThreadId == null && ctx.threadParentId == null &&
    !/(?:group|@g\.us|broadcast)/i.test(String(ctx.sessionKey || '')) &&
    Array.isArray(policy?.requester_hashes) && policy.requester_hashes.includes(hash(owner)));
}

function relay(request) {
  return new Promise((resolve, reject) => {
    let raw = '', settled = false;
    const socket = createConnection(endpoint);
    socket.setEncoding('utf8');
    const finish = (error, data) => {
      if (settled) return;
      settled = true; socket.destroy(); error ? reject(error) : resolve(data);
    };
    socket.setTimeout(128000, () => finish(new Error('Timeout')));
    socket.on('connect', () => socket.write(JSON.stringify(request) + '\n'));
    socket.on('error', err => finish(err));
    socket.on('data', chunk => {
      raw += chunk;
      if (Buffer.byteLength(raw) > 16000) return finish(new Error('Reply too large'));
      if (!raw.includes('\n')) return;
      try { finish(null, JSON.parse(raw.slice(0, raw.indexOf('\n')))); }
      catch (error) { finish(error); }
    });
    socket.on('end', () => finish(new Error('Incomplete reply')));
  });
}

export function command(agent, policy, transport = relay) {
  if (!Object.hasOwn(names, agent)) throw new Error('Unknown resident');
  const name = names[agent];
  return {name: agent, description: 'Consulta privada de texto con ' + name + ': /' + agent + ' <tema>.',
    acceptsArgs: true, requireAuth: true,
    async handler(ctx) {
      if (!allowed(ctx, policy)) return {text: 'Esta consulta solo está disponible en el chat privado del propietario.'};
      const subject = typeof ctx.args === 'string' ? ctx.args.trim() : '';
      if (!subject || [...subject].length > 1200) return {text: 'Escribe /' + agent + ' seguido del tema (máx. 1.200 caracteres). No incluye mensajes anteriores.'};
      try {
        ctx.assertOwnerCurrent?.();
        const result = await transport({agent, text: subject});
        ctx.assertOwnerCurrent?.();
        if (result?.ok !== true || result.agent !== agent || !/^[a-f0-9-]{36}$/.test(result.id) ||
            typeof result.answer !== 'string' || !result.answer.trim()) throw new Error('No completed resident response');
        return {text: name + ' (consulta ' + result.id.slice(0, 8) + '):\n' + result.answer.trim().slice(0, 3500)};
      } catch { return {text: 'No pude consultar a ' + name + ' ahora. No se usaron contactos ni otra fuente.'}; }
    }};
}

export function computeModeCommand(policy, transport = relay) {
  return {name: 'karen', description: 'Modo de cómputo del dueño: /karen auto, /karen gpu o /karen cpu.',
    acceptsArgs: true, requireAuth: true, async handler(ctx) {
      if (!allowed(ctx, policy)) return {text: 'El modo de cómputo solo está disponible en el chat privado del propietario.'};
      const mode = typeof ctx.args === 'string' ? ctx.args.trim().toLowerCase() : '';
      if (!['auto', 'gpu', 'cpu'].includes(mode)) return {text: 'Usa /karen auto, /karen gpu o /karen cpu.'};
      try {
        ctx.assertOwnerCurrent?.();
        const result = await transport({compute_mode: mode});
        ctx.assertOwnerCurrent?.();
        if (result?.ok !== true || result.mode !== mode) throw new Error('Mode was not saved');
        const target = mode === 'gpu' ? 'Ollama RTX del PC cuando invoques a Karen' :
          mode === 'cpu' ? 'CPU de CT101, sin usar la GPU del PC' : 'ruta automática actual';
        return {text: 'Modo de cómputo guardado: ' + mode + ' (' + target + ').'};
      } catch { return {text: 'No pude confirmar el cambio de modo de cómputo.'}; }
    }};
}

export default {id: 'karen-resident-relay', name: 'Karen Resident Relay', register(api) {
  const policy = JSON.parse(readFileSync(ownerPolicy, 'utf8'));
  api.registerCommand(computeModeCommand(policy));
  for (const agent of Object.keys(names)) api.registerCommand(command(agent, policy));
  api.registerCommand({name: 'equipo', description: 'Solicita un proyecto: /equipo <tema>.',
    acceptsArgs: true, requireAuth: true, async handler(ctx) {
      if (!allowed(ctx, policy)) return {text: 'Disponible solo en el chat privado del propietario.'};
      const text = typeof ctx.args === 'string' ? ctx.args.trim() : '';
      if (!text || [...text].length > 800) return {text: 'Usa /equipo seguido de la solicitud (máx. 800 caracteres).'};
      try {
        ctx.assertOwnerCurrent?.();
        const result = await relay({project_text: text});
        ctx.assertOwnerCurrent?.();
        if (!result?.ok) throw new Error('Core unavailable');
        return {text: result.answer + (result.project ? '\nProyecto: ' + result.project : '')};
      } catch { return {text: 'No pude enviar la solicitud al Core.'}; }
    }});
}};
