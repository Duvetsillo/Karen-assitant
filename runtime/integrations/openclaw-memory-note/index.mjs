import { constants } from 'node:fs';
import { lstat, open } from 'node:fs/promises';
import path from 'node:path';

const FOLDER = '/var/lib/karen/workspace/memory';
const MAX_TEXT = 400, MAX_FILE = 16 * 1024, MAX_ENTRIES = 40;
const SECRET = new RegExp([
  '-----BEGIN', '\\b(?:sk-|gh[pousr]_|github_pat_)[A-Za-z0-9_-]{15,}', '\\bAKIA[0-9A-Z]{16}\\b', 'bearer\\s+\\S{12,}',
  '\\b(?:\\d[ -]?){13,19}\\b',
].join('|'), 'i');
const CREDENTIAL = /(?<!\p{L})(?:passwords?|passwd|passphrase|contrase[nñ]as?|claves?|tokens?|secretos?|secrets?|api[ _-]?keys?|pin|c[oó]digos?|credencial(?:es)?)(?!\p{L})/iu;

// The model rewords what it saves, so look for a value anywhere in the line.
function mayRevealCredential(line) {
  if (SECRET.test(line)) return true;
  const word = CREDENTIAL.exec(line);
  if (!word) return false;
  if (/[:=]|(?<!\p{L})(?:es|era|fue|ser[aá]|son|is|was)(?!\p{L})/iu.test(line.slice(word.index))) return true;
  return line.split(/[\s,;()"']+/).some(part => /\d/.test(part) && !/^(?:\d{1,2}|(?:19|20)\d\d)[.:]?$/.test(part));
}

export function clean(text) {
  if (typeof text !== 'string') throw new Error('Invalid note');
  // One plain line: a note cannot forge headings, links to files or comments.
  const line = text.normalize('NFC').replace(/[\p{Cc}\p{Cf}\u2028\u2029]+/gu, ' ').replace(/[<>`[\]]/g, '')
    .replace(/\s+/g, ' ').trim().replace(/^[-#*>\s]+/, '');
  if (line.length < 5 || line.length > MAX_TEXT) throw new Error('Invalid note length');
  if (mayRevealCredential(line)) throw new Error('Possible credential; not saved');
  return line;
}

export async function append(text, { folder = FOLDER, now = new Date() } = {}) {
  const line = clean(text);
  const two = value => String(value).padStart(2, '0');
  const day = `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
  if (!(await lstat(folder)).isDirectory()) throw new Error('Memory folder unavailable');
  // The model chooses only the text. The path and append mode are fixed here.
  const file = await open(path.join(folder, day + '.md'),
    constants.O_RDWR | constants.O_APPEND | constants.O_CREAT | (constants.O_NOFOLLOW ?? 0), 0o600);
  try {
    const info = await file.stat();
    if (!info.isFile() || info.nlink !== 1) throw new Error('Invalid note file');
    if (info.size > MAX_FILE) throw new Error('Daily note is full');
    const current = (await file.readFile()).toString('utf8');
    const entries = current.split('\n').filter(row => row.startsWith('- '));
    const result = { saved: true, note: `memory/${day}.md` };
    if (entries.some(row => row.replace(/^- \d\d:\d\d /, '') === line)) return { ...result, duplicate: true };
    if (entries.length >= MAX_ENTRIES) throw new Error('Daily note is full');
    const head = current.trim() ? (current.endsWith('\n') ? '' : '\n') : `# Notas de Karen ${day}\n\n`;
    await file.appendFile(`${head}- ${two(now.getHours())}:${two(now.getMinutes())} ${line}\n`);
    return result;
  } finally {
    await file.close();
  }
}

let queue = Promise.resolve();

export default {
  id: 'karen-memory-note', name: 'Karen Memory Note',
  register(api) {
    api.registerTool({
      name: 'memory_note',
      description: 'Guarda un recuerdo en la nota de hoy. Úsala cuando Dayver pida recordar o anotar algo, o exprese una decisión o preferencia duradera. Escribe una frase completa en tercera persona. No guarda contraseñas ni contenido de correos. Solo añade: no edita ni borra. Confirma solo si devuelve saved=true.',
      parameters: { type: 'object', additionalProperties: false, required: ['text'], properties: {
        text: { type: 'string', minLength: 5, maxLength: MAX_TEXT } } },
      async execute(_id, params) {
        if (!params || Object.keys(params).some(key => key !== 'text')) throw new Error('Invalid fields');
        const task = queue.then(() => append(params.text));
        queue = task.catch(() => {});
        const result = await task;
        return { content: [{ type: 'text', text: JSON.stringify(result) }], details: result };
      },
    });
  },
};
