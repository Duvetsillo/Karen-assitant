import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {allowed, command, computeModeCommand} from '../integrations/openclaw-residents/index.mjs';

const owner = '15551231234';
const policy = {requester_hashes: [createHash('sha256').update(owner).digest('hex')]};
const context = {channel: 'whatsapp', agentId: 'main', isAuthorizedSender: true,
  senderIsOwner: true, senderId: '+' + owner, from: 'whatsapp:+' + owner,
  sessionKey: 'agent:main:whatsapp:direct:+' + owner, args: 'Compara dos respaldos locales'};
const response = agent => ({ok: true, agent, id: '477b3cdd-5960-49a2-8df3-5466d14c6d92', answer: 'Usa el respaldado.'});

test('allows only the authenticated private operator, no group or other channel', () => {
  assert.equal(allowed(context, policy), true);
  for (const diff of [{isAuthorizedSender:false}, {senderIsOwner:false}, {channel:'webchat'}, {agentId:'other'},
    {from:'1234567@g.us'}, {from:'whatsapp:+15551231250'}, {from:undefined}, {messageThreadId:'t'},
    {sessionKey:'agent:main:whatsapp:group:100'}]) {
    assert.equal(allowed({...context, ...diff}, policy), false);
  }
});
for (const agent of ['aqua', 'rebecca']) {
  test('routes only explicit bounded subject to ' + agent, async () => {
    let seen = [];
    const handler = command(agent, policy, async request => { seen.push(request); return response(agent); }).handler;
    const r = await handler(context);
    assert.deepEqual(seen, [{agent, text: context.args}]);
    assert.match(r.text, /477b3cdd.*\nUsa/);
    await handler({...context, args:''});
    await handler({...context, args:'x'.repeat(1201)});
    await handler({...context, isAuthorizedSender:false});
    assert.equal(seen.length, 1);
  });
}
test('bad, wrong-target or rejected response never impersonates a resident', async () => {
  for (const fixture of [{ok:false}, response('aqua'), {ok:true, agent:'rebecca', answer:'missing trace'}]) {
    const r = await command('rebecca', policy, async () => fixture).handler(context);
    assert.match(r.text, /^No pude consultar a Rebecca/);
  }
  assert.throws(() => command('other', policy));
});

test('compute mode changes require the existing owner context', async () => {
  const seen = [];
  const handler = computeModeCommand(policy, async request => {
    seen.push(request);
    return {ok:true, mode:request.compute_mode};
  }).handler;
  for (const mode of ['gpu', 'cpu', 'auto']) {
    assert.match((await handler({...context, args:mode})).text, new RegExp('guardado: ' + mode));
  }
  assert.deepEqual(seen, [{compute_mode:'gpu'}, {compute_mode:'cpu'}, {compute_mode:'auto'}]);
  for (const fixture of [{args:'force'}, {args:'gpu', isAuthorizedSender:false},
    {args:'gpu', from:'whatsapp:+15551231250'}]) {
    const before = seen.length;
    await handler({...context, ...fixture});
    assert.equal(seen.length, before);
  }
});

test('declares both native slash aliases and activates when configured', () => {
  const manifest = JSON.parse(readFileSync(
    new URL('../integrations/openclaw-residents/openclaw.plugin.json', import.meta.url), 'utf8'));
  assert.deepEqual(manifest.activation.onConfigPaths, ['plugins.entries.karen-resident-relay']);
  assert.deepEqual(manifest.commandAliases, ['karen', 'aqua', 'rebecca'].map(name => ({name, kind: 'runtime-slash'})));
});
