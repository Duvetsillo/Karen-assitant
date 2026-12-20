'use strict';
const $ = id => document.getElementById(id);
let accessToken = '', selected = 'karen', room = 'central', snapshot, activeId, refreshing = false;
let connected = false;
let epoch = 0;
let residentKey = '', roomsKey = '';
const stateNames = {disconnected:'Desconectada', configured:'Puente configurado', suspended:'Suspendida'};
const descriptions = {
  central:'Un punto de encuentro para las tres inteligencias.',
  'karen-room':'Un estudio sereno para organizar información y conversar con Karen.',
  'aqua-lab':'Laboratorio creativo. La integración y el avatar 3D de Aqua siguen pendientes.',
  'rebecca-workshop':'Taller de ingeniería. La integración de Rebecca sigue pendiente.',
  archive:'El archivo común está reservado para la siguiente fase de memoria. No copia tus notas.',
  control:'Guardian conserva la autoridad sobre las operaciones. La autonomía permanece desactivada.'
};
function announce(message) { $('feedback').textContent = message; }
async function api(path, body) {
  const response = await fetch(path, {
    method:body === undefined ? 'GET':'POST', cache:'no-store', credentials:'omit',
    headers:{...(accessToken ? {Authorization:'Bearer '+accessToken} : {}), 'Content-Type':'application/json'},
    body:body === undefined ? undefined:JSON.stringify(body)
  });
  if (!response.ok) {
    const names = {401:'La clave no es válida. Inicia sesión de nuevo.',
      400:'Revisa el mensaje y vuelve a intentarlo.', 403:'Esta operación no está habilitada.',
      429:'Ya hay una respuesta pendiente. Espera o cancélala.',
      503:'Guardian o el servicio de inteligencia no está disponible. Las operaciones permanecen bloqueadas.'};
    throw new Error(names[response.status] || 'No se pudo completar la solicitud.');
  }
  return response.json();
}
function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}
function paintSnapshot() {
  const current = snapshot.agents.find(agent => agent.id === selected);
  $('connection').textContent = !snapshot.guardian.online ? 'Guardian sin conexión':
    snapshot.guardian.stopped ? 'Mindspace detenido':'Guardian conectado';
  $('security-state').textContent = snapshot.guardian.stopped ? 'Operaciones bloqueadas.':'Sin herramientas externas habilitadas.';
  $('stop').disabled = snapshot.guardian.stopped;
  const nextResidentKey = JSON.stringify([selected, snapshot.agents.map(a => [a.id,a.state,a.room])]);
  const nextRoomsKey = JSON.stringify([room, snapshot.agents.map(a => [a.id,a.room])]);
  const focusedResident = document.activeElement?.dataset.agent;
  const focusedRoom = document.activeElement?.dataset.room;
  if (residentKey !== nextResidentKey) $('residents').replaceChildren(...snapshot.agents.map(agent => {
    const button = node('button', undefined, 'resident');
    button.dataset.agent = agent.id;
    button.setAttribute('aria-pressed', String(agent.id === selected));
    button.append(node('strong', agent.name), node('span', stateNames[agent.state]));
    button.onclick = () => { selected = agent.id; activeId = undefined; paintSnapshot(); refreshHistory().catch(error => announce(error.message)); };
    return button;
  }));
  if (roomsKey !== nextRoomsKey) $('rooms').replaceChildren(...snapshot.rooms.map(item => {
    const button = node('button', item.name, 'room');
    button.dataset.room = item.id;
    button.setAttribute('aria-pressed', String(item.id === room));
    const occupants = snapshot.agents.filter(a => a.room === item.id).map(a => a.name).join(', ');
    button.append(node('span', occupants || 'Sin habitantes ubicados'));
    button.onclick = () => { room = item.id; paintSnapshot(); };
    return button;
  }));
  residentKey = nextResidentKey; roomsKey = nextRoomsKey;
  if (focusedResident) document.querySelector(`[data-agent="${focusedResident}"]`)?.focus({preventScroll:true});
  if (focusedRoom) document.querySelector(`[data-room="${focusedRoom}"]`)?.focus({preventScroll:true});
  $('room-name').textContent = snapshot.rooms.find(item => item.id === room).name;
  $('room-description').textContent = descriptions[room];
  $('move').textContent = 'Ubicar a '+current.name+' aquí';
  $('chat-title').textContent = current.name;
  $('agent-state').textContent = stateNames[current.state];
  $('limitations').textContent = current.integration === 'pending' ?
    'Integración pendiente. Su identidad y sus datos originales se conservan en su aplicación.':
    'Canal de texto limitado. La memoria operativa, la voz y las herramientas siguen en Karen original.';
  const execution = snapshot.active_jobs?.find(job => job.agent === selected && job.activity === 'resident.text');
  if (execution) $('limitations').textContent = execution.task+' · '+execution.project+' · Nodo '+execution.node;
  $('send').textContent = 'Enviar a '+current.name;
  $('send').disabled = !current.can_chat || Boolean(activeId);
  $('message').disabled = !current.can_chat;
  $('cancel').hidden = !activeId;
  $('activity').replaceChildren(...snapshot.guardian.audit.slice(0,12).map(event =>
    node('li', (event.agent || 'Administración')+' · '+event.action+' · '+event.decision)));
  window.dispatchEvent(new CustomEvent('mindspace:snapshot', {detail:snapshot}));
}
async function refreshHistory() {
  const agent = selected, version = epoch;
  const rows = await api('/api/history?agent='+agent);
  if (agent !== selected || version !== epoch || !connected) return;
  const history = $('history');
  const atBottom = history.scrollHeight - history.scrollTop - history.clientHeight < 80;
  const children = [];
  activeId = undefined;
  for (const row of rows) {
    const prompt = node('article', undefined, 'turn user');
    prompt.append(node('strong','Tú'), document.createTextNode(row.prompt));
    children.push(prompt);
    if (row.answer) {
      const reply = node('article', undefined, 'turn');
      reply.append(node('strong', snapshot.agents.find(a => a.id === agent).name), document.createTextNode(row.answer));
      children.push(reply);
    }
    if (row.state === 'queued' || row.state === 'running') {
      activeId = row.id;
      children.push(node('p', row.state === 'queued' ? 'En cola…':'Esperando respuesta…', 'turn pending'));
    } else if (row.state !== 'complete') {
      children.push(node('p', row.state === 'cancelled' ? 'Respuesta cancelada.':
        'Respuesta interrumpida o servicio no disponible. Puedes enviar un nuevo mensaje.', 'turn pending'));
    }
  }
  if (!rows.length) children.push(node('p', 'El historial de este canal aparecerá aquí.', 'quiet'));
  history.replaceChildren(...children);
  if (atBottom) history.scrollTop = history.scrollHeight;
  const last = rows.at(-1);
  const metrics = last ? JSON.parse(last.metrics):{};
  $('metrics').textContent = typeof metrics.total_seconds === 'number' ?
    'Duración real: '+metrics.total_seconds.toFixed(2)+' s'+
    (typeof metrics.first_token_seconds === 'number' ? ' · Primer texto: '+metrics.first_token_seconds.toFixed(2)+' s':''):'';
  paintSnapshot();
}
async function refresh() {
  if (!connected || document.hidden || refreshing) return;
  refreshing = true;
  const version = epoch;
  try {
    const next = await api('/api/snapshot');
    if (version !== epoch || !connected) return;
    snapshot = next;
    paintSnapshot();
    await refreshHistory();
  } catch (error) { if (version === epoch) announce(error.message); }
  finally { refreshing = false; }
}
async function login(silent = false) {
  const version = ++epoch;
  try {
    const next = await api('/api/snapshot');
    if (version !== epoch) return;
    snapshot = next; connected = true;
    $('token').value = ''; $('access').hidden = true; $('workspace').hidden = false;
    $('stop').hidden = false; $('logout').hidden = false;
    announce(''); paintSnapshot(); await refreshHistory();
  } catch (error) {
    if (version !== epoch) return;
    accessToken = ''; connected = false;
    if (!silent) announce(error.message);
  }
}
$('login').onsubmit = event => {
  event.preventDefault();
  accessToken = $('token').value;
  login();
};
login(true);
$('chat').onsubmit = async event => {
  event.preventDefault();
  const text = $('message').value.trim();
  if (!text || activeId || $('send').disabled) return;
  $('send').disabled = true;
  try {
    const job = await api('/api/chat', {id:crypto.randomUUID(), agent:selected, text});
    activeId = job.id; $('message').value = ''; announce(''); await refreshHistory();
  } catch (error) { announce(error.message); paintSnapshot(); }
};
$('cancel').onclick = async () => {
  try { await api('/api/cancel', {id:activeId}); announce('Cancelación solicitada.'); await refresh(); }
  catch (error) { announce(error.message); }
};
$('move').onclick = async () => {
  try { await api('/api/presence', {agent:selected, room}); await refresh(); }
  catch (error) { announce(error.message); }
};
$('stop').onclick = async () => {
  try { await api('/api/stop', {}); announce('Mindspace detenido. La administración del servidor debe reactivarlo.'); await refresh(); }
  catch (error) { announce(error.message); }
};
$('logout').onclick = () => {
  window.dispatchEvent(new Event('mindspace:logout'));
  accessToken = ''; connected = false; snapshot = undefined; activeId = undefined; epoch++;
  residentKey = ''; roomsKey = '';
  $('history').replaceChildren(); $('activity').replaceChildren(); $('message').value = '';
  $('metrics').textContent = ''; $('residents').replaceChildren(); $('rooms').replaceChildren();
  $('workspace').hidden = true; $('access').hidden = false; $('stop').hidden = true; $('logout').hidden = true;
  $('connection').textContent = 'Acceso privado'; announce(''); $('token').focus();
};
$('export').onclick = async () => {
  try {
    const data = await api('/api/export');
    const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)], {type:'application/json'}));
    const link = node('a'); link.href = url; link.download = 'mindspace-history.json'; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (error) { announce(error.message); }
};
setInterval(refresh, 2000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });

if(document.getElementById('library-dialog'))import('/v4-library-ui.mjs').then(({installLibrary})=>installLibrary(api)).catch(()=>{document.getElementById('v4-art-state').textContent+=' Catálogo no disponible; recorrido libre.';});

window.addEventListener('mindspace:snapshot', ({detail}) => {
  let status = document.getElementById('replica-state');
  if (!detail.replica) { status?.remove(); return; }
  if (!status) {
    status = document.createElement('p'); status.id = 'replica-state';
    status.className = 'quiet'; status.setAttribute('role', 'status');
    (document.querySelector('.residence .section-heading') ?? document.getElementById('workspace')).after(status);
  }
  const replica = detail.replica;
  const time = replica.last_sync ? new Date(replica.last_sync * 1000).toLocaleTimeString('es') : 'pendiente';
  const text = (detail.guardian.online ? 'Base principal: servidor' : 'Servidor sin conexión; copia local de lectura') +
    ' · réplica: ' + time + ' · pendientes: ' + replica.pending +
    (replica.last_error ? ' · sincronización pendiente' : '') +
    (replica.conflicts ? ' · conflictos: ' + replica.conflicts : '');
  if (status.textContent !== text) status.textContent = text;
});
window.addEventListener('mindspace:logout', () => document.getElementById('replica-state')?.remove());
