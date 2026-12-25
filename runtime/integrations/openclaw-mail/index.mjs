import { execFile } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import net from 'node:net';

const OWNER = '/etc/karen-browser/policy.json', SOCKET = '/run/karen-mail/mail.sock';
const PYTHON = '/opt/karen-tools/venv/bin/python', COMPOSE = '/opt/karen-tools/server_mail_compose.py';
const LIFE_MS = 30 * 60 * 1000, MAX_BODY = 2500;
/** Set while a preview replaces the reply, so karen-memory-note does not write over it. */
export const PREVIEW = Symbol.for('karen.outbound.preview');
const plain = text => String(text || '').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/\s+/g, ' ').trim();
const hash = value => createHash('sha256').update(value).digest('hex');
const phone = value => /^(?:whatsapp:)?\+?(\d{7,15})(?::\d+)?(?:@s\.whatsapp\.net)?$/i.exec(String(value || ''))?.[1];
const END = '(?:[\\s,.!]*(?:ya|karen|gracias|por favor|porfa|asi))*[\\s.!]*$';
const SEND = new RegExp('^(?:karen[\\s,]+)?(?:(?:si|dale|ok|listo|perfecto)[\\s,.]+)?(?:envial[oa]|mandal[oa]|envia el correo|manda el correo)' + END);
const YES = new RegExp('^(?:si+|sip|dale|ok|okay|vale|claro|listo|perfecto|esta bien|👍\\S*|✅)' + END, 'u');
const CANCEL = new RegExp('^(?:karen[\\s,]+)?(?:no+|cancela(?:lo|la)?|descartal[oa]|borral[oa]|dejalo|olvidalo|no l[oa] (?:envies|mandes)|👎\\S*|❌)' + END, 'u');
const CLAIM = /\b(?:he enviado|he mandado|envie|mande)\b.{0,60}\b(?:correo|email|e-mail)\b|\b(?:correo|email)\b.{0,40}\b(?:ya (?:lo )?(?:envie|mande)|lo he (?:enviado|mandado))\b/;
const ADDRESS = /[\w.!#$%&'*+/=?^`{|}~-]{1,64}@[\w-]+(?:\.[\w-]+)+/g;
const REPLY = /\b(?:respond|respuesta|contest)/;
const RESULT = { no_permission: 'No lo envié: todavía no tengo permiso de Google para enviar.',
  test_mode: 'No lo envié: estoy en pruebas y solo puedo escribir a tu propia dirección.',
  daily_limit: 'No lo envié: ya salieron 20 correos hoy y ese es mi tope.', rejected: 'Gmail lo rechazó. No se envió.',
  duplicate: 'Ese correo ya se había tramitado. No lo mando dos veces.', invalid: 'No lo envié: el borrador no es válido.' };

export function preview(draft) {
  return ['✉️ *Borrador, sin enviar*', `Para: ${draft.name ? `${draft.name} <${draft.to}>` : draft.to}`,
    ...(draft.written_before ? [] : ['⚠️ Nunca le has escrito a esta dirección. Revísala.']),
    ...(draft.thread_id ? ['En respuesta a su último correo'] : []), `Asunto: ${draft.subject}`, '', draft.body, '',
    'Escribe *envíalo* para mandarlo, *cancela* para descartarlo, o dime qué cambio.'].join('\n');
}

export function createMail({ owners, resolve, send, clock = Date.now, id = randomUUID }) {
  let draft = null, said = [];
  const isOwner = value => { const number = phone(value); return Boolean(number) && owners.includes(hash(number)); };
  const alive = () => { if (draft && clock() - draft.at > LIFE_MS) draft = null; return draft; };
  return {
    async inbound(event, ctx) {
      const channel = String(event?.channel || ctx?.channelId || '').toLowerCase();
      if (channel !== 'whatsapp' || event?.isGroup || !isOwner(event?.senderId || ctx?.senderId)) return undefined;
      const text = String(event.content || event.body || '');
      if (/<media:/.test(text)) return undefined;
      said = [...said, text].slice(-6);
      const answer = plain(text), current = alive();
      if (event.replyToBody && !/Borrador, sin enviar/.test(event.replyToBody)) return undefined;
      if (SEND.test(answer)) {
        if (!current) return { handled: true, text: 'No hay ningún borrador esperando, así que no envié nada.' };
        if (!current.shown) return { handled: true, text: 'Todavía no te enseñé ese borrador. No envié nada.' };
        draft = null; // one approval, one attempt
        let status;
        try {
          status = (await send({ op: 'send', id: current.id, to: current.to, subject: current.subject, body: current.body,
            thread_id: current.thread_id || '', in_reply_to: current.in_reply_to || '' })).status;
        } catch { status = 'uncertain'; }
        if (status === 'sent') return { handled: true, text: `Enviado a ${current.to}. ✅` };
        return { handled: true, text: '⚠️ ' + (RESULT[status] || 'No sé si salió. Mira «Enviados» en Gmail antes de repetirlo; yo no lo reintento.') };
      }
      if (!current?.shown) return undefined;
      if (CANCEL.test(answer)) { draft = null; return { handled: true, text: 'Borrador descartado. No envié nada.' }; }
      if (YES.test(answer)) return { handled: true, text: 'Para mandarlo, escribe *envíalo*. Aún no ha salido.' };
      return undefined;
    },
    async compose(input, ctx) {
      // A small model sometimes writes " mensaje" for "mensaje". The draft is always shown before it is sent.
      const params = Object.fromEntries(Object.entries(input || {}).map(([key, value]) => [plain(key), value]));
      if (String(ctx?.messageChannel || '').toLowerCase() !== 'whatsapp' || !isOwner(ctx?.requesterSenderId)) {
        return { sent: false, error: 'Los correos solo se preparan cuando los pide Dayver por WhatsApp.' };
      }
      const before = alive(), last = said.at(-1) || '', written = [...new Set(last.match(ADDRESS) || [])];
      draft = null; // never leave an older draft behind the new request
      const body = String(params.mensaje || '').replace(/\r/g, '').trim(), given = String(params.asunto || '').replace(/\s+/g, ' ').trim().slice(0, 180);
      if (!body || body.length > MAX_BODY) return { sent: false, error: `El mensaje debe tener entre 1 y ${MAX_BODY} caracteres.` };
      // What he typed decides the address and whether it is a reply; the model may get either wrong.
      const para = written.length === 1 ? written[0] : String(params.para || '').slice(0, 200);
      const responder = params.responder === true || REPLY.test(plain(last)) || Boolean(before?.thread_id && plain(before.para) === plain(para));
      const found = await resolve({ para, dicho: said.join('\n'), responder });
      if (found.error) return { sent: false, error: found.error };
      if (found.candidatos) return { sent: false, candidatos: found.candidatos, siguiente: 'Pregunta a Dayver a cuál de estas direcciones. No elijas tú.' };
      const subject = found.subject ? (/^re:/i.test(found.subject) ? found.subject : `Re: ${found.subject}`) : given;
      if (!subject) return { sent: false, error: 'Falta el asunto.' };
      draft = { ...found, para, id: id(), subject, body, at: clock(), shown: false };
      return { sent: false, borrador: true, siguiente: 'El programa le enseñará el borrador completo. No está enviado. Contesta solo: «Aquí tienes el borrador».' };
    },
    outbound(event) {
      if (!isOwner(event?.to) || !String(event?.content || '').trim()) return undefined;
      if (alive() && !draft.shown) {
        draft.shown = true; draft.at = clock();
        globalThis[PREVIEW] = event.content;
        return { content: preview(draft) };
      }
      return CLAIM.test(plain(event.content)) && !event.content.startsWith('Enviado a ')
        ? { content: event.content.trimEnd() + '\n\n⚠️ No envié ningún correo: solo salen cuando me escribes «envíalo» tras ver el borrador.' } : undefined;
    },
  };
}

function resolve(request) {
  return new Promise(done => {
    const child = execFile(PYTHON, ['-B', COMPOSE], { timeout: 45000, maxBuffer: 200000 }, (error, stdout) => {
      try { done(JSON.parse(stdout)); } catch { done({ error: 'No pude consultar el correo ahora mismo.' }); }
    });
    child.stdin.end(JSON.stringify(request));
  });
}

function send(request) {
  return new Promise((done, fail) => {
    let data = '';
    const socket = net.createConnection(SOCKET, () => socket.write(JSON.stringify(request) + '\n'));
    socket.setTimeout(90000, () => socket.destroy(new Error('timeout')));
    socket.on('data', chunk => { data += chunk; });
    socket.on('end', () => { try { done(JSON.parse(data)); } catch (error) { fail(error); } });
    // Nothing was asked of the sender when there is no connection.
    socket.on('error', error => ['ENOENT', 'ECONNREFUSED', 'EACCES'].includes(error.code) ? done({ status: 'no_permission' }) : fail(error));
  });
}

export default {
  id: 'karen-mail', name: 'Karen Mail',
  register(api) {
    let owners = [];
    try { owners = JSON.parse(readFileSync(OWNER, 'utf8')).requester_hashes; }
    catch { api.logger?.error?.('karen-mail: sin dueño reconocido; no prepara correos'); }
    // OpenClaw registers a plugin more than once per process: the copy that runs the tool is not the
    // one that receives the hooks. Both must see the same state.
    const mail = globalThis[Symbol.for('karen.mail')] ??= createMail({ owners, resolve, send });
    api.on('before_dispatch', (event, ctx) => mail.inbound(event, ctx), { priority: 700, timeoutMs: 100000 });
    api.on('message_sending', event => mail.outbound(event), { priority: 700 });
    api.registerTool(ctx => ({
      name: 'mail_draft',
      description: 'Prepara un correo para que Dayver lo revise. No envía nada. Úsala cuando pida escribir, mandar o responder un correo, o cambiar el borrador. No inventes direcciones ni datos que él no dijo.',
      parameters: { type: 'object', properties: {
        para: { type: 'string', maxLength: 200, description: 'Nombre o dirección tal como lo dijo Dayver. «yo» si es para él mismo.' },
        asunto: { type: 'string', maxLength: 180 },
        mensaje: { type: 'string', maxLength: MAX_BODY, description: 'Texto completo, listo para enviar, escrito como Dayver en primera persona.' },
        responder: { type: 'boolean', description: 'true si es respuesta al último correo de esa persona.' } } },
      async execute(_id, params) {
        const result = await mail.compose(params, ctx);
        return { content: [{ type: 'text', text: JSON.stringify(result) }], details: result };
      },
    }), { name: 'mail_draft' });
  },
};
