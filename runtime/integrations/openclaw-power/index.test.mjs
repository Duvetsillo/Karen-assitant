import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import net from 'node:net';
import test from 'node:test';
import { createLink, createPower, magicPacket } from './index.mjs';

const ME = '+18095550100', GUEST = '+18095550199', hash = v => createHash('sha256').update(v).digest('hex');
function setup({ on = true, answers = on, result = 'ok', wakes = false } = {}) {
  const orders = [], time = { now: 1e9 }; let woke = 0, up = on;
  const power = createPower({ owners: [hash(ME.slice(1))], clock: () => time.now, wait: async () => {}, wake: async () => { woke++; if (wakes) up = true; },
    answers: async () => answers || up, link: { connected: () => up, order: async op => { orders.push(op); return result; } } });
  return { orders, time, woke: () => woke, say: async (content, extra = {}) => (await power.inbound({ channel: 'whatsapp', senderId: ME, content, ...extra }, {}))?.text };
}

test('shutting down needs the request and then the exact approval, once', async () => {
  const { say, orders } = setup();
  assert.match(await say('Karen, apaga mi PC por favor'), /apágala/); assert.deepEqual(orders, []);
  assert.equal(await say('sí'), undefined); assert.deepEqual(orders, []);
  assert.match(await say('Apágala'), /60 segundos/); assert.deepEqual(orders, ['shutdown']);
  assert.match(await say('Apágala'), /ningún apagado/); assert.deepEqual(orders, ['shutdown']);
  assert.match(await say('cancela'), /cancelado/); assert.deepEqual(orders, ['shutdown', 'cancel']);
});
test('an old, cancelled or missing request never shuts down', async () => {
  const a = setup(); await a.say('apágala'); assert.deepEqual(a.orders, []);
  const b = setup(); await b.say('apaga la pc'); b.time.now += 121000; await b.say('apágala'); assert.deepEqual(b.orders, []);
  const c = setup(); await c.say('apaga la pc'); assert.match(await c.say('No'), /no la apago/); await c.say('apágala'); assert.deepEqual(c.orders, []);
});
test('only the owner, in a private WhatsApp chat', async () => {
  const { say, orders } = setup();
  for (const extra of [{ senderId: GUEST }, { isGroup: true }, { channel: 'webchat' }]) { assert.equal(await say('apaga la pc', extra), undefined); assert.equal(await say('apágala', extra), undefined); }
  assert.deepEqual(orders, []);
});
test('other sentences are left alone', async () => {
  const { say, orders, woke } = setup();
  for (const text of ['apaga la luz', 'no apagues la pc', 'ayer apagué la pc', 'apaga la pc a las 10', 'mi pc está lenta', 'enciende el abanico', 'cancela', 'no', '¿por qué se apaga mi pc?', 'cuando apagues la pc avísame'])
    assert.equal(await say(text), undefined, text);
  assert.deepEqual(orders, []); assert.equal(woke(), 0);
});
test('waking reports only what it can see', async () => {
  const on = setup(); assert.match(await on.say('enciende la pc'), /Ya está/); assert.equal(on.woke(), 0);
  const ok = setup({ on: false, wakes: true }); assert.match(await ok.say('Préndeme la computadora'), /ya me responde/); assert.equal(ok.woke(), 1);
  const bad = setup({ on: false }); assert.match(await bad.say('puedes encender mi pc?'), /no me respondió/);
  assert.match(await bad.say('¿está encendida mi PC?'), /No me responde/); assert.match(await bad.say('apaga la pc'), /ya esté apagada/);
  assert.match(await on.say('mi pc está encendida?'), /Está encendida/);
});
test('an unconfirmed order is not reported as done', async () => {
  for (const [result, reply] of [['uncertain', /No sé/], ['refused', /rechazó/], ['test', /No la apagué/]]) {
    const { say } = setup({ result }); await say('apaga la pc'); assert.match(await say('apágala'), reply);
  }
});
test('magic packet', () => {
  const packet = magicPacket('02-00-00-00-00-01'); assert.equal(packet.length, 102); assert.equal(packet.subarray(96).toString('hex'), '020000000001');
  assert.throws(() => magicPacket('nope'));
});
test('the link carries one order to the PC and reads its answer', async () => {
  const path = process.platform === 'win32' ? `\\\\.\\pipe\\karen-power-${process.pid}` : `/tmp/karen-power-${process.pid}/pc.sock`;
  if (process.platform === 'win32') return; // the socket file lives on the Linux server
  const link = createLink(path, 300); await link.listen(); assert.equal(await link.order('shutdown'), 'uncertain');
  const pc = net.connect(path), seen = []; pc.write('{"hello":"karen-pc"}\n');
  pc.on('data', d => { const m = JSON.parse(d); seen.push(m.op); if (m.op !== 'cancel') pc.write(JSON.stringify({ id: m.id, status: 'ok' }) + '\n'); });
  await new Promise(r => setTimeout(r, 50));
  assert.equal(link.connected(), true); assert.equal(await link.order('shutdown'), 'ok'); assert.equal(await link.order('cancel'), 'uncertain');
  pc.destroy(); await new Promise(r => setTimeout(r, 50)); assert.equal(link.connected(), false); link.close();
});
