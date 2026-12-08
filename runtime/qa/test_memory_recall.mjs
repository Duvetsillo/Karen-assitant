import {test} from 'node:test';
import assert from 'node:assert/strict';
import {authorizedRecall, createRecallBridge, recallContext, recallQuery} from '../deploy/server/karen-pre-recall.mjs';

const config = {channels: {whatsapp: {dmPolicy: 'allowlist', groupPolicy: 'disabled', allowFrom: ['owner-test']}}};
const identity = {sessionId: 'test', sessionKey: 'agent:main:test', requesterSenderId: 'owner-test',
  messageChannel: 'whatsapp', config, senderIsOwner: false};
const context = {sessionId: 'test', sessionKey: 'agent:main:test', senderId: 'owner-test',
  messageProvider: 'whatsapp', runId: 'run-test', trigger: 'user',
  hookInvocation: {assertActive() {}}, toolAuthority: {allows: () => true, assertActive() {}}};

test('native current text wins; greetings and internal metadata do not cause recall', () => {
  assert.equal(recallQuery({currentUserMessage: 'Hola', prompt: 'recuerda memoria'}), null);
  assert.equal(recallQuery({prompt: '<<<BEGIN_OPENCLAW_INTERNAL_CONTEXT>>> recuerda'}), null);
  assert.equal(recallQuery({currentUserMessage: 'Recuerda mi preferencia'}), 'preferencia');
  assert.equal(recallQuery({currentUserMessage: 'Recuerda zxqv991'}), 'zxqv991');
  assert.equal(recallQuery({currentUserMessage: '¿Recuerdas mi preferencia?'}), 'preferencia');
});

test('authorization requires native identity and current explicit direct-channel policy', () => {
  assert.equal(authorizedRecall(identity, config), true);
  for (const change of [{requesterSenderId: 'stranger'}, {sandboxed: true}, {nativeChannelId: 'group@g.us'}, {sessionId: ''}]) {
    assert.equal(authorizedRecall({...identity, ...change}, config), false);
  }
  assert.equal(authorizedRecall(identity, {channels: {whatsapp: {...config.channels.whatsapp, groupPolicy: 'open'}}}), false);
  assert.equal(authorizedRecall({...identity, senderIsOwner: true, sessionKey: 'agent:main:group:test'}, config), false);
});

test('retrieval is bounded and distinguishes empty, malformed and failed searches', () => {
  const rows = Array.from({length: 8}, () => ({source: 'memory', path: 'memory/test.md', snippet: 'x'.repeat(900)}));
  const recalled = recallContext({results: rows});
  assert.equal(recalled.hits, 3);
  assert.ok(recalled.text.length < 2400);
  assert.equal(recallContext({results: []}).status, 'empty');
  assert.equal(recallContext({disabled: true}).status, 'error');
  assert.equal(recallContext({results: rows, warning: 'partial'}).status, 'error');
  assert.throws(() => recallContext({}));
});

function harness() {
  let hook, calls = 0;
  const api = {on(name, handler, options) {assert.equal(name, 'before_prompt_build'); assert.ok(options.requiresToolAuthority); hook = handler;},
    logger: {info() {}}};
  const bridge = createRecallBridge(api, () => ({async execute(_id, args) {
    calls++;
    assert.equal(args.corpus, 'memory');
    return {content: [{type: 'text', text: JSON.stringify({results: [
      {source: 'memory', path: 'memory/general.md', snippet: 'Confirmed preference: concise replies.'}
    ]})}]};
  }}));
  bridge.factory(identity);
  bridge.register();
  return {hook, bridge, calls: () => calls};
}

test('hook invokes the scoped native tool without inference and includes source', async () => {
  const h = harness();
  const result = await h.hook({currentUserMessage: 'Recuerda mi preferencia'}, context);
  assert.equal(h.calls(), 1);
  assert.match(result.prependContext, /memory\/general.md/);
});

test('tool authority, session, sender, greeting and live revocation prevent retrieval', async () => {
  const h = harness();
  for (const ctx of [{...context, senderId: 'stranger'}, {...context, sessionKey: 'agent:main:other'}, {...context, accountId: 'other'},
    {...context, trigger: 'cron'}, {...context, toolAuthority: {allows: () => false}}]) {
    assert.equal(await h.hook({currentUserMessage: 'Recuerda mi preferencia'}, ctx), undefined);
  }
  assert.equal(await h.hook({currentUserMessage: 'Hola'}, context), undefined);
  h.bridge.factory({...identity, config: {}});
  assert.equal(await h.hook({currentUserMessage: 'Recuerda mi preferencia'}, context), undefined);
  assert.equal(h.calls(), 0);
});
