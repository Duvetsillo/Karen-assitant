// Un turno del chat neuronal. Entra una línea {text, session} por stdin; salen eventos por stdout.
// Mientras dura, el proxy de inferencia ofrece por un socket local los cálculos de ESTE mensaje.
// La clave del gateway se lee aquí y no sale del servidor.
import net from 'node:net';
import { chmodSync, mkdirSync, readFileSync, rmSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import { createInterface } from 'node:readline';

const CARPETA = '/var/lib/karen/neuronal', SOCKET = `${CARPETA}/turno.sock`, ESPERA = 290000;
const di = (o) => process.stdout.write(`${JSON.stringify(o)}\n`);
const llano = (t) => String(t ?? '').replace(/\s+/g, ' ').trim();
const texto = (m) => (typeof m?.content === 'string' ? m.content : Array.isArray(m?.content) ? m.content.filter((p) => p?.type === 'text').map((p) => p.text).join('\n') : m?.text || '')
  .replace(/<think\b[^>]*>[\s\S]*?(?:<\/think>|$)/gi, '').replace(/\[\[(?:reply_to_[^\]]*|audio_as_voice)\]\]/g, '').trim();

let turno = null, ws = null, run = '', hecho = false, mio = false;
const pendientes = new Map(), espera = new Map();
const pide = (method, params) => new Promise((a, b) => { const n = randomUUID(); espera.set(n, [a, b]); ws.send(JSON.stringify({ type: 'req', id: n, method, params })); });
const sal = (o) => {
  if (hecho) return; hecho = true;
  if (mio) rmSync(SOCKET, { force: true });
  if (o) di(o);
  setTimeout(() => process.exit(0), o ? 50 : 400);
};
setTimeout(() => sal({ t: 'error', error: 'tiempo' }), ESPERA);
for (const s of ['SIGTERM', 'SIGHUP', 'SIGINT']) process.on(s, () => sal(null));
process.stdout.on('error', () => sal(null));

// El proxy pregunta primero por el mensaje; solo si es el de este turno manda la petición.
const servidor = net.createServer((c) => {
  const id = randomUUID(); let resto = '', aceptado = false;
  c.setEncoding('utf8'); c.on('error', () => {}); c.on('close', () => pendientes.delete(id));
  c.on('data', (d) => {
    resto += d; if (resto.length > 2e6) return c.destroy();
    for (let i; (i = resto.indexOf('\n')) >= 0;) {
      const linea = resto.slice(0, i); resto = resto.slice(i + 1);
      let m; try { m = JSON.parse(linea); } catch { return c.destroy(); }
      if (!aceptado) {
        aceptado = !hecho && turno !== null && llano(m.asked) === llano(turno.text);
        c.write(`${JSON.stringify({ take: aceptado })}\n`); if (!aceptado) c.end();
      } else { pendientes.set(id, c); di({ t: 'infer', id, payload: m }); }
    }
  });
});

function habla() {
  const auth = { token: JSON.parse(readFileSync('/var/lib/karen/.openclaw/openclaw.json', 'utf8')).gateway.auth.token };
  ws = new WebSocket('ws://127.0.0.1:18789'); const id = randomUUID(); run = id;
  ws.onerror = ws.onclose = () => sal({ t: 'error', error: 'canal' });
  ws.onmessage = async ({ data }) => {
    let m; try { m = JSON.parse(data); } catch { return; }
    if (m.type === 'res') { const e = espera.get(m.id); espera.delete(m.id); if (e) m.ok ? e[0](m.payload) : e[1](new Error(m.error?.code || 'rechazado')); return; }
    if (m.event === 'connect.challenge') {
      try {
        await pide('connect', { minProtocol: 4, maxProtocol: 4, client: { id: 'gateway-client', displayName: 'Chat neuronal', version: '1.0.0', platform: 'linux', mode: 'backend' }, role: 'operator', scopes: ['operator.read', 'operator.write'], caps: [], auth });
        run = (await pide('chat.send', { sessionKey: turno.session, message: turno.text, idempotencyKey: id }))?.runId || id;
      } catch (e) { sal({ t: 'error', error: e.message }); }
      return;
    }
    const p = m.payload || {};
    if (m.event !== 'chat' || p.sessionKey !== turno.session || (p.runId !== run && p.runId !== id)) return;
    if (p.state === 'final') { const t = texto(p.message); sal(t && !/^(NO_REPLY|HEARTBEAT_OK)$/i.test(t) ? { t: 'final', text: t } : { t: 'error', error: 'sin respuesta' }); }
    else if (p.state === 'error' || p.state === 'aborted') sal({ t: 'error', error: p.state });
  };
}

// El chat late cada 4 s: si el PC se apaga a mitad, Karen no se queda esperándolo.
let latido = Date.now();
setInterval(() => { if (Date.now() - latido > 20000) corta(); }, 2000);

const entrada = createInterface({ input: process.stdin });
entrada.on('line', (l) => {
  latido = Date.now();
  let m; try { m = JSON.parse(l); } catch { return sal({ t: 'error', error: 'formato' }); }
  if (turno) { const c = pendientes.get(m.id); if (c) c.end(`${JSON.stringify({ reply: m.reply ?? null })}\n`); return; }
  if (typeof m.text !== 'string' || !m.text.trim() || m.text.length > 24000 || !/^agent:main:[\w:-]{1,60}$/.test(m.session)) return sal({ t: 'error', error: 'formato' });
  turno = { text: m.text, session: m.session };
  mkdirSync(CARPETA, { recursive: true, mode: 0o700 });
  const prueba = net.connect(SOCKET);       // otro turno vivo, o un resto de uno que se cortó
  prueba.on('connect', () => { prueba.destroy(); sal({ t: 'error', error: 'ocupada' }); });
  prueba.on('error', () => {
    rmSync(SOCKET, { force: true });
    servidor.on('error', () => sal({ t: 'error', error: 'ocupada' }));
    servidor.listen(SOCKET, () => { mio = true; chmodSync(SOCKET, 0o600); habla(); });
  });
});
// Si el chat se cierra o lo detienen, el turno se cancela también en Karen.
async function corta() {
  if (hecho) return;
  if (ws?.readyState === 1 && turno) { try { await Promise.race([pide('chat.abort', { sessionKey: turno.session, runId: run }), new Promise((r) => setTimeout(r, 1500))]); } catch { /* ya terminó */ } }
  sal(null);
}
entrada.on('close', corta);
