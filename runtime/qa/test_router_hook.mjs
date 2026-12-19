import {test, mock} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {registerRouter} from '../web_lab/hook.mjs';

const senderId = '18095550101';
const requester_hashes = [createHash('sha256').update(senderId).digest('hex')];
const policy = async () => ({requester_hashes});
const ctx = {channelId:'whatsapp', senderId, conversationId:senderId, sessionKey:'agent:main:main'};
const event = {content:'qué tengo el lunes', channel:'whatsapp', isGroup:false, senderId};

function hook(dispatch, owner = policy) {
  const on = mock.fn();
  registerRouter({on, pluginConfig:{preRouter:true}}, dispatch, owner);
  assert.equal(on.mock.callCount(), 1);
  assert.equal(on.mock.calls[0].arguments[0], 'before_dispatch');
  return on.mock.calls[0].arguments[1];
}

test('no registra por defecto ni admite dos lectores', () => {
  const on = mock.fn();
  registerRouter({on});
  assert.equal(on.mock.callCount(), 0);
  assert.throws(() => registerRouter({on, pluginConfig:{preRouter:true, directAgendaRead:true}}));
});

test('solo entrega el texto del turno autorizado al router', async () => {
  const dispatch = mock.fn(async () => ({origin:'agenda', text:'RD'}));
  const handler = hook(dispatch);
  for (const extra of [{isGroup:true}, {replyToId:'x'}, {senderId:'18095550999'}]) {
    assert.equal(await handler({...event, ...extra}, ctx), undefined);
  }
  assert.deepEqual(await handler(event, ctx), {handled:true,text:'RD'});
  assert.deepEqual(dispatch.mock.calls.map(call => call.arguments), [[event.content]]);
});

test('agente continúa, fallos terminan y la revocación suprime la respuesta', async () => {
  assert.equal(await hook(async () => ({origin:'agente'}))(event,ctx), undefined);
  assert.equal((await hook(async () => { throw new Error(); })(event,ctx)).handled, true);
  let reads = 0;
  const handler = hook(async () => ({origin:'web',text:'privado'}),
    async () => ++reads === 1 ? {requester_hashes} : {});
  assert.deepEqual(await handler(event,ctx), {handled:true});
});


test('recorre el hook, la decisión Python y el lector de prueba sin red', async () => {
  const {execFileSync} = await import('node:child_process');
  const handler = hook(async text => JSON.parse(execFileSync(process.env.PYTHON || 'python',
    ['-X', 'utf8', '-B', '-m', 'web_lab.replay'], {
      input: JSON.stringify(text), encoding:'utf8', timeout:10000,
      cwd:new URL('../', import.meta.url),
    })));
  const ask = content => handler({...event, content}, ctx);
  assert.match((await ask('¿Qué tengo el lunes?')).text, /21\/12\/2026/);
  assert.match((await ask('¿Qué es telescopio orbital?')).text, /ensayo\.md/);
  assert.match((await ask('¿Dónde vive mi madre?')).text, /No lo encontré/);
  assert.match((await ask('¿Qué es la fotosíntesis?')).text, /No envié/);
  assert.equal(await ask('hola'), undefined);
});
