import {sanitize, trimQueue} from './privacy.mjs';
import {newJob, scanSlice} from './history.mjs';
import {failureState} from './retry.mjs';

let policy;
const ready = Promise.all([
  fetch(chrome.runtime.getURL('policy.json')).then(response => response.json()),
  chrome.storage.local.setAccessLevel({accessLevel: 'TRUSTED_CONTEXTS'}),
  chrome.storage.session.setAccessLevel({accessLevel: 'TRUSTED_CONTEXTS'})
]).then(([value]) => { policy = value; });
const endpoints = new Set(['https://127.0.0.1:8794', 'https://192.168.100.115:19443']);
const defaults = {mode: 'paused', consent: false, endpoint: 'https://127.0.0.1:8794',
  queue: [], excluded: [], domains: [], scopes: [], days: 7, cursor: 0, lastSync: null,
  expires: null, sourceSince: null, historyWindow: 'none', memoryEnabled: false, progressEnabled: false, retry: {attempts: 0, nextAt: 0}, notice: '',
  importTx: {job: null, rows: []}};
let pending = Promise.resolve();
let syncing = null;
let scanning = null;
const serial = task => {
  const result = pending.then(task);
  pending = result.catch(() => {});
  return result;
};
async function state() {
  await ready;
  let value = await chrome.storage.local.get(defaults);
  // Startup events are not guaranteed before the first reopened extension page.
  // Session credentials must exist before any collection can resume.
  if ((!(await chrome.storage.session.get('key')).key || value.expires && Date.now() / 1000 >= value.expires) && (value.consent || value.mode !== 'paused')) {
    value = {...value, mode: 'paused', consent: false};
    await chrome.storage.local.set({mode: 'paused', consent: false});
    await badge('paused');
  }
  const queue = trimQueue(value.queue, value.days);
  const retained = trimQueue(value.importTx.rows, value.days);
  const importTx = retained.length === value.importTx.rows.length ? value.importTx :
    {rows: retained, job: value.importTx.job ? {...value.importTx.job, status: 'paused_expired', notice: 'Caducaron visitas no enviadas; revisa antes de reiniciar el período.'} : null};
  if (queue.length !== value.queue.length || importTx !== value.importTx) await chrome.storage.local.set({queue, importTx});
  return {...value, queue, importTx};
}

async function badge(mode) {
  await chrome.action.setBadgeText({text: mode === 'paused' ? 'PAU' : mode === 'history' ? 'HIS' : 'MAN'});
  await chrome.action.setTitle({title: 'Karen Browser Companion: ' + mode});
}

async function request(path, body, config) {
  if (!endpoints.has(config.endpoint)) throw new Error('Solo destinos locales autorizados con HTTPS.');
  const {key} = await chrome.storage.session.get('key');
  if (!key) throw new Error('Introduce de nuevo tu clave de dispositivo; no se guarda en disco.');
  const prefix = config.endpoint === 'https://192.168.100.115:19443' ? '/browser' : '';
  let response;
  try { response = await fetch(config.endpoint + prefix + path, {
    method: body ? 'POST' : 'GET', credentials: 'omit', redirect: 'error', cache: 'no-store',
    headers: {Authorization: 'Bearer ' + key, 'Content-Type': 'application/json'},
    body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(10000)
  }); } catch {
    const retry = failureState(0, config.retry?.attempts);
    await chrome.storage.local.set({retry, notice: retry.notice});
    throw new Error(retry.notice);
  }
  if (!response.ok) {
    const retry = failureState(response.status, config.retry?.attempts);
    await chrome.storage.local.set({retry, notice: retry.notice});
    if (retry.authorization || retry.review) {
      await chrome.storage.local.set({mode: 'paused', ...(retry.authorization ? {consent: false} : {})});
      await chrome.alarms.clear('incremental-sync'); await badge('paused');
    }
    throw new Error('Acceso rechazado o servicio no disponible (' + response.status + '). Se conserva la cola.');
  }
  return response.json();
}

async function queueRecords(rawRows) {
  return serial(async () => {
    const config = await state();
    if (!config.consent || config.mode === 'paused') throw new Error('Captura pausada.');
    const queue = [...config.queue];
    let added = 0, filtered = 0;
    for (const raw of rawRows) {
      let row;
      try {
        row = sanitize(raw, config.domains, config.excluded, policy, Date.now(), config.sourceSince);
        if (!config.scopes.includes(row.kind)) throw new Error('Fuente sin permiso.');
      } catch { filtered++; continue; }
      if (queue.some(item => row.kind === 'history' ? item.id === row.id : item.url === row.url && item.query === row.query && item.kind === row.kind && item.at.slice(0, 10) === row.at.slice(0, 10))) continue;
      if (queue.length + config.importTx.rows.length >= policy.max_queue) {
        await chrome.storage.local.set({mode: 'paused'}); await badge('paused');
        throw new Error('Cola llena; sincroniza o elimina datos antes de continuar.');
      }
      queue.push({...row, queued_at: Date.now()}); added++;
    }
    await chrome.storage.local.set({queue});
    return {added, filtered};
  });
}

async function sync(force = false) {
  if (syncing) return syncing;
  syncing = (async () => {
    const config = await state();
    if (!config.consent || config.mode === 'paused') throw new Error('La pausa también detiene la transmisión.');
    if (!force && config.retry.nextAt > Date.now()) return {acknowledged: []};
    const batch = [...config.queue, ...config.importTx.rows].slice(0, policy.max_batch);
    if (!batch.length) return {acknowledged: []};
    const records = batch.map(({queued_at, ...record}) => record);
    const result = await request('/v1/sync', {records}, config);
    if (!Array.isArray(result.acknowledged) || result.acknowledged.some(id => !batch.some(row => row.id === id))) {
      throw new Error('Confirmación inválida; se conserva la cola.');
    }
    await serial(async () => {
      const current = await state();
      const importTx = {...current.importTx, rows: current.importTx.rows.filter(row => !result.acknowledged.includes(row.id))};
      let cursor = current.cursor;
      if (importTx.job?.status === 'complete' && !importTx.rows.length) {
        cursor = Math.max(cursor, importTx.job.end); importTx.job = {...importTx.job, status: 'delivered', notice: 'Período disponible por API sincronizado; la cobertura y exclusiones siguen visibles.'};
      }
      await chrome.storage.local.set({queue: current.queue.filter(row => !result.acknowledged.includes(row.id)), importTx, cursor, lastSync: Date.now(), retry: {attempts: 0, nextAt: 0}, notice: ''});
    });
    return result;
  })();
  try { return await syncing; } finally { syncing = null; }
}

async function historyBatch() {
  if (scanning) return scanning;
  scanning = scanHistory();
  try { return await scanning; } finally { scanning = null; }
}

async function scanHistory() {
  const config = await state();
  if (!config.consent || config.mode !== 'history' || !config.scopes.includes('history')) return;
  if (config.retry.nextAt > Date.now()) return;
  if (!(await chrome.permissions.contains({permissions: ['history']}))) {
    await chrome.storage.local.set({mode: 'paused'}); await badge('paused'); return;
  }
  const existing = config.importTx.job;
  if (existing && !['running', 'delivered'].includes(existing.status)) return;
  const job = existing?.status === 'running' ? existing : newJob(config.cursor || Date.now(), Date.now(), false);
  const capacity = Math.min(100, policy.max_queue - config.queue.length - config.importTx.rows.length);
  if (capacity <= 0) return;
  const filtered = raw => sanitize(raw, config.domains, config.excluded, policy, Date.now(), config.sourceSince);
  const result = await scanSlice(job, chrome.history, config.device, filtered, capacity);
  await serial(async () => {
    const current = await state();
    if (!current.consent || current.mode !== 'history' || current.importTx.job && current.importTx.job.id !== job.id && current.importTx.job.status !== 'delivered') return;
    const rows = [...current.importTx.rows];
    for (const row of result.rows) if (!rows.some(existing => existing.id === row.id)) rows.push({...row, queued_at: Date.now()});
    let next = result.job, cursor = current.cursor;
    if (next.status === 'complete' && !rows.length) { cursor = Math.max(cursor, next.end); next = {...next, status: 'delivered'}; }
    await chrome.storage.local.set({importTx: {job: next, rows}, cursor});
  });
}

async function reportProgress() {
  const config = await state(), job = config.importTx.job;
  if (!config.progressEnabled || !job || !config.consent || config.mode === 'paused' || config.retry.nextAt > Date.now()) return;
  await request('/v1/import-progress', {progress: {job_id: job.id, start: job.start, end: job.end,
    status: job.status, scanned: job.scanned, filtered: job.filtered, prepared: job.produced, windows_done: job.windowsDone || 0}}, config);
}

chrome.alarms.onAlarm.addListener(async alarm => {
  if (alarm.name !== 'incremental-sync') return;
  try { await historyBatch(); for (let batch = 0; batch < 4; batch++) await sync(); await reportProgress(); }
  catch { /* Preserve bounded queue; never log URL, key or page content. */ }
});
chrome.runtime.onInstalled.addListener(async () => {
  const config = await state(); await badge(config.mode);
});
chrome.runtime.onStartup.addListener(async () => {
  await chrome.alarms.clear('incremental-sync');
  await chrome.storage.local.set({mode: 'paused', consent: false}); await badge('paused');
});
chrome.permissions.onRemoved.addListener(async () => {
  await chrome.alarms.clear('incremental-sync');
  await chrome.storage.local.set({mode: 'paused'}); await badge('paused');
});

async function command(message) {
  const config = await state();
  switch (message.type) {
    case 'state': {
      return {...config, hasKey: Boolean((await chrome.storage.session.get('key')).key)};
    }
    case 'inspect':
    case 'connect': {
      if ((message.type === 'connect' && message.consent !== true) || !endpoints.has(message.endpoint) || typeof message.key !== 'string' || message.key.length < 32) {
        throw new Error('Consentimiento explícito y clave individual requeridos.');
      }
      await chrome.storage.session.set({key: message.key});
      // Chromium can omit Origin on privileged GETs. POST preserves strict Origin validation.
      const grant = await request('/v1/status', {}, {...config, endpoint: message.endpoint});
      const scope = JSON.stringify([grant.id, message.endpoint, grant.domains, grant.scopes, grant.expires, grant.policy, grant.retention_days]);
      if (message.type === 'inspect') {
        await chrome.storage.session.set({previewGrant: scope});
        return grant;
      }
      if ((await chrome.storage.session.get('previewGrant')).previewGrant !== scope) {
        throw new Error('Revisa el alcance actual antes de consentir; pudo cambiar.');
      }
      const consent = grant.policy === 2 ? {consent: true, policy: 2, history_window: message.historyWindow || 'none', memory: message.memory === true}
        : {consent: true, policy: policy.version};
      const confirmed = await request('/v1/consent', consent, {...config, endpoint: message.endpoint});
      await chrome.storage.local.set({consent: true, endpoint: message.endpoint, domains: grant.domains, scopes: grant.scopes,
        device: grant.id, mode: 'manual', cursor: Date.now(), notice: '', expires: grant.expires,
        sourceSince: typeof confirmed.history_since === 'number' ? confirmed.history_since * 1000 : null,
        historyWindow: confirmed.history_window || 'none', memoryEnabled: confirmed.memory_enabled === true, progressEnabled: grant.import_progress === true});
      await chrome.alarms.create('incremental-sync', {periodInMinutes: 5});
      await badge('manual'); return {connected: true};
    }
    case 'settings': {
      if (!['paused', 'manual', 'selected', 'history'].includes(message.mode) ||
          !Number.isInteger(message.days) || message.days < 1 || message.days > 30 ||
          !Array.isArray(message.excluded) || message.excluded.length > 50 ||
          message.excluded.some(d => !/^[a-z0-9.-]{1,200}$/.test(d))) throw new Error('Configuración inválida.');
      if (message.mode !== 'paused' && (!config.consent || !(await chrome.storage.session.get('key')).key)) throw new Error('Conecta con consentimiento primero.');
      if (message.mode === 'history' && (!config.scopes.includes('history') || !(await chrome.permissions.contains({permissions: ['history']})))) {
        throw new Error('Historial no autorizado.');
      }
      await serial(async () => {
        const current = await state();
        const queue = trimQueue(current.queue, message.days).filter(row => {
          try { sanitize(row, current.domains, message.excluded, policy, Date.now(), current.sourceSince); return true; }
          catch { return false; }
        });
        const imported = trimQueue(current.importTx.rows, message.days).filter(row => {
          try { sanitize(row, current.domains, message.excluded, policy, Date.now(), current.sourceSince); return true; }
          catch { return false; }
        });
        await chrome.storage.local.set({mode: message.mode, days: message.days, excluded: message.excluded,
          queue, importTx: {...current.importTx, rows: imported}, cursor: current.cursor});
      });
      if (message.mode === 'paused') await chrome.alarms.clear('incremental-sync');
      else await chrome.alarms.create('incremental-sync', {periodInMinutes: 5});
      await badge(message.mode); return {saved: true};
    }
    case 'preview-tab': {
      if (!config.consent || config.mode === 'paused') throw new Error('Captura pausada.');
      const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
      const row = sanitize({url: tab.url, title: tab.title || '', incognito: tab.incognito}, config.domains, config.excluded, policy);
      return {rows: [row]};
    }
    case 'preview-manual': {
      if (!config.consent || config.mode === 'paused') throw new Error('Captura pausada.');
      return {rows: [sanitize({url: message.url, title: message.title, kind: 'manual'}, config.domains, config.excluded, policy)]};
    }
    case 'bookmarks': {
      if (!config.consent || config.mode !== 'selected' || !config.scopes.includes('bookmark') ||
          !(await chrome.permissions.contains({permissions: ['bookmarks']}))) throw new Error('Marcadores no autorizados.');
      if (typeof message.query !== 'string' || message.query.length < 2 || message.query.length > 80) throw new Error('Usa una búsqueda acotada.');
      const rows = await chrome.bookmarks.search({query: message.query});
      return {rows: rows.slice(0, 30).flatMap(row => {
        try { return [sanitize({url: row.url, title: row.title || '', kind: 'bookmark'}, config.domains, config.excluded, policy)]; }
        catch { return []; }
      })};
    }
    case 'enqueue':
      if (!Array.isArray(message.rows) || !message.rows.length || message.rows.length > 25) throw new Error('Selección inválida.');
      return queueRecords(message.rows);
    case 'start-import': {
      if (!config.consent || config.sourceSince === null || config.historyWindow === 'none' ||
          !config.scopes.includes('history') || !(await chrome.permissions.contains({permissions: ['history']}))) {
        throw new Error('Primero autoriza el período y el permiso de historial.');
      }
      if (config.importTx.rows.length) throw new Error('Sincroniza o cancela la importación pendiente antes de iniciar otra.');
      await chrome.storage.local.set({mode: 'history', importTx: {job: newJob(config.sourceSince, Date.now()), rows: []}});
      await badge('history'); await chrome.alarms.create('incremental-sync', {periodInMinutes: 1});
      await historyBatch(); return sync();
    }
    case 'sync':
      await historyBatch(); {const result = await sync(true); await reportProgress(); return result;}
    case 'clear-queue':
      return serial(async () => {
        await chrome.storage.local.set({queue: [], mode: 'paused', importTx: {job: null, rows: []}});
        await chrome.alarms.clear('incremental-sync'); await badge('paused'); return {cleared: true};
      });
    case 'revoke': {
      await chrome.alarms.clear('incremental-sync');
      await chrome.storage.local.set({mode: 'paused', queue: [], importTx: {job: null, rows: []}, consent: false}); await badge('paused');
      await request('/v1/revoke', {forget: true}, config);
      await chrome.storage.session.remove(['key', 'previewGrant']); return {revoked: true};
    }
    default: throw new Error('Operación no admitida.');
  }
}

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (sender.id !== chrome.runtime.id || sender.url !== chrome.runtime.getURL('popup.html')) return false;
  command(message).then(value => reply({ok: true, value}), error => reply({ok: false, error: error.message || 'Operación bloqueada.'}));
  return true;
});
