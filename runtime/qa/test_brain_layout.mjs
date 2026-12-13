import assert from 'node:assert/strict';
import {test} from 'node:test';
import {hash, position, nearest} from '../hindsight_memory/brain_web/brain-layout.mjs';

test('layout is deterministic, bounded and scales with the browser', () => {
  for (let n = 0; n < 500; n++) {
    const id = 'memory-' + n;
    assert.equal(hash(id), hash(id));
    const a = position(id, 1000, 600), b = position(id, 500, 300);
    assert.deepEqual(a, position(id, 1000, 600));
    assert.equal(a.x, b.x * 2); assert.equal(a.y, b.y * 2);
    assert.ok(a.x > 100 && a.x < 900 && a.y > 90 && a.y < 450);
  }
});

test('touch and mouse hit tests select only existing nearby nodes', () => {
  const points = [{id:'first',x:20,y:30},{id:'second',x:80,y:90}];
  assert.equal(nearest(points, 21, 31).id, 'first');
  assert.equal(nearest(points, 96, 90, 18).id, 'second');
  assert.equal(nearest(points, 96, 90), null);
  assert.equal(nearest([], 20, 30), null);
});
