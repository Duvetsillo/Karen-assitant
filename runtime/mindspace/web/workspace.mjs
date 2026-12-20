const $ = id => document.getElementById(id);
const titles = {karen: 'Karen', aqua: 'Aqua', rebecca: 'Rebecca'};
const states = {queued: 'Pendiente', running: 'Reservada', complete: 'Completada',
  interrupted: 'Reserva vencida', exhausted: 'Intentos agotados', cancelled: 'Cancelada'};
const actionNames = {create: 'Proyecto creado', claim: 'Tarea reservada', finish: 'Resultado guardado',
  release: 'Reserva devuelta', cancel: 'Tarea cancelada', meeting_record: 'Acta guardada'};
const nonce = () => crypto.randomUUID();
let token = '', authenticated = false, selected = null, project, running = false, refreshing = false;
let status, projectList, resultTask, report, lastRender = '';
let proposedPlan;

async function responseFor(path, body) {
  const headers = new Headers();
  if (token) headers.set('Authorization', 'Bearer ' + token);
  if (body) headers.set('Content-Type', 'application/json');
  const response = await fetch(path, {cache: 'no-store', credentials: 'omit',
    method: body ? 'POST' : 'GET', headers, body: body ? JSON.stringify(body) : undefined});
  if (!response.ok) {
    const messages = {400: 'Revisa los campos de la solicitud.', 401: 'Introduce la clave de operador.',
      403: 'Guardian bloqueó la operación.', 404: 'El proyecto ya no está disponible.',
      409: 'La tarea cambió de estado o tiene dependencias pendientes.',
      503: 'El servicio o Guardian no está disponible.'};
    throw Object.assign(new Error(messages[response.status] || 'No se pudo completar la operación.'), {status: response.status});
  }
  return response;
}

async function api(path, body) { return (await responseFor(path, body)).json(); }

function node(tag, content, className) {
  const element = document.createElement(tag);
  if (content !== null) element.textContent = content;
  if (className) element.className = className;
  return element;
}

function button(label, callback) {
  const element = node('button', label, 'quiet');
  element.type = 'button';
  element.onclick = callback;
  return element;
}

function feedback(message = '') {
  $('feedback').textContent = message;
  $('feedback').hidden = !message;
}

function renderTeam() {
  const speaker = status.active_jobs.find(job => job.space === 'meetings');
  $('meeting-status').textContent = speaker ? titles[speaker.agent] + ' tiene el turno' : 'Sin reunión activa';
  $('team').replaceChildren(...status.agents.map(agent => {
    const item = node('li', null);
    item.dataset.agent = agent.id;
    const detail = node('div', null);
    const assigned = project?.tasks.filter(task => task.agent === agent.id) || [];
    const latest = assigned.find(task => task.state === 'running') || assigned.at(-1);
    $('map-' + agent.id).textContent = latest ? states[latest.state] : 'Puesto habitual';
    const live = status.active_jobs.find(job => job.agent === agent.id);
    const label = live?.node ? 'Ejecutando en ' + live.node : live ? 'Conversación activa' : agent.can_chat ? 'Disponible para conversar'
      : agent.state === 'suspended' ? 'Suspendida' : 'Sin conexión de inferencia';
    detail.append(node('strong', agent.name), node('p', label));
    if (latest) detail.append(node('p', states[latest.state] + ' · ' + latest.context));
    item.append(node('span', null, 'person-dot'), detail);
    return item;
  }));
}

function renderHistory() {
  const format = new Intl.DateTimeFormat('es', {dateStyle: 'short', timeStyle: 'short'});
  $('events').replaceChildren(...project.events.slice().reverse().map(event => {
    const name = titles[event.actor] || event.actor;
    const task = project.tasks.find(row => row.id === event.task);
    const label = [actionNames[event.action], name, task?.context].filter(Boolean).join(' · ');
    const line = node('li', label + ' ');
    const time = new Date(event.at * 1000);
    const stamp = node('time', format.format(time));
    stamp.dateTime = time.toISOString();
    line.append(stamp);
    return line;
  }));
}

function localVoice() {
  return window.speechSynthesis?.getVoices().find(voice => voice.localService && /^es(?:-|_)/i.test(voice.lang));
}

function renderReport() {
  report = null;
  const final = project.tasks.at(-1);
  if (project.synthetic_finance && final?.state === 'complete') {
    try {
      const parsed = JSON.parse(final.result);
      if (typeof parsed.report === 'string' && parsed.currency === 'DOP' && parsed.net.length === 2 &&
          parsed.months.length === 2 && parsed.net.every(value => Number.isFinite(Number(value)))) report = parsed;
    } catch { /* Malformed text stays in the project history. */ }
  }
  $('report').hidden = !report;
  $('listen').hidden = !report || !localVoice();
  if (!report) return;
  $('report-text').textContent = report.report;
  const max = Math.max(1, ...report.net.map(Number));
  $('chart').replaceChildren(...report.months.map((month, index) => {
    const row = node('div', null, 'chart-row');
    const meter = node('meter', null);
    meter.min = 0;
    meter.max = max;
    meter.value = Number(report.net[index]);
    meter.setAttribute('aria-label', month);
    row.append(node('span', month), meter, node('span', 'DOP ' + report.net[index]));
    return row;
  }));
}

function render() {
  const stopped = !status.guardian.online || status.guardian.stopped;
  $('connection').textContent = !status.guardian.online ? 'Guardian sin conexión'
    : stopped ? 'Guardian detenido' : 'Guardian conectado';
  $('connection').dataset.online = String(!stopped);
  $('emergency-stop').hidden = stopped;
  const fingerprint = JSON.stringify([status.agents, status.active_jobs, stopped,
    status.execution?.online, status.execution?.revoked, projectList, project]);
  if (fingerprint === lastRender) return;
  lastRender = fingerprint;
  renderTeam();
  $('new-project').disabled = stopped;
  $('new-meeting').disabled = stopped;
  $('save-plan').disabled = stopped;
  $('observe-device').disabled = stopped;
  $('start-demo').disabled = stopped;
  $('projects').replaceChildren(...projectList.map(item => {
    const entry = node('li', null);
    const control = button('', () => perform(async () => {
      selected = item.id;
      await refresh();
    }));
    if (item.id === selected) control.setAttribute('aria-current', 'true');
    control.append(node('strong', item.objective), node('span', item.completed + '/' + item.total));
    entry.append(control);
    return entry;
  }));
  $('empty').hidden = Boolean(project);
  $('selection').hidden = !project;
  if (!project) return;
  $('project-title').textContent = project.objective;
  const meeting = project.meeting;
  $('project-kind').textContent = meeting ? 'Reunión de trabajo'
    : project.synthetic_finance ? 'Ensayo financiero · Datos sintéticos' : 'Proyecto de operador';
  $('meeting-detail').hidden = !meeting;
  if (meeting) {
    $('meeting-agenda').replaceChildren(...meeting.agenda.map(item => node('li', item)));
    $('meeting-budget').textContent = meeting.seconds + ' s · ' + meeting.tokens + ' tokens de salida como máximo' +
      (meeting.elapsed ? ' · Tiempo agotado' : '');
    $('add-record').hidden = stopped || Boolean(meeting.record) || project.tasks.some(task => task.state !== 'complete');
    $('meeting-record').hidden = !meeting.record;
    if (meeting.record) {
      const {summary, decisions, actions} = meeting.record;
      $('meeting-record').textContent = [summary, ...decisions.map(item => 'Decisión · ' + item),
        ...actions.map(item => 'Acción · ' + item)].join('\n');
    }
  }
  const next = project.tasks.find(task => task.state !== 'complete');
  $('step').hidden = !project.synthetic_finance || !next || ['cancelled', 'exhausted'].includes(next.state);
  $('step').disabled = stopped || next?.state === 'running';
  $('run-plan').hidden = project.synthetic_finance || meeting?.elapsed || !status.execution?.online ||
    status.execution?.revoked || !project.tasks.some(task => ['queued', 'interrupted'].includes(task.state));
  $('run-plan').disabled = stopped;
  $('tasks').replaceChildren(...project.tasks.map(task => {
    const row = node('li', null);
    const heading = node('div', null, 'task-heading');
    heading.dataset.agent = task.agent;
    heading.append(node('strong', task.context), node('span', titles[task.agent]), node('small', states[task.state]));
    row.append(heading, node('p', task.expected));
    const run = project.executions?.findLast(entry => entry.task === task.id);
    if (run?.duration != null) {
      const reading = [run.node, run.duration.toFixed(1) + ' s'];
      if (run.output_tokens != null) reading.push(run.output_tokens + ' tokens de salida');
      if (run.failure === 'output_limit') reading.push('Límite de salida. Requiere revisión');
      row.append(node('p', reading.join(' · ')));
    }
    if (task.state === 'complete' && !project.synthetic_finance) row.append(node('p', task.result));
    if (['queued', 'running', 'interrupted', 'exhausted'].includes(task.state)) {
      const controls = node('div', null, 'actions');
      if (!project.synthetic_finance && !stopped && !meeting?.elapsed) {
        if (['queued', 'interrupted'].includes(task.state)) controls.append(button('Reservar tarea', () => sendTask('claim', task)));
        if (['queued', 'interrupted'].includes(task.state) && status.execution?.online && !status.execution?.revoked) {
          controls.append(button('Enviar al ejecutor', () => perform(async () => {
            await api('/api/execution', {project: selected, task: task.id});
            await refresh();
            feedback('Tarea en la cola de ejecución.');
          })));
        }
        if (task.state === 'running') controls.append(button('Registrar resultado', () => {
          resultTask = task;
          $('result-form').reset();
          $('result-dialog').showModal();
        }));
      }
      if (status.guardian.online) controls.append(button('Cancelar tarea', () => sendTask('cancel', task)));
      if (controls.childElementCount) row.append(controls);
    }
    return row;
  }));
  renderHistory();
  renderReport();
}

async function refresh(preferred) {
  const [snapshot, list] = await Promise.all([api('/api/snapshot'), api('/api/projects')]);
  status = snapshot;
  projectList = list.projects;
  selected = preferred || selected || projectList[0]?.id || null;
  project = selected ? await api('/api/project?id=' + encodeURIComponent(selected)) : null;
  authenticated = true;
  $('sign-in').hidden = true;
  $('workspace').hidden = false;
  render();
}

async function perform(operation) {
  if (running || refreshing) return;
  running = true;
  $('workspace').setAttribute('aria-busy', 'true');
  feedback();
  try { await operation(); }
  catch (error) { feedback(error.message); }
  finally {
    running = false;
    $('workspace').removeAttribute('aria-busy');
  }
}

async function connect() {
  try { await refresh(); }
  catch (error) {
    $('connection').dataset.online = 'false';
    $('connection').textContent = 'Sin conexión';
    $('sign-in').hidden = error.status !== 401;
    feedback(error.status === 401 && !token ? '' : error.message);
  }
}

function sendTask(action, task, extra = {}, done) {
  return perform(async () => {
    await api('/api/project', {id: nonce(), project: selected, action,
      actor: action === 'cancel' ? project.coordinator : task.agent, recipient: task.agent, task: task.id, ...extra});
    done?.();
    await refresh();
  });
}

$('sign-in').onsubmit = event => {
  event.preventDefault();
  token = $('operator').value.trim();
  $('operator').value = '';
  connect();
};
$('start-demo').onclick = () => perform(async () => {
  const demo = await api('/api/workspace/demo', {id: nonce(), project: nonce(), action: 'create'});
  await refresh(demo.id);
});
$('step').onclick = () => perform(async () => {
  await api('/api/workspace/demo', {id: nonce(), project: selected, action: 'step'});
  await refresh();
});
$('run-plan').onclick = () => perform(async () => {
  await api('/api/execution', {project: selected});
  await refresh();
  feedback('Se enviaron las tareas pendientes al ejecutor.');
});
$('emergency-stop').onclick = () => {
  if (!window.confirm('¿Detener las operaciones de Mindspace en esta instancia?')) return;
  perform(async () => {
    await api('/api/stop', {});
    await refresh();
  });
};
$('new-project').onclick = () => {
  $('project-form').reset();
  $('project-dialog').showModal();
};
$('plan-text').oninput = () => {
  proposedPlan = undefined;
  $('plan-preview').hidden = true;
};
$('plan-preview-form').onsubmit = event => {
  event.preventDefault();
  perform(async () => {
    const text = $('plan-text').value.trim();
    const plan = await api('/api/plan/preview', {text});
    if (text !== $('plan-text').value.trim()) return;
    proposedPlan = {...plan, text, id: nonce(), project: nonce()};
    $('plan-preview').hidden = false;
    $('plan-answer').textContent = plan.answer || plan.reason + ' · ' + plan.agents.map(agent => titles[agent]).join(' → ');
    $('save-plan').hidden = plan.level === 0;
  });
};
$('save-plan').onclick = () => perform(async () => {
  const {text, level, id, project} = proposedPlan;
  const saved = await api('/api/plan', {text, level, id, project});
  $('plan-preview-form').reset();
  $('plan-preview').hidden = true;
  proposedPlan = undefined;
  await refresh(saved.id);
});
$('close-project').onclick = () => $('project-dialog').close();
$('close-result').onclick = () => $('result-dialog').close();
const lines = id => $(id).value.split('\n').map(item => item.trim()).filter(Boolean);
$('new-meeting').onclick = () => {
  $('meeting-form').reset();
  $('meeting-dialog').showModal();
};
$('close-meeting').onclick = () => $('meeting-dialog').close();
$('meeting-form').onsubmit = event => {
  event.preventDefault();
  perform(async () => {
    const meeting = await api('/api/meeting', {id: nonce(), project: nonce(), objective: $('meeting-objective').value.trim(),
      participants: ['rebecca', 'aqua', 'karen'], agenda: lines('meeting-items'), seconds: Number($('meeting-seconds').value)});
    $('meeting-dialog').close();
    await refresh(meeting.id);
  });
};
$('add-record').onclick = () => {
  $('record-form').reset();
  $('record-dialog').showModal();
};
$('close-record').onclick = () => $('record-dialog').close();
$('record-form').onsubmit = event => {
  event.preventDefault();
  perform(async () => {
    await api('/api/project', {id: nonce(), project: selected, action: 'meeting_record', actor: project.coordinator,
      recipient: project.coordinator, summary: $('record-summary').value.trim(),
      decisions: lines('record-decisions'), actions: lines('record-actions')});
    $('record-dialog').close();
    await refresh();
  });
};
$('project-form').onsubmit = event => {
  event.preventDefault();
  perform(async () => {
    const id = nonce();
    await api('/api/project', {id: nonce(), project: id, action: 'create', actor: 'karen', recipient: 'karen',
      objective: $('objective').value.trim(), tasks: [{id: nonce(), agent: $('assignee').value,
        context: $('task-context').value.trim(), expected: $('expected').value.trim(), depends_on: [], priority: 2, seconds: 300}]});
    $('project-dialog').close();
    await refresh(id);
  });
};
$('result-form').onsubmit = event => {
  event.preventDefault();
  const claim = project.events.findLast(item => item.task === resultTask.id && item.action === 'claim');
  sendTask('finish', resultTask, {claim: claim.id, result: $('result-text').value.trim()}, () => $('result-dialog').close());
};
$('download').onclick = () => perform(async () => {
  if (!report) return;
  const format = $('export-format').value;
  const blob = format === 'txt' ? new Blob([report.report + '\n'], {type: 'text/plain;charset=utf-8'})
    : await (await responseFor('/api/project/report?' + new URLSearchParams({id: selected, format}))).blob();
  const url = URL.createObjectURL(blob);
  const link = node('a', null);
  link.href = url;
  link.download = 'informe-sintetico.' + format;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

async function listDevices() {
  const result = await api('/api/devices');
  const labels = {observed: 'Observado', offline: 'Apagado', stale: 'Lectura vencida', unverified: 'Pendiente de verificación'};
  $('devices').replaceChildren(...result.devices.map(device => {
    const row = node('li', device.name + ' · ' + labels[device.availability]);
    if (device.source === 'proxmox-ssh') {
      const checked = new Date(device.verified_at * 1000).toLocaleString('es', {dateStyle: 'short', timeStyle: 'short'});
      row.append(node('p', 'Proxmox · ' + checked), node('small', device.addresses.join(', ') || 'Sin dirección observada'));
    }
    return row;
  }));
  if (!result.devices.length) $('devices').append(node('li', 'Sin dispositivos registrados'));
}
$('devices-panel').ontoggle = () => {
  if ($('devices-panel').open) perform(listDevices);
};
$('observe-device').onclick = () => perform(async () => {
  await api('/api/devices', {action: 'observe-local'});
  await listDevices();
});
$('integrations-panel').ontoggle = () => {
  if (!$('integrations-panel').open) return;
  perform(async () => {
    const result = await api('/api/integrations');
    $('integrations').replaceChildren(...result.integrations.map(item => {
      const row = node('li', null);
      const scope = item.evidence === 'sin_enlace' ? 'Sin enlace' : item.capability + ' · Conexión sin verificar aquí';
      row.append(node('strong', item.name), node('p', scope), node('small', item.limit));
      return row;
    }));
  });
};
$('listen').onclick = () => {
  const voice = localVoice();
  if (!report || !voice) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(report.report);
  utterance.voice = voice;
  utterance.lang = voice.lang;
  window.speechSynthesis.speak(utterance);
};
window.speechSynthesis?.addEventListener('voiceschanged', () => { $('listen').hidden = !report || !localVoice(); });

async function updateVisible() {
  if (document.hidden || running || refreshing || !authenticated) return;
  refreshing = true;
  try { await refresh(); }
  catch (error) {
    $('connection').dataset.online = 'false';
    $('connection').textContent = 'Sin conexión';
    $('emergency-stop').hidden = true;
    $('new-project').disabled = $('new-meeting').disabled = $('start-demo').disabled = $('step').disabled = true;
    $('save-plan').disabled = true;
    $('observe-device').disabled = true;
    $('run-plan').disabled = true;
    lastRender = '';
    feedback(error.message);
  } finally { refreshing = false; }
}

document.addEventListener('visibilitychange', updateVisible);
setInterval(updateVisible, 8000);
connect();
