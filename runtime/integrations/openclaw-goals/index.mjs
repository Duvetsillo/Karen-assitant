import { createHash } from 'node:crypto';
import { readFileSync, renameSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const FOLDER = '/var/lib/karen/avisos', OWNER = '/etc/karen-browser/policy.json';
const OPEN_MS = 48 * 3600 * 1000, CONFIRM_MS = 3600 * 1000, MAX_TEXT = 300;
const plain = text => String(text || '').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/\s+/g, ' ').trim();
const hash = value => createHash('sha256').update(value).digest('hex');
const phone = value => /^(?:whatsapp:)?\+?(\d{7,15})(?::\d+)?(?:@s\.whatsapp\.net)?$/i.exec(String(value || ''))?.[1];
const NOTHING = /^(?:nada|ninguna?|nada (?:de nada|esta semana)|esta semana nada)[\s.!]*$/;
const YES = /^(?:si+|sip|claro|dale|ok|okay|vale|apuntalo|hazlo|👍\S*|✅)(?:[\s,.!]*(?:karen|gracias|apuntalo|por favor|dale))*[\s.!]*$/u;
const NO = /^(?:no+|nop|nah|mejor no|👎\S*|❌)(?:[\s,.!]*(?:karen|gracias|lo apuntes|dejalo))*[\s.!]*$/u;
const SUMMARY = /^(?:karen[\s,]*)?¿?(?:como (?:voy|van) (?:(?:con|en) )?(?:mis |las )?metas|(?:ver |ensename |muestrame )?mis metas)(?:[\s,]*karen)?[\s?.!]*$/;

/** Numbered lines: [{ n, text }], or null when any line is something else. */
export function numbered(text, goals) {
  const rows = [];
  for (const line of String(text || '').split('\n').map(row => row.trim()).filter(Boolean)) {
    const match = /^(\d{1,2})\s*([.):,-]*)\s*(.*)$/s.exec(line);
    const n = Number(match?.[1]);
    if (!match || !goals.some(goal => goal.n === n) || !/\p{L}{2}/u.test(match[3])) return null;
    rows.push({ n, text: match[3].slice(0, MAX_TEXT).trim(), marked: Boolean(match[2]) });
  }
  return rows.length ? rows : null;
}

export const mentioned = (text, goals) => {
  const words = plain(text).split(/[^\p{L}\p{N}]+/u);
  return goals.filter(goal => goal.claves.some(key => words.some(word => word.startsWith(plain(key)))));
};

export function summary(goals, weeks) {
  const answered = Object.keys(weeks).sort();
  if (!answered.length) return '🎯 Todavía no tengo ningún avance apuntado. Te pregunto los domingos a las 6 p. m.';
  return `🎯 Tus metas, semanas con respuesta: ${Math.min(answered.length, 6)}\n` + goals.map(goal => {
    const last = answered.findLast(week => weeks[week][goal.n]);
    return `${goal.n}. ${goal.nombre} ${answered.slice(-6).map(week => weeks[week][goal.n] ? '✅' : '▫️').join('')}` +
      (last ? `\n   Último, ${last.split('-').reverse().slice(0, 2).join('/')}: ${weeks[last][goal.n]}` : '\n   Sin avances todavía');
  }).join('\n');
}

/** load() returns { goals, asked: { week: ISO time }, weeks: { week: { n: text } } }. */
export function createGoals({ owners, load, store, clock = Date.now }) {
  const seen = new Set();
  let pending = null;
  const isOwner = value => { const number = phone(value); return Boolean(number) && owners.includes(hash(number)); };
  const write = (state, week, rows) => {
    const entry = { ...state.weeks[week] };
    for (const { n, text } of rows) { if (NOTHING.test(plain(text))) delete entry[n]; else entry[n] = text; }
    try { store({ ...state.weeks, [week]: entry }); } catch { return '⚠️ No pude apuntarlo. Mándamelo otra vez en un rato.'; }
    const done = state.goals.filter(goal => entry[goal.n]);
    if (!done.length) return 'Apuntado: esta semana, nada. Por lo menos eres sincero. El domingo que viene te vuelvo a preguntar. 😏';
    return `🎯 Apuntado (${done.length} de ${state.goals.length}):\n` + done.map(goal => `${goal.n}. ${goal.nombre}: ${entry[goal.n]}`).join('\n') +
      '\n\nSi algo está mal, mándalo otra vez con su número. «3 nada» lo borra.';
  };
  return {
    inbound(event, ctx) {
      const channel = String(event?.channel || ctx?.channelId || '').toLowerCase();
      if (channel !== 'whatsapp' || event?.isGroup || !isOwner(event?.senderId || ctx?.senderId)) return undefined;
      const text = String(event.content || event.body || '').trim(), said = plain(text);
      if (!text || /<media:/.test(text)) return undefined;
      const waiting = pending && clock() - pending.at < CONFIRM_MS ? pending : null;
      pending = null;
      const isSummary = SUMMARY.test(said);
      let state;
      try { state = load(); } catch { return isSummary ? { handled: true, text: '⚠️ No pude leer tus metas.' } : undefined; }
      if (isSummary) return { handled: true, text: summary(state.goals, state.weeks) };
      const week = Object.keys(state.asked).sort().at(-1);
      const age = week ? clock() - Date.parse(state.asked[week]) : NaN;
      if (!(age >= 0 && age < OPEN_MS)) return undefined;
      const quoted = /Domingo de metas/.test(event.replyToBody || '');
      if (event.replyToBody && !quoted && !waiting) return undefined;
      const first = !seen.has(week) && !state.weeks[week];
      seen.add(week);
      if (waiting?.week === week) {
        if (YES.test(said)) return { handled: true, text: write(state, week, waiting.rows) };
        if (NO.test(said)) return { handled: true, text: 'Vale, no lo apunto. Si querías hablar de eso, dímelo otra vez y te contesto.' };
      }
      const rows = numbered(text, state.goals);
      // "2 cafés" in the middle of a chat is not progress.
      if (rows && (first || quoted || rows.length > 1 || rows[0].marked || state.weeks[week])) return { handled: true, text: write(state, week, rows) };
      if (NOTHING.test(said) && (first || quoted)) return { handled: true, text: write(state, week, []) };
      if (!(first || quoted) || /[¿?]/.test(text)) return undefined;
      const goals = mentioned(text, state.goals);
      if (goals.length) {
        const words = text.replace(/\s+/g, ' ').slice(0, MAX_TEXT);
        pending = { week, at: clock(), rows: goals.map(goal => ({ n: goal.n, text: words })) };
        return { handled: true, text: `🎯 ¿Lo apunto como avance en ${goals.map(goal => goal.nombre).join(' y ')}? «${words}»` };
      }
      return quoted ? { handled: true, text: 'No sé en qué meta ponerlo. Mándalo con su número, por ejemplo: «1 entregué la tarea».' } : undefined;
    },
  };
}

export default {
  id: 'karen-goals', name: 'Karen Goals',
  register(api) {
    let owners = [];
    try { owners = JSON.parse(readFileSync(OWNER, 'utf8')).requester_hashes; }
    catch { api.logger?.error?.('karen-goals: sin dueño reconocido; no apunta nada'); }
    const read = (name, missing) => {
      try { return JSON.parse(readFileSync(path.join(FOLDER, name), 'utf8')); }
      catch (error) { if (missing && error.code === 'ENOENT') return missing; throw error; }
    };
    // OpenClaw registers a plugin more than once per process: the copy that runs the tool is not the
    // one that receives the hooks. Both must see the same state.
    const goals = globalThis[Symbol.for('karen.goals')] ??= createGoals({ owners,
      load: () => ({ goals: read('metas.json').metas, asked: read('metas-pregunta.json', {}), weeks: read('metas-avance.json', {}) }),
      store: weeks => {
        const file = path.join(FOLDER, 'metas-avance.json');
        writeFileSync(file + '.tmp', JSON.stringify(weeks, null, 1), { mode: 0o600 });
        renameSync(file + '.tmp', file);
      } });
    // Before karen-memory-note, so an answer is not also offered as a memory.
    api.on('before_dispatch', (event, ctx) => goals.inbound(event, ctx), { priority: 600 });
  },
};
