// Brain-like shape. The shape is a drawing; which points light up is not.
// Axes: x left/right, y up, z towards the front. Everything is deterministic.
export function random(seed) {
  return () => {
    seed = seed + 0x6d2b79f5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

const hash = (x, y, z) => {
  let h = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(z, 2147483647) | 0;
  h = Math.imul(h ^ h >>> 13, 1274126177);
  return ((h ^ h >>> 16) >>> 0) / 2147483648 - 1;
};
const ease = t => t * t * t * (t * (t * 6 - 15) + 10);
const mix = (a, b, t) => a + (b - a) * t;
export function noise(x, y, z) {
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z);
  const u = ease(x - i), v = ease(y - j), w = ease(z - k);
  const edge = (b, c) => mix(hash(i, j + b, k + c), hash(i + 1, j + b, k + c), u);
  return mix(mix(edge(0, 0), edge(1, 0), v), mix(edge(0, 1), edge(1, 1), v), w);
}

// Winding field whose zero lines are the sulci.
export function fold(x, y, z) {
  const wx = x + .3 * noise(x * 2.1 + 7, y * 2.1, z * 2.1), wy = y + .3 * noise(x * 2.1, y * 2.1 + 19, z * 2.1),
        wz = z + .3 * noise(x * 2.1, y * 2.1, z * 2.1 + 31);
  return noise(wx * 6.2, wy * 6.2, wz * 6.2) + .3 * noise(wx * 11 + 3, wy * 11, wz * 11);
}

const bump = (value, center, width) => Math.exp(-(((value - center) / width) ** 2));

// Maps a point of the unit half ball (px >= 0) to one hemisphere.
export function hemisphere(px, py, pz, side) {
  const front = 1 - .17 * Math.max(0, pz) ** 2 - .06 * Math.max(0, -pz) ** 2;
  let x = .035 + .76 * Math.max(0, px) * front;
  let y = py * (py > 0 ? .8 : .5), z = pz * 1.1;
  y -= .2 * bump(pz, .22, .42) * Math.max(0, -py) * Math.min(1, px * 1.6);   // temporal lobe
  y += .05 * bump(pz, -.25, .5) * Math.max(0, py);
  x += .05 * bump(pz, -.05, .4) * bump(py, -.35, .4) * px;
  return [side * x, y + .22, z];
}

// `count` points filling the volume, sorted from front to back, so consecutive
// blocks of equal size (the model's layers) become consecutive slices.
export function unitPositions(count) {
  const next = random(20261231), points = new Float32Array(count * 3), order = new Uint32Array(count);
  for (let i = 0; i < count; i++) {
    let x, y, z, r;
    do { x = next(); y = 2 * next() - 1; z = 2 * next() - 1; r = x * x + y * y + z * z; } while (r > 1);
    points.set(hemisphere(x * .93, y * .93, z * .93, next() < .5 ? -1 : 1), i * 3);
    order[i] = i;
  }
  order.sort((a, b) => points[b * 3 + 2] - points[a * 3 + 2]);
  const sorted = new Float32Array(count * 3);
  order.forEach((from, to) => sorted.set(points.subarray(from * 3, from * 3 + 3), to * 3));
  return sorted;
}

// Surface: position(3) normal(3) field(1) kind(1). kind 0 cortex, 1 cerebellum, 2 stem.
export function shell(across = 230, down = 200) {
  const vertices = [], indices = [];
  const patch = (columns, rows, kind, surface) => {
    const start = vertices.length / 8, grid = [];
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= columns; i++) grid.push(surface(i / columns, j / rows));
    const at = (i, j) => grid[Math.min(rows, Math.max(0, j)) * (columns + 1) + Math.min(columns, Math.max(0, i))].p;
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= columns; i++) {
      const a = at(i - 1, j), b = at(i + 1, j), c = at(i, j - 1), d = at(i, j + 1);
      const u = b.map((v, k) => v - a[k]), v = d.map((w, k) => w - c[k]);
      const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
      const size = Math.hypot(...n) || 1, {p, f} = grid[j * (columns + 1) + i];
      vertices.push(...p, n[0] / size, n[1] / size, n[2] / size, f, kind);
      if (i < columns && j < rows) {
        const q = start + j * (columns + 1) + i;
        indices.push(q, q + 1, q + columns + 1, q + 1, q + columns + 2, q + columns + 1);
      }
    }
  };
  for (const side of [-1, 1]) patch(across, down, 0, (u, v) => {
    const a = (u - .5) * Math.PI, b = v * Math.PI, s = Math.sin(b);
    const p = [Math.cos(a) * s, Math.cos(b), Math.sin(a) * s];
    const f = fold(p[0] * side + 5, p[1], p[2]);
    const r = 1 - .04 * Math.exp(-((f / .16) ** 2));      // sulci sink inwards
    return {p: hemisphere(p[0] * r, p[1] * r, p[2] * r, side), f};
  });
  for (const side of [-1, 1]) patch(60, 44, 1, (u, v) => {
    const a = u * 2 * Math.PI, b = v * Math.PI, s = Math.sin(b);
    const y = Math.cos(b), f = Math.sin(y * 15 + 1.2 * Math.sin(a));
    return {p: [side * .25 + .33 * s * Math.cos(a), -.42 + .21 * y, -.62 + .3 * s * Math.sin(a)], f};
  });
  patch(40, 40, 2, (u, v) => {
    const a = u * 2 * Math.PI, r = .15 - .075 * v + .035 * bump(v, .2, .14);
    return {p: [r * Math.cos(a), -.16 - 1.02 * v, -.2 - .2 * v + r * Math.sin(a)], f: Math.sin(a * 6 + v * 2)};
  });
  return {vertices: Float32Array.from(vertices), indices: Uint32Array.from(indices)};
}
