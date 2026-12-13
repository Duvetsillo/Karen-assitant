import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {sanitize, trimQueue} from '../browser_companion/extension/privacy.mjs';
const policy = JSON.parse(readFileSync(new URL('../browser_companion/extension/policy.json', import.meta.url)));
const fixtures = JSON.parse(readFileSync(new URL('./fixtures/browser_privacy.json', import.meta.url)));
const domains = ['docs.python.org', 'www.google.com', 'mail.google.com', '127.0.0.1'];
for (const row of fixtures) test(row.name, () => {
  if (!row.allowed) assert.throws(() => sanitize(row, domains, [], policy));
  else {
    const result = sanitize(row, domains, [], policy);
    assert.equal(result.url, row.clean); assert.equal(result.query, row.query);
    assert.equal(Object.hasOwn(result, 'content'), false);
  }
});
test('private browsing, exclusions, queue TTL and size', () => {
  assert.throws(() => sanitize({...fixtures[0], incognito: true}, domains, [], policy));
  assert.throws(() => sanitize(fixtures[0], domains, ['python.org'], policy));
  const now = Date.now();
  const rows = Array.from({length: 300}, () => ({at: new Date(now).toISOString()}));
  assert.equal(trimQueue(rows, 7).length, 200);
  assert.equal(trimQueue([{at: new Date(now - 8 * 86400000).toISOString()}], 7).length, 0);
});
