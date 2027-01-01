// WebGL2 view: a folded brain with one cell body per real unit.
// Every light starts at a unit of a received frame. Nothing glows without one.
import {cell, random, shell, tracts, unitPositions} from './shape.js';

const SWEEP = .2;                 // seconds a token's layers take to light, in the order the model computes them
const GLOW = .16;                 // seconds the tissue keeps the light
const LINKS = 4096, CELLS = 2200, RESTING = 1400, PER_LAYER = 2;
const BOX = [1.7, 1.9, 2.5], LOW = [-.85, -1.1, -1.25], SIDE = [34, 38, 50];      // light volume
// Colour of the light: what the model is doing.
const MOODS = {reading: [.2, .85, .72], thinking: [.68, .45, 1], writing: [.3, .52, 1], calling: [1, .5, .42], tools: [1, .5, .42], checking: [1, .5, .42]};

const COMMON = `#version 300 es
precision highp float; precision highp sampler3D;
uniform vec2 spin; uniform float aspect, zoom; uniform vec3 mood; uniform sampler3D light;
mat3 view() { float c = cos(spin.x), s = sin(spin.x), d = cos(spin.y), e = sin(spin.y);
  return mat3(c, e * s, -d * s, 0., d, e, s, -e * c, d * c); }
vec4 project(vec3 v) { float w = zoom - v.z; return vec4(v.x * 2.2 / aspect, v.y * 2.2, (w * 12.04 - .96) / 11.96, w); }
vec3 place(vec3 p) { return view() * (p + vec3(0., .03, .05)); }
float near(float w) { return 1. - smoothstep(zoom - 1.05, zoom + 1.05, w); }
float glow(vec3 p) { return texture(light, (p - vec3(${LOW})) / vec3(${BOX.map(v => v.toFixed(2))})).r; }
`;
const TISSUE = [COMMON + `
layout(location=0) in vec3 position; layout(location=1) in vec3 normal; layout(location=2) in vec2 field;
out vec3 spot, at, side; out float open; flat out float kind;
void main() { spot = position; at = place(position); side = view() * normal; open = field.x; kind = field.y; gl_Position = project(at); }`, COMMON + `
in vec3 spot, at, side; in float open; flat in float kind; uniform float inside; out vec4 color;
void main() {
  vec3 n = normalize(side) * (inside > .5 ? -1. : 1.), eye = normalize(vec3(0., 0., zoom) - at);
  float w = zoom - at.z, face = max(0., dot(n, eye)), rim = pow(1. - face, 3.), n0 = near(w);
  // A thin line of light along both banks of every fold, and a faint one on its floor.
  float thin = fwidth(open) + 1e-4;
  float line = (1. - smoothstep(.7 * thin, 2. * thin, abs(open - .55))) * (1. - smoothstep(.15, .5, thin));
  float floor_ = 1. - smoothstep(.0, .5, open), relief = pow(.5 + .5 * dot(n, normalize(vec3(-.45, .8, .55))), 3.);
  float shine = line * (kind > 1.5 ? .2 : .62) + rim * .42 + relief * open * .13 + floor_ * .035;
  float seen = inside > .5 ? .2 : mix(.2, 1., n0 * n0);
  float cut = smoothstep(-1.04, -.72, spot.y) * smoothstep(.5, 1.3, w);
  vec3 lit = mix(vec3(.08, .5, .6), vec3(.26, .9, .86), n0) * shine * seen;
  // Light of the cells under this exact patch.
  float under = glow(spot - normalize(side * view()) * .05);
  lit += mix(mood, vec3(1.), .35 * under * line) * under * (.16 + .5 * open * relief + .6 * line + .3 * rim) * (inside > .5 ? .3 : .35 + .65 * n0);
  color = vec4(lit * cut, inside > .5 ? 0. : .5 * cut);      // the near side dims the far one: that is the depth
}`];
const POINTS = [COMMON + `
layout(location=0) in vec3 position; layout(location=1) in float level; layout(location=2) in float fresh;
uniform float scale, idle, size; out vec4 tint; out float lit;
void main() {
  vec3 v = place(position); gl_Position = project(v); float w = gl_Position.w, n = near(w);
  lit = level;
  gl_PointSize = clamp(scale / w * (level > 0. ? size * (.45 + .8 * level) : idle), 1., 90.);
  tint = level > 0. ? vec4(mix(mood, vec3(1., .96, .9), fresh), (.35 + .9 * n) * (.2 + 1.1 * level)) : vec4(.34, .68, .74, .015 + .1 * n * n);
}`, `#version 300 es
precision highp float; in vec4 tint; in float lit; out vec4 color;
void main() {
  float r = 2. * length(gl_PointCoord - .5); if (r > 1.) discard;
  // Lit: bright body with a halo. At rest: a small shaded sphere.
  float a = lit > 0. ? exp(-r * r * 30.) + .3 * exp(-r * r * 4.) * (1. - r) : (1. - r * r) * (.6 + .8 * max(0., .5 - gl_PointCoord.y));
  color = vec4(tint.rgb * tint.a * a, 0.);
}`];
const TREES = [COMMON + `
layout(location=0) in vec4 branch; layout(location=1) in vec3 position; layout(location=2) in vec2 state;
uniform float size; out vec3 tint;
void main() {
  float a = fract(position.x * 91.7 + position.y * 47.3) * 6.283, b = fract(position.z * 73.1) * 6.283;
  vec3 out_ = normalize(position * vec3(1.4, 1.2, .8) - vec3(0., .1, 0.)), p = branch.xyz; p.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * p.xz; p.yz = mat2(cos(b), sin(b), -sin(b), cos(b)) * p.yz;
  p -= out_ * max(0., dot(p, out_)) * .9;      // branches stay under the surface
  gl_Position = project(place(position + p * size)); float n = near(gl_Position.w), tip = 1. - branch.w;
  float level = max(0., state.x - .12);
  tint = state.x > 0. ? mix(mood, vec3(1., .95, .9), state.y * .8) * level * (.12 + .75 * tip * tip) * (.3 + .7 * n) : vec3(.2, .55, .58) * (.02 + .1 * tip) * n * n;
}`, `#version 300 es
precision highp float; in vec3 tint; out vec4 color; void main() { color = vec4(tint, 0.); }`];
const TRACTS = [COMMON + `
layout(location=0) in vec3 position; out vec3 tint;
void main() { gl_Position = project(place(position)); float n = near(gl_Position.w);
  // Fades where many lines meet: a crowd of drawn lines must not look like activity.
  float apart = smoothstep(.12, .75, length(position - vec3(0., -.1, -.1)));
  tint = (vec3(.14, .5, .54) * (.01 + .05 * n) + mood * glow(position) * .05) * apart * apart; }`, TREES[1]];
const SIGNALS = [COMMON + `
layout(location=0) in float along; layout(location=1) in vec3 from; layout(location=2) in vec3 to; layout(location=3) in vec2 born;
uniform float now, still; out vec3 tint;
void main() {
  vec3 a = vec3(from.x * .45, .05 + from.y * .4, from.z * .9), b = vec3(to.x * .45, .05 + to.y * .4, to.z * .9); float s = 1. - along;
  vec3 p = s * s * s * from + 3. * s * s * along * a + 3. * s * along * along * b + along * along * along * to;
  gl_Position = project(place(p)); float age = (now - born.x) / .34, d = along - age * 1.25;
  float head = exp(-d * d * (d > 0. ? 900. : 45.)) * step(0., age) * (1. - smoothstep(.85, 1.1, age));
  float power = still > .5 ? .22 : head;
  if (power < .004) gl_Position = vec4(2., 2., 2., 1.);
  tint = mix(mood, vec3(1.), .55 * head) * power * (.3 + .7 * born.y) * (.25 + .75 * smoothstep(.1, .6, length(p - vec3(0., .05, 0.)))) * (.35 + .65 * near(gl_Position.w));
}`, TREES[1]];
const QUAD = `#version 300 es
out vec2 uv; void main() { uv = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.; gl_Position = vec4(uv * 2. - 1., 0., 1.); }`;
const BLUR = [QUAD, `#version 300 es
precision highp float; in vec2 uv; uniform sampler2D image; uniform vec2 way; uniform float floor_; out vec4 color;
void main() { vec3 sum = vec3(0.); float total = 0.;
  for (int i = -4; i <= 4; i++) { float k = exp(-float(i * i) / 7.); sum += k * max(vec3(0.), texture(image, uv + way * float(i)).rgb - floor_); total += k; }
  color = vec4(sum / total, 1.); }`];
const FINISH = [QUAD, `#version 300 es
precision highp float; in vec2 uv; uniform sampler2D image, close, wide; out vec4 color;
void main() { vec3 c = texture(image, uv).rgb + texture(close, uv).rgb * .55 + texture(wide, uv).rgb * .8;
  float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5;
  color = vec4(c + grain / 255., 1.); }`];

export class Brain {
  constructor(canvas) {
    this.canvas = canvas;
    this.spin = [.95, .2]; this.zoom = 2.75; this.turning = true; this.calm = false;
    this.held = false; this.queue = []; this.mood = [...MOODS.writing]; this.goal = MOODS.writing;
    this.volume = new Float32Array(SIDE[0] * SIDE[1] * SIDE[2]); this.soft = new Float32Array(this.volume.length); this.volumeBytes = new Uint8Array(this.volume.length);
    this.start();
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); this.gl = null; });
    canvas.addEventListener('webglcontextrestored', () => { this.frame = this.points = null; this.start(); if (this.layers) { const {layers, perLayer} = this; this.layers = 0; this.shape(layers, perLayer); } });
    new ResizeObserver(() => { this.dirty = true; }).observe(canvas);
    this.controls();
    const loop = now => { requestAnimationFrame(loop); if (!document.hidden && canvas.clientWidth) this.draw(now); };
    requestAnimationFrame(loop);
  }

  start() {
    const gl = this.gl = this.canvas.getContext('webgl2', {alpha: false, antialias: false, depth: false});
    if (!gl) throw new Error('WebGL2 no disponible');
    const program = sources => {
      const p = gl.createProgram();
      sources.forEach((source, i) => {
        const s = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER);
        gl.shaderSource(s, source); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
        gl.attachShader(p, s);
      });
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
      const places = {};
      return {use: () => gl.useProgram(p), at: name => places[name] ??= gl.getUniformLocation(p, name)};
    };
    this.programs = Object.fromEntries(Object.entries({tissue: TISSUE, points: POINTS, trees: TREES, tracts: TRACTS, signals: SIGNALS, blur: BLUR, finish: FINISH}).map(([name, s]) => [name, program(s)]));
    const buffer = (data, use = gl.STATIC_DRAW) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, use); return b; };
    const field = (i, n, stride = 0, offset = 0, each = 0) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, stride, offset); gl.vertexAttribDivisor(i, each); };
    const array = make => { const a = gl.createVertexArray(); gl.bindVertexArray(a); make(); gl.bindVertexArray(null); return a; };
    const mesh = this.mesh ??= shell(), fibres = this.fibres ??= tracts(), tree = this.tree ??= cell(8);
    this.surface = array(() => {
      buffer(mesh.vertices); field(0, 3, 32); field(1, 3, 32, 12); field(2, 2, 32, 24);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.indices, gl.STATIC_DRAW);
    });
    this.white = array(() => { buffer(fibres); field(0, 3); });
    this.cells = new Float32Array((CELLS + RESTING) * 5); this.cellCount = 0;
    this.trees = array(() => { buffer(tree); field(0, 4); this.cellBuffer = buffer(this.cells, gl.DYNAMIC_DRAW); field(1, 3, 20, 0, 1); field(2, 2, 20, 12, 1); });
    this.links = new Float32Array(LINKS * 8).fill(-99); this.linkAt = 0;
    this.signals = array(() => {
      buffer(Float32Array.from({length: 44}, (_, i) => (i + 1 >> 1) / 22)); field(0, 1);
      this.linkBuffer = buffer(this.links, gl.DYNAMIC_DRAW); field(1, 3, 32, 0, 1); field(2, 3, 32, 12, 1); field(3, 2, 32, 24, 1);
    });
    this.empty = gl.createVertexArray();
    this.lightTexture = gl.createTexture(); gl.bindTexture(gl.TEXTURE_3D, this.lightTexture);
    for (const name of ['MIN_FILTER', 'MAG_FILTER']) gl.texParameteri(gl.TEXTURE_3D, gl['TEXTURE_' + name], gl.LINEAR);
    for (const name of ['S', 'T', 'R']) gl.texParameteri(gl.TEXTURE_3D, gl['TEXTURE_WRAP_' + name], gl.CLAMP_TO_EDGE);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texImage3D(gl.TEXTURE_3D, 0, gl.R8, ...SIDE, 0, gl.RED, gl.UNSIGNED_BYTE, this.volumeBytes);
    this.dirty = true;
  }

  // One cell body per unit of the loaded model.
  shape(layers, perLayer) {
    this.clear();
    if (this.layers === layers && this.perLayer === perLayer && this.points) return;
    const gl = this.gl, count = layers * perLayer;
    Object.assign(this, {layers, perLayer, count, level: new Float32Array(count), fresh: new Float32Array(count), bytes: new Uint8Array(count * 2), active: new Uint32Array(count), activeCount: 0, listed: new Uint8Array(count)});
    this.places = unitPositions(count); this.voxel = new Uint32Array(count);
    for (let u = 0; u < count; u++) { const [x, y, z] = SIDE.map((n, k) => Math.max(1, Math.min(n - 2, Math.floor((this.places[u * 3 + k] - LOW[k]) / BOX[k] * n)))); this.voxel[u] = x + SIDE[0] * (y + SIDE[1] * z); }
    const next = random(5); this.resting = Uint32Array.from({length: Math.min(RESTING, count)}, () => Math.floor(next() * count));
    if (!gl) return;
    if (this.points) { gl.deleteBuffer(this.spots); gl.deleteBuffer(this.lights); gl.deleteVertexArray(this.points); }
    this.points = gl.createVertexArray(); gl.bindVertexArray(this.points);
    this.spots = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.spots); gl.bufferData(gl.ARRAY_BUFFER, this.places, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    this.lights = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.lights); gl.bufferData(gl.ARRAY_BUFFER, this.bytes, gl.DYNAMIC_DRAW);
    for (const i of [1, 2]) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 1, gl.UNSIGNED_BYTE, true, 2, i - 1); }
    gl.bindVertexArray(null);
    this.dirty = this.changed = true;
  }

  feel(phase) { if (MOODS[phase]) { this.goal = MOODS[phase]; this.dirty = true; } }

  clear() {
    this.queue.length = 0; this.held = false; this.volume.fill(0); this.links?.fill(-99); this.linksChanged = true;
    if (this.level) { this.level.fill(0); this.fresh.fill(0); this.bytes.fill(0); this.listed.fill(0); this.activeCount = 0; }
    this.changed = true;
  }

  // Receives the units one token lit. They light layer by layer, in the order they were computed.
  fire({units, strengths}, hold = false) {
    if (!this.level || !hold && (document.hidden || performance.now() / 1000 - (this.seen ?? 0) > 1)) return;      // nobody is looking
    if (hold) this.clear();
    this.held = hold;
    const now = performance.now() / 1000, slow = hold || this.calm ? 0 : SWEEP / this.layers;
    // Same brightness per token whether they come fast or slow.
    if (!hold) { this.pace = .8 * (this.pace ?? .05) + .2 * Math.min(.4, now - (this.last ?? now)); this.last = now; this.exposure = 2.6 * (1 - Math.exp(-this.pace / GLOW)); }
    let from = 0, before = null;
    for (let layer = 0; layer < this.layers; layer++) {
      let to = from; while (to < units.length && units[to] < (layer + 1) * this.perLayer) to++;
      const strongest = this.strongest(units, strengths, from, to);
      this.queue.push({at: now + layer * slow, units: units.subarray(from, to), strengths: strengths.subarray(from, to), links: before && !this.calm ? [before, strongest] : null, hold});
      before = strongest.length ? strongest : null; from = to;
    }
  }
  strongest(units, strengths, from, to) {
    const best = [];
    for (let i = from; i < to; i++) { let k = best.length; while (k && strengths[best[k - 1]] < strengths[i]) k--; if (k < PER_LAYER) { best.splice(k, 0, i); best.length = Math.min(best.length, PER_LAYER); } }
    return best.map(i => [units[i], strengths[i]]);
  }

  // White: was dark just before. Coloured: a recent token had already lit it.
  light({units, strengths, links, hold, at}) {
    const gain = Math.min(6, 5000 / (this.layers * Math.max(1, units.length)));
    for (let i = 0; i < units.length; i++) {
      const u = units[i], was = this.level[u], s = strengths[i];
      this.level[u] = hold ? .4 + .6 * s : Math.max(was, .15 + .85 * s); this.fresh[u] = hold ? .35 : was > .02 ? this.fresh[u] * .5 : 1;
      if (!this.listed[u]) { this.listed[u] = 1; this.active[this.activeCount++] = u; }
      this.volume[this.voxel[u]] += (.15 + s) * gain * (hold ? 2.6 : this.exposure);
    }
    // Both ends of a signal are units this token really lit, in consecutive layers.
    if (links) links[0].forEach(([a, s], i) => {
      const end = links[1][i % Math.max(1, links[1].length)]; if (!end) return;
      const k = this.linkAt++ % LINKS * 8;
      for (let d = 0; d < 3; d++) { this.links[k + d] = this.places[a * 3 + d]; this.links[k + 3 + d] = this.places[end[0] * 3 + d]; }
      this.links[k + 6] = at - this.zero; this.links[k + 7] = Math.sqrt((s + end[1]) / 2); this.linksChanged = true;
    });
    this.changed = true;
  }

  advance(seconds, dt) {
    let due = 0; while (due < this.queue.length && this.queue[due].at <= seconds) this.light(this.queue[due++]);
    if (due) this.queue.splice(0, due);
    if (!this.activeCount) return;
    const few = this.count < 5000, fade = this.held ? 1 : Math.exp(-dt / .26), cool = this.held ? 1 : Math.exp(-dt / .1);
    const keep = Math.min(1, CELLS / Math.max(1, this.candidates || 1)); let kept = 0, out = 0, wanted = 0;
    for (let i = 0; i < this.activeCount; i++) {
      const u = this.active[i]; let level = this.level[u] * fade; if (level < .012) level = 0;
      this.level[u] = level; this.fresh[u] *= cool;
      this.bytes[u * 2] = Math.round(level * 255); this.bytes[u * 2 + 1] = Math.round(this.fresh[u] * 255);
      if (!level) { this.listed[u] = 0; continue; }
      this.active[kept++] = u;
      if (level > .13) { wanted++; if (out < CELLS && (Math.imul(u, 2654435761) >>> 0) / 4294967296 < keep) this.cells.set([this.places[u * 3], this.places[u * 3 + 1], this.places[u * 3 + 2], level, this.fresh[u]], out++ * 5); }
    }
    this.activeCount = kept; this.candidates = wanted; this.litCells = out;
    const v = this.volume, total = v.length; if (!this.held) { const dim = Math.exp(-dt / GLOW); for (let i = 0; i < total; i++) v[i] *= dim; }
    if (!kept) v.fill(0);
    let a = v, b = this.soft;      // spread each light to its neighbours
    for (const s of [1, SIDE[0], SIDE[0] * SIDE[1]]) { for (let i = s; i < total - s; i++) b[i] = a[i] * .5 + (a[i - s] + a[i + s]) * .25; a = b; b = a === this.soft ? this.extra ??= new Float32Array(total) : this.soft; }
    for (let i = 0; i < total; i++) this.volumeBytes[i] = 255 * (1 - Math.exp(-((a[i] * (few ? 1.1 : 1.25)) ** 2)));
    this.changed = true;
  }

  buffers(width, height) {
    const gl = this.gl;
    if (this.frame?.width === width && this.frame.height === height) return;
    if (this.frame) { this.frame.all.forEach(({f, t}) => { gl.deleteFramebuffer(f); gl.deleteTexture(t); }); gl.deleteFramebuffer(this.frame.scene); this.frame.stores.forEach(r => gl.deleteRenderbuffer(r)); }
    const store = (format, point) => { const r = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, r); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, 4, format, width, height); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, point, gl.RENDERBUFFER, r); return r; };
    const scene = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, scene);
    const stores = [store(gl.RGBA8, gl.COLOR_ATTACHMENT0), store(gl.DEPTH_COMPONENT24, gl.DEPTH_ATTACHMENT)];
    const target = part => {
      const w = Math.max(1, Math.ceil(width / part)), h = Math.max(1, Math.ceil(height / part)), t = gl.createTexture(), f = gl.createFramebuffer();
      gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      for (const [n, v] of [['MIN_FILTER', gl.LINEAR], ['MAG_FILTER', gl.LINEAR], ['WRAP_S', gl.CLAMP_TO_EDGE], ['WRAP_T', gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, gl['TEXTURE_' + n], v);
      gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
      return {f, t, w, h};
    };
    this.frame = {width, height, scene, stores, all: [target(1), target(3), target(3), target(8), target(8)]};
  }

  draw(now) {
    this.seen = now / 1000;
    const gl = this.gl, seconds = now / 1000, dt = Math.min(.1, seconds - (this.before ?? seconds));
    if (!gl) return;
    this.zero ??= seconds;
    const busy = this.queue.length || (this.activeCount && !this.held);
    if (!this.dirty && !this.changed && !busy && !(this.turning && !this.drag)) { this.before = seconds; return; }
    if (seconds - this.before < (this.slow ? .024 : .0155)) return;       // while it answers, the model needs this same GPU
    this.before = seconds;
    this.advance(seconds, dt);
    if (this.turning && !this.drag) this.spin[0] += dt * .13;
    let drift = 0; this.mood = this.mood.map((v, k) => { const d = this.goal[k] - v; drift += Math.abs(d); return v + d * (1 - Math.exp(-dt / .2)); });

    const ratio = Math.min(this.slow ? 1.25 : 1.75, devicePixelRatio || 1), {clientWidth, clientHeight} = this.canvas;
    const width = Math.round(clientWidth * ratio), height = Math.round(clientHeight * ratio);
    if (!width || !height) return;
    if (this.canvas.width !== width || this.canvas.height !== height) { this.canvas.width = width; this.canvas.height = height; }
    this.buffers(width, height);
    const aspect = width / height, distance = this.zoom * Math.max(1, 1.05 / aspect), {programs, frame} = this;
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_3D, this.lightTexture);
    if (this.changed) gl.texSubImage3D(gl.TEXTURE_3D, 0, 0, 0, 0, ...SIDE, gl.RED, gl.UNSIGNED_BYTE, this.volumeBytes);
    const use = name => { const p = programs[name]; p.use(); gl.uniform2f(p.at('spin'), ...this.spin); gl.uniform1f(p.at('aspect'), aspect); gl.uniform1f(p.at('zoom'), distance); gl.uniform3f(p.at('mood'), ...this.mood); gl.uniform1i(p.at('light'), 0); return p; };

    gl.bindFramebuffer(gl.FRAMEBUFFER, frame.scene); gl.viewport(0, 0, width, height);
    gl.depthMask(true); gl.clearColor(16 / 255, 19 / 255, 21 / 255, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthFunc(gl.LEQUAL);
    const tissue = () => { gl.bindVertexArray(this.surface); gl.drawElements(gl.TRIANGLES, this.mesh.indices.length, gl.UNSIGNED_INT, 0); };
    // 1. The far side, seen through.
    let p = use('tissue'); gl.uniform1f(p.at('inside'), 1); gl.cullFace(gl.FRONT); tissue(); gl.clear(gl.DEPTH_BUFFER_BIT);
    // 2. White matter.
    gl.depthMask(false); gl.disable(gl.CULL_FACE);
    use('tracts'); gl.bindVertexArray(this.white); gl.drawArrays(gl.LINES, 0, this.fibres.length / 3);
    if (this.points) {
      const few = this.count < 5000;
      if (this.changed) {
        const rest = this.resting, lit = this.activeCount ? this.litCells || 0 : 0;
        rest.forEach((u, i) => this.cells.set([this.places[u * 3], this.places[u * 3 + 1], this.places[u * 3 + 2], 0, 0], (lit + i) * 5)); this.cellCount = lit + rest.length;
        gl.bindBuffer(gl.ARRAY_BUFFER, this.cellBuffer); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.cells, 0, this.cellCount * 5);
        gl.bindBuffer(gl.ARRAY_BUFFER, this.lights); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.bytes);
      }
      if (this.linksChanged) { gl.bindBuffer(gl.ARRAY_BUFFER, this.linkBuffer); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.links); this.linksChanged = false; }
      this.lightsUp = () => {
        let p = use('points'); gl.uniform1f(p.at('scale'), height); gl.uniform1f(p.at('idle'), few ? .03 : .0062); gl.uniform1f(p.at('size'), few ? .15 : .046);
        gl.bindVertexArray(this.points); gl.drawArrays(gl.POINTS, 0, this.count);
        p = use('trees'); gl.uniform1f(p.at('size'), few ? .13 : .05); gl.bindVertexArray(this.trees); gl.drawArraysInstanced(gl.LINES, 0, this.tree.length / 4, this.cellCount);
        if (this.activeCount) { p = use('signals'); gl.uniform1f(p.at('now'), seconds - this.zero); gl.uniform1f(p.at('still'), this.held ? 1 : 0); gl.bindVertexArray(this.signals); gl.drawArraysInstanced(gl.LINES, 0, 44, Math.min(LINKS, this.linkAt)); }
      };
    }
    // 3. The near surface, only its closest layer.
    gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); p = use('tissue'); gl.uniform1f(p.at('inside'), 0);
    gl.depthMask(true); gl.colorMask(false, false, false, false); tissue(); gl.colorMask(true, true, true, true); gl.depthMask(false); tissue();
    // Cells and signals go last: no surface hides a light, only distance dims it.
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); if (this.points) this.lightsUp();
    gl.disable(gl.BLEND);

    // 4. Glow around the light, never around the dark.
    const [whole, near, nearB, wide, wideB] = frame.all;
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, frame.scene); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, whole.f); gl.blitFramebuffer(0, 0, width, height, 0, 0, width, height, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    gl.bindVertexArray(this.empty); programs.blur.use(); gl.uniform1i(programs.blur.at('image'), 0);
    const blur = (from, to, x, y, floor = 0) => { gl.bindFramebuffer(gl.FRAMEBUFFER, to.f); gl.viewport(0, 0, to.w, to.h); gl.bindTexture(gl.TEXTURE_2D, from.t); gl.uniform2f(programs.blur.at('way'), x / to.w, y / to.h); gl.uniform1f(programs.blur.at('floor_'), floor); gl.drawArrays(gl.TRIANGLES, 0, 3); };
    blur(whole, nearB, 1, 0, .42); blur(nearB, near, 0, 1); blur(near, wideB, 1, 0); blur(wideB, wide, 0, 1);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, width, height); programs.finish.use();
    [whole, near, wide].forEach(({t}, i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(programs.finish.at(['image', 'close', 'wide'][i]), i); });
    gl.drawArrays(gl.TRIANGLES, 0, 3); gl.bindVertexArray(null);
    this.changed = false; this.dirty = drift > .01;
  }

  controls() {
    const c = this.canvas, turn = (x, y) => { this.spin[0] += x; this.spin[1] = Math.max(-1.4, Math.min(1.4, this.spin[1] + y)); this.dirty = true; };
    const near = by => { this.zoom = Math.max(1.3, Math.min(5.5, this.zoom + by)); this.dirty = true; };
    c.addEventListener('pointerdown', e => { this.drag = [e.clientX, e.clientY]; c.setPointerCapture(e.pointerId); });
    c.addEventListener('pointermove', e => { if (this.drag) { turn((e.clientX - this.drag[0]) * .008, (e.clientY - this.drag[1]) * .006); this.drag = [e.clientX, e.clientY]; } });
    for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) c.addEventListener(name, () => { this.drag = null; });
    c.addEventListener('wheel', e => { e.preventDefault(); near(e.deltaY * .002); }, {passive: false});
    c.addEventListener('keydown', e => {
      const move = {ArrowLeft: [-.12, 0], ArrowRight: [.12, 0], ArrowUp: [0, -.12], ArrowDown: [0, .12]}[e.key];
      if (move) turn(...move); else if (e.key === '+') near(-.3); else if (e.key === '-') near(.3); else return;
      e.preventDefault();
    });
  }
}
