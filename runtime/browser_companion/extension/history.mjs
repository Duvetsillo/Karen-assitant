// Read only through the supported History API. No raw URL or visit arrays persist.
// A bounded scan can pause explicitly; it never claims complete coverage after a cap.
export const MAX_PAGES = 5000;
export const MAX_VISITS = 50000;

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
    resume: null, scanned: 0, filtered: 0, produced: 0, notice: ''};
}

export async function scanSlice(job, api, device, filter, capacity = 100) {
  if (job.status !== 'running' || !Number.isInteger(capacity) || capacity < 1 || capacity > 200) return {job, rows: []};
  const items = await api.search({text: '', startTime: job.start, endTime: job.end, maxResults: MAX_PAGES + 1});
  if (items.length > MAX_PAGES) return {job: {...job, status: 'paused_limit', notice: 'Más de5000 páginas en el período. Selecciona un período menor; no se declara cobertura completa.'}, rows: []};
  const next = structuredClone(job), completed = new Set(next.completed), rows = [];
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
      if (next.produced >= MAX_VISITS) {
        next.status = 'paused_limit'; next.notice = 'Límite50000 visitas: importación parcial, requiere revisión.'; break;
      }
      const id = await visitUUID(device, visit.visitId);
      try { rows.push(filter({id, kind: 'history', url: item.url, title: item.title || '', at: new Date(visit.visitTime).toISOString()})); next.produced++; }
      catch { next.filtered++; }
      processed++;
      next.resume = {item: itemId, time: visit.visitTime, visit: visit.visitId};
      if (rows.length >= capacity) break;
    }
    if (processed >= remaining.length) {
      completed.add(itemId); next.scanned++; next.resume = null;
    }
    if (rows.length >= capacity || next.status !== 'running') break;
  }
  next.completed = [...completed];
  if (next.status === 'running' && items.every(item => completed.has(String(item.id)))) {
    next.status = 'complete'; next.notice = 'Escaneo finalizado para las páginas disponibles por la API; quedan por confirmar los envíos pendientes.';
  }
  return {job: next, rows};
}
