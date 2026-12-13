import {test} from 'node:test';
import assert from 'node:assert/strict';
import {requesterHash, permitted, makeTool} from '../integrations/openclaw-browser/index.mjs';

const requester = '15550001111'; // Synthetic identity, never a configured contact.
const policy = {requester_hashes: [requesterHash(requester)]};
const context = {agentId: 'main', messageChannel: 'whatsapp',
  conversationReadOrigin: 'direct-operator', requesterSenderId: requester};

test('identity normalization preserves trusted sender identity', () => {
  assert.equal(requesterHash('whatsapp:+15550001111@s.whatsapp.net'), requesterHash(requester));
  assert.equal(requesterHash(undefined), '');
});
test('missing provenance, delegation and other agents fail closed', () => {
  assert.ok(permitted(context, policy));
  for (const patch of [{agentId:'aqua'}, {agentId:'rebecca'}, {conversationReadOrigin:undefined},
    {conversationReadOrigin:'delegated'}, {requesterSenderId:'15550002222'}, {messageChannel:'webchat'}]) {
    assert.equal(makeTool({...context, ...patch}, policy), null);
  }
});
test('model arguments never set identity or destination', async () => {
  const calls = [];
  const tool = makeTool(context, policy, async value => {calls.push(value); return {sources:[]};});
  await assert.rejects(tool.execute('1', {query:'ayer', agent:'main'}), /Closed/);
  assert.equal(calls.length, 0);
  await tool.execute('1', {query:'ayer'});
  assert.equal(calls[0].origin, 'direct-operator');
  assert.equal(calls[0].requester, requesterHash(requester));
  assert.equal(tool.parameters.additionalProperties, false);
});
