import {hash, position, nearest} from './brain-layout.mjs';

const $ = id => document.getElementById(id);
const banks = {
  obsidian: ['Obsidian', 'Archivo personal', '#73e9e2'],
  karen: ['Karen', 'Asistencia y coordinación', '#ffc698'],
  aqua: ['Aqua', 'Ideas e investigación', '#ff58b7'],
  rebecca: ['Rebecca', 'Ingeniería', '#7aa8ff'],
  shared: ['Compartida', 'Conocimiento autorizado', '#c5c2df']
};
let key = '', bank = 'obsidian', epoch = '', cursor = 0, online = false;
let generation = 0, currentRequest = null, frame = 0, lastFrame = 0;
let width = 0, height = 0, nodes = new Map(), edges = [], selected = null, hovered = null;
let graphIds = new Set();
let bursts = [], ambient = !matchMedia('(prefers-reduced-motion: reduce)').matches;
const motionPreference = matchMedia('(prefers-reduced-motion: reduce)');
const played = new Set(), base = $('network').getContext('2d'), overlay = $('pulses').getContext('2d');
let outline = null;

function text(id, value) { $(id).textContent = value; }
function number(value) { return Number.isFinite(value) ? value.toLocaleString('es') : '—'; }
function date(value) {
  const parsed = new Date(value);
  return value && Number.isFinite(parsed.getTime()) ? parsed.toLocaleString('es', {dateStyle: 'short', timeStyle: 'short'}) : 'Sin fecha de fuente';
}
function connection(value, message) {
  online = value; text('connection', message); $('connection').dataset.online = String(value);
  if (!value) { bursts = []; overlay?.clearRect(0, 0, width, height); }
  else wake();
}

async function api(path, body, signal) {
  const response = await fetch(path, {method: body ? 'POST' : 'GET', signal, cache: 'no-store',
    headers: {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
    body: body ? JSON.stringify(body) : undefined});
  if (!response.ok) {
    if (response.status === 401) throw new Error('Clave no válida. Vuelve a entrar.');
    if (response.status === 400) throw new Error('La consulta no se pudo aceptar. Revisa su contenido o la configuración de la fuente.');
    throw new Error('La memoria no está disponible. Puedes volver a intentar.');
  }
  const value = await response.json();
  value.requestId = response.headers.get('X-Mindspace-Request');
  return value;
}

function buildOutline() {
  const path = new Path2D();
  for (const side of [-1, 1]) {
    const x = value => (side === -1 ? value : 1 - value) * width;
    const move = (a, b) => path.moveTo(x(a), b * height);
    const curve = (...v) => path.bezierCurveTo(x(v[0]), v[1] * height, x(v[2]), v[3] * height, x(v[4]), v[5] * height);
    move(.48, .19);
    curve(.40, .08, .28, .10, .23, .20);
    curve(.10, .20, .075, .34, .14, .43);
    curve(.055, .53, .12, .70, .24, .72);
    curve(.28, .83, .42, .82, .48, .73);
    curve(.50, .58, .47, .36, .48, .19);
    for (let fold = 0; fold < 5; fold++) {
      const y = .25 + fold * .092;
      move(.17 + (fold % 2) * .05, y);
      curve(.29, y - .065, .35, y + .07, .445, y - .015);
    }
  }
  path.moveTo(.47 * width, .76 * height);
  path.bezierCurveTo(.48 * width, .84 * height, .47 * width, .88 * height, .5 * width, .9 * height);
  path.bezierCurveTo(.53 * width, .88 * height, .52 * width, .84 * height, .53 * width, .76 * height);
  return path;
}

function size() {
  const rect = $('network').parentElement.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  width = rect.width; height = rect.height;
  const ratio = Math.min(devicePixelRatio || 1, 1.5);
  for (const canvas of [$('network'), $('pulses')]) {
    canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio);
    canvas.getContext('2d')?.setTransform(ratio, 0, 0, ratio, 0, 0);
  }
  for (const node of nodes.values()) Object.assign(node, position(node.id, width, height));
  outline = buildOutline(); renderBase(); wake();
}

function renderBase() {
  if (!outline || !base) return;
  base.clearRect(0, 0, width, height);
  base.strokeStyle = '#315660'; base.lineWidth = .8; base.globalAlpha = .28; base.stroke(outline);
  base.globalAlpha = 1;
  for (const edge of edges) {
    const a = nodes.get(edge.source), b = nodes.get(edge.target);
    if (!a || !b) continue;
    const active = [selected, hovered].includes(a.id) || [selected, hovered].includes(b.id);
    base.beginPath(); base.moveTo(a.x, a.y);
    base.quadraticCurveTo((a.x + b.x) / 2 + (a.y - b.y) * .08, (a.y + b.y) / 2, b.x, b.y);
    base.strokeStyle = active ? '#97f6ec' : '#457e8e';
    base.globalAlpha = active ? .65 : .12; base.lineWidth = active ? 1.1 : .5; base.stroke();
  }
  base.globalAlpha = 1;
  for (const point of nodes.values()) {
    const active = point.id === selected || point.id === hovered;
    base.beginPath(); base.arc(point.x, point.y, active ? 4 : 1.5 + (hash(point.id) % 16) / 16, 0, Math.PI * 2);
    base.fillStyle = active ? '#e0fff7' : banks[bank][2]; base.shadowColor = banks[bank][2];
    base.shadowBlur = active ? 15 : 5; base.globalAlpha = active ? 1 : .65; base.fill();
    base.shadowBlur = 0;
    if (active) {
      base.beginPath(); base.arc(point.x, point.y, 8, 0, Math.PI * 2);
      base.strokeStyle = '#d8fff4'; base.globalAlpha = .4; base.lineWidth = .7; base.stroke();
    }
  }
  base.globalAlpha = 1;
}

function animate(now) {
  frame = 0;
  if (!overlay || document.hidden || !$('login').hidden) return;
  if (now - lastFrame >= 33) {
    lastFrame = now; overlay?.clearRect(0, 0, width, height);
    const moving = ambient && !motionPreference.matches;
    if (moving && outline && online) {
      overlay.strokeStyle = banks[bank][2]; overlay.globalAlpha = .035 + .03 * (1 + Math.sin(now / 1600));
      overlay.lineWidth = 1.5; overlay.stroke(outline); overlay.globalAlpha = 1;
    }
    bursts = bursts.filter(b => now - b.started < 1900);
    if (moving && online) {
      for (const burst of bursts) {
        const t = Math.min(1, (now - burst.started) / 1200);
        const point = nodes.get(burst.id);
        if (!point) continue;
        const x = width / 2 + (point.x - width / 2) * t;
        const y = height * .85 + (point.y - height * .85) * t;
        overlay.beginPath(); overlay.arc(x, y, 2.1, 0, Math.PI * 2);
        overlay.fillStyle = '#ecfff4'; overlay.shadowColor = banks[bank][2]; overlay.shadowBlur = 15;
        overlay.globalAlpha = Math.max(0, 1 - (now - burst.started) / 1900); overlay.fill();
        overlay.shadowBlur = 0; overlay.globalAlpha = 1;
      }
    }
  }
  if (online && (ambient && !motionPreference.matches || bursts.length)) frame = requestAnimationFrame(animate);
}

function wake() { if (!frame && !document.hidden && $('login').hidden) frame = requestAnimationFrame(animate); }
function pulse(identifiers, requestId) {
  if (requestId) { played.add(requestId); if (played.size > 128) played.delete(played.values().next().value); }
  if (!ambient || motionPreference.matches || !online) return;
  bursts.push(...identifiers.filter(id => nodes.has(id)).slice(0, 8).map(id => ({id, started: performance.now()})));
  wake();
}

async function loadBank() {
  const turn = ++generation;
  currentRequest?.abort(); currentRequest = new AbortController();
  nodes = new Map(); graphIds.clear(); edges = []; selected = hovered = null; bursts = [];
  renderBase();
  for (const id of ['documents', 'memories', 'links', 'pending']) text(id, '—');
  $('graph-empty').hidden = true; $('node-list').replaceChildren();
  $('detail').hidden = true; $('detail-hint').hidden = false; $('results').replaceChildren();
  text('detail-text', ''); text('detail-path', ''); text('detail-date', '');
  text('detail-state', 'Explorar'); text('detail-hint', 'Toca un punto o busca una nota para abrir su contenido.');
  text('brain-title', banks[bank][0]); text('bank-caption', banks[bank][1]);
  document.documentElement.style.setProperty('--accent', banks[bank][2]);
  for (const button of document.querySelectorAll('[data-bank]')) button.setAttribute('aria-pressed', String(button.dataset.bank === bank));
  text('notice', ''); text('visible-count', 'Cargando conexiones…'); $('refresh').disabled = true;
  try {
    const value = await api('/brain/api/overview?bank=' + bank, null, currentRequest.signal);
    if (turn !== generation) return;
    nodes = new Map(value.nodes.map(node => [node.id, {...node, ...position(node.id, width, height)}])); edges = value.edges;
    graphIds = new Set(nodes.keys());
    for (const node of nodes.values()) {
      const button = document.createElement('button'); button.type = 'button'; button.textContent = node.label;
      button.onclick = () => selectNode(node.id); $('node-list').append(button);
    }
    selected = hovered = null; bursts = []; renderBase(); connection(true, 'Archivo conectado');
    for (const [id, field] of [['documents', 'total_documents'], ['memories', 'total_nodes'], ['links', 'total_links'], ['pending', 'pending_operations']]) text(id, number(value.stats[field]));
    text('visible-count', nodes.size + ' de ' + number(value.stats.total_nodes) + ' recuerdos · ' + edges.length + ' conexiones visibles');
    text('freshness', 'Actualizado ' + date(value.fetched_at * 1000) + (value.last_write ? ' · Última escritura ' + date(value.last_write) : ''));
    $('graph-empty').hidden = nodes.size > 0;
    $('detail').hidden = true; $('detail-hint').hidden = false; text('detail-hint', 'Toca un punto o busca una nota para abrir su contenido.'); $('results').replaceChildren();
    text('detail-state', 'Explorar'); wake();
  } catch (error) {
    if (error.name === 'AbortError') return;
    connection(false, 'Sin conexión a memoria'); text('notice', error.message); text('visible-count', 'Datos sin actualizar');
  } finally { if (turn === generation) $('refresh').disabled = false; }
}

function showDetail(value) {
  $('detail').hidden = false; $('detail-hint').hidden = true;
  text('detail-path', value.path || 'Recuerdo de ' + banks[bank][0]); text('detail-date', date(value.date));
  text('detail-text', value.text); text('detail-state', value.verified ? 'Verificado' : 'Fuente reportada');
  $('detail-link').href = '/banks/' + bank;
}

async function selectNode(identifier) {
  const selectedBank = bank, turn = generation;
  selected = identifier; renderBase(); text('detail-state', 'Leyendo…');
  $('detail').hidden = true; $('detail-hint').hidden = false; text('detail-hint', 'Consultando el recuerdo…');
  try {
    const value = await api('/brain/api/memory?bank=' + selectedBank + '&id=' + encodeURIComponent(identifier));
    if (turn !== generation || selected !== identifier) return;
    showDetail(value); pulse([identifier], value.requestId);
  } catch (error) { if (turn === generation && selected === identifier) text('notice', error.message); }
}

$('search-form').onsubmit = async event => {
  event.preventDefault(); const query = $('query').value.trim(); if (!query) { $('query').focus(); return; }
  const selectedBank = bank, turn = generation; $('search-button').disabled = true; text('notice', 'Buscando recuerdos…');
  try {
    const value = await api('/brain/api/search', {bank: selectedBank, query});
    if (turn !== generation) return;
    $('results').replaceChildren();
    for (const id of nodes.keys()) if (!graphIds.has(id)) nodes.delete(id);
    for (const result of value.results) {
      if (!nodes.has(result.id)) nodes.set(result.id, {id: result.id, label: result.text.slice(0, 96), ...position(result.id, width, height)});
      const button = document.createElement('button'), source = document.createElement('span');
      button.type = 'button'; button.textContent = result.text.slice(0, 150);
      source.textContent = result.path || banks[bank][0]; button.append(source);
      button.onclick = () => { selected = result.id; showDetail(result); renderBase(); };
      $('results').append(button);
    }
    renderBase(); pulse(value.results.map(row => row.id), value.requestId);
    text('notice', value.results.length ? value.results.length + ' recuerdos recuperados.' : 'No se encontró evidencia en este banco.');
    if (value.results[0]) { selected = value.results[0].id; showDetail(value.results[0]); renderBase(); }
    await pollEvents();
  } catch (error) { if (turn === generation) text('notice', error.message); }
  finally { $('search-button').disabled = false; }
};

async function pollEvents() {
  if (!key || document.hidden) return;
  const turn = generation;
  try {
    let value = await api('/brain/api/events?after=' + cursor);
    if (!key || turn !== generation) return;
    if (epoch && value.epoch !== epoch) { cursor = 0; $('events').replaceChildren(); played.clear(); value = await api('/brain/api/events?after=0'); }
    if (!key || turn !== generation) return;
    epoch = value.epoch; cursor = value.sequence;
    for (const event of value.events) {
      if (event.bank !== bank) continue;
      const li = document.createElement('li'), detail = document.createElement('span');
      const labels = {recall: 'Recuperación completada', read: 'Recuerdo consultado', retain: 'Retención solicitada', reflect: 'Reflexión completada'};
      li.textContent = event.status === 200 ? labels[event.action] : 'Solicitud bloqueada o fallida';
      detail.textContent = date(event.time * 1000) + ' · ' + event.milliseconds + ' ms'; li.append(detail); $('events').prepend(li);
      if (event.status === 200 && !played.has(event.request_id)) pulse(event.nodes, event.request_id);
    }
    while ($('events').children.length > 6) $('events').lastChild.remove();
    $('activity-empty').hidden = $('events').children.length > 0;
  } catch { /* Overview health, not the local event buffer, determines online status. */ }
}

$('login-form').onsubmit = async event => {
  event.preventDefault(); key = $('key').value.trim(); const button = $('login-form').querySelector('button'); button.disabled = true;
  try {
    await api('/brain/api/overview?bank=obsidian'); $('key').value = ''; text('login-error', '');
    $('login').hidden = true; $('workspace').hidden = false; $('logout').hidden = false;
    size(); await loadBank(); await pollEvents();
  } catch (error) { key = ''; text('login-error', error.message); }
  finally { button.disabled = false; }
};
$('logout').onclick = () => {
  generation++; currentRequest?.abort(); key = ''; cursor = 0; epoch = ''; nodes.clear(); edges = []; bursts = []; played.clear();
  cancelAnimationFrame(frame); frame = 0; $('workspace').hidden = true; $('login').hidden = false; $('logout').hidden = true;
  $('detail-text').textContent = ''; $('events').replaceChildren(); $('results').replaceChildren();
  $('detail-path').textContent = ''; $('detail-date').textContent = ''; $('query').value = ''; $('node-list').replaceChildren();
  base?.clearRect(0, 0, width, height); overlay?.clearRect(0, 0, width, height);
  connection(false, 'Acceso privado'); $('key').focus();
};
for (const button of document.querySelectorAll('[data-bank]')) button.onclick = () => { bank = button.dataset.bank; $('events').replaceChildren(); $('activity-empty').hidden = false; loadBank(); };
$('refresh').onclick = loadBank;
$('motion').onclick = () => {
  ambient = !ambient; $('motion').setAttribute('aria-pressed', String(ambient));
  text('motion', ambient ? 'Pausar ambiente' : 'Activar ambiente');
  if (!ambient) { bursts = []; overlay?.clearRect(0, 0, width, height); }
  wake();
};
$('reset-view').onclick = () => { selected = hovered = null; renderBase(); };
$('pulses').onpointermove = event => {
  const box = $('pulses').getBoundingClientRect(); const found = nearest(nodes.values(), event.clientX - box.left, event.clientY - box.top);
  const next = found?.id ?? null;
  if (next !== hovered) { hovered = next; $('pulses').style.cursor = next ? 'pointer' : 'default'; renderBase(); }
};
$('pulses').onpointerleave = () => { hovered = null; renderBase(); };
let touchStart = null;
$('pulses').onpointerdown = event => { touchStart = {x: event.clientX, y: event.clientY}; };
$('pulses').onpointerup = event => {
  if (touchStart && Math.hypot(event.clientX - touchStart.x, event.clientY - touchStart.y) > 10) return;
  const box = $('pulses').getBoundingClientRect(); const found = nearest(nodes.values(), event.clientX - box.left, event.clientY - box.top, 18);
  if (found) selectNode(found.id);
};
new ResizeObserver(size).observe($('network').parentElement);
motionPreference.addEventListener('change', () => {
  if (motionPreference.matches) { bursts = []; overlay?.clearRect(0, 0, width, height); }
  wake();
  $('motion').disabled = motionPreference.matches;
  text('motion', motionPreference.matches ? 'Movimiento reducido' : ambient ? 'Pausar ambiente' : 'Activar ambiente');
  $('motion').setAttribute('aria-pressed', String(ambient && !motionPreference.matches));
});
document.addEventListener('visibilitychange', () => {
  if (document.hidden) { cancelAnimationFrame(frame); frame = 0; }
  else { if (key) { refreshStatus(); pollEvents(); } wake(); }
});
setInterval(pollEvents, 5000);
async function refreshStatus() {
  if (!key || document.hidden) return;
  const turn = generation;
  try {
    const result = await api('/brain/api/status?bank=' + bank);
    if (!key || turn !== generation) return;
    connection(true, 'Archivo conectado');
    for (const [id, field] of [['documents', 'total_documents'], ['memories', 'total_nodes'], ['links', 'total_links'], ['pending', 'pending_operations']]) text(id, number(result.stats[field]));
  } catch { if (key && turn === generation) connection(false, 'Sin conexión a memoria'); }
}
setInterval(refreshStatus, 30000);
$('motion').setAttribute('aria-pressed', String(ambient));
text('motion', ambient ? 'Pausar ambiente' : 'Activar ambiente');
$('motion').disabled = motionPreference.matches;
text('motion', motionPreference.matches ? 'Movimiento reducido' : ambient ? 'Pausar ambiente' : 'Activar ambiente');
  $('motion').setAttribute('aria-pressed', String(ambient && !motionPreference.matches));
