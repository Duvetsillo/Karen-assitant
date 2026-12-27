/** Wake the owner's PC, or ask it to shut down after a second explicit message.
 *
 * The PC keeps an outbound connection to a Unix socket here (through SSH), so nothing
 * listens on the PC. Only two words travel: «shutdown» and «cancel». No model takes part.
 */
import { createHash, randomUUID } from 'node:crypto';
import dgram from 'node:dgram';
import { chmodSync, mkdirSync, readFileSync, unlinkSync } from 'node:fs';
import net from 'node:net';
import { dirname } from 'node:path';

const OWNER = '/etc/karen-browser/policy.json', CONFIG = '/etc/karen-power/config.json', SOCKET = '/var/lib/karen/pc-power/pc.sock';
const CONFIRM_MS = 2 * 60 * 1000, REPLY_MS = 8000;
export const DELAY_SECONDS = 60;
const plain = text => String(text || '').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/[¿?¡!.,:;"«»*]+/g, ' ').replace(/\s+/g, ' ').trim();
const hash = value => createHash('sha256').update(value).digest('hex');
const phone = value => /^(?:whatsapp:)?\+?(\d{7,15})(?::\d+)?(?:@s\.whatsapp\.net)?$/i.exec(String(value || ''))?.[1];
const LEAD = '^(?:(?:hola|oye|ey|ok|si|dale) )*(?:karen )?(?:por favor )?(?:(?:me )?(?:puedes|podrias) |quiero que |necesito que )?(?:me )?';
const PC = '(?: (?:a|la|mi|el))? (?:pc|compu|computadora|ordenador|computador)(?: (?:de escritorio|de casa|del cuarto|principal))?';
const TAIL = '(?: (?:por favor|porfa|karen|gracias|ahora|ya|mismo))*$';
const ON = new RegExp(`${LEAD}(?:enciende(?:me)?|encender(?:me)?|enciendas|prende(?:me)?|prender(?:me)?|prendas|despierta|despertar)${PC}${TAIL}`);
const OFF = new RegExp(`${LEAD}(?:apaga(?:me)?|apagar(?:me)?|apagues)${PC}${TAIL}`);
const STATE = new RegExp(`^(?:karen )?(?:(?:como )?esta (?:encendida|apagada|prendida)${PC}|(?:como )?esta${PC}(?: (?:encendida|apagada|prendida))?|(?:(?:la|mi|el) )?(?:pc|compu|computadora|ordenador|computador) esta (?:encendida|apagada|prendida))${TAIL}`);
const APPROVE = /^(?:karen )?(?:si )?apagala(?: (?:ya|karen|por favor|porfa))*$/;
const CANCEL = /^(?:karen )?(?:no+|cancela(?:lo|la)?|cancela el apagado|no la apagues|dejala|detente|espera)(?: (?:karen|por favor|porfa))*$/;

export function magicPacket(mac) {
  const bytes = Buffer.from(String(mac).replace(/[:-]/g, ''), 'hex');
  if (bytes.length !== 6) throw new Error('mac');
  return Buffer.concat([Buffer.alloc(6, 0xff), ...Array(16).fill(bytes)]);
}

export function createPower({ owners, wake, link, answers, clock = Date.now, wait = ms => new Promise(r => setTimeout(r, ms)) }) {
  let asked = 0, ordered = 0;
  const isOwner = value => { const number = phone(value); return Boolean(number) && owners.includes(hash(number)); };
  return {
    async inbound(event, ctx) {
      const channel = String(event?.channel || ctx?.channelId || '').toLowerCase();
      if (channel !== 'whatsapp' || event?.isGroup || !isOwner(event?.senderId || ctx?.senderId)) return undefined;
      const raw = String(event.content || event.body || '');
      if (raw.length > 160 || /<media:/.test(raw)) return undefined;
      const text = plain(raw), now = clock(), say = text => ({ handled: true, text });
      if (STATE.test(text)) {
        if (link.connected()) return say('Está encendida y conectada conmigo.');
        return say(await answers() ? 'Responde en la red, pero el programa de Karen no está abierto en ella.' : 'No me responde. Lo más probable es que esté apagada.');
      }
      if (ON.test(text)) {
        if (link.connected() || await answers()) return say('Ya está encendida.');
        try { await wake(); } catch { return say('No pude mandar la señal de encendido.'); }
        for (let i = 0; i < 18; i++) { await wait(5000); if (link.connected() || await answers()) return say('Encendida: ya me responde. ✅'); }
        return say('Mandé la señal de encendido, pero en minuto y medio no me respondió. Puede estar en la pantalla de inicio de sesión o no haber encendido.');
      }
      if (OFF.test(text)) {
        if (!link.connected()) {
          asked = 0;
          return say(await answers() ? 'Está encendida, pero no puedo apagarla: el programa de Karen no está abierto en ella.' : 'No me responde. Lo más probable es que ya esté apagada.');
        }
        asked = now;
        return say(`Se cerrará todo lo que tengas abierto; lo que no esté guardado se pierde. Escribe *apágala* para confirmar, o *cancela*.`);
      }
      if (APPROVE.test(text)) {
        const valid = asked && now - asked <= CONFIRM_MS;
        asked = 0; // one approval, one attempt
        if (!valid) return say('No tengo ningún apagado pendiente. Si quieres apagarla, dime «apaga la PC».');
        const result = await link.order('shutdown');
        if (result === 'ok') { ordered = clock(); return say(`Se apaga en ${DELAY_SECONDS} segundos. Escribe *cancela* si te arrepientes.`); }
        if (result === 'test') return say('Prueba correcta: la orden llegó a la PC. No la apagué.');
        return say(result === 'refused' ? 'La PC rechazó la orden. No se apaga.' : 'No sé si la orden llegó. Pregúntame en un minuto si está encendida.');
      }
      if (CANCEL.test(text)) {
        if (asked && now - asked <= CONFIRM_MS) { asked = 0; return say('De acuerdo, no la apago.'); }
        if (ordered && now - ordered <= (DELAY_SECONDS + 10) * 1000) {
          const result = await link.order('cancel');
          if (result === 'ok' || result === 'test') { ordered = 0; return say('Apagado cancelado. Sigue encendida.'); }
          return say('No pude cancelarlo: la PC no me confirmó.');
        }
      }
      return undefined;
    },
  };
}

/** The newest connection is the PC. It answers {"id","status"} to each order. */
export function createLink(path = SOCKET, timeout = REPLY_MS) {
  let peer, ready = false, pending;
  const settle = value => { const done = pending; pending = undefined; done?.finish(value); };
  const server = net.createServer(socket => {
    let data = '';
    socket.setEncoding('utf8');
    socket.on('error', () => socket.destroy());
    socket.on('close', () => { if (peer === socket) { peer = undefined; ready = false; settle('uncertain'); } });
    socket.on('data', chunk => {
      data += chunk;
      if (data.length > 2000) { socket.destroy(); return; }
      for (let at; (at = data.indexOf('\n')) >= 0; data = data.slice(at + 1)) {
        let message; try { message = JSON.parse(data.slice(0, at)); } catch { socket.destroy(); return; }
        if (message.hello === 'karen-pc') { if (peer && peer !== socket) peer.destroy(); peer = socket; ready = true; }
        else if (peer === socket && pending?.id === message.id) settle(['ok', 'test'].includes(message.status) ? message.status : 'refused');
      }
    });
  });
  return {
    listen() {
      mkdirSync(dirname(path), { recursive: true, mode: 0o700 });
      try { unlinkSync(path); } catch { /* first start */ }
      return new Promise((done, fail) => { server.once('error', fail); server.listen(path, () => { chmodSync(path, 0o600); done(); }); });
    },
    close: () => { peer?.destroy(); server.close(); },
    connected: () => ready,
    order(op) {
      if (!ready || pending) return Promise.resolve('uncertain');
      return new Promise(done => {
        const id = randomUUID(), timer = setTimeout(() => settle('uncertain'), timeout);
        pending = { id, finish: value => { clearTimeout(timer); done(value); } };
        peer.write(JSON.stringify({ id, op }) + '\n');
      });
    },
  };
}

function wakePc({ mac, broadcast }) {
  const packet = magicPacket(mac), socket = dgram.createSocket('udp4');
  return new Promise((done, fail) => {
    socket.once('error', error => { socket.close(); fail(error); });
    socket.bind(0, () => {
      socket.setBroadcast(true);
      let left = 3;
      const next = () => socket.send(packet, 9, broadcast, error => {
        if (error) { socket.close(); fail(error); } else if (--left) setTimeout(next, 200); else { socket.close(); done(); }
      });
      next();
    });
  });
}

/** Any answer from the machine, even a refused connection, means it is on. */
function reachable({ address, port }) {
  return new Promise(done => {
    const socket = net.connect({ host: address, port });
    const end = value => { socket.destroy(); done(value); };
    socket.setTimeout(2000, () => end(false));
    socket.once('connect', () => end(true)).once('error', error => end(error.code === 'ECONNREFUSED'));
  });
}

export default {
  id: 'karen-power', name: 'Karen Power',
  register(api) {
    let owners, config;
    try { owners = JSON.parse(readFileSync(OWNER, 'utf8')).requester_hashes; config = JSON.parse(readFileSync(CONFIG, 'utf8')); magicPacket(config.mac); }
    catch { api.logger?.error?.('karen-power: falta configuración; no controla la PC'); return; }
    // OpenClaw registers a plugin more than once per process: one socket and one state for all copies.
    const power = globalThis[Symbol.for('karen.power')] ??= (() => {
      const link = createLink();
      link.listen().catch(() => api.logger?.error?.('karen-power: no pude abrir el canal con la PC'));
      return createPower({ owners, link, wake: () => wakePc(config), answers: () => reachable(config) });
    })();
    api.on('before_dispatch', (event, ctx) => power.inbound(event, ctx), { priority: 720, timeoutMs: 170000 });
  },
};
