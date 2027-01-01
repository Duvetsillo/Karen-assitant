import {Brain} from './brain.js';
import {decodeFrame} from './frames.js';
import {render} from './markdown.js';

const $ = id => document.getElementById(id), STORE = 'karen.neural.chats';
const number = value => value.toLocaleString('es', {useGrouping: 'always'});
const PHASES = {idle: 'En reposo', loading: 'Cargando el modelo', reading: 'Leyendo', thinking: 'Razonando', writing: 'Escribiendo',
  server: 'Karen prepara el turno', calling: 'Pidiendo una herramienta', tools: 'Usando una herramienta', checking: 'Buscando y comprobando'};
let chats = [], current = null, running = null, shape = null, frames = [], brain = null, pulse = [];

try { const saved = JSON.parse(localStorage.getItem(STORE)); if (Array.isArray(saved)) chats = saved; } catch { /* starts empty */ }
try { brain = new Brain($('brain')); } catch { $('brain').hidden = true; $('graphics').hidden = false; $('spin').hidden = true; }

function save() {
  // Keeps the newest chats if the browser's space runs out.
  for (let keep = 60; keep; keep = Math.floor(keep / 2)) {
    try { localStorage.setItem(STORE, JSON.stringify(chats.slice(0, keep))); return; } catch { /* try with fewer */ }
  }
}
function notice(text = '', bad = false) { $('notice').textContent = text; $('notice').classList.toggle('bad', bad); }
function phase(name, extra = '') { $('phase').textContent = PHASES[name] + extra; $('phase').dataset.phase = name; brain?.feel(name); }
const element = (tag, name, text) => { const e = document.createElement(tag); if (name) e.className = name; if (text != null) e.textContent = text; return e; };

function drawHistory() {
  $('history').replaceChildren(...chats.map(chat => {
    const li = element('li', chat === current ? 'on' : ''), open = element('button', 'open', chat.title), drop = element('button', 'drop', '×');
    open.type = drop.type = 'button'; drop.setAttribute('aria-label', 'Borrar ' + chat.title);
    if (chat === current) open.setAttribute('aria-current', 'true');
    open.onclick = () => show(chat);
    drop.onclick = () => {
      if (running?.chat === chat) return notice('Espera a que termine la respuesta para borrarla.');
      if (!confirm(`¿Borrar «${chat.title}»? No se puede recuperar.`)) return;
      chats = chats.filter(other => other !== chat); save();
      chat === current ? show(null) : drawHistory();
    };
    li.append(open, drop); return li;
  }));
}

function addMessage(message) {
  if (message.role === 'user') { const e = element('div', 'user', message.content); $('messages').append(e); return e; }
  const e = element('article', 'karen');
  $('messages').append(e); paint(e, message); return e;
}
function paint(e, message, live = false) {
  let thought = e.querySelector('.thought'), body = e.querySelector('.body');
  if (!body) { body = element('div', 'body'); e.append(body); }
  if ((message.thought || message.thoughtSeconds) && !thought) {
    thought = element('details', 'thought'); thought.append(element('summary'), element('div')); e.prepend(thought);
  }
  if (thought) {
    thought.firstChild.textContent = live && !message.content ? 'Razonando' : `Razonó ${message.thoughtSeconds || 1} s`;
    thought.lastChild.textContent = message.thought || 'El razonamiento no se guarda.';
  }
  body.replaceChildren(render(message.content));
  if (message.note) body.append(element('p', 'foot', message.note));
}
const atEnd = () => $('scroll').scrollHeight - $('scroll').scrollTop - $('scroll').clientHeight < 90;
const toEnd = () => { $('scroll').scrollTop = $('scroll').scrollHeight; };

function show(chat) {
  if (running && running.chat !== chat) return notice('Espera a que termine la respuesta o detenla.');
  current = chat; document.body.classList.remove('menu'); $('menu').setAttribute('aria-expanded', 'false');
  $('messages').replaceChildren(); $('empty').hidden = Boolean(chat); $('messages').hidden = !chat;
  $('title').textContent = document.title = chat?.title || 'Nueva conversación';
  chat?.messages.forEach(addMessage); frames = []; $('review').hidden = true; brain?.clear(); drawPulse(pulse = []);
  drawHistory(); toEnd(); $('input').focus();
}

function setShape(info) {
  shape = info; brain?.shape(info.layers, info.per_layer);
  $('bars').replaceChildren(...info.gpu_layers.map(onGpu => element('i', onGpu ? '' : 'cpu')));
  const onGpu = info.gpu_layers.filter(Boolean).length, total = number(info.layers * info.per_layer), experts = info.units === 'experts';
  $('bars').title = `${onGpu} capas en la gráfica y ${info.layers - onGpu} en el procesador`;
  $('lit-label').textContent = experts ? 'Expertos usados' : 'Neuronas encendidas';
  $('explain').textContent = (experts
    ? `Hay un punto por cada uno de los ${total} expertos del modelo: ${info.layers} capas de ${info.per_layer}. En cada palabra el modelo elige unos pocos por capa, y se encienden exactamente esos, con más brillo cuanto más peso les da. `
    : `Hay un punto por cada una de las ${total} neuronas de las capas de cálculo: ${info.layers} capas de ${number(info.per_layer)}. Una se enciende cuando su valor supera lo que solo alcanza habitualmente el 0,5 % más activo de su capa; se dibujan hasta 200 por capa y se cuentan todas. `)
    + 'Blanco: acaba de encenderse. En color: ya venía encendida, y el color dice qué hace el modelo: verde leer, violeta razonar, azul escribir, coral usar herramientas. '
    + 'El tejido brilla solo encima de las que están encendidas. Cada señal que viaja une dos encendidas por la misma palabra en capas seguidas; no mide que una active a la otra. '
    + 'El pulso tiene una barra por palabra o trozo, tan alta como ' + (experts ? 'expertos usó' : 'neuronas encendió') + '. Las barras de capas muestran ' + (experts ? 'cuánto se inclina cada capa por un solo experto' : 'la actividad de cada capa frente a su media reciente')
    + '. La forma, los pliegues, las ramas y el lugar de cada punto son un dibujo: las primeras capas van delante y las últimas detrás, y cada palabra las recorre en ese orden, frenado para que se vea.';
}
// One bar per token: how many units it lit. Nothing is added between tokens.
function drawPulse(values, mark = -1) {
  const c = $('pulse'), ratio = Math.min(2, devicePixelRatio || 1), w = c.width = Math.round(c.clientWidth * ratio), h = c.height = Math.round(c.clientHeight * ratio), pen = c.getContext('2d');
  const wide = 3 * ratio, room = Math.floor(w / wide), first = mark < 0 ? Math.max(0, values.length - room) : Math.max(0, Math.min(mark - (room >> 1), values.length - room)), seen = values.slice(first, first + room);
  const top = Math.max(1, ...seen.map(v => v.lit));
  seen.forEach(({lit, phase}, i) => {
    const tall = Math.max(ratio, lit / top * (h - ratio)); pen.globalAlpha = mark < 0 || first + i === mark ? 1 : .4;
    pen.fillStyle = first + i === mark ? '#e8ebe9' : getComputedStyle(document.documentElement).getPropertyValue('--' + phase) || '#6d95ff'; pen.fillRect(i * wide, h - tall, wide - ratio, tall);
  });
}
function display(frame, lit, hold = false) {
  brain?.fire(frame, hold);
  if (!hold) { pulse.push({lit, phase: $('phase').dataset.phase}); if (pulse.length > 400) pulse.shift(); drawPulse(pulse); }
  $('top').textContent = `${frame.levels.indexOf(Math.max(...frame.levels)) + 1} de ${shape.layers}`;
  [...$('bars').children].forEach((bar, i) => { bar.style.transform = `scaleY(${Math.max(.03, frame.levels[i])})`; });
  $('lit').textContent = `${number(lit)} de ${number(shape.layers * shape.per_layer)}`;
}
function rest() {
  phase('idle'); [...$('bars').children].forEach(bar => { bar.style.transform = 'scaleY(.03)'; });
  $('lit').textContent = $('top').textContent = '—';
  if (frames.length < 2) return;
  $('step').max = frames.length - 1; $('step').value = 0; $('word').textContent = 'Mueve el control para ver qué encendió cada palabra.'; $('review').hidden = false;
}

async function ask(text) {
  if (!current) { current = {id: Date.now(), title: text.replace(/\s+/g, ' ').replace(/^(.{60}).+$/, '$1…'), messages: []}; }
  const chat = current;
  chats = [chat, ...chats.filter(other => other !== chat)];
  chat.messages.push({role: 'user', content: text}); save();
  $('empty').hidden = true; $('messages').hidden = false; $('title').textContent = document.title = chat.title; drawHistory();
  const question = addMessage(chat.messages.at(-1)), answer = {role: 'assistant', content: ''}, view = addMessage(answer); toEnd();
  const control = new AbortController(); running = {chat, control};
  document.body.classList.add('busy'); $('send').setAttribute('aria-label', 'Detener'); update(); notice();
  $('review').hidden = true; frames = []; brain?.clear(); drawPulse(pulse = []); phase('reading');
  if (brain) brain.slow = true;
  let thinkingSince = 0, queued = false, failure = '';
  const refresh = () => {
    if (queued) return; queued = true;
    requestAnimationFrame(() => { queued = false; const follow = atEnd(); paint(view, answer, Boolean(running)); if (follow) toEnd(); });
  };
  const handle = event => {
    if (event.t === 'phase') phase(event.phase);
    else if (event.t === 'final') {     // What her server finally says, after its own checks.
      answer.content = event.text; answer.thought = undefined; refresh();
      if (!event.observed) answer.note = 'Sin lectura: esta respuesta la calculó Ollama o no necesitó el modelo.';
      else if (event.missed) answer.note = 'Lectura parcial: Ollama calculó una parte.';
    }
    else if (event.t === 'model') { if (!event.silent) { answer.content = ''; frames = []; } setShape(event); if (event.dropped) notice('La conversación es larga: los primeros mensajes ya no entran.'); }
    else if (event.t === 'read') { phase('reading', event.of > event.done ? ` ${Math.round(100 * event.done / event.of)} %` : ''); display(decodeFrame(event.a, shape.layers, shape.per_layer), event.n); }
    else if (event.t === 'token') {
      const frame = decodeFrame(event.a, shape.layers, shape.per_layer);
      if (!event.silent) frames.push({frame, lit: event.n, text: event.text, phase: event.phase});
      phase(event.phase); display(frame, event.n); $('speed').textContent = `${number(event.speed)} t/s`;
      if (event.silent) { if (event.phase === 'calling') answer.content = ''; }
      else if (event.phase === 'thinking') { thinkingSince ||= performance.now(); answer.thought = (answer.thought || '') + event.text; }
      else {
        if (thinkingSince && !answer.thoughtSeconds) answer.thoughtSeconds = Math.max(1, Math.round((performance.now() - thinkingSince) / 1000));
        answer.content += answer.content ? event.text : event.text.trimStart();
      }
      refresh();
    } else if (event.t === 'done') {
      if (event.reason === 'length') answer.note = 'Llegué al límite de longitud. Pídeme que siga.';
      if (event.reason === 'stopped') answer.note = 'Respuesta detenida.';
    } else if (event.t === 'error') failure = event.error;
  };
  try {
    const response = await fetch('/api/chat', {method: 'POST', signal: control.signal, headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({model: $('model').value, thinking: $('think').getAttribute('aria-pressed') === 'true',
        messages: chat.messages.map(({role, content}) => ({role, content}))})});
    if (!response.ok) throw new Error((await response.json()).error);
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let rest = '';
    for (;;) {
      const {value, done} = await reader.read(); if (done) break;
      const lines = (rest + value).split('\n'); rest = lines.pop();
      for (const line of lines) if (line) handle(JSON.parse(line));
    }
  } catch (error) {
    if (control.signal.aborted) answer.note = 'Respuesta detenida.';
    else failure = error instanceof TypeError ? 'El chat no responde. Comprueba que sigue abierto.' : error.message;
  }
  running = null; if (brain) brain.slow = false; document.body.classList.remove('busy'); $('send').setAttribute('aria-label', 'Enviar');
  if (answer.content.trim()) {
    chat.messages.push({role: 'assistant', content: answer.content, thoughtSeconds: answer.thoughtSeconds, note: answer.note});
    paint(view, answer);
  } else {      // Nothing was said: give the text back instead of keeping half a turn.
    chat.messages.pop(); question.remove(); view.remove(); if (!$('input').value) { $('input').value = text; grow(); }
    if (!chat.messages.length) { chats = chats.filter(other => other !== chat); show(null); }
    failure ||= answer.note?.startsWith('Llegué') ? 'Se quedó razonando sin llegar a contestar. Prueba sin Razonar.' : '';
    if (!failure) notice('Detenido. Tu mensaje sigue aquí.');
  }
  if (failure) notice(failure, true);
  save(); drawHistory(); update(); rest(); state();
}

function grow() { const e = $('input'); e.style.height = 'auto'; e.style.height = e.scrollHeight + 'px'; update(); }
function update() { $('send').disabled = !running && (!$('input').value.trim() || !$('model').value); }
$('input').addEventListener('input', grow);
$('input').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!running) $('composer').requestSubmit(); } });
$('composer').addEventListener('submit', e => {
  e.preventDefault();
  if (running) { fetch('/api/stop', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'}).catch(() => running?.control.abort()); return; }
  const text = $('input').value.trim(); if (!text || !$('model').value) return;
  $('input').value = ''; grow(); ask(text);
});
$('new').onclick = () => show(null);
$('menu').onclick = e => { e.stopPropagation(); $('menu').setAttribute('aria-expanded', String(document.body.classList.toggle('menu'))); };
document.addEventListener('click', e => { if (document.body.classList.contains('menu') && !$('sidebar').contains(e.target)) { document.body.classList.remove('menu'); $('menu').setAttribute('aria-expanded', 'false'); } });
document.addEventListener('keydown', e => { if (e.key === 'Escape') { document.body.classList.remove('menu'); $('menu').setAttribute('aria-expanded', 'false'); } });
$('toggle').onclick = () => $('toggle').setAttribute('aria-pressed', String(!document.body.classList.toggle('no-panel')));
$('think').onclick = () => $('think').setAttribute('aria-pressed', String($('think').getAttribute('aria-pressed') !== 'true'));
const turn = on => { if (brain) brain.turning = on; $('spin').setAttribute('aria-pressed', String(on)); $('spin').textContent = on ? 'Parar giro' : 'Girar'; };
$('spin').onclick = () => turn(!brain.turning);
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches; turn(!calm); if (brain) brain.calm = calm;
$('grow').onclick = () => { const on = document.body.classList.toggle('big'); $('grow').setAttribute('aria-pressed', String(on)); $('grow').textContent = on ? 'Reducir' : 'Ampliar'; };
$('step').oninput = () => {
  const at = Number($('step').value), {frame, lit} = frames[at], words = from => from.map(f => f.text).join('').replace(/\s+/g, ' ');
  phase(frames[at].phase); $('phase').textContent = 'Repasando';
  display(frame, lit, true); drawPulse(frames, at);
  $('word').replaceChildren(words(frames.slice(Math.max(0, at - 6), at)), ' ', element('mark', '', frames[at].text.trim() || '␣'), /^\s/.test(frames[at + 1]?.text || '') ? ' ' : '', words(frames.slice(at + 1, at + 7)));
};

let models = [];
function modelChanged() {
  const model = models.find(m => m.id === $('model').value); if (!model) return;
  if (!running && model.layers) brain?.shape(model.layers, model.per_layer);      // at rest, already with its own units
  $('think').hidden = Boolean(model.server); $('where').textContent = model.server
    ? 'Hablas con la Karen de siempre: comparte conversación con WhatsApp.' : 'Este modelo se calcula y se guarda en este equipo.';
  $('think').disabled = !model.optional_thinking; $('think').setAttribute('aria-pressed', String(!model.optional_thinking && !model.server));
  $('think').title = model.optional_thinking ? 'Piensa antes de contestar: tarda más' : 'Este modelo siempre razona'; $('model').title = model.note;
}
$('model').onchange = modelChanged;
async function state() {
  try {
    const value = await (await fetch('/api/state')).json();
    $('gpu').textContent = value.gpu ? `${value.gpu.busy_percent} %` : '—';
    if (value.gpu) $('gpu').title = `${number(value.gpu.free_mib)} de ${number(value.gpu.total_mib)} MiB libres, contando todos los programas`;
    if (!models.length) {
      models = value.models.filter(m => m.available);
      $('model').replaceChildren(...models.map(m => { const o = element('option', '', m.label); o.value = m.id; return o; }));
      if (!models.length) notice('No encuentro ningún modelo en este equipo.', true);
      modelChanged(); update();
    }
  } catch { $('gpu').textContent = '—'; if (!models.length) notice('El chat no responde. Comprueba que sigue abierto.', true); }
}
setInterval(() => { if (!document.hidden) state(); }, 3000);
state(); show(null);
