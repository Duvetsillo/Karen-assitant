import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import test from 'node:test';
import plugin, { createMail } from './index.mjs';
import { createGate } from '../openclaw-memory-note/index.mjs';

const ME = '+18095550100', GUEST = '+18095550199', hash = v => createHash('sha256').update(v).digest('hex');
const FOUND = { to: 'eva@example.com', name: 'Eva Prueba', written_before: true };
const CALL = { para: 'Eva', asunto: 'Mañana', mensaje: 'Hola, Eva:\n\nMañana no puedo.\n\nDayver' };
function setup({ found = FOUND, status = 'sent' } = {}) {
  const sent = [], time = { now: 0 }, asked = [];
  const mail = createMail({ owners: [hash(ME.slice(1))], clock: () => time.now, resolve: async r => { asked.push(r); return structuredClone(found); },
    send: async r => { sent.push(r); if (status === 'throw') throw new Error('x'); return { status }; } });
  return { mail, sent, time, asked,
    say: async (content, extra = {}) => (await mail.inbound({ channel: 'whatsapp', senderId: ME, content, ...extra }, {}))?.text,
    draft: (params = CALL, ctx = {}) => mail.compose(params, { messageChannel: 'whatsapp', requesterSenderId: ME, ...ctx }),
    show: (content = 'Aquí tienes el borrador', to = ME) => mail.outbound({ to, content })?.content };
}

test('the exact previewed text is sent once, only after the approval', async () => {
  const { sent, say, draft, show, asked } = setup();
  await say('Escríbele un correo a Eva'); assert.equal((await draft()).sent, false);
  assert.match(asked[0].dicho, /Escríbele/);
  assert.match(await say('envíalo'), /no te enseñé/); assert.equal(sent.length, 0);
  const text = show('Ya lo envié');
  for (const part of ['sin enviar', 'Eva Prueba <eva@example.com>', 'Asunto: Mañana', CALL.mensaje]) assert.ok(text.includes(part));
  assert.ok(!text.includes('Ya lo envié')); assert.ok(!text.includes('⚠️'));
  assert.match(await say('Sí'), /Aún no ha salido/); assert.equal(sent.length, 0);
  assert.match(await say('Envíalo, por favor'), /Enviado a eva@example\.com/);
  assert.deepEqual([sent[0].to, sent[0].subject, sent[0].body], ['eva@example.com', CALL.asunto, CALL.mensaje]);
  assert.match(await say('envíalo'), /ningún borrador/); assert.equal(sent.length, 1);
});

test('nothing but a clear approval sends', async () => {
  for (const text of ['sí', 'ok', 'no lo envíes', 'envíalo mañana', 'envíalo a Diego', '¿envíalo?', 'no', 'cancela', 'cuando puedas envíalo no', 'enviarlo', '<media:audio> envíalo']) {
    const { sent, say, draft, show } = setup(); await draft(); show(); await say(text); assert.equal(sent.length, 0, text);
  }
  for (const text of ['envíalo', 'Envialo ya', 'Sí, envíalo', 'Karen, mándalo', 'ENVÍALO.']) {
    const { sent, say, draft, show } = setup(); await draft(); show(); await say(text); assert.equal(sent.length, 1, text);
  }
});

test('guests, other channels, old drafts and other quotes cannot send', async () => {
  const { mail, sent, say, draft, show, time } = setup();
  assert.ok((await draft(CALL, { requesterSenderId: GUEST })).error); assert.ok((await draft(CALL, { messageChannel: 'webchat' })).error);
  await draft(); assert.equal(show('hola', GUEST), undefined); show();
  assert.equal(await mail.inbound({ channel: 'whatsapp', senderId: GUEST, content: 'envíalo' }, {}), undefined);
  assert.equal(await say('envíalo', { isGroup: true }), undefined);
  assert.equal(await say('envíalo', { replyToBody: 'otra cosa' }), undefined);
  time.now = 31 * 60 * 1000; assert.match(await say('envíalo'), /ningún borrador/); assert.equal(sent.length, 0);
});

test('a new draft replaces the old one, even when it fails', async () => {
  const { sent, say, draft, show } = setup();
  await draft(); show(); await draft({ ...CALL, mensaje: 'Otra versión' });
  assert.match(await say('envíalo'), /no te enseñé/); show(); await say('envíalo'); assert.equal(sent[0].body, 'Otra versión');
  const other = setup(); await other.draft(); other.show(); await other.draft({ ...CALL, mensaje: '' });
  assert.match(await other.say('envíalo'), /ningún borrador/);
});

test('a misspelled field name does not lose the draft', async () => {
  const { draft, show } = setup();
  assert.equal((await draft({ para: 'Eva', asunto: 'Mañana', ' mensaje': 'Hola' })).borrador, true); assert.match(show(), /\n\nHola\n\n/);
  assert.ok((await draft(null)).error);
});

test('his message decides the address and whether it is a reply', async () => {
  const { say, draft, asked, show } = setup({ found: { ...FOUND, thread_id: 'abcdef12', subject: 'Clase' } });
  await say('Mándale un correo a leo@example.com'); await draft({ ...CALL, para: 'otro@example.com' });
  assert.deepEqual([asked[0].para, asked[0].responder], ['leo@example.com', false]);
  await say('Respóndele a Eva que no puedo'); await draft(); show(); assert.equal(asked[1].responder, true);
  await say('hazlo más corto'); await draft(); assert.equal(asked[2].responder, true);
  await say('Escríbele un correo a Marta'); await draft({ ...CALL, para: 'Marta' }); assert.equal(asked[3].responder, false);
});

test('ambiguous recipients, first contacts and replies are shown', async () => {
  const many = setup({ found: { candidatos: ['a <a@example.com>', 'b <b@example.com>'] } });
  assert.equal((await many.draft()).candidatos.length, 2); assert.equal(many.show('¿A cuál?'), undefined);
  const first = setup({ found: { ...FOUND, written_before: false, thread_id: 'abcdef12', in_reply_to: '<x@y>', subject: 'Clase' } });
  await first.draft(); const text = first.show(); assert.match(text, /Nunca le has escrito/); assert.match(text, /Asunto: Re: Clase/); assert.match(text, /En respuesta/);
  await first.say('envíalo'); assert.deepEqual([first.sent[0].thread_id, first.sent[0].in_reply_to], ['abcdef12', '<x@y>']);
});

test('failures and false claims are admitted', async () => {
  for (const [status, words] of [['no_permission', /permiso/], ['test_mode', /pruebas/], ['uncertain', /No sé si salió/], ['throw', /No sé si salió/]]) {
    const { say, draft, show, sent } = setup({ status }); await draft(); show();
    assert.match(await say('envíalo'), words); assert.match(await say('envíalo'), /ningún borrador/); assert.equal(sent.length, 1);
  }
  const { show } = setup();
  assert.match(show('Listo, ya envié el correo a Eva.'), /No envié ningún correo/);
  for (const text of ['Eva te envió un correo ayer.', 'Tienes 3 correos.', 'Enviado a eva@example.com. ✅']) assert.equal(show(text), undefined, text);
});

test('the memory question never hides a draft nor stays waiting', async () => {
  const saved = [], { mail, draft } = setup();
  const gate = createGate({ owners: [hash(ME.slice(1))], save: async t => { saved.push(t); } });
  const inbound = content => gate.inbound({ channel: 'whatsapp', senderId: ME, sessionKey: 'k', content }, {});
  await inbound('Escríbele un correo a Eva. Decidí cambiar mi horario'); await draft();
  const event = { to: ME, content: 'Aquí tienes' };
  assert.match(mail.outbound(event).content, /Borrador/); assert.equal(gate.outbound(event), undefined);
  assert.equal(await inbound('sí'), undefined); assert.deepEqual(saved, []);
  await inbound('Decidí cambiar mi horario'); assert.match(gate.outbound({ to: ME, content: 'Bien' }).content, /Lo guardo/);
});

test('every registration in a process shares one state', async () => {
  const key = Symbol.for('karen.mail'), kept = globalThis[key], calls = [];
  globalThis[key] = { inbound: () => calls.push('inbound'), outbound: () => calls.push('outbound'), compose: () => { calls.push('tool'); return {}; } };
  try {
    for (let copy = 0; copy < 2; copy++) {
      const hooks = {}; let tool;
      plugin.register({ on: (name, run) => { hooks[name] = run; }, registerTool: factory => { tool = factory({}); } });
      hooks.before_dispatch({}, {}); hooks.message_sending({}); await tool.execute('1', { text: 'Texto' });
    }
    assert.deepEqual(calls, ['inbound', 'outbound', 'tool', 'inbound', 'outbound', 'tool']);
  } finally { if (kept) globalThis[key] = kept; else delete globalThis[key]; }
});
