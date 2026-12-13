// Pure local filter, also tested against the server's shared policy fixtures.
export function sensitive(text, policy) {
  if (new RegExp(policy.secret_pattern, 'i').test(text)) return true;
  return policy.sensitive_words.some(word => new RegExp('(^|[^a-z0-9])' + word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '([^a-z0-9]|$)', 'i').test(text));
}

export function sanitize(raw, domains, excluded, policy, now = Date.now(), sourceSince = null) {
  const url = new URL(raw.url);
  if (raw.incognito || url.protocol !== 'https:' || url.username || url.password ||
      (url.port && url.port !== '443') || (!domains.includes(url.hostname) && !domains.includes('@public-filtered')) ||
      !url.hostname.includes('.') || /^[\d.]+$/.test(url.hostname) ||
      policy.private_suffixes.some(suffix => url.hostname === suffix || url.hostname.endsWith('.' + suffix)) ||
      sensitive(url.hostname, policy)) throw new Error('Dominio no autorizado.');
  if ([...policy.denied_domains, ...excluded].some(d => url.hostname === d || url.hostname.endsWith('.' + d))) {
    throw new Error('Dominio excluido.');
  }
  if (raw.kind === 'history' && (policy.manual_only_domains || []).some(d => url.hostname === d || url.hostname.endsWith('.' + d))) {
    throw new Error('Este sitio puede contener espacios privados: requiere selección explícita.');
  }
  const decoded = decodeURIComponent(decodeURIComponent(url.pathname));
  if (raw.url.length > 2048 || /[\x00-\x20\\]/.test(raw.url) || decoded.length > 500 ||
      /[\x00-\x20\\]/.test(decoded) || sensitive(decoded, policy)) throw new Error('Ruta sensible.');
  const searchKey = policy.search_hosts[url.hostname];
  const queries = searchKey ? url.searchParams.getAll(searchKey) : [];
  if (queries.length > 1) throw new Error('Búsqueda ambigua.');
  const query = (queries[0] || raw.query || '').trim();
  if (raw.query && !searchKey) throw new Error('Origen de búsqueda no admitido.');
  const title = (raw.title || '').trim();
  const project = raw.project || '';
  if (title.length > 200 || query.length > 160 || project.length > 64 ||
      (project && !/^[a-z0-9_-]{1,64}$/.test(project)) ||
      [title, query, project].some(s => sensitive(s, policy) || /[\x00-\x1f]/.test(s))) {
    throw new Error('Metadatos sensibles o demasiado largos.');
  }
  const at = raw.at || new Date(now).toISOString();
  const age = now - Date.parse(at);
  const floor = raw.kind === 'history' && sourceSince !== null ? sourceSince : now - 30 * 86400000;
  if (!Number.isFinite(age) || age < -60000 || Date.parse(at) < floor) throw new Error('Fecha fuera del alcance autorizado.');
  url.search = ''; url.hash = '';
  return {id: raw.id || crypto.randomUUID(), kind: raw.kind || 'manual', url: url.href,
    title, query, at: new Date(at).toISOString(), project};
}

export function trimQueue(queue, days, now = Date.now()) {
  const cutoff = now - Math.max(1, Math.min(30, days)) * 86400000;
  return queue.filter(row => (row.queued_at || Date.parse(row.at)) > cutoff).slice(-200);
}
