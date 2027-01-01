import assert from 'node:assert/strict';
import test from 'node:test';
import {decodeFrame} from '../neural_chat/web/frames.js';
import {inline, parse} from '../neural_chat/web/markdown.js';
import {cell, shell, tracts, unitPositions} from '../neural_chat/web/shape.js';

test('decodes the frame packed by Python', () => {
  const frame = decodeFrame('/wIBALwC/4AAAA==', 2, 1000);
  assert.deepEqual([...frame.units], [1, 700]);
  assert.deepEqual([...frame.levels], [1, 0]);
  assert.ok(Math.abs(frame.strengths[1] - .5) < .01);
  assert.throws(() => decodeFrame('/wIBALwC/4AAAA==', 2, 500));
  assert.throws(() => decodeFrame('/wIBALwC/4AAAA==', 1, 1000));
});
test('one stable place per unit, ordered from front to back', () => {
  const a = unitPositions(4000, 3);
  assert.deepEqual(a, unitPositions(4000, 3));
  assert.equal(a.length, 12000);
  assert.ok(a.every(Number.isFinite));
  for (let i = 1; i < 4000; i++) assert.ok(a[i * 3 + 2] <= a[i * 3 - 1]);
});
test('surface is finite and its indices are valid', () => {
  const {vertices, indices} = shell(3);
  assert.ok(vertices.every(Number.isFinite));
  assert.ok(indices.every(i => i < vertices.length / 8));
  assert.ok(tracts(40, 3).every(Number.isFinite));
  assert.equal(cell(8).length % 8, 0);
});
test('surface faces outwards, so the near side hides the far one', () => {
  const {vertices, indices} = shell(3); let volume = 0;
  for (let i = 0; i < indices.length; i += 3) {
    const [a, b, c] = [0, 1, 2].map(k => vertices.subarray(indices[i + k] * 8, indices[i + k] * 8 + 3));
    volume += a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0]);
  }
  assert.ok(volume > 0);
});
test('markdown keeps structure and never yields unsafe links', () => {
  const kinds = parse('# T\n\nuno\ndos\n\n1. a\n2. b\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n```js\nx < 1\n```\n> c').map(b => b.type);
  assert.deepEqual(kinds, ['heading', 'text', 'list', 'table', 'code', 'quote']);
  assert.equal(parse('```\nsin cerrar')[0].text, 'sin cerrar');
  assert.equal(inline('[x](javascript:alert(1))')[0].tag, undefined);
  assert.deepEqual(inline('a **b** `c`').map(p => p.tag), [undefined, 'strong', undefined, 'code']);
});
