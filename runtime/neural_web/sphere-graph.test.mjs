import assert from 'node:assert/strict';
import test from 'node:test';
import { createSphereGraph } from './sphere-graph.mjs';

for (const [count, constrained] of [[150, true], [280, false]]) {
  test(`${count} nodes form a bounded, connected volume with interior chords`, () => {
    const graph = createSphereGraph(count, constrained);
    assert.equal(graph.positions.length, count);
    const radii = graph.positions.map(point => Math.hypot(...point));
    assert.ok(radii.every(radius => Number.isFinite(radius) && radius <= 1.7));
    assert.ok(radii.filter(radius => radius < 1.2).length >= count * .2,
      'The sphere must contain nodes inside its volume, not only on a shell');
    assert.ok(graph.edges.length >= count * 7 && graph.edges.length <= count * 15,
      'Dense connections must stay within the client rendering budget');
    const unique = new Set();
    let chords = 0;
    for (const [a, b] of graph.edges) {
      assert.ok(a !== b && a >= 0 && b >= 0 && a < count && b < count);
      unique.add([a,b].sort((x,y) => x-y).join(':'));
      const distance = Math.hypot(...graph.positions[a].map((v, axis) => v-graph.positions[b][axis]));
      if (distance > 1.5) chords++;
    }
    assert.equal(unique.size, graph.edges.length);
    assert.ok(chords > graph.edges.length * .25, 'Long interior connections must remain visible');
    const visited = new Set([0]), pending = [0];
    while (pending.length) for (const next of graph.adjacency[pending.pop()]) {
      if (!visited.has(next)) {visited.add(next);pending.push(next);}
    }
    assert.equal(visited.size, count, 'Every rendered node must belong to the network');
  });
}

test('geometry is stable across reloads and rejects excessive node budgets', () => {
  assert.deepEqual(createSphereGraph(150,true), createSphereGraph(150,true));
  for (const count of [0, 12, 401, NaN, 150.5]) assert.throws(() => createSphereGraph(count), RangeError);
});
