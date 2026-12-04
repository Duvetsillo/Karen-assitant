// Reproducible visual geometry. Coordinates never represent model internals.
export function createSphereGraph(count, constrained = false, seed = 0x4b415245) {
  if (!Number.isInteger(count) || count < 30 || count > 400) throw new RangeError('Invalid node budget');
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  const positions = [], edges = [], adjacency = Array.from({length: count}, () => []);
  for (let i = 0; i < count; i++) {
    const y = random() * 2 - 1, angle = random() * Math.PI * 2;
    const radius = i < Math.floor(count * .28)
      ? 1.5 * Math.cbrt(random()) * .78
      : 1.5 * (.88 + random() * .23);
    const ring = Math.sqrt(1 - y * y) * radius;
    positions.push([Math.cos(angle) * ring, y * radius, Math.sin(angle) * ring]);
  }
  const keys = new Set();
  function connect(a, b) {
    if (a === b) return;
    const key = Math.min(a, b) * count + Math.max(a, b);
    if (keys.has(key)) return;
    keys.add(key);edges.push([a, b]);adjacency[a].push(b);adjacency[b].push(a);
  }
  for (let i = 0; i < count; i++) {
    // The ring keeps every node reachable. Local edges and long chords fill
    // the volume, instead of triangulating a hollow, perfectly regular shell.
    connect(i, (i + 1) % count);
    const nearest = positions.map((point, j) => ({j, distance: point.reduce(
      (sum, value, axis) => sum + (value - positions[i][axis]) ** 2, 0)}))
      .filter(point => point.j !== i).sort((a, b) => a.distance - b.distance);
    for (const point of nearest.slice(0, 4)) connect(i, point.j);
    for (let j = 0; j < (constrained ? 5 : 9); j++) connect(i, Math.floor(random() * count));
  }
  return {positions, edges, adjacency};
}
