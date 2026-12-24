import { existsSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { randomUUID } from 'node:crypto';
import { describeTime, REMINDER_TEXT_LIMIT, type Reminder, type ReminderCommand } from '../shared/reminders.js';

const LIMIT = 100;
const valid = (r: Reminder) => Boolean(r) && typeof r.id === 'string' && r.id.length <= 64 && ['reminder', 'timer'].includes(r.kind) &&
  Number.isSafeInteger(r.at) && Number.isSafeInteger(r.createdAt) && (r.firedAt === undefined || Number.isSafeInteger(r.firedAt)) &&
  typeof r.text === 'string' && r.text.length <= REMINDER_TEXT_LIMIT + 10;

/** «5:00 p. m.» ya termina en punto. */
const sentence = (text: string) => text.replace(/\.?$/, '.');

/** Recordatorios de este equipo. Solo suenan mientras Karen está abierta; los vencidos aparecen al volver. */
export class ReminderService {
  private items: Reminder[] = [];
  private file: string;
  constructor(directory: string, private publish: (items: Reminder[]) => void) {
    this.file = join(directory, 'reminders.json');
    if (existsSync(this.file)) {
      const data = JSON.parse(readFileSync(this.file, 'utf8')) as { version: number; items: Reminder[] };
      if (data?.version !== 1 || !Array.isArray(data.items) || data.items.length > LIMIT || !data.items.every(valid))
        throw new Error('Archivo de recordatorios incompatible. Se conserva para recuperación.');
      this.items = data.items;
    }
  }
  snapshot(): Reminder[] { return structuredClone(this.items).sort((a, b) => a.at - b.at); }
  /** Guarda antes de aplicar: si el disco falla, no se anuncia algo que se perdería. */
  private replace(items: Reminder[]) {
    writeFileSync(this.file + '.tmp', JSON.stringify({ version: 1, items }, null, 2), { mode: 0o600 });
    renameSync(this.file + '.tmp', this.file);
    this.items = items;
    this.publish(this.snapshot());
  }
  run(command: ReminderCommand, now = Date.now()): string {
    if (command.action === 'explain') return command.message;
    if (command.action === 'create') {
      if (this.items.length >= LIMIT) throw new Error('Ya hay 100 recordatorios. Quita alguno antes de añadir otro.');
      this.replace([...this.items, { id: randomUUID(), kind: command.kind, at: command.at, text: command.text, createdAt: now }]);
      return command.kind === 'timer' ? sentence(`Temporizador listo. Te aviso ${describeTime(command.at, now)}`)
        : sentence(`Anotado: «${command.text}». Te aviso ${describeTime(command.at, now)}`);
    }
    const waiting = this.snapshot().filter(item => !item.firedAt);
    if (command.action === 'list')
      return waiting.length ? 'Esto tienes pendiente:\n\n' + waiting.map(item => `- ${item.text} — ${describeTime(item.at, now)}`).join('\n') : 'No tienes recordatorios pendientes.';
    const matching = waiting.filter(item => item.kind === command.kind);
    const name = command.kind === 'timer' ? 'temporizador' : 'recordatorio';
    if (!matching.length) return `No hay ningún ${name} pendiente.`;
    if (matching.length > 1) return `Hay ${matching.length} pendientes de ese tipo. Elige cuál quitar en la sección Recordatorios.`;
    this.remove(matching[0].id);
    return `Cancelé el ${name} «${matching[0].text}».`;
  }
  remove(id: string) {
    if (!this.items.some(item => item.id === id)) throw new Error('Ese recordatorio ya no existe.');
    this.replace(this.items.filter(item => item.id !== id));
  }
  snooze(id: string, minutes: number, now = Date.now()) {
    if (!this.items.some(item => item.id === id)) throw new Error('Ese recordatorio ya no existe.');
    this.replace(this.items.map(item => item.id === id ? { id, kind: item.kind, text: item.text, createdAt: item.createdAt, at: now + minutes * 60000 } : item));
  }
  /** Devuelve una sola vez cada recordatorio que acaba de vencer. */
  tick(now = Date.now()): Reminder[] {
    const due = this.items.filter(item => !item.firedAt && item.at <= now).map(item => ({ ...item, firedAt: now }));
    if (due.length) this.replace(this.items.map(item => due.find(d => d.id === item.id) ?? item));
    return due;
  }
}
