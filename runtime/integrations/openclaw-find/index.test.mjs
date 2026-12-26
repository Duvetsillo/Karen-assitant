import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { createFinder, wanted } from './index.mjs';
const ME = '+18095550100', hash = v => createHash('sha256').update(v).digest('hex');
function setup({ ready = ['iphone', 'ipad'], fail = false } = {}) {
  const rung = [], time = { now: 0 };
  const f = createFinder({ owners: [hash(ME.slice(1))], ready, clock: () => time.now, ring: async d => { if (fail) throw new Error('x'); rung.push(d); } });
  return { rung, time, say: async (content, extra = {}) => (await f.inbound({ channel: 'whatsapp', senderId: ME, content, ...extra }, {}))?.text };
}
test('recognizes each device', () => {
  for (const [text, key] of [['¿Dónde está mi iPad?', 'ipad'], ['Karen, no encuentro mi celular', 'iphone'], ['haz sonar el iPhone X', 'iphone_x'], ['busca mi iPhone 13 por favor', 'iphone'],
    ['dónde están mis audífonos', 'audifonos'], ['haz que suene el ipad', 'ipad'], ['haz que el iPad suene', 'ipad'], ['¿puedes hacer sonar mi teléfono?', 'iphone'], ['¿dónde dejé los AirPods?', 'audifonos']]) assert.equal(wanted(text), key, text);
  for (const text of ['¿dónde está mi hermano?', 'cuánto cuesta un iPad', 'dónde está el iPad más barato', 'dónde está la nota del iPhone', 'mi iPad está lento', 'llama a mi celular mañana']) assert.equal(wanted(text), undefined, text);
});
test('rings once and never says it was found', async () => {
  const { say, rung, time } = setup(), text = await say('¿Dónde está mi iPad?');
  assert.match(text, /Le pedí al iPad que suene/); assert.match(text, /Si no lo oyes/); assert.deepEqual(rung, ['ipad']);
  await say('dónde está mi ipad'); assert.equal(rung.length, 1); time.now = 11000; await say('dónde está mi ipad'); assert.equal(rung.length, 2);
});
test('says so when a device is not connected or Home Assistant is down', async () => {
  const a = setup(); assert.match(await a.say('dónde están mis audífonos'), /Todavía no puedo/); assert.deepEqual(a.rung, []);
  assert.match(await setup({ fail: true }).say('dónde está mi iPad'), /No pude/);
});
test('only the owner, in private', async () => {
  const { say, rung } = setup();
  for (const extra of [{ senderId: '+18095550199' }, { isGroup: true }, { channel: 'webchat' }]) assert.equal(await say('dónde está mi ipad', extra), undefined);
  assert.deepEqual(rung, []);
});
