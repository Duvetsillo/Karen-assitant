import { createHash } from 'node:crypto';
import { constants, readFileSync, readdirSync } from 'node:fs';
import { lstat, open } from 'node:fs/promises';
import path from 'node:path';

const FOLDER = '/var/lib/karen/workspace/memory';
const MAX_TEXT = 400, MAX_FILE = 16 * 1024, MAX_ENTRIES = 40;
const SECRET = new RegExp([
  '-----BEGIN', '\\b(?:sk-|gh[pousr]_|github_pat_)[A-Za-z0-9_-]{15,}', '\\bAKIA[0-9A-Z]{16}\\b', 'bearer\\s+\\S{12,}',
  '\\b(?:\\d[ -]?){13,19}\\b',
].join('|'), 'i');
const CREDENTIAL = /(?<!\p{L})(?:passwords?|passwd|passphrase|contrase[nñ]as?|claves?|tokens?|secretos?|secrets?|api[ _-]?keys?|pin|c[oó]digos?|credencial(?:es)?)(?!\p{L})/iu;

// The model rewords what it saves, so look for a value anywhere in the line.
function mayRevealCredential(line) {
  if (SECRET.test(line)) return true;
  const word = CREDENTIAL.exec(line);
  if (!word) return false;
  if (/[:=]|(?<!\p{L})(?:es|era|fue|ser[aá]|son|is|was)(?!\p{L})/iu.test(line.slice(word.index))) return true;
  return line.split(/[\s,;()"']+/).some(part => /\d/.test(part) && !/^(?:\d{1,2}|(?:19|20)\d\d)[.:]?$/.test(part));
}

export function clean(text) {
  if (typeof text !== 'string') throw new Error('Invalid note');
  // One plain line: a note cannot forge headings, links to files or comments.
  const line = text.normalize('NFC').replace(/[\p{Cc}\p{Cf}\u2028\u2029]+/gu, ' ').replace(/[<>`[\]]/g, '')
    .replace(/\s+/g, ' ').trim().replace(/^[-#*>\s]+/, '');
  if (line.length < 5 || line.length > MAX_TEXT) throw new Error('Invalid note length');
  if (mayRevealCredential(line)) throw new Error('Possible credential; not saved');
  return line;
}

export async function append(text, { folder = FOLDER, now = new Date() } = {}) {
  const line = clean(text);
  const two = value => String(value).padStart(2, '0');
  const day = `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
  if (!(await lstat(folder)).isDirectory()) throw new Error('Memory folder unavailable');
  // The model chooses only the text. The path and append mode are fixed here.
  const file = await open(path.join(folder, day + '.md'),
    constants.O_RDWR | constants.O_APPEND | constants.O_CREAT | (constants.O_NOFOLLOW ?? 0), 0o600);
  try {
    const info = await file.stat();
    if (!info.isFile() || info.nlink !== 1) throw new Error('Invalid note file');
    if (info.size > MAX_FILE) throw new Error('Daily note is full');
    const current = (await file.readFile()).toString('utf8');
    const entries = current.split('\n').filter(row => row.startsWith('- '));
    const result = { saved: true, note: `memory/${day}.md` };
    if (entries.some(row => row.replace(/^- \d\d:\d\d /, '') === line)) return { ...result, duplicate: true };
    if (entries.length >= MAX_ENTRIES) throw new Error('Daily note is full');
    const head = current.trim() ? (current.endsWith('\n') ? '' : '\n') : `# Notas de Karen ${day}\n\n`;
    await file.appendFile(`${head}- ${two(now.getHours())}:${two(now.getMinutes())} ${line}\n`);
    return result;
  } finally {
    await file.close();
  }
}

const OWNER = '/etc/karen-browser/policy.json';
const ASK_MS = 5 * 60 * 1000, ANSWER_MS = 60 * 60 * 1000, MAX_PENDING = 3;
const plain = text => String(text || '').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/\s+/g, ' ').trim();
const hash = value => createHash('sha256').update(value).digest('hex');
const phone = value => /^(?:whatsapp:)?\+?(\d{7,15})(?::\d+)?(?:@s\.whatsapp\.net)?$/i.exec(String(value || ''))?.[1];

// Same grammar as SAVE_REQUEST in server_inference_proxy.py.
const REQUEST = /^(?:(?:hola|oye|ok|karen|por favor|porfa)[\s,.!:]*)*(?:recuerda(?:me)? (?:que|esto|eso|lo siguiente)\b|recuerda:|(?:anota|apunta|memoriza)(?:lo|me)?\b|guarda(?:lo)? en (?:tu )?memoria\b|no (?:te )?olvides (?:de )?que\b|acuerdate (?:de )?que\b)/;
const POLITE = '(?:[\\s,.!]*(?:karen|gracias|por favor|porfa|claro|guardalo|guardala|guardalos|hazlo|dale|esta bien))*[\\s.!]*$';
const YES = new RegExp('^(?:si+|sip|claro|dale|ok|okay|vale|guardalo|guardala|guardalos|hazlo|por favor|de acuerdo|👍\\S*|✅)' + POLITE, 'u');
const NO = /^(?:no+|nop|nah|mejor no|dejalo|olvidalo|👎\S*|❌)(?:[\s,.!]*(?:karen|gracias|lo guardes|guardes nada|hace falta|dejalo|olvidalo|mejor no))*[\s.!]*$/u;

export const isRequest = text => REQUEST.test(plain(text).replace(/^\[[^\]]*\]\s*/, '')) && !plain(text).endsWith('?');
const shown = item => /^Dayver contó: «(.*)»$/s.exec(item)?.[1] ?? item;
export const question = items => items.length === 1 ? `📝 ¿Lo guardo? «${shown(items[0])}»`
  : '📝 ¿Guardo esto?\n' + items.map(item => `• ${shown(item)}`).join('\n');

// Lasting first-person facts. A small model rarely notices them by itself.
const PERSONAL = new RegExp([
  '\\bme (?:gusta|gustan|gusto|gustaron|encanta|encantan|encanto|encantaron|fascinan?|fascino|apasionan?|molestan?|aburren?|chocan?)\\b',
  '\\b(?:odio|detesto|no soporto|no aguanto|prefiero|suelo|soy alergic[oa]|soy fan)\\b', '\\bmis? [^,;]{0,40}\\bfavorit[oa]s?\\b',
  '\\b(?:decidi|he decidido|mi meta|empece|he empezado|deje de|me mude|me inscribi|me gradue|me compre)\\b',
  '\\b(?:voy a|quiero) (?:empezar|dejar|cambiar|mudarme|estudiar|aprender|inscribirme|lograr)\\b',
  '\\bestoy (?:yendo|aprendiendo|estudiando|entrenando)\\b', '\\bya no (?:como|tomo|uso|juego|veo|escucho|voy|trabajo)\\b',
  '\\b(?:cumple|cumplen|cumplo)\\b.*\\d', '\\bcumpleanos\\b.*\\bes\\b.*\\d',
  '\\bmi (?:madre|mama|padre|papa|herman[oa]|abuel[oa]|ti[oa]|prim[oa]|novi[oa]|amig[oa]|cunad[oa]|cuna)\\b.{0,30}\\b(?:se llama|vive|trabaja|estudia|nacio|es alergic[oa])\\b',
].join('|'));
// About this conversation or this moment, not about him.
const PASSING = /\b(?:me (?:gusta|gusto|encanta|encanto) (?:tu|esa|ese|eso|esta|este|esto|como|asi)|prefiero (?:la|el) (?:primer|segund|tercer|ultim|otr)\w*|prefiero (?:que|esa|ese|eso|esta|este)|ahora mismo|ahorita|un rato|esta noche)\b/;
const COMMON = new Set('para pero porque como cuando desde hasta esta este esto esos esas ayer hoy manana semana primera primer tambien mucho mucha muchos muchas todo todos todas entre sobre tengo tiene estoy voy quiero decidi dejar cambiar favorito favorita favoritos favoritas gusta gustan encanta encantan encanto prefiero odio empece anos cumple cumplo mejor nada solo siempre nunca ahora luego verdad karen'.split(' '));

/** Return his own words when they state something lasting and new, or null. */
export function personalFact(text, known = '') {
  const parts = String(text || '').split(/(?<=[.!?\n])\s*/).map(part => part.trim())
    .filter(part => part && !/[¿?]/.test(part) && PERSONAL.test(plain(part)) && !PASSING.test(plain(part)));
  const words = parts.join(' ').replace(/[\s.]+$/, '');
  if (words.length < 8 || words.length > 300 || isRequest(text)) return null;
  const content = plain(words).split(/[^\p{L}\p{N}]+/u).filter(word => (word.length > 3 || /^\d+$/.test(word)) && !COMMON.has(word));
  const have = new Set(plain(known).split(/[^\p{L}\p{N}]+/u));
  return content.length && content.some(word => !have.has(word)) ? `Dayver contó: «${words}»` : null;
}

/** The model may only propose. A note is written after the owner asks for it or answers yes. */
export function createGate({ owners, save, known = () => '', clock = Date.now }) {
  const requested = new Set(), refused = new Set();
  let pending = null; // one owner, so one open question
  const isOwner = value => { const number = phone(value); return Boolean(number) && owners.includes(hash(number)); };
  const alive = () => {
    if (pending && clock() - pending.at > (pending.asked ? ANSWER_MS : ASK_MS)) pending = null;
    return pending;
  };
  const saw = (session, text) => { if (session) isRequest(text) ? requested.add(session) : requested.delete(session); };
  return {
    // Any channel: remember only whether this turn explicitly asked to save.
    turn(event, ctx) {
      if (!String(ctx?.messageProvider || ctx?.channel || '').toLowerCase().includes('whatsapp')) saw(ctx?.sessionKey, event?.prompt);
    },
    async inbound(event, ctx) {
      const channel = String(event?.channel || ctx?.channelId || '').toLowerCase();
      if (channel !== 'whatsapp' || event?.isGroup || !isOwner(event?.senderId || ctx?.senderId)) return undefined;
      const text = String(event.content || event.body || '');
      saw(event.sessionKey || ctx?.sessionKey, text);
      const done = await this.answer(event, text);
      if (done) return done;
      const fact = personalFact(text, known());
      if (fact) {
        // His literal words, so nothing can be added to them.
        try { if (!refused.has(plain(fact))) pending = { items: [clean(fact)], at: clock(), asked: false, literal: true }; } catch { /* not a valid note */ }
      }
      return undefined;
    },
    async answer(event, text) {
      if (!alive()?.asked || /<media:/.test(text)) return undefined;
      if (event.replyToBody && !/¿(?:Lo guardo|Guardo esto)\?/.test(event.replyToBody)) return undefined;
      const answer = plain(text), items = pending.items;
      pending = null; // anything but a clear yes leaves nothing waiting
      if (NO.test(answer)) {
        for (const item of items) refused.add(plain(item));
        return { handled: true, text: 'Vale, no lo guardo.' };
      }
      if (!YES.test(answer)) return undefined;
      const failed = [];
      for (const item of items) { try { await save(item); } catch { failed.push(item); } }
      return { handled: true, text: failed.length ? 'No pude guardarlo: ' + failed.join(' / ') : 'Guardado. ✅' };
    },
    async note(text, ctx) {
      const line = clean(text), session = ctx?.sessionKey;
      if (session && requested.delete(session)) return save(line); // one note per explicit request
      if (String(ctx?.messageChannel || '').toLowerCase() !== 'whatsapp' || !isOwner(ctx?.requesterSenderId)) {
        return { saved: false, reason: 'Dayver no pidió guardarlo. Solo se le puede preguntar por WhatsApp. No digas que lo guardaste.' };
      }
      if (refused.has(plain(line))) return { saved: false, reason: 'Dayver ya dijo que no. No lo menciones.' };
      const literal = Boolean(alive() && !pending.asked && pending.literal);
      const items = alive() && !pending.asked ? pending.items : [];
      if (!literal && !items.some(item => plain(item) === plain(line))) items.push(line);
      pending = { items: items.slice(0, MAX_PENDING), at: clock(), asked: false, literal };
      return { saved: false, pending: true, reason: 'Aún no está guardado. El programa añadirá la pregunta «¿Lo guardo?» a tu respuesta. ' +
        'Contesta con naturalidad a lo que dijo Dayver; no digas que lo guardaste ni preguntes tú.' };
    },
    outbound(event) {
      const preview = Symbol.for('karen.outbound.preview');
      if (globalThis[preview] !== undefined && globalThis[preview] === event?.content) {
        // karen-mail replaced this reply. Asking here would hide the draft, so nothing stays waiting.
        delete globalThis[preview];
        if (pending && !pending.asked) pending = null;
        return undefined;
      }
      if (!alive() || pending.asked || !isOwner(event?.to) || !String(event?.content || '').trim()) return undefined;
      pending.asked = true; pending.at = clock();
      return { content: event.content.trimEnd() + '\n\n' + question(pending.items) };
    },
  };
}

let queue = Promise.resolve();
function save(text) {
  const task = queue.then(() => append(text));
  queue = task.catch(() => {});
  return task;
}

export default {
  id: 'karen-memory-note', name: 'Karen Memory Note',
  register(api) {
    let owners = [];
    try { owners = JSON.parse(readFileSync(OWNER, 'utf8')).requester_hashes; }
    catch { api.logger?.error?.('karen-memory-note: sin dueño reconocido; solo guarda peticiones expresas'); }
    // What Karen already knows is not asked again.
    const known = () => {
      const root = path.dirname(FOLDER), files = ['USER.md', 'MEMORY.md'];
      try { files.push(...readdirSync(FOLDER).filter(name => name.endsWith('.md')).map(name => path.join('memory', name))); } catch { /* none yet */ }
      return files.map(name => { try { return readFileSync(path.join(root, name), 'utf8'); } catch { return ''; } }).join('\n');
    };
    // OpenClaw registers a plugin more than once per process: the copy that runs the tool is not the
    // one that receives the hooks. Both must see the same state.
    const gate = globalThis[Symbol.for('karen.memory-note')] ??= createGate({ owners, save, known });
    api.on?.('before_dispatch', (event, ctx) => gate.inbound(event, ctx), { priority: 500 });
    api.on?.('before_agent_run', (event, ctx) => gate.turn(event, ctx), { priority: 500 });
    api.on?.('message_sending', event => gate.outbound(event), { priority: 500 });
    api.registerTool(ctx => ({
      name: 'memory_note',
      description: 'Propone un recuerdo sobre Dayver. Úsala cuando pida recordar o anotar algo, y también cuando cuente un gusto, costumbre, decisión, meta o dato duradero sobre él o su gente. Escribe una frase completa en tercera persona. Si él no lo pidió, el programa le preguntará antes de guardar. Está guardado solo si devuelve saved=true. No guarda contraseñas ni contenido de correos.',
      parameters: { type: 'object', additionalProperties: false, required: ['text'], properties: {
        text: { type: 'string', minLength: 5, maxLength: MAX_TEXT } } },
      async execute(_id, params) {
        if (!params || Object.keys(params).some(key => key !== 'text')) throw new Error('Invalid fields');
        const result = await gate.note(params.text, ctx);
        return { content: [{ type: 'text', text: JSON.stringify(result) }], details: result };
      },
    }), { name: 'memory_note' });
  },
};
