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

const bump = (value, center, width) => Math.exp(-(((value - center) / width) ** 2));
const step = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// Evenly spread sphere: directions, triangles and who touches whom.
function sphere(detail) {
  const g = (1 + Math.sqrt(5)) / 2, points = [], middle = new Map();
  const add = (x, y, z) => { const r = Math.hypot(x, y, z); points.push(x / r, y / r, z / r); return points.length / 3 - 1; };
  for (const [a, b] of [[-1, g], [1, g], [-1, -g], [1, -g]]) add(a, b, 0);
  for (const [a, b] of [[-1, g], [1, g], [-1, -g], [1, -g]]) add(0, a, b);
  for (const [a, b] of [[-1, g], [1, g], [-1, -g], [1, -g]]) add(b, 0, a);
  let faces = [0,11,5, 0,5,1, 0,1,7, 0,7,10, 0,10,11, 1,5,9, 5,11,4, 11,10,2, 10,7,6, 7,1,8, 3,9,4, 3,4,2, 3,2,6, 3,6,8, 3,8,9, 4,9,5, 2,4,11, 6,2,10, 8,6,7, 9,8,1];
  const half = (a, b) => {
    const key = Math.min(a, b) * 1048576 + Math.max(a, b);
    let m = middle.get(key);
    if (m === undefined) middle.set(key, m = add(points[a * 3] + points[b * 3], points[a * 3 + 1] + points[b * 3 + 1], points[a * 3 + 2] + points[b * 3 + 2]));
    return m;
  };
  for (let d = 0; d < detail; d++) {
    const finer = [];
    for (let i = 0; i < faces.length; i += 3) {
      const [a, b, c] = [faces[i], faces[i + 1], faces[i + 2]], ab = half(a, b), bc = half(b, c), ca = half(c, a);
      finer.push(a, ab, ca, b, bc, ab, c, ca, bc, ab, bc, ca);
    }
    faces = finer; middle.clear();
  }
  const count = points.length / 3, near = new Int32Array(count * 6).fill(-1), used = new Uint8Array(count);
  for (let i = 0; i < faces.length; i += 3) for (let k = 0; k < 3; k++) { const a = faces[i + k]; near[a * 6 + used[a]++] = faces[i + (k + 1) % 3]; }
  for (let a = 0; a < count; a++) for (let k = used[a]; k < 6; k++) near[a * 6 + k] = near[a * 6];   // the 12 five-sided corners
  return {points, faces, near, count};
}

// Unit direction (x outwards) to the smooth outline of one hemisphere, before folding.
function outline(x, y, z) {
  const wide = (.69 + .05 * bump(z, -.25, .5)) * (1 - .2 * Math.max(0, z) ** 2 - .12 * Math.max(0, -z) ** 2);
  const temporal = bump(z, .12, .48), low = .3 + .28 * temporal + .05 * bump(z, -.75, .25);
  const px = x > 0 ? .022 + wide * Math.pow(x, .88) : .022 + .016 * x;
  let py = y > 0 ? y * (.72 + .05 * bump(z, -.2, .5)) : y * (low - .17 * temporal * (1 - step(.05, .5, x)));
  const pz = z * 1.13 + .05 * temporal * step(.1, .6, -y) * step(.1, .5, x);
  return [px, py + .16, pz];
}

// Named sulci every brain has, as lines over the side view (z, y): [points, half width, depth].
const SULCI = [
  [[[.66, -.16], [.4, -.08], [.05, .05], [-.3, .2], [-.42, .32]], .026, .13],   // lateral (Sylvian)
  [[[.1, .14], [.12, .24], [.03, .34], [.04, .46], [-.07, .56], [-.06, .68], [-.15, .9]], .017, .06],                // central
  [[[.5, -.28], [.1, -.17], [-.3, -.04], [-.55, .05]], .016, .05],               // superior temporal
];
function toLine(line, z, y) {
  z += .035 * noise(z * 5, y * 5, 2); y += .035 * noise(z * 5, y * 5, 8);      // no sulcus runs straight
  let best = 9;
  for (let i = 1; i < line.length; i++) {
    const [[az, ay], [bz, by]] = [line[i - 1], line[i]], dz = bz - az, dy = by - ay;
    const t = Math.min(1, Math.max(0, ((z - az) * dz + (y - ay) * dy) / (dz * dz + dy * dy)));
    best = Math.min(best, Math.hypot(z - az - dz * t, y - ay - dy * t));
  }
  return best;
}

// Area-weighted normals, pointing where the triangles do.
function normals(places, faces) {
  const out = new Float32Array(places.length);
  for (let i = 0; i < faces.length; i += 3) {
    const a = faces[i] * 3, b = faces[i + 1] * 3, c = faces[i + 2] * 3;
    const ux = places[b] - places[a], uy = places[b + 1] - places[a + 1], uz = places[b + 2] - places[a + 2];
    const vx = places[c] - places[a], vy = places[c + 1] - places[a + 1], vz = places[c + 2] - places[a + 2];
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    for (const v of [a, b, c]) { out[v] += nx; out[v + 1] += ny; out[v + 2] += nz; }
  }
  for (let i = 0; i < out.length; i += 3) { const r = Math.hypot(out[i], out[i + 1], out[i + 2]) || 1; out[i] /= r; out[i + 1] /= r; out[i + 2] /= r; }
  return out;
}

// Folds grow like the real ones look: short-range growth against long-range braking
// settles into a labyrinth of ridges with an even width.
function grow(ball, places, side, detail) {
  const {near, count} = ball, next = random(side > 0 ? 71 : 1913);
  let u = Float32Array.from({length: count}, () => next() * 2 - 1), spare = new Float32Array(count);
  const fixed = new Float32Array(count);
  for (let i = 0; i < count; i++) if (places[i * 3] > .2)
    for (const [line, width, depth] of SULCI) fixed[i] = Math.max(fixed[i], bump(toLine(line, places[i * 3 + 2], places[i * 3 + 1]), 0, width) * Math.min(1, depth / .05));
  const soften = times => {
    for (let t = 0; t < times; t++) {
      for (let i = 0, k = 0; i < count; i++, k += 6)
        spare[i] = .4 * u[i] + .1 * (u[near[k]] + u[near[k + 1]] + u[near[k + 2]] + u[near[k + 3]] + u[near[k + 4]] + u[near[k + 5]]);
      [u, spare] = [spare, u];
    }
  };
  const short = 3, long = detail > 5 ? 17 : 4;
  for (let round = 0; round < 16; round++) {
    soften(short); const fine = u.slice(); soften(long);
    for (let i = 0; i < count; i++) u[i] = Math.tanh(7 * (fine[i] - u[i]) + .16) - 1.6 * fixed[i];
  }
  soften(1);
  return u;
}

const built = new Map();
function cortex(detail) {
  if (built.has(detail)) return built.get(detail);
  const ball = sphere(detail), sides = [1, -1].map(side => {
    const places = new Float32Array(ball.count * 3), open = new Float32Array(ball.count);
    for (let i = 0; i < ball.count; i++) places.set(outline(ball.points[i * 3], ball.points[i * 3 + 1], ball.points[i * 3 + 2]), i * 3);
    const out = normals(places, ball.faces), u = grow(ball, places, side, detail);
    for (let i = 0; i < ball.count; i++) {
      const k = i * 3, x = places[k], y = places[k + 1], z = places[k + 2];
      const inner = .25 + .75 * step(.02, .09, x), crown = step(-.95, .55, u[i]);
      let sink = .07 * (1 - crown) * inner;
      if (x > .2) for (const [line, width, depth] of SULCI) sink = Math.max(sink, depth * step(.2, .42, x) * bump(toLine(line, z, y), 0, width));
      sink -= .012 * noise(x * 4 + side * 9, y * 4, z * 4);
      places[k] = Math.max(.012, x - out[k] * sink); places[k + 1] = y - out[k + 1] * sink; places[k + 2] = z - out[k + 2] * sink;
      open[i] = Math.min(crown, 1 - Math.min(1, Math.max(0, sink - .05) * 7));
    }
    const faces = side > 0 ? ball.faces : ball.faces.map((_, i, f) => f[i - i % 3 + [0, 2, 1][i % 3]]);
    if (side < 0) for (let i = 0; i < places.length; i += 3) places[i] *= -1;
    return {places, faces, out: normals(places, faces), open, kind: 0};
  });
  built.set(detail, sides);
  return sides;
}

// Grid surface with triangles facing away from `center`.
function grid(columns, rows, kind, center, surface) {
  const places = [], open = [], faces = [];
  for (let j = 0; j <= rows; j++) for (let i = 0; i <= columns; i++) { const [p, o] = surface(i / columns * 2 * Math.PI, j / rows); places.push(...p); open.push(o); }
  for (let j = 0; j < rows; j++) for (let i = 0; i < columns; i++) { const q = j * (columns + 1) + i, r = q + columns + 1; faces.push(q, q + 1, r, q + 1, r + 1, r); }
  let out = normals(places, faces), sum = 0;
  for (let i = 0; i < places.length; i += 3) sum += out[i] * (places[i] - center[0]) + out[i + 2] * (places[i + 2] - center[2]);
  if (sum < 0) { for (let i = 0; i < faces.length; i += 3) [faces[i + 1], faces[i + 2]] = [faces[i + 2], faces[i + 1]]; out = normals(places, faces); }
  return {places, faces, out, open, kind};
}
function cerebellum(detail) {
  const fine = detail > 5;
  return grid(fine ? 150 : 24, fine ? 230 : 20, 1, [0, 0, -.66], (a, v) => {
    const b = v * Math.PI, s = Math.sin(b), c = Math.cos(a), d = Math.sin(a);
    const leaf = Math.abs(Math.sin(b * 15 + .9 * Math.cos(a * 2) + .5 * noise(c * 2, v * 5, d * 2)));
    const r = 1 - .05 * (1 - leaf) ** 2 - .16 * bump(c, 0, .2) * Math.max(0, -d) * s;
    return [[.47 * s * c * r, -.3 + .2 * Math.cos(b) * r, -.66 + .3 * s * d * r], .25 + .75 * Math.sqrt(leaf)];
  });
}
function stem(detail) {
  const fine = detail > 5;
  return grid(fine ? 56 : 14, fine ? 70 : 12, 2, [0, 0, -.3], (a, v) => {
    const r = .135 - .06 * v + .06 * bump(v, .28, .13), pons = bump(v, .28, .13);
    const line = 1 - .07 * bump(Math.cos(a), 0, .16);
    return [[r * 1.15 * Math.cos(a) * line, -.08 - .98 * v, -.2 - .2 * v * v + r * Math.sin(a) * line + .03 * pons], 1 - .55 * pons * Math.abs(Math.sin(v * 130)) ** 6];
  });
}

const FINE = 6;
// Surface: position(3) normal(3) openness(1, 0 = bottom of a fold) kind(1). 0 cortex, 1 cerebellum, 2 stem.
export function shell(detail = FINE) {
  const parts = [...cortex(detail), cerebellum(detail), stem(detail)];
  const vertices = new Float32Array(parts.reduce((n, p) => n + p.places.length / 3 * 8, 0)), indices = new Uint32Array(parts.reduce((n, p) => n + p.faces.length, 0));
  let v = 0, f = 0;
  for (const {places, faces, out, open, kind} of parts) {
    const start = v / 8;
    for (const i of faces) indices[f++] = start + i;
    for (let i = 0; i < places.length; i += 3) {
      for (let k = 0; k < 3; k++) { vertices[v + k] = places[i + k]; vertices[v + 3 + k] = out[i + k]; }
      vertices[v + 6] = open[i / 3]; vertices[v + 7] = kind; v += 8;
    }
  }
  return {vertices, indices};
}

// `count` cell bodies: most in the folded ribbon of grey matter, some in the cerebellum and
// the deep nuclei. Sorted from front to back, so the model's layers become consecutive slices.
export function unitPositions(count, detail = FINE) {
  const next = random(20261231), points = new Float32Array(count * 3), depth = new Float32Array(count), order = new Uint32Array(count);
  const spread = part => {
    const {places, faces} = part, sums = new Float64Array(faces.length / 3); let sum = 0;
    for (let i = 0; i < faces.length; i += 3) {
      const [a, b, c] = [faces[i] * 3, faces[i + 1] * 3, faces[i + 2] * 3], u = [0, 1, 2].map(k => places[b + k] - places[a + k]), w = [0, 1, 2].map(k => places[c + k] - places[a + k]);
      sums[i / 3] = sum += Math.hypot(u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]);
    }
    return (thick, at) => {
      const goal = next() * sum; let low = 0, high = sums.length - 1;
      while (low < high) { const m = low + high >> 1; sums[m] < goal ? low = m + 1 : high = m; }
      let s = next(), t = next(); if (s + t > 1) { s = 1 - s; t = 1 - t; }
      const [a, b, c] = [0, 1, 2].map(k => faces[low * 3 + k] * 3), inwards = .006 + thick * next() ** 1.4;
      for (let k = 0; k < 3; k++) points[at + k] = (places[a + k] * (1 - s - t) + places[b + k] * s + places[c + k] * t) - (part.out[a + k] * (1 - s - t) + part.out[b + k] * s + part.out[c + k] * t) * inwards;
    };
  };
  const [right, left] = cortex(detail).map(spread), back = spread(cerebellum(detail));
  for (let i = 0; i < count; i++) {
    const where = next(), at = i * 3;
    if (where < .84) (next() < .5 ? right : left)(.075, at);
    else if (where < .94) back(.1, at);
    else {
      let x, y, z; do { x = next() * 2 - 1; y = next() * 2 - 1; z = next() * 2 - 1; } while (x * x + y * y + z * z > 1);
      points.set([(next() < .5 ? -1 : 1) * (.17 + .1 * x), .06 + .11 * y, .02 + .26 * z], at);
    }
    depth[i] = points[at + 2]; order[i] = i;
  }
  order.sort((a, b) => depth[b] - depth[a]);
  const sorted = new Float32Array(count * 3);
  for (let to = 0; to < count; to++) for (let k = 0; k < 3; k++) sorted[to * 3 + k] = points[order[to] * 3 + k];
  return sorted;
}

const bend = (a, b, c, d, t) => { const s = 1 - t; return s * s * s * a + 3 * s * s * t * b + 3 * s * t * t * c + t * t * t * d; };
// White matter: line segments fanning from the core to the folds, and bridges between both halves.
export function tracts(amount = 1500, detail = FINE, pieces = 14) {
  const next = random(404), [right, left] = cortex(detail), out = [];
  const curve = (a, b, c, d) => { for (let i = 0; i < pieces; i++) for (const t of [i / pieces, (i + 1) / pieces]) for (let k = 0; k < 3; k++) out.push(bend(a[k], b[k], c[k], d[k], t)); };
  const end = part => { const i = Math.floor(next() * part.places.length / 3) * 3; return [0, 1, 2].map(k => part.places[i + k] - part.out[i + k] * .06); };
  for (let i = 0; i < amount; i++) {
    const side = i % 2 ? 1 : -1, tip = end(side > 0 ? right : left);
    if (i % 5 < 3) curve([side * .07, -.3, -.2], [side * .16, .02, tip[2] * .1], [tip[0] * .55, .1 + tip[1] * .45, tip[2] * .6], tip);
    else { const z = tip[2] * .5, other = [-tip[0], tip[1], tip[2]]; if (tip[1] > .1) curve(tip, [tip[0] * .5, .2, z], [other[0] * .5, .2, z], other); }
  }
  return Float32Array.from(out);
}

// One nerve cell as line segments: position(3) and distance from the body 0..1.
export function cell(seed) {
  const next = random(seed), out = [];
  const branch = (from, way, length, reach, forks) => {
    const to = from.map((v, k) => v + way[k] * length);
    out.push(...from, reach, ...to, Math.min(1, reach + length));
    if (!forks) return;
    for (let i = 0; i < 2; i++) { const turn = way.map(v => v + (next() - .5) * 1.5), r = Math.hypot(...turn) || 1; branch(to, turn.map(v => v / r), length * (.6 + .3 * next()), Math.min(1, reach + length), forks - 1); }
  };
  for (let i = 0; i < 5; i++) { const y = 1 - 2 * (i + .5) / 5, a = i * 2.4 + next(), s = Math.sqrt(1 - y * y); branch([0, 0, 0], [s * Math.cos(a), y, s * Math.sin(a)], .34 + .14 * next(), 0, 2); }
  return Float32Array.from(out);
}
