import { fold } from './fold.js';

export interface Reminder {
  id: string;
  kind: 'reminder' | 'timer';
  at: number;
  text: string;
  createdAt: number;
  /** Presente cuando ya sonó y espera a que lo atiendas. */
  firedAt?: number;
}
export type ReminderCommand =
  | { action: 'create'; kind: Reminder['kind']; at: number; text: string }
  | { action: 'list' }
  | { action: 'cancel'; kind: Reminder['kind'] }
  | { action: 'explain'; message: string };

const MINUTE = 60000, HOUR = 60 * MINUTE, DAY = 24 * HOUR;
const MAX_AHEAD = 366 * DAY;
export const REMINDER_TEXT_LIMIT = 300;

const words: Record<string, number> = {
  un: 1, una: 1, uno: 1, dos: 2, tres: 3, cuatro: 4, cinco: 5, seis: 6, siete: 7, ocho: 8, nueve: 9, diez: 10,
  once: 11, doce: 12, trece: 13, catorce: 14, quince: 15, veinte: 20, veinticinco: 25, treinta: 30,
  'treinta y cinco': 35, cuarenta: 40, 'cuarenta y cinco': 45, cincuenta: 50, 'cincuenta y cinco': 55, sesenta: 60, noventa: 90,
};
const NUM = `(?:\\d{1,4}(?:[.,]\\d{1,2})?|${Object.keys(words).sort((a, b) => b.length - a.length).join('|')})`;
const UNIT = '(?:segundos?|segs?|minutos?|mins?|horas?|hrs?|h|dias?|semanas?)';
const AMOUNT = `(?:(?:un\\s+)?cuarto de hora|tres cuartos de hora|media hora|${NUM}\\s*${UNIT}\\b(?:\\s+y\\s+(?:media|cuarto|${NUM}\\s*${UNIT})\\b)?)`;
const MONTHS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const WEEKDAYS = ['domingo', 'lunes', 'martes', 'miercoles', 'jueves', 'viernes', 'sabado'];
const CLOCK = new RegExp(`\\b(?:(?:a|para)\\s+las?\\s+(\\d{1,2}|${Object.keys(words).slice(0, 14).join('|')})(?!\\d)(?:\\s*[:.h]\\s*(\\d{2})(?!\\d)|\\s+(y|menos)\\s+(media|cuarto|${NUM})\\b)?(?:\\s*(a\\.?\\s?m\\b\\.?|p\\.?\\s?m\\b\\.?|de la (?:manana|tarde|noche|madrugada)\\b|del mediodia\\b))?|(?:al|a) (mediodia|medianoche)\\b)`);

const number = (value: string) => words[value] ?? Number(value.replace(',', '.'));
const unit = (value: string) => value.startsWith('s') ? (value.startsWith('sem') ? 7 * DAY : 1000) : value.startsWith('m') ? MINUTE : value.startsWith('h') ? HOUR : DAY;

function duration(value: string): number {
  if (/tres cuartos/.test(value)) return 45 * MINUTE;
  if (/cuarto de hora/.test(value)) return 15 * MINUTE;
  if (/^media hora/.test(value)) return 30 * MINUTE;
  const match = new RegExp(`^(${NUM})\\s*(${UNIT})(?:\\s+y\\s+(?:(media|cuarto)|(${NUM})\\s*(${UNIT})))?`).exec(value)!;
  const size = unit(match[2]);
  return number(match[1]) * size + (match[3] ? size * (match[3] === 'media' ? .5 : .25) : match[4] ? number(match[4]) * unit(match[5]) : 0);
}

interface Span { start: number; end: number }
const span = (match: RegExpExecArray): Span => ({ start: match.index, end: match.index + match[0].length });

/** Hora escrita: minutos desde medianoche, y si no se dijo mañana o tarde. */
function clock(match: RegExpExecArray): { hour: number; minute: number; open: boolean } | undefined {
  if (match[6]) return { hour: match[6] === 'mediodia' ? 12 : 0, minute: 0, open: false };
  let hour = number(match[1]), minute = Number(match[2] ?? 0);
  if (match[3]) {
    const extra = match[4] === 'media' ? 30 : match[4] === 'cuarto' ? 15 : number(match[4]);
    if (match[3] === 'y') minute = extra;
    else { minute = 60 - extra; hour = hour === 0 ? 23 : hour - 1; }
  }
  const period = (match[5] ?? '').replace(/[.\s]/g, '');
  if (hour > 23 || minute > 59 || minute < 0) return undefined;
  if (period && hour <= 12) {
    if (period === 'pm' || period === 'delatarde' || period === 'delmediodia') hour = hour === 12 ? 12 : hour + 12;
    else if (period === 'delanoche') hour = hour === 12 ? 0 : hour >= 6 ? hour + 12 : hour;
    else if (hour === 12) hour = 0;
  }
  return { hour, minute, open: !period && hour >= 1 && hour <= 11 && !/^0/.test(match[1]) };
}

/** Interpreta solo frases claras de recordatorio; lo demás sigue hacia el modelo. */
export function reminderCommand(input: string, now = Date.now()): ReminderCommand | undefined {
  if (input.length > 1000) return undefined;
  const original = input.normalize('NFC').trim().replace(/^[¿¡\s]+/, '').replace(/[.!?\s]+$/, match => /m\.$/i.test(input.trim()) && match.startsWith('.') ? '.' : '');
  const text = fold(original);
  const lead = /^(?:(?:oye|hey|por favor)[,\s]+)?(?:(?:karen|caren)[,.:!]?\s+)?(?:por favor[,\s]+)?/.exec(text)![0].length;
  const body = text.slice(lead);

  if (/^(?:(?:muestra(?:me)?|dime|ver|lista|cuales son)\s+)?(?:mis\s+|los\s+)?(?:recordatorios|temporizadores)(?: pendientes)?$|^que (?:recordatorios|temporizadores) (?:tengo|hay)$/.test(body)) return { action: 'list' };
  const cancel = /^(?:cancela|borra|elimina|quita|deten|para) (?:el |mi |la )?(?:ultimo )?(recordatorio|temporizador|timer|alarma)$/.exec(body);
  if (cancel) return { action: 'cancel', kind: /temporizador|timer/.test(cancel[1]) ? 'timer' : 'reminder' };

  const timer = /^(?:(?:pon(?:me)?|inicia|crea|activa|programa|empieza)\s+)?(?:(?:un|el)\s+)?(?:temporizador|timer|cuenta atras)\b\s*/.exec(body);
  const alarm = !timer && /^(?:(?:pon(?:me)?|crea(?:me)?|programa|activa|anade|agrega)\s+)(?:(?:un|una)\s+)?(?:recordatorio|alarma)\b\s*/.exec(body);
  const remind = !timer && !alarm && /^(?:recuerdame|acuerdame|hazme acordar)\b[,:]?\s*/.exec(body);
  const notify = !timer && !alarm && !remind && /^avisame\b[,:]?\s*/.exec(body);
  const head = timer || alarm || remind || notify;
  if (!head) return undefined;
  const offset = lead + head[0].length, rest = text.slice(offset);
  const kind: Reminder['kind'] = timer ? 'timer' : 'reminder';
  // «Recuérdame qué hablamos ayer» es una pregunta sobre la conversación.
  if (remind && /^(?:quien|cual|cuando|como|donde|por que|cuant[oa]s?|lo que|de que|el nombre|que (?:dij|habl|hic|hiz|era|es |fue|te |me |habia|significa))/.test(rest)) return undefined;

  const spans: Span[] = [];
  const amount = new RegExp(timer ? `(?:\\b(?:de|en|por|dentro de)\\s+)?\\b(${AMOUNT})` : `\\b(?:en|dentro de)\\s+(${AMOUNT})`).exec(rest);
  const hour = CLOCK.exec(rest);
  const useAmount = Boolean(amount && (!hour || amount.index < hour.index));
  if (!amount && !hour && notify) return undefined;
  if (/\b(?:cada (?:\d+|hora|dia|semana|mes|ano|lunes|martes|miercoles|jueves|viernes|sabado|domingo|manana|tarde|noche|media|un|dos|tres)|todos los|todas las|diariamente|semanalmente)\b/.test(rest))
    return { action: 'explain', message: 'Todavía no puedo repetir recordatorios. Dime una sola fecha y hora, por ejemplo: «recuérdame mañana a las 9 a. m. tomar la medicina».' };

  let at: number;
  if (useAmount) {
    spans.push(span(amount!));
    const length = duration(amount![1]);
    if (length < 5000) return { action: 'explain', message: 'El tiempo mínimo es de 5 segundos.' };
    at = now + length;
  } else if (hour) {
    spans.push(span(hour));
    const value = clock(hour);
    if (!value) return { action: 'explain', message: 'No reconozco esa hora. Prueba con «a las 5:30 p. m.» o «a las 17:30».' };
    // Sin la hora: «de la mañana» no debe leerse como el día siguiente.
    const blank = rest.slice(0, hour.index) + ' '.repeat(hour[0].length) + rest.slice(hour.index + hour[0].length);
    if (/\b(?:(?:la )?(?:proxima semana|semana que viene|semana proxima)|(?:el )?(?:proximo mes|mes que viene))\b/.test(blank))
      return { action: 'explain', message: 'Necesito el día exacto. Por ejemplo: «el lunes a las 9 a. m.» o «el 15 de enero a las 9 a. m.».' };
    const today = new Date(now);
    const make = (days: number, h: number, base = today) => new Date(base.getFullYear(), base.getMonth(), base.getDate() + days, h, value.minute).getTime();
    const part = /\b(?:esta|por la|en la) (tarde|noche|manana|madrugada)\b/.exec(blank);
    let { hour: h, open } = value;
    if (part) {
      spans.push(span(part));
      if (open) { if (part[1] === 'tarde' || (part[1] === 'noche' && h >= 6)) h += 12; open = false; }
      else if (part[1] === 'noche' && h === 12 && !hour[5] && !hour[6]) h = 0;
    }
    const likely = open && h < 7 ? h + 12 : h;
    const dayText = part ? blank.slice(0, part.index) + ' '.repeat(part[0].length) + blank.slice(part.index + part[0].length) : blank;
    const date = new RegExp(`\\b(?:para )?el (?:dia )?(\\d{1,2})(?:\\s+de\\s+(${MONTHS.join('|')})|/(\\d{1,2}))?(?!\\d)(?:\\s+de\\s+(\\d{4}))?`).exec(dayText);
    const weekday = new RegExp(`\\b(?:para )?(?:el |este )?(?:proximo )?(${WEEKDAYS.join('|')})(?: que viene| proximo)?\\b`).exec(dayText);
    const relative = /\b(?:para )?(hoy|pasado manana|manana)\b/.exec(dayText);
    if (date) {
      spans.push(span(date));
      const day = Number(date[1]), month = date[2] ? MONTHS.indexOf(date[2]) : date[3] ? Number(date[3]) - 1 : undefined;
      const build = (year: number, m: number) => { const d = new Date(year, m, day, likely, value.minute); return d.getMonth() === m && d.getDate() === day ? d.getTime() : NaN; };
      at = NaN;
      if (date[4] && month !== undefined) at = build(Number(date[4]), month);
      else for (let i = 0; i < 13 && !(at > now); i++) {
        if (month !== undefined) { if (i > 1) break; at = build(today.getFullYear() + i, month); }
        else { const m = new Date(today.getFullYear(), today.getMonth() + i, 1); at = build(m.getFullYear(), m.getMonth()); }
      }
      if (!Number.isFinite(at)) return { action: 'explain', message: 'Esa fecha no existe. Revisa el día y el mes.' };
    } else if (weekday) {
      spans.push(span(weekday));
      const days = (WEEKDAYS.indexOf(weekday[1]) - today.getDay() + 7) % 7;
      at = make(days, likely); if (at <= now) at = make(days + 7, likely);
    } else if (relative && relative[1] !== 'hoy') {
      spans.push(span(relative));
      at = make(relative[1] === 'manana' ? 1 : 2, likely);
    } else {
      if (relative) spans.push(span(relative));
      at = make(0, h);
      if (at <= now && open) at = make(0, h + 12);
      // Las 12 de la noche de «hoy» son el comienzo del día siguiente.
      if (at <= now && (!relative && !part || h === 0)) at = make(1, likely);
    }
    if (at <= now) return { action: 'explain', message: 'Esa hora ya pasó. Dime otra hora o indica el día.' };
  } else if (timer) return { action: 'explain', message: 'Dime cuánto tiempo. Por ejemplo: «pon un temporizador de 10 minutos».' };
  else return { action: 'explain', message: 'Dime cuándo. Por ejemplo: «recuérdame en 20 minutos sacar la ropa» o «recuérdame mañana a las 9 a. m. llamar al banco».' };
  if (at - now > MAX_AHEAD) return { action: 'explain', message: 'Puedo guardar recordatorios de hasta un año.' };

  let content = '', cursor = 0;
  for (const s of spans.sort((a, b) => a.start - b.start)) { content += original.slice(offset + cursor, offset + s.start) + ' '; cursor = s.end; }
  content = (content + original.slice(offset + cursor)).replace(/\s+/g, ' ').replace(/^[\s,.;:]+|[\s,;:]+$/g, '')
    .replace(/^(?:que|de que|de|para|sobre)\s+/i, '').replace(/\s+(?:que|para|de)$/i, '').replace(/^(?:que|para|de)$/i, '').trim().slice(0, REMINDER_TEXT_LIMIT);
  content = content ? content[0].toLocaleUpperCase('es') + content.slice(1) : timer ? 'Se acabó el tiempo' : 'Tienes un recordatorio';
  return { action: 'create', kind, at: Math.round(at), text: content };
}

export function describeTime(at: number, now = Date.now()): string {
  const time = new Intl.DateTimeFormat('es-DO', { hour: 'numeric', minute: '2-digit', hour12: true }).format(at);
  const start = (value: number) => { const d = new Date(value); return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime(); };
  const days = Math.round((start(at) - start(now)) / DAY);
  if (days === 0) return `hoy, ${time}`;
  if (days === 1) return `mañana, ${time}`;
  if (days === -1) return `ayer, ${time}`;
  const date = new Intl.DateTimeFormat('es-DO', { weekday: 'long', day: 'numeric', month: 'long' }).format(at);
  return `${date}, ${time}`;
}
