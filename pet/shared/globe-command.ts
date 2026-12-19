const layers = {vuelos: 'flights', 'satélites': 'satellites', clima: 'weather-radar', sismos: 'earthquakes'} as const;
type Layer = typeof layers[keyof typeof layers];
export type GlobeCommand = {kind: 'open'; place?: string} | {kind: 'layer'; layer: Layer; enabled: boolean}
  | {kind: 'pass'; name: string; place: string};

export function globeCommand(input: string): GlobeCommand | undefined {
  const text = input.trim().replace(/[.!?]+$/, '');
  if (/^(?:\/globo|abre el globo)$/iu.test(text)) return {kind: 'open'};
  const go = /^(?:\/globo|ll[eé]vame a)\s+([ \p{L}\p{N},'-]{1,120})$/iu.exec(text);
  if (go) return {kind: 'open', place: go[1].trim()};
  const layer = /^(activa|desactiva)\s+(?:la\s+)?capa(?:\s+de)?\s+(vuelos|satélites|clima|sismos)$/iu.exec(text);
  if (layer) return {kind: 'layer', layer: layers[layer[2].toLowerCase() as keyof typeof layers], enabled: layer[1].toLowerCase() === 'activa'};
  const pass = /^(?:\/pase|pr[oó]ximo pase)(?:\s+de\s+([ \p{L}\p{N}-]{1,40}))?\s+sobre\s+([ \p{L}\p{N},'-]{1,120})$/iu.exec(text);
  if (pass) return {kind: 'pass', name: pass[1]?.trim() || 'ISS', place: pass[2].trim()};
}

export const santoDomingo = {lat: 18.4861, lon: -69.9312};

export function describePass(data: {stale?: boolean; pass?: {rise?: string; max_elevation_deg?: number} | null},
  name: string, place: string) {
  if (!data.pass?.rise || !Number.isFinite(data.pass.max_elevation_deg)) return 'La fuente del globo no confirmó un pase en las próximas 48 horas.';
  const rise = new Date(data.pass.rise);
  if (Number.isNaN(rise.valueOf())) return 'La fuente del globo devolvió un horario inválido.';
  const local = new Intl.DateTimeFormat('es-DO', {timeZone: 'America/Santo_Domingo',
    dateStyle: 'medium', timeStyle: 'short'}).format(rise);
  return 'Próximo pase de ' + name + ' sobre ' + place + ': ' + local +
    ' (hora dominicana). Elevación máxima ' + data.pass.max_elevation_deg + ' grados.' +
    (data.stale ? ' Estimación con datos orbitales en caché.' : '');
}
