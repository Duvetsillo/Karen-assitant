import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import plugin, { append, clean, createGate, isRequest, personalFact } from './index.mjs';

const now = new Date(2027, 0, 3, 9, 5);
async function folder(t) {
  const value = await mkdtemp(path.join(os.tmpdir(), 'memory-note-'));
  t.after(() => rm(value, { recursive: true, force: true }));
  return value;
}

test('appends to today and keeps what was there', async t => {
  const dir = await folder(t), file = path.join(dir, '2027-01-03.md');
  await writeFile(file, '');
  await append('Dayver prefiere café sin azúcar.', { folder: dir, now });
  await append('Decidió usar la RTX 2060.', { folder: dir, now });
  assert.equal((await append('Decidió usar la RTX 2060.', { folder: dir, now })).duplicate, true);
  assert.equal(await readFile(file, 'utf8'),
    '# Notas de Karen 2027-01-03\n\n- 09:05 Dayver prefiere café sin azúcar.\n- 09:05 Decidió usar la RTX 2060.\n');
  assert.deepEqual(await readdir(dir), ['2027-01-03.md']);
});

test('a note is one plain line', () => {
  assert.equal(clean('# Título\n- otra <!-- x --> [[Red]] `rm`'), 'Título - otra !-- x -- Red rm');
});

test('rejects credentials, card numbers and invalid sizes', () => {
  for (const text of ['La contraseña del wifi es abc12345', 'password: abcd', 'Dayver indicó que la clave de prueba del wifi era Sintetica-4821.',
    'El 24 de diciembre, Sintetica-4821 quedó como contraseña del wifi', 'La clave fue caballo batería grapa',
    'Usa el PIN 4821 en la puerta', 'El código de la alarma: gato', 'token=abcdef', 'Tarjeta 4111 1111 1111 1111',
    'ghp_abcdefghijklmnopqrstu', 'hola', 'x'.repeat(401), 7, null]) assert.throws(() => clean(text));
  for (const text of ['Dayver quiere cambiar la contraseña del router este mes', 'Decidió guardar sus claves en Vaultwarden en 2026',
    'Su reunión es el 24 de diciembre a las 15:30', 'Usa Proxmox en 192.168.100.242']) assert.ok(clean(text), text);
});

test('stops at the daily limit', async t => {
  const dir = await folder(t);
  for (let i = 0; i < 40; i++) await append(`Recuerdo número ${i}`, { folder: dir, now });
  await assert.rejects(append('Uno más de la cuenta', { folder: dir, now }));
});

test('registers one tool that accepts only text', async () => {
  const tools = [];
  plugin.register({ registerTool: factory => tools.push(factory({})) });
  assert.deepEqual(tools.map(tool => tool.name), ['memory_note']);
  await assert.rejects(tools[0].execute('1', { text: 'Texto válido', path: '../AGENTS.md' }));
});

const ME = '+18095550100', GUEST = '+18095550199', KEY = 'agent:main:main';
function setup() {
  const saved = [], time = { now: 0 };
  const gate = createGate({ owners: [createHash('sha256').update(ME.slice(1)).digest('hex')],
    save: async text => { saved.push(text); return { saved: true }; }, clock: () => time.now });
  return { saved, time, gate,
    say: (content, extra = {}) => gate.inbound({ channel: 'whatsapp', senderId: ME, sessionKey: KEY, content, ...extra }, {}),
    note: (text, extra = {}) => gate.note(text, { sessionKey: KEY, messageChannel: 'whatsapp', requesterSenderId: ME, ...extra }),
    send: (content, to = ME) => gate.outbound({ to, content }) };
}

test('an unrequested note waits for a yes', async () => {
  const { gate, saved, say, note, send } = setup();
  assert.equal(await say('Ayer probé el ramen'), undefined);
  assert.equal((await note('A Dayver le encanta el ramen')).pending, true);
  assert.deepEqual(saved, []);
  assert.equal(send('hola', GUEST), undefined);
  assert.match(send('¡Qué rico!').content, /^¡Qué rico!\n\n📝 ¿Lo guardo\? «A Dayver le encanta el ramen»$/);
  assert.equal(send('otro mensaje'), undefined);
  assert.equal(await gate.inbound({ channel: 'whatsapp', senderId: GUEST, content: 'sí' }, {}), undefined);
  assert.equal((await say('Sí, guárdalo')).handled, true);
  assert.deepEqual(saved, ['A Dayver le encanta el ramen']);
  assert.equal(await say('sí'), undefined);
  assert.equal(saved.length, 1);
});

test('only a clear yes saves', async () => {
  for (const [answer, writes] of [['si', 1], ['Sí', 1], ['sí por favor', 1], ['Dale, gracias', 1], ['👍', 1], ['👍🏽', 1], ['ok', 1],
    ['no', 0], ['No, gracias', 0], ['sí que eres lenta', 0], ['sí, pero no era ramen', 0], ['¿sí?', 0], ['¿qué hora es?', 0],
    ['no sé', 0], ['siempre', 0], ['claro que no', 0], ['ok, ¿y mañana qué tengo?', 0]]) {
    const { saved, say, note, send } = setup();
    await say('hoy comí ramen'); await note('A Dayver le gusta el ramen'); send('Bien.');
    await say(answer); await say('sí');
    assert.equal(saved.length, writes, answer);
  }
});

test('a yes never answers a question that was not shown, expired or belongs to another message', async () => {
  const first = setup();
  await first.say('x'); await first.note('A Dayver le gusta el té'); await first.say('sí');
  assert.deepEqual(first.saved, []);
  const late = setup();
  await late.say('x'); await late.note('A Dayver le gusta el té'); late.send('Bien.'); late.time.now = 61 * 60 * 1000;
  await late.say('sí');
  assert.deepEqual(late.saved, []);
  const other = setup();
  await other.say('x'); await other.note('A Dayver le gusta el té'); other.send('Bien.');
  await other.say('sí', { replyToBody: '¿Te reservo la cita?' });
  assert.deepEqual(other.saved, []);
});

test('an explicit request saves one note without asking', async () => {
  const { saved, say, note } = setup();
  await say('Karen, recuerda que mi vuelo sale el lunes');
  assert.equal((await note('El vuelo de Dayver sale el lunes')).saved, true);
  assert.equal((await note('Dayver odia volar')).pending, true);
  assert.deepEqual(saved, ['El vuelo de Dayver sale el lunes']);
  assert.ok(isRequest('Anota esto: comprar café')); assert.ok(!isRequest('¿Recuerda que día es?')); assert.ok(!isRequest('Me gusta el café'));
});

test('other channels and people cannot save or be asked', async () => {
  const { gate, saved, note, send } = setup();
  assert.equal((await note('Dayver prefiere el té', { messageChannel: 'webchat' })).saved, false);
  assert.equal((await note('Dayver prefiere el té', { requesterSenderId: GUEST })).saved, false);
  assert.equal(send('hola'), undefined);
  gate.turn({ prompt: 'Recuerda que prefiero el té' }, { sessionKey: 'agent:main:web', messageProvider: 'webchat' });
  assert.equal((await note('Dayver prefiere el té', { sessionKey: 'agent:main:web', messageChannel: 'webchat' })).saved, true);
  assert.equal(saved.length, 1);
});

test('a refused note is not proposed again and credentials are never proposed', async () => {
  const { say, note, send } = setup();
  await say('x'); await note('A Dayver le gusta el té'); send('Bien.'); await say('no');
  assert.equal((await note('A Dayver le gusta el té')).pending, undefined);
  await assert.rejects(note('La contraseña del wifi es abc12345'));
});

test('notices lasting personal facts and quotes them literally', async () => {
  const known = '- Música: su artista favorito es Bach.\n- Es alérgico al polen.\n- Eva: 9 de marzo.';
  for (const text of ['Ayer probé el ramen por primera vez y me encantó', 'Desde esta semana estoy yendo a natación los martes',
    'Decidí que voy a cambiar mi gráfica por una tarjeta nueva en marzo', 'Mi tío cumple años el 7 de agosto',
    'Odio que me llamen por teléfono, prefiero mensajes', 'Empecé a ver Heidi y ya es de mis animes favoritos',
    'Ya no tomo refresco', 'Quiero aprender japonés', 'Mi prima Sara estudia derecho', 'Soy alérgico al maní']) assert.ok(personalFact(text, known), text);
  for (const text of ['¿Qué hora es?', 'Hola, ¿cómo va todo?', 'Tengo sueño', 'Gracias, eso era todo', 'Mi artista favorito es Bach',
    'Soy alérgico al polen', '¿Me gusta el sushi?', 'Me gusta tu respuesta', 'Prefiero la segunda opción', 'Prefiero que me lo resumas',
    'Voy a comer', 'Pon música', 'Recuerda que me gusta el té verde', 'sí', 'no', 'Me encanta', '¿Cuándo cumple años Marta?',
    'Apaga la luz de la sala', 'Me gusta eso', 'x'.repeat(500)]) assert.equal(personalFact(text, known), null, text);
  assert.equal(personalFact('Hola Karen. Me encanta el sushi de anguila. ¿Qué tengo hoy?'), 'Dayver contó: «Me encanta el sushi de anguila»');
  const { saved, say, note, send } = setup();
  assert.equal(await say('Mi tío cumple años el 7 de agosto'), undefined);
  await note('El tío de Dayver nació el 7 de agosto de 1950');
  assert.equal(send('¡Anotada la fecha!').content.split('\n\n')[1], '📝 ¿Lo guardo? «Mi tío cumple años el 7 de agosto»');
  assert.deepEqual(saved, []);
  await say('sí');
  assert.deepEqual(saved, ['Dayver contó: «Mi tío cumple años el 7 de agosto»']);
});

test('every registration in a process shares one state', async () => {
  const key = Symbol.for('karen.memory-note'), kept = globalThis[key], calls = [];
  globalThis[key] = { inbound: () => calls.push('inbound'), outbound: () => calls.push('outbound'), note: () => { calls.push('tool'); return {}; } };
  try {
    for (let copy = 0; copy < 2; copy++) {
      const hooks = {}; let tool;
      plugin.register({ on: (name, run) => { hooks[name] = run; }, registerTool: factory => { tool = factory({}); } });
      hooks.before_dispatch({}, {}); hooks.message_sending({}); await tool.execute('1', { text: 'Texto' });
    }
    assert.deepEqual(calls, ['inbound', 'outbound', 'tool', 'inbound', 'outbound', 'tool']);
  } finally { if (kept) globalThis[key] = kept; else delete globalThis[key]; }
});
