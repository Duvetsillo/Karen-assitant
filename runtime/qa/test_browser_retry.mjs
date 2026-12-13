import {test} from 'node:test';
import assert from 'node:assert/strict';
import {failureState} from '../browser_companion/extension/retry.mjs';

test('outages use bounded backoff and never remove source records', () => {
  assert.equal(failureState(503,0,1000).nextAt,16000);
  assert.equal(failureState(429,1,1000).nextAt,31000);
  assert.equal(failureState(0,100,1000).nextAt,901000);
  assert.equal(failureState(503).authorization,false);
  assert.equal(Object.hasOwn(failureState(503),'queue'),false);
});
test('authorization and invalid batches require explicit recovery', () => {
  assert.equal(failureState(403).authorization,true);
  assert.equal(failureState(400).review,true);
  assert.equal(failureState(413).review,true);
  assert.equal(failureState(503).review,false);
});
