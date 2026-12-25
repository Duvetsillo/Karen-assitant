import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import { createGoals, numbered } from './index.mjs';

const ME = '+18095550100', GUEST = '+18095550199', T0 = Date.parse('2027-01-10T18:00:05-04:00'), WEEK = '2027-01-10';
const GOALS = [{ n: 1, nombre: 'Universidad', claves: ['universidad', 'examen'] }, { n: 2, nombre: 'Guitarra', claves: ['guitarra'] },
  { n: 3, nombre: 'Leer más', claves: ['libro', 'lei'] }];
function setup({ asked = { [WEEK]: '2027-01-10T18:00:05-04:00' }, weeks = {} } = {}) {
  const state = { goals: GOALS, asked, weeks }, time = { now: T0 + 60000 };
  const goals = createGoals({ owners: [createHash('sha256').update(ME.slice(1)).digest('hex')],
    load: () => structuredClone(state), store: value => { state.weeks = value; }, clock: () => time.now });
  return { state, time, say: (content, extra = {}) => goals.inbound({ channel: 'whatsapp', senderId: ME, content, ...extra }, {})?.text };
}

test('numbered lines are recorded literally', () => {
  const { state, say } = setup();
  assert.match(say('1 entregué la tarea\n3. leí 20 páginas'), /Apuntado \(2 de 3\)/);
  assert.deepEqual(state.weeks, { [WEEK]: { 1: 'entregué la tarea', 3: 'leí 20 páginas' } });
  say('3 leí 40 páginas'); assert.equal(state.weeks[WEEK][3], 'leí 40 páginas');
  say('3 nada'); assert.deepEqual(state.weeks[WEEK], { 1: 'entregué la tarea' });
});

test('nothing counts as an answer without progress', () => {
  const { state, say } = setup();
  assert.match(say('Nada'), /nada/); assert.deepEqual(state.weeks, { [WEEK]: {} });
});

test('free text is only recorded after a yes', () => {
  const a = setup();
  assert.match(a.say('Practiqué guitarra dos días'), /¿Lo apunto como avance en Guitarra\?/);
  assert.deepEqual(a.state.weeks, {});
  a.say('sí'); assert.deepEqual(a.state.weeks[WEEK], { 2: 'Practiqué guitarra dos días' });
  const b = setup(); b.say('Practiqué guitarra'); assert.match(b.say('no'), /no lo apunto/); assert.deepEqual(b.state.weeks, {});
  const c = setup(); c.say('Practiqué guitarra'); assert.equal(c.say('¿qué hora es?'), undefined); assert.equal(c.say('sí'), undefined);
  assert.deepEqual(c.state.weeks, {});
});

test('normal conversation is left alone', () => {
  for (const text of ['hola', '¿Qué tengo en la universidad mañana?', '1', '9 cosas que hacer', 'sí', 'pon música', '18:30 me voy']) {
    const { state, say } = setup(); assert.equal(say(text), undefined, text); assert.deepEqual(state.weeks, {});
  }
  const { state, say } = setup();
  say('hola');
  for (const text of ['2 cafés hoy', 'nada', 'Mañana toco guitarra']) assert.equal(say(text), undefined, text);
  assert.deepEqual(state.weeks, {});
  assert.match(say('2. practiqué acordes'), /Apuntado/);
});

test('quoting the question always counts, quoting another message never does', () => {
  const { state, say } = setup(), replyToBody = '🎯 Domingo de metas. ¿Qué avanzaste esta semana?';
  say('hola');
  assert.equal(say('1 fui a clase', { replyToBody: 'otra cosa' }), undefined);
  assert.match(say('avancé bastante', { replyToBody }), /número/);
  assert.match(say('1 fui a clase', { replyToBody }), /Apuntado/);
  assert.deepEqual(state.weeks[WEEK], { 1: 'fui a clase' });
});

test('guests, groups, other channels and late answers are ignored', () => {
  const { state, time, say } = setup();
  for (const extra of [{ senderId: GUEST }, { isGroup: true }, { channel: 'webchat' }]) {
    assert.equal(say('1 fui a clase', extra), undefined); assert.equal(say('mis metas', extra), undefined);
  }
  time.now = T0 + 49 * 3600 * 1000;
  assert.equal(say('1. fui a clase'), undefined); assert.deepEqual(state.weeks, {});
  assert.equal(setup({ asked: {} }).say('1. fui a clase'), undefined);
});

test('the summary shows each goal, and failures are admitted', () => {
  const weeks = { '2026-12-27': { 1: 'examen' }, '2027-01-03': { 1: 'tarea', 2: 'acordes' } };
  const text = setup({ weeks }).say('¿Cómo voy con mis metas?');
  assert.match(text, /1\. Universidad ✅✅\n {3}Último, 03\/01: tarea/); assert.match(text, /3\. Leer más ▫️▫️\n {3}Sin avances/);
  assert.match(setup().say('mis metas'), /Todavía no/);
  const broken = createGoals({ owners: [createHash('sha256').update(ME.slice(1)).digest('hex')], clock: () => T0 + 1,
    load: () => ({ goals: GOALS, asked: { [WEEK]: new Date(T0).toISOString() }, weeks: {} }), store: () => { throw new Error('disk'); } });
  assert.match(broken.inbound({ channel: 'whatsapp', senderId: ME, content: '1 fui a clase' }, {}).text, /No pude/);
  assert.equal(numbered('1 fui\nhola', GOALS), null);
});
