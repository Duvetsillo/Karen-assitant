import {sanitize, trimQueue} from './privacy.mjs';

let policy;
const ready = Promise.all([
  fetch(chrome.runtime.getURL('policy.json')).then(response => response.json()),
  chrome.storage.local.setAccessLevel({accessLevel: 'TRUSTED_CONTEXTS'}),
  chrome.storage.session.setAccessLevel({accessLevel: 'TRUSTED_CONTEXTS'})
]).then(([value]) => { policy = value; });
const endpoints = new Set(['https://127.0.0.1:8794', 'https://192.168.100.115:19443']);
const defaults = {mode: 'paused', consent: false, endpoint: 'https://127.0.0.1:8794',
  queue: [], excluded: [], domains: [], scopes: [], days: 7, cursor: 0, lastSync: null};
let pending = Promise.resolve();
let syncing = null;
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
  if (!(await chrome.storage.session.get('key')).key && (value.consent || value.mode !== 'paused')) {
    value = {...value, mode: 'paused', consent: false};
    await chrome.storage.local.set({mode: 'paused', consent: false});
    await badge('paused');
  }
  const queue = trimQueue(value.queue, value.days);
  if (queue.length !== value.queue.length) await chrome.storage.local.set({queue});
  return {...value, queue};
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
  const response = await fetch(config.endpoint + prefix + path, {
    method: body ? 'POST' : 'GET', credentials: 'omit', redirect: 'error', cache: 'no-store',
    headers: {Authorization: 'Bearer ' + key, 'Content-Type': 'application/json'},
    body: body ? JSON.stringify(body) : undefined, signal: AbortSignal.timeout(10000)
  });
  if (!response.ok) throw new Error('Acceso rechazado o servicio no disponible (' + response.status + ').');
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
        row = sanitize(raw, config.domains, config.excluded, policy);
        if (!config.scopes.includes(row.kind)) throw new Error('Fuente sin permiso.');
      } catch { filtered++; continue; }
      if (queue.some(item => item.url === row.url && item.query === row.query && item.kind === row.kind && item.at.slice(0, 10) === row.at.slice(0, 10))) continue;
      if (queue.length >= policy.max_queue) {
        await chrome.storage.local.set({mode: 'paused'}); await badge('paused');
        throw new Error('Cola llena; sincroniza o elimina datos antes de continuar.');
      }
      queue.push(row); added++;
    }
    await chrome.storage.local.set({queue});
    return {added, filtered};
  });
}

async function sync() {
  if (syncing) return syncing;
  syncing = (async () => {
    const config = await state();
    if (!config.consent || config.mode === 'paused') throw new Error('La pausa también detiene la transmisión.');
    if (!config.queue.length) return {acknowledged: []};
    const batch = config.queue.slice(0, policy.max_batch);
    const result = await request('/v1/sync', {records: batch}, config);
    if (!Array.isArray(result.acknowledged) || result.acknowledged.some(id => !batch.some(row => row.id === id))) {
      throw new Error('Confirmación inválida; se conserva la cola.');
    }
    await serial(async () => {
      const current = await state();
      await chrome.storage.local.set({queue: current.queue.filter(row => !result.acknowledged.includes(row.id)), lastSync: Date.now()});
    });
    return result;
  })();
  try { return await syncing; } finally { syncing = null; }
}

async function historyBatch() {
  const config = await state();
  if (!config.consent || config.mode !== 'history' || !config.scopes.includes('history')) return;
  if (!(await chrome.permissions.contains({permissions: ['history']}))) {
    await chrome.storage.local.set({mode: 'paused'}); await badge('paused'); return;
  }
  const endTime = Date.now();
  const rows = await chrome.history.search({text: '', startTime: config.cursor || endTime, endTime, maxResults: 100});
  if (rows.length === 100) {
    await chrome.storage.local.set({mode: 'paused', notice: 'Ventana de historial demasiado grande; captura pausada para evitar omisiones silenciosas.'});
    await badge('paused'); return;
  }
  await queueRecords(rows.map(row => ({url: row.url, title: row.title || '', kind: 'history', at: new Date(row.lastVisitTime).toISOString()})));
  await chrome.storage.local.set({cursor: endTime});
}

chrome.alarms.onAlarm.addListener(async alarm => {
  if (alarm.name !== 'incremental-sync') return;
  try { await historyBatch(); await sync(); }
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
      const scope = JSON.stringify([grant.id, message.endpoint, grant.domains, grant.scopes, grant.expires]);
      if (message.type === 'inspect') {
        await chrome.storage.session.set({previewGrant: scope});
        return grant;
      }
      if ((await chrome.storage.session.get('previewGrant')).previewGrant !== scope) {
        throw new Error('Revisa el alcance actual antes de consentir; pudo cambiar.');
      }
      await request('/v1/consent', {consent: true, policy: policy.version}, {...config, endpoint: message.endpoint});
      await chrome.storage.local.set({consent: true, endpoint: message.endpoint, domains: grant.domains, scopes: grant.scopes,
        device: grant.id, mode: 'manual', cursor: Date.now(), notice: ''});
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
          try { sanitize(row, current.domains, message.excluded, policy); return true; }
          catch { return false; }
        });
        await chrome.storage.local.set({mode: message.mode, days: message.days, excluded: message.excluded,
          queue, cursor: message.mode === 'history' && current.mode !== 'history' ? Date.now() : current.cursor});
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
    case 'sync': return sync();
    case 'clear-queue':
      return serial(async () => { await chrome.storage.local.set({queue: []}); return {cleared: true}; });
    case 'revoke': {
      await chrome.alarms.clear('incremental-sync');
      await chrome.storage.local.set({mode: 'paused', queue: [], consent: false}); await badge('paused');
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
