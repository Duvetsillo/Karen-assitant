const $ = id => document.getElementById(id);
const domainLabel = domains => domains.map(domain => domain === '@public-filtered'
  ? 'Todos los dominios públicos HTTPS, salvo exclusiones sensibles y workspaces privados' : domain).join(', ');
let preview = [];
async function call(message) {
  const result = await chrome.runtime.sendMessage(message);
  if (!result?.ok) throw new Error(result?.error || 'Servicio de extensión no disponible.');
  return result.value;
}
async function refresh() {
  const s = await call({type: 'state'});
  $('status').textContent = 'Modo: ' + s.mode + (s.consent && s.hasKey ? ' · Consentimiento activo' : ' · Sin captura autorizada');
  $('mode').value = s.mode; $('endpoint').value = s.endpoint; $('days').value = s.days;
  $('excluded').value = s.excluded.join('\n');
  $('domains').textContent = 'Dominios: ' + (domainLabel(s.domains) || 'ninguno');
  $('queue').textContent = (s.queue.length + s.importTx.rows.length) + '/200 en cola · Última sincronización: ' + (s.lastSync ? new Date(s.lastSync).toLocaleString() : 'ninguna');
  const job = s.importTx.job;
  $('import-state').textContent = job ? job.status + ' · Páginas revisadas: ' + job.scanned + ' · Descartes: ' + job.filtered + ' · Preparadas: ' + job.produced + ' · Ventanas: ' + (job.windowsDone || 0) + ' · ' + job.notice : 'Sin importación retrospectiva.';
  if (s.notice) $('message').textContent = s.notice;
}
function action(id, task) {
  $(id).onclick = async () => {
    $(id).disabled = true; $('message').textContent = '';
    try { await task(); await refresh(); }
    catch (error) { $('message').textContent = error.message; }
    finally { $(id).disabled = id === 'save' && !preview.length; }
  };
}
function show(rows) {
  preview = rows; $('preview').replaceChildren();
  rows.forEach((row, index) => {
    const label = document.createElement('label'), check = document.createElement('input'), text = document.createElement('span');
    check.type = 'checkbox'; check.dataset.index = index; check.className = 'selected';
    text.textContent = row.title + '\n' + row.url + (row.query ? '\nBúsqueda: ' + row.query : '');
    label.className = 'check'; label.append(check, text); $('preview').append(label);
  });
  $('save').disabled = !rows.length;
  if (!rows.length) $('message').textContent = 'Sin resultados autorizados.';
}
async function authorizeEndpoint() {
  const target = new URL($('endpoint').value);
  const origin = target.protocol + '//' + target.hostname + '/*';
  // The loopback bridge is declared at installation. LAN remains an optional grant.
  if (target.hostname !== '127.0.0.1' && !(await chrome.permissions.request({origins: [origin]}))) throw new Error('Destino no autorizado por el navegador.');
}
action('inspect', async () => {
  await authorizeEndpoint();
  const grant = await call({type: 'inspect', endpoint: $('endpoint').value, key: $('key').value.trim()});
  $('grant').textContent = 'Dominios: ' + domainLabel(grant.domains) + ' · Fuentes: ' + grant.scopes.join(', ') + ' · Caduca: ' + new Date(grant.expires * 1000).toLocaleString() + (grant.retention_days ? ' · Datos retenidos: ' + grant.retention_days + ' días desde su recepción.' : '');
  $('history-window').disabled = grant.policy !== 2 || !grant.scopes.includes('history');
  $('memory').disabled = grant.policy !== 2;
  $('connect').disabled = false; $('consent').checked = false;
});
action('connect', async () => {
  if (!$('consent').checked) throw new Error('Marca tu consentimiento explícito.');
  if ($('history-window').value !== 'none' && !(await chrome.permissions.request({permissions: ['history']}))) throw new Error('Permiso de historial rechazado.');
  await call({type: 'connect', endpoint: $('endpoint').value, key: $('key').value.trim(), consent: true,
    historyWindow: $('history-window').value, memory: $('memory').checked});
  $('key').value = ''; $('message').textContent = 'Conectado. Captura manual; no se importó historial.';
});
for (const id of ['key', 'endpoint']) $(id).onchange = () => {
  $('connect').disabled = true; $('consent').checked = false;
};
action('settings', async () => {
  if ($('mode').value === 'history' && !(await chrome.permissions.request({permissions: ['history']}))) throw new Error('Permiso de historial rechazado.');
  await call({type: 'settings', mode: $('mode').value, days: Number($('days').value), excluded: $('excluded').value.split('\n').map(s => s.trim().toLowerCase()).filter(Boolean)});
  preview = []; $('preview').replaceChildren(); $('save').disabled = true;
});
action('current', async () => show((await call({type: 'preview-tab'})).rows));
action('prepare', async () => show((await call({type: 'preview-manual', url: $('url').value, title: $('title').value})).rows));
action('bookmarks', async () => {
  if (!(await chrome.permissions.request({permissions: ['bookmarks']}))) throw new Error('Permiso de marcadores rechazado.');
  show((await call({type: 'bookmarks', query: $('bookmark-query').value})).rows);
});
action('save', async () => {
  const rows = [...document.querySelectorAll('.selected:checked')].map(box => preview[Number(box.dataset.index)]);
  const result = await call({type: 'enqueue', rows});
  $('message').textContent = result.added + ' guardados; ' + result.filtered + ' filtrados.';
  show([]); $('message').textContent = result.added + ' guardados; ' + result.filtered + ' filtrados.';
});
action('sync', async () => { const r = await call({type: 'sync'}); $('message').textContent = r.acknowledged.length + ' confirmados por el servidor.'; });
action('start-import', async () => { const r = await call({type: 'start-import'}); $('message').textContent = 'Importación iniciada; ' + r.acknowledged.length + ' confirmados en este lote.'; });
action('clear', async () => { await call({type: 'clear-queue'}); $('message').textContent = 'Cola local eliminada; los registros ya sincronizados se gestionan en Actividad digital.'; });
action('revoke', async () => { await call({type: 'revoke'}); $('message').textContent = 'Revocación remota confirmada y datos del dispositivo eliminados.'; });
refresh().catch(() => { $('message').textContent = 'No se pudo iniciar la extensión.'; });
