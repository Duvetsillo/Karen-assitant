// WebGL2 view: one point per real unit. No light exists without a received frame.
import {shell, unitPositions} from './shape.js';

const CAMERA = `
uniform vec2 spin; uniform float aspect, zoom;
vec4 project(vec3 p, out float depth) {
  float c = cos(spin.x), s = sin(spin.x), d = cos(spin.y), e = sin(spin.y);
  p.y += .1;
  p = vec3(c * p.x + s * p.z, p.y, c * p.z - s * p.x);
  p = vec3(p.x, d * p.y - e * p.z, e * p.y + d * p.z);
  depth = zoom - p.z;
  return vec4(p.x * 2.5 / max(aspect, .1), p.y * 2.5, 0., depth);
}`;
const SHELL = [`#version 300 es
precision highp float;
layout(location=0) in vec3 position; layout(location=1) in vec3 normal; layout(location=2) in vec2 field;
${CAMERA}
out float f; out float facing; flat out float kind; out float far;
void main() {
  gl_Position = project(position, far);
  float c = cos(spin.x), s = sin(spin.x), d = cos(spin.y), e = sin(spin.y);
  vec3 n = vec3(c * normal.x + s * normal.z, normal.y, c * normal.z - s * normal.x);
  facing = abs(e * n.y + d * n.z);
  far = smoothstep(zoom - 1., zoom + 1., far); f = field.x; kind = field.y;
}`, `#version 300 es
precision highp float;
in float f; in float facing; flat in float kind; in float far; out vec4 color;
void main() {
  float w = fwidth(f) + 1e-4;
  float line = 1. - smoothstep(.6 * w, 1.9 * w, abs(f));
  float rim = pow(1. - facing, 3.);
  float a = (line * (kind < .5 ? .34 : .24) + rim * .13) * mix(1., .16, far);
  color = vec4(vec3(.2, .74, .72) * a, a);
}`];
const POINTS = [`#version 300 es
precision highp float;
layout(location=0) in vec3 position; layout(location=1) in float level; layout(location=2) in float fresh;
${CAMERA}
uniform float scale, idle, glow;
out vec4 tint;
void main() {
  float depth; gl_Position = project(position, depth);
  float near = 1. - smoothstep(zoom - 1., zoom + 1., depth) * .65;
  gl_PointSize = max(1., scale / depth * (idle + glow * sqrt(level)));
  vec3 lit = mix(vec3(.33, .53, 1.), vec3(1., .97, .92), fresh);
  tint = level > 0. ? vec4(lit, near * (.1 + .7 * level)) : vec4(.42, .62, .72, near * .055 * (idle > .02 ? 5. : 1.));
}`, `#version 300 es
precision highp float;
in vec4 tint; out vec4 color;
void main() {
  float r = 2. * length(gl_PointCoord - .5);
  float a = tint.a * (.3 * exp(-r * r * 5.) + exp(-r * r * 45.)) * (1. - smoothstep(.85, 1., r));
  color = vec4(tint.rgb * a, a);
}`];

export class Brain {
  constructor(canvas) {
    this.canvas = canvas;
    this.spin = [.75, .16]; this.zoom = 4.1; this.turning = true;
    this.active = new Set(); this.held = false;
    this.start();
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); this.gl = null; });
    canvas.addEventListener('webglcontextrestored', () => { this.start(); if (this.layers) this.shape(this.layers, this.perLayer); });
    new ResizeObserver(() => { this.dirty = true; }).observe(canvas);
    this.controls();
    const loop = now => { requestAnimationFrame(loop); if (!document.hidden) this.draw(now); };
    requestAnimationFrame(loop);
  }

  start() {
    const gl = this.gl = this.canvas.getContext('webgl2', {alpha: true, antialias: true, premultipliedAlpha: true});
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
      return new Proxy({}, {get: (memo, name) => name === 'use' ? () => gl.useProgram(p) : memo[name] ??= gl.getUniformLocation(p, name)});
    };
    this.shellProgram = program(SHELL); this.pointProgram = program(POINTS);
    const mesh = shell(), size = 32;
    this.shellArray = gl.createVertexArray(); gl.bindVertexArray(this.shellArray);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, mesh.vertices, gl.STATIC_DRAW);
    [[0, 3, 0], [1, 3, 12], [2, 2, 24]].forEach(([i, n, offset]) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, size, offset); });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.indices, gl.STATIC_DRAW);
    this.shellCount = mesh.indices.length;
    gl.bindVertexArray(null);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    this.dirty = true;
  }

  // One point per unit of the loaded model.
  shape(layers, perLayer) {
    if (this.layers === layers && this.perLayer === perLayer && this.points) { this.clear(); return; }
    const gl = this.gl, count = layers * perLayer;
    Object.assign(this, {layers, perLayer, count, level: new Float32Array(count), fresh: new Float32Array(count), bytes: new Uint8Array(count * 2)});
    this.active.clear();
    if (!gl) return;
    if (this.points) { gl.deleteBuffer(this.places); gl.deleteBuffer(this.lights); gl.deleteVertexArray(this.points); }
    this.points = gl.createVertexArray(); gl.bindVertexArray(this.points);
    this.places = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.places);
    gl.bufferData(gl.ARRAY_BUFFER, unitPositions(count), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    this.lights = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.lights);
    gl.bufferData(gl.ARRAY_BUFFER, this.bytes, gl.DYNAMIC_DRAW);
    for (const i of [1, 2]) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 1, gl.UNSIGNED_BYTE, true, 2, i - 1); }
    gl.bindVertexArray(null);
    this.dirty = this.changed = true;
  }

  put(unit, level, fresh) {
    this.level[unit] = level; this.fresh[unit] = fresh;
    this.bytes[unit * 2] = Math.round(level * 255); this.bytes[unit * 2 + 1] = Math.round(fresh * 255);
    level > 0 ? this.active.add(unit) : this.active.delete(unit);
    this.changed = true;
  }

  clear() { for (const unit of [...this.active]) this.put(unit, 0, 0); this.held = false; }

  // White: was dark just before. Blue: it was already lit by a recent token.
  fire({units, strengths}, hold = false) {
    if (hold) this.clear();
    this.held = hold;
    units.forEach((unit, i) => {
      const before = this.level[unit];
      this.put(unit, hold ? .4 + .6 * strengths[i] : Math.max(before, strengths[i]), hold ? .35 : before > .02 ? this.fresh[unit] * .5 : 1);
    });
  }

  draw(now) {
    const gl = this.gl, dt = Math.min(.1, (now - (this.before ?? now)) / 1000);
    this.before = now;
    if (!gl) return;
    if (!this.held && this.active.size) {
      const fade = Math.exp(-dt / .32), cool = Math.exp(-dt / .16);
      for (const unit of [...this.active]) {
        const level = this.level[unit] * fade;
        this.put(unit, level < .012 ? 0 : level, this.fresh[unit] * cool);
      }
    }
    if (this.turning && !this.drag) { this.spin[0] += dt * .16; this.dirty = true; }
    if (!this.dirty && !this.changed) return;
    const ratio = Math.min(2, devicePixelRatio || 1), {clientWidth, clientHeight} = this.canvas;
    const width = Math.round(clientWidth * ratio), height = Math.round(clientHeight * ratio);
    if (!width || !height) return;
    if (this.canvas.width !== width || this.canvas.height !== height) { this.canvas.width = width; this.canvas.height = height; }
    gl.viewport(0, 0, width, height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    const distance = this.zoom * Math.max(1, .78 * height / width);
    const camera = p => { p.use(); gl.uniform2f(p.spin, ...this.spin); gl.uniform1f(p.aspect, width / height); gl.uniform1f(p.zoom, distance); };
    camera(this.shellProgram); gl.bindVertexArray(this.shellArray); gl.drawElements(gl.TRIANGLES, this.shellCount, gl.UNSIGNED_INT, 0);
    if (this.points) {
      camera(this.pointProgram); gl.bindVertexArray(this.points);
      if (this.changed) { gl.bindBuffer(gl.ARRAY_BUFFER, this.lights); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.bytes); }
      const few = this.count < 5000, p = this.pointProgram;
      gl.uniform1f(p.scale, height * 2.5); gl.uniform1f(p.idle, few ? .022 : .004); gl.uniform1f(p.glow, few ? .15 : .03);
      gl.drawArrays(gl.POINTS, 0, this.count);
    }
    gl.bindVertexArray(null);
    this.dirty = this.changed = false;
  }

  controls() {
    const c = this.canvas, turn = (x, y) => { this.spin[0] += x; this.spin[1] = Math.max(-1.2, Math.min(1.2, this.spin[1] + y)); this.dirty = true; };
    const near = by => { this.zoom = Math.max(2.6, Math.min(6.5, this.zoom + by)); this.dirty = true; };
    c.addEventListener('pointerdown', e => { this.drag = [e.clientX, e.clientY]; c.setPointerCapture(e.pointerId); });
    c.addEventListener('pointermove', e => { if (this.drag) { turn((e.clientX - this.drag[0]) * .008, (e.clientY - this.drag[1]) * .006); this.drag = [e.clientX, e.clientY]; } });
    for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) c.addEventListener(name, () => { this.drag = null; });
    c.addEventListener('wheel', e => { e.preventDefault(); near(e.deltaY * .003); }, {passive: false});
    c.addEventListener('keydown', e => {
      const move = {ArrowLeft: [-.12, 0], ArrowRight: [.12, 0], ArrowUp: [0, -.12], ArrowDown: [0, .12]}[e.key];
      if (move) turn(...move); else if (e.key === '+') near(-.3); else if (e.key === '-') near(.3); else return;
      e.preventDefault();
    });
  }
}
