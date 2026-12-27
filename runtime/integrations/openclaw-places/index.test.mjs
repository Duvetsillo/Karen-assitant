import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { cleanName, createPlaces, kind, makeTool, metres } from './index.mjs';
const ME = '+18095550100', T = 1_800_000_000_000, HOME = { nombre: 'Casa', tipo: 'casa', lat: 10, lon: -60 };
function setup({ fix = { at: T / 1000 - 60, lat: 10.02, lon: -60, acc: 15 }, mine = { lugares: [HOME] }, question = null } = {}) {
  const time = { now: T }, s = { mine, fix, question };
  const p = createPlaces({ owners: [createHash('sha256').update(ME.slice(1)).digest('hex')], clock: () => time.now, load: () => s, store: m => { s.mine = m; } });
  return { s, time, p, say: (content, extra = {}) => p.inbound({ channel: 'whatsapp', senderId: ME, content, ...extra }, {})?.text };
}
test('saves a fresh place, keeps his spelling and never shows coordinates', () => {
  const { say, s } = setup();
  assert.match(say('Karen, guarda este sitio como casa de Diego.'), /Guardado: «Casa de Diego»/);
  assert.deepEqual([s.mine.lugares[1].tipo, s.mine.lugares[1].lat], ['casa', 10.02]);
  assert.match(say('¿Dónde estoy?'), /«Casa de Diego»/);
  assert.match(say('mis lugares'), /Casa\n• Casa de Diego/);
  assert.doesNotMatch(say('mis lugares') + say('dónde estoy') + JSON.stringify(setup().p.describe()), /10\.0|-60/);
  assert.match(say('guarda aquí como la uni'), /ya lo tengo/);
  assert.match(say('olvida el lugar casa de Diego'), /Olvidado/); assert.equal(s.mine.lugares.length, 1);
});
test('shops across the street are told apart', () => {
  const { say, s } = setup({ mine: { lugares: [{ nombre: 'Tienda A', tipo: 'otro', lat: 10.021, lon: -60 }] } });
  assert.match(say('guarda este sitio como Merca B'), /Guardado: «Merca B»/); assert.equal(s.mine.lugares[1].tipo, 'supermercado'); assert.match(say('dónde estoy'), /«Merca B»/);
});
test('an old fix needs a yes, a stale one is refused', () => {
  const a = setup({ fix: { at: T / 1000 - 7200, lat: 10.02, lon: -60, acc: 15 } });
  assert.match(a.say('guarda este lugar como Courier X'), /hace 2 h/); assert.equal(a.s.mine.lugares.length, 1);
  assert.match(a.say('sí'), /Guardado.*te aviso/); assert.equal(a.s.mine.lugares[1].tipo, 'courier');
  const b = setup({ fix: { at: T / 1000 - 90000, lat: 10.02, lon: -60, acc: 15 } });
  assert.match(b.say('guarda este lugar como gym'), /No tengo una ubicación reciente/);
  const c = setup(); c.say('esto es el supermercado'); c.time.now += 11 * 60e3; assert.equal(c.say('sí'), undefined);
});
test('ordinary conversation passes through', () => {
  const { say } = setup({ question: null });
  for (const text of ['esto es una locura', 'es verdad', 'guarda esto como nota', 'sí', '¿dónde está mi iPad?', 'olvídalo', 'esto es el supermercado?', 'donde estoy fallando', 'guarda este contacto como Luis']) assert.equal(say(text), undefined, text);
});
test('answers the question about a repeated place once', () => {
  const question = { at: T / 1000 - 600, lat: 10.1, lon: -60 };
  const a = setup({ question }); assert.match(a.say('es la universidad'), /Guardado: «Universidad»/); assert.equal(a.s.mine.lugares[1].lat, 10.1); assert.equal(a.say('es verdad'), undefined);
  const b = setup({ question }); assert.match(b.say('ignóralo'), /no te pregunto más/); assert.equal(b.s.mine.ignorados.length, 1);
  const c = setup({ question: { ...question, at: T / 1000 - 86400 } }); assert.equal(c.say('es la universidad'), undefined);
  assert.match(c.say('Plaza Central', { replyToBody: '📍 …\n¿Qué es ese sitio? Contéstame' }), /Guardado: «Plaza Central»/);
});
test('pause and erase', () => {
  const { say, s } = setup();
  say('deja de seguir mi ubicación'); assert.equal(s.mine.pausado, true); assert.match(say('dónde estoy'), /en pausa/); assert.match(say('guarda este sitio como gym'), /en pausa/);
  say('activa mi ubicación'); assert.equal(s.mine.pausado, false); say('borra mi recorrido'); assert.equal(s.mine.borrar_antes, T / 1000); assert.equal(s.mine.lugares.length, 1);
});
test('only the owner, in private', () => {
  const { say, p } = setup();
  for (const extra of [{ senderId: '+18095550199' }, { isGroup: true }, { channel: 'webchat' }]) assert.equal(say('dónde estoy', extra), undefined);
  const ctx = { agentId: 'main', messageChannel: 'whatsapp', conversationReadOrigin: 'direct-operator', requesterSenderId: ME };
  assert.equal(makeTool(ctx, p).name, 'my_places');
  for (const bad of [{ requesterSenderId: '+18095550199' }, { agentId: 'residente' }, { messageChannel: 'webchat' }, { conversationReadOrigin: 'group' }]) assert.equal(makeTool({ ...ctx, ...bad }, p), null);
});
test('helpers', () => {
  assert.ok(Math.abs(metres({ lat: 10, lon: -60 }, { lat: 10.01, lon: -60 }) - 1112) < 2);
  assert.equal(cleanName('  el súper «Bravo», por favor.'), 'Súper Bravo'); assert.equal(kind('Súper Bravo'), 'supermercado'); assert.equal(kind('Mercadeo'), 'otro');
});
