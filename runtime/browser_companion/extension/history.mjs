// Read only through the supported History API. No raw URL or visit arrays persist.
// A bounded scan can pause explicitly; it never claims complete coverage after a cap.
export const MAX_PAGES = 5000;
export const MAX_VISITS_PER_SLICE = 1000;

export async function visitUUID(device, visitId) {
  const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(device + ':visit:' + visitId)));
  bytes[6] = (bytes[6] & 15) | 128; // RFC9562 custom UUIDv8; identity, not a security credential.
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = [...bytes.slice(0, 16)].map(value => value.toString(16).padStart(2, '0')).join('');
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-');
}

export function newJob(start, end, retrospective = true) {
  if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || start > end) throw new Error('Período inválido.');
  return {id: crypto.randomUUID(), start, end, retrospective, status: 'running', completed: [],
    window: {start, end}, pendingWindows: [], windowsDone: 0,
    resume: null, scanned: 0, filtered: 0, produced: 0, notice: ''};
}

export async function scanSlice(job, api, device, filter, capacity = 100) {
  if (job.status !== 'running' || !Number.isInteger(capacity) || capacity < 1 || capacity > 200) return {job, rows: []};
  const next = structuredClone(job), window = next.window || {start: job.start, end: job.end};
  next.pendingWindows ||= []; next.windowsDone ||= 0;
  const items = await api.search({text: '', startTime: window.start, endTime: window.end, maxResults: MAX_PAGES + 1});
  if (items.length > MAX_PAGES) {
    if (window.end - window.start <= 2 || next.pendingWindows.length >= 64) {
      return {job: {...next, status: 'paused_limit', notice: 'Más de5000 páginas en el intervalo mínimo de la API; no se declara cobertura completa.'}, rows: []};
    }
    const dates = items.map(item => item.lastVisitTime).filter(value => Number.isFinite(value) &&
      value > window.start + 1 && value < window.end - 1).sort((a,b) => a-b);
    // Start near observed visits, avoiding repeated empty decades for "all history".
    const middle = Math.floor(dates.length ? dates[Math.floor(dates.length / 2)] : (window.start + window.end) / 2);
    // Overlap the boundary by a millisecond: UUID dedup is safer than losing a visit.
    next.pendingWindows.push({start: window.start, end: middle + 1});
    next.window = {start: middle, end: window.end}; next.completed = []; next.resume = null;
    next.notice = 'Período grande: dividido en ventanas temporales, sin descartar páginas.';
    return {job: next, rows: []};
  }
  const completed = new Set(next.completed), rows = [];
  let examined = 0;
  // Source IDs are local API cursors, not URLs or page content.
  const candidates = items.filter(item => !completed.has(String(item.id)));
  for (const item of candidates.slice(0, 50)) {
    const itemId = String(item.id);
    try {
      filter({kind: 'history', url: item.url, title: item.title || '', at: new Date(job.end).toISOString()});
    } catch {
      completed.add(itemId); next.filtered++; next.scanned++; continue;
    }
    const visits = (await api.getVisits({url: item.url})).filter(visit =>
      visit.visitTime >= job.start && visit.visitTime <= job.end && typeof visit.visitId === 'string')
      .sort((a, b) => b.visitTime - a.visitTime || b.visitId.localeCompare(a.visitId));
    const resume = next.resume?.item === itemId ? next.resume : null;
    const remaining = resume ? visits.filter(visit => visit.visitTime < resume.time ||
      visit.visitTime === resume.time && visit.visitId.localeCompare(resume.visit) < 0) : visits;
    let processed = 0;
    for (const visit of remaining) {
      const id = await visitUUID(device, visit.visitId);
      try { rows.push(filter({id, kind: 'history', url: item.url, title: item.title || '', at: new Date(visit.visitTime).toISOString()})); next.produced++; }
      catch { next.filtered++; }
      processed++; examined++;
      next.resume = {item: itemId, time: visit.visitTime, visit: visit.visitId};
      if (rows.length >= capacity || examined >= MAX_VISITS_PER_SLICE) break;
    }
    if (processed >= remaining.length) {
      completed.add(itemId); next.scanned++; next.resume = null;
    }
    if (rows.length >= capacity || examined >= MAX_VISITS_PER_SLICE || next.status !== 'running') break;
  }
  next.completed = [...completed];
  if (next.status === 'running' && items.every(item => completed.has(String(item.id)))) {
    next.windowsDone++;
    if (next.pendingWindows.length) {
      next.window = next.pendingWindows.pop(); next.completed = []; next.resume = null;
    } else {
      next.status = 'complete'; next.notice = 'Escaneo finalizado para las páginas disponibles por la API; quedan por confirmar los envíos pendientes.';
    }
  }
  return {job: next, rows};
}
