import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mock, test} from 'node:test';
import plugin, {agendaHandler} from '../integrations/openclaw-calendar/index.mjs';

const sender = '18095550101';
const hash = createHash('sha256').update(sender).digest('hex');
const context = {channelId: 'whatsapp', senderId: '+' + sender,
  sessionKey: 'agent:main:whatsapp:direct:+' + sender, conversationId: sender + '@s.whatsapp.net'};
const message = content => ({content, channel: 'whatsapp', senderId: '+' + sender, isGroup: false});
const owner = async () => ({requester_hashes: [hash]});

test('the flag defaults off and only the boolean true registers the read hook', () => {
  for (const pluginConfig of [undefined, {}, {directAgendaRead: false}, {directAgendaRead: 'true'},
    {directAgendaRead: true}]) {
    const on = mock.fn();
    const registerTool = mock.fn();
    plugin.register({pluginConfig, on, registerTool});
    assert.equal(on.mock.callCount(), pluginConfig?.directAgendaRead === true ? 1 : 0);
    if (on.mock.callCount()) assert.equal(on.mock.calls[0].arguments[0], 'before_dispatch');
    assert.equal(registerTool.mock.calls[0].arguments[0].name, 'calendar_event_propose');
  }
});

test('today and tomorrow return the exact formatted response from the reader', async () => {
  const results = {
    today: 'Agenda del 15/12/2026 (hora de RD)\n23:59:45 · Ensayo Mirlo  0042',
    tomorrow: 'Agenda del 16/12/2026 (hora de RD)\nNo hay eventos.',
  };
  const read = mock.fn(async period => ({text: results[period]}));
  const handler = agendaHandler(read, owner);
  for (const [query, period] of [['¿qué tengo hoy?', 'today'], ['¿qué tengo mañana?', 'tomorrow']]) {
    assert.deepEqual(await handler(message(query), context), {handled: true, text: results[period]});
  }
  assert.deepEqual(read.mock.calls.map(call => call.arguments), [['today'], ['tomorrow']]);
});

test('provider failure returns one explicit reply and does not retry', async () => {
  const read = mock.fn(async () => { throw new Error('private-source-detail'); });
  const result = await agendaHandler(read, owner)(message('¿qué tengo hoy?'), context);
  assert.deepEqual(result, {handled: true, text: 'No pude consultar la agenda de iCloud ahora.'});
  assert.equal(read.mock.callCount(), 1);
});

test('write, mixed, quoted and unauthorized requests never call the reader', async () => {
  const read = mock.fn();
  const handler = agendaHandler(read, owner);
  for (const query of ['crea una cita hoy', 'mueve la primera cita de mañana',
    '¿qué tengo hoy? y crea un evento', '¿qué tengo mañana?\nMueve la reunión', '«¿qué tengo hoy?»']) {
    assert.equal(await handler(message(query), context), undefined);
  }
  const query = message('¿qué tengo hoy?');
  assert.equal(await handler({...query, replyToId: 'quoted'}, context), undefined);
  assert.equal(await handler({...query, isGroup: true}, context), undefined);
  assert.equal(await handler(query, {...context, sessionKey: 'agent:other:main'}), undefined);
  assert.equal(await handler(query, {...context, conversationId: '18095550102@s.whatsapp.net'}), undefined);
  assert.equal(await agendaHandler(read, async () => ({requester_hashes: []}))(query, context), undefined);
  assert.equal(read.mock.callCount(), 0);
});

test('revoking the owner during the read suppresses the agenda', async () => {
  let permitted = true;
  const read = async () => {
    permitted = false;
    return {text: 'Evento sintético privado'};
  };
  const policy = async () => ({requester_hashes: permitted ? [hash] : []});
  assert.deepEqual(await agendaHandler(read, policy)(message('¿qué tengo hoy?'), context),
    {handled: true});
});
