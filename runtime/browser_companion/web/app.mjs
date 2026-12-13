const $ = id => document.getElementById(id);
const root = location.pathname.startsWith('/browser/') ? '/browser' : '';
let key = '', cursor = 0, correction = '', currentQuery = '', session = 0;
const date = value => value ? new Date(typeof value === 'number' ? value * 1000 : value).toLocaleString() : 'ninguna';
function element(tag, text, className) {
  const value = document.createElement(tag); value.textContent = text;
  if (className) value.className = className;
  return value;
}
async function api(path, body) {
  const response = await fetch(root + path, {method: body ? 'POST' : 'GET', cache: 'no-store', credentials: 'omit',
    headers: {Authorization: 'Bearer ' + key, 'Content-Type': 'application/json'},
    body: body ? JSON.stringify(body) : undefined});
  if (!response.ok) throw new Error(response.status === 403 ? 'Acceso no autorizado; revisa la clave de operador.' : 'Consulta bloqueada o servicio no disponible.');
  return response.json();
}
function action(label, callback, danger = false) {
  const button = element('button', label, danger ? 'danger' : ''); button.type = 'button';
  button.onclick = async () => {
    button.disabled = true;
    try { await callback(); } catch (error) { $('message').textContent = error.message; }
    finally { button.disabled = false; }
  };
  return button;
}
async function load(append = false) {
  const turn = session;
  const value = await api('/api/digital?after=' + (append ? cursor : 0) + '&query=' + encodeURIComponent(currentQuery));
  if (!key || turn !== session) return;
  cursor = value.cursor;
  $('summary').textContent = value.count + ' registros · ' + (value.stopped ? 'CAPTURA DETENIDA' : 'Guardian local activo');
  $('limits').textContent = 'Retención servidor: ' + value.retention_days + ' días. Análisis sobre los últimos ' + value.analysis_sample + ' registros, máximo500. Sugerencias deterministas, sin inferencia.';
  for (const id of ['research', 'recommendations', 'devices']) $(id).replaceChildren();
  if (!append) $('resources').replaceChildren();
  $('correct-project').replaceChildren(element('option', 'Sin asignar'));
  $('correct-project').firstChild.value = '';
  for (const project of value.projects) { const option = element('option', project.label); option.value = project.id; $('correct-project').append(option); }
  for (const row of value.research) {
    const card = element('article', '', 'card'); card.append(element('h3', row.topic),
      element('p', row.count + ' fuentes · ' + row.days + ' días · ' + row.interest + ' · ' + row.state.replaceAll('_', ' ')),
      element('p', 'Proyectos: ' + (row.projects.map(p => p.label + ' (' + p.basis + ')').join('; ') || 'sin relación confirmada')));
    if (row.purchase_hypothesis) card.append(element('p', row.purchase_hypothesis, 'hypothesis'));
    card.append(element('small', 'Evidencia: ' + row.evidence.join(', '))); $('research').append(card);
  }
  for (const row of value.recommendations) {
    const card = element('article', '', 'card'); card.append(element('h3', row.topic + ': ' + row.suggestion), element('p', row.reason), element('small', 'Hipótesis · Fuentes: ' + row.evidence.join(', '))); $('recommendations').append(card);
  }
  for (const row of value.devices) {
    const card = element('article', '', 'card'); card.append(element('h3', row.label || row.id),
      element('p', (row.revoked ? 'Revocado' : row.connected ? 'Sincronización reciente; no acredita presencia continua' : 'Sin señal reciente') + ' · Última: ' + date(row.last_sync)),
      element('p', 'Consentimiento: ' + Boolean(row.consent) + ' · Permisos: ' + (row.scopes || []).join(', ')),
      element('p', 'Dominios: ' + (row.domains || []).join(', ') + ' · Caduca: ' + date(row.expires)));
    if (!row.revoked) card.append(action('Revocar y eliminar datos de este navegador', async () => { await api('/api/revoke', {id: row.id}); await load(); }, true));
    $('devices').append(card);
  }
  for (const row of value.records) {
    const card = element('article', '', 'card'); const link = element('a', row.title || row.url);
    link.href = row.url; link.target = '_blank'; link.rel = 'noopener noreferrer nofollow';
    card.append(link, element('p', row.url), element('p', date(row.at) + ' · ' + row.kind + ' · Fuente: navegador ' + row.device),
      element('p', row.query ? 'Consulta reportada: ' + row.query : 'Sin consulta de búsqueda'),
      element('small', 'ID de evidencia: ' + row.id));
    const controls = element('div', '', 'controls');
    controls.append(action('Corregir', () => {
      correction = row.id; $('correct-title').value = row.title; $('correct-project').value = row.project;
      $('editor').hidden = false; $('correct-title').focus();
    }), action('Preparar memoria', async () => {
      const record = await api('/api/memory-review?id=' + row.id);
      $('review-text').textContent = JSON.stringify(record, null, 2); $('review').hidden = false;
    }), action('Eliminar registro', async () => {
      await api('/api/delete', {id: row.id}); $('review').hidden = true; $('review-text').textContent = ''; await load();
    }, true));
    card.append(controls); $('resources').append(card);
  }
  for (const id of ['research', 'recommendations', 'devices', 'resources']) {
    if (!$(id).children.length) $(id).append(element('p', 'Sin datos autorizados para mostrar.', 'quiet'));
  }
  $('more').hidden = !value.has_more;
}
$('login').onsubmit = async event => {
  event.preventDefault(); key = $('key').value.trim();
  try { await load(); $('key').value = ''; $('login').hidden = true; $('workspace').hidden = false; $('logout').hidden = false; $('message').textContent = ''; }
  catch (error) { key = ''; $('message').textContent = error.message; }
};
$('logout').onclick = () => {
  session++; key = ''; correction = ''; cursor = 0; $('workspace').hidden = true; $('logout').hidden = true; $('login').hidden = false;
  for (const id of ['research', 'recommendations', 'devices', 'resources']) $(id).replaceChildren();
  $('review-text').textContent = ''; $('review').hidden = true; $('editor').hidden = true;
  $('correct-title').value = ''; $('query').value = ''; currentQuery = ''; $('key').focus();
};
$('refresh').onclick = () => load().catch(error => { $('message').textContent = error.message; });
$('search').onsubmit = event => { event.preventDefault(); currentQuery = $('query').value.trim(); $('refresh').click(); };
$('more').onclick = () => load(true).catch(error => { $('message').textContent = error.message; });
$('stop').onclick = async () => {
  try { await api('/api/stop', {}); await load(); } catch (error) { $('message').textContent = error.message; }
};
$('correction').onsubmit = async event => {
  event.preventDefault();
  try { await api('/api/correct', {id: correction, title: $('correct-title').value, project: $('correct-project').value}); $('editor').hidden = true; await load(); }
  catch (error) { $('message').textContent = error.message; }
};
