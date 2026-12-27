/** "¿Dónde está mi iPad?" makes it ring.
 *
 * Karen holds no Home Assistant token: only the address of one local webhook that can do
 * nothing but ring the devices listed in the configuration. She never reads a location.
 */
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const OWNER = '/etc/karen-browser/policy.json', CONFIG = '/etc/karen-find/config.json';
const plain = text => String(text || '').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/[¿?¡!.,:;"«»*]+/g, ' ').replace(/\s+/g, ' ').trim();
const hash = value => createHash('sha256').update(value).digest('hex');
const phone = value => /^(?:whatsapp:)?\+?(\d{7,15})(?::\d+)?(?:@s\.whatsapp\.net)?$/i.exec(String(value || ''))?.[1];
/** What he calls each device. The first match wins, so the exact model goes first. */
export const DEVICES = {
  iphone_x: { name: 'el iPhone X', said: '(?:iphone (?:x|10|diez|equis)|(?:otro|segundo) (?:iphone|celular|telefono))' },
  iphone: { name: 'el iPhone 13', said: '(?:iphone(?: (?:13|trece))?|celular|celu|telefono|movil)' },
  ipad: { name: 'el iPad', said: '(?:ipad|tablet|tableta)s?' },
  audifonos: { name: 'los AirPods', said: '(?:airpods?|audifonos|auriculares|cascos)' },
};
const to = name => name.startsWith('el ') ? 'al ' + name.slice(3) : 'a ' + name;
const LEAD = '^(?:(?:hola|oye|ey|ok) )*(?:karen )?(?:por favor )?', TAIL = '(?: (?:por favor|porfa|karen|gracias|ahora|ya))*$';
const THE = '(?:(?:a|al|el|la|los|las|mi|mis) )*';
const ASK = ['donde (?:esta|estan|deje|puse|quedo|quedaron) ', '(?:no encuentro|perdi|se me perdio|se me perdieron) ', '(?:busca(?:me)?|encuentra(?:me)?) ',
  '(?:(?:puedes|podrias|quiero que) )?(?:haz(?:me)?|hacer|hagas) (?:sonar|que suenen?) ', '(?:haz(?:me)?|hacer) que (?:suenen? )?', 'suena '].join('|');

export function wanted(text) {
  const said = plain(text);
  if (said.length > 120) return undefined;
  return Object.keys(DEVICES).find(key => new RegExp(`${LEAD}(?:${ASK})${THE}${DEVICES[key].said}(?: suenen?)?${TAIL}`).test(said));
}

export function createFinder({ owners, ready, ring, clock = Date.now }) {
  const last = {};
  const isOwner = value => { const number = phone(value); return Boolean(number) && owners.includes(hash(number)); };
  return {
    async inbound(event, ctx) {
      const channel = String(event?.channel || ctx?.channelId || '').toLowerCase();
      if (channel !== 'whatsapp' || event?.isGroup || !isOwner(event?.senderId || ctx?.senderId)) return undefined;
      const raw = String(event.content || event.body || ''), key = /<media:/.test(raw) ? undefined : wanted(raw);
      if (!key) return undefined;
      const { name } = DEVICES[key], say = text => ({ handled: true, text });
      if (!ready.includes(key)) return say(`Todavía no puedo hacer sonar ${name}: falta conectarlo. Mientras tanto, búscalo en la app Buscar de Apple.`);
      if (clock() - (last[key] ?? -Infinity) < 10000) return say(`Ya le pedí ${to(name)} que suene. Dale unos segundos.`);
      last[key] = clock();
      try { await ring(key); } catch { delete last[key]; return say(`No pude pedirle ${to(name)} que suene: Home Assistant no me respondió.`); }
      return say(`Le pedí ${to(name)} que suene. Si no lo oyes, puede estar apagado o sin internet; pídemelo otra vez para repetir.`);
    },
  };
}

export default {
  id: 'karen-find', name: 'Karen Find',
  register(api) {
    let owners;
    try { owners = JSON.parse(readFileSync(OWNER, 'utf8')).requester_hashes; } catch { api.logger?.error?.('karen-find: sin dueño reconocido'); return; }
    let config = {};
    try { config = JSON.parse(readFileSync(CONFIG, 'utf8')); } catch { /* nothing connected yet: she says so */ }
    const finder = globalThis[Symbol.for('karen.find')] ??= createFinder({ owners, ready: config.url ? config.devices ?? [] : [],
      ring: async device => {
        const reply = await fetch(config.url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ device }), redirect: 'error', signal: AbortSignal.timeout(8000) });
        if (!reply.ok) throw new Error('webhook');
      } });
    api.on('before_dispatch', (event, ctx) => finder.inbound(event, ctx), { priority: 710, timeoutMs: 15000 });
  },
};
