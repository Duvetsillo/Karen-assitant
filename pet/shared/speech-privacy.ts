import { plainReply } from './plain-text.js';

/**
 * Which replies may be spoken by an online voice. It fails closed: anything
 * not approved here, or not recognized later, is spoken by the local voice.
 */
const PRIVATE = new RegExp('\\b(?:' + [
  // What Karen keeps for him.
  'agenda', 'calendario', 'evento', 'cita', 'reunion', 'recordatorio', 'recuerd', 'recorda', 'recuerda', 'memoria', 'tarea', 'pendiente',
  'nota', 'apunt', 'anot', 'obsidian', 'boveda', 'guard[aeo]', 'meta(?:s)?\\b', 'habito', 'proyecto', 'perfil', 'historial', 'conversacion',
  'correo', 'e?-?mail', 'gmail', 'bandeja', 'borrador', 'asunto', 'remitente', 'mensaje', 'whatsapp', 'chat', 'llamada', 'contacto', 'adjunto',
  // Identity, money, health, work and people.
  'telefono', 'numero', 'direccion', 'cedula', 'pasaporte', 'clave', 'contrasena', 'token', 'codigo', 'usuario', 'cuenta', 'banco', 'pag[aou]', 'tarjeta',
  'dinero', 'peso', 'dolar', 'euro', 'factura', 'deuda', 'sueldo', 'salud', 'medic', 'doctor', 'pastilla', 'enferm', 'terapia', 'ansiedad', 'diagnostic', 'hospital',
  'familia', 'mama\\b', 'madre', 'papa\\b', 'padre', 'herman', 'cunad', 'abuel', 'prim[oa]s?\\b', 'ti[oa]s?\\b', 'novi[oa]', 'espos', 'pareja', 'hij[oa]', 'amig', 'cumple',
  'trabajo', 'jefe', 'client', 'universidad', 'escuela', 'examen', 'clase', 'servidor', 'proxmox', 'gusta', 'gusto', 'favorit', 'prefier', 'sueles',
  // Plans.
  'manana', 'ayer', 'anoche', 'semana', 'lunes', 'martes', 'miercoles', 'jueves', 'viernes', 'sabado', 'domingo',
  'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
].join('|') + ')');
const DATA = /[@$€£\\]|\d[\d.,:/-]*\d|https?:|www\.|\.\w{2,4}\//;
const KNOWN = new Set(['karen', 'dayver', 'spotify', 'discord', 'youtube', 'google', 'windows', 'chrome', 'steam', 'netflix', 'internet']);
const FOLLOW_UP_MS = 5 * 60_000;

const fold = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const flat = (text: string) => plainReply(text).replace(/\s+/g, ' ').trim();

/** A capital inside a sentence is a name: a person, a place, a company. */
function namesSomeone(text: string): boolean {
  let start = true;
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const bare = word.replace(/^[^\p{L}\d]+|[^\p{L}\d]+$/gu, '');
    if (!start && /^\p{Lu}/u.test(bare) && !KNOWN.has(fold(bare))) return true;
    start = /[.!?:…]["»”)]*$/.test(word);
  }
  return false;
}
export function looksPrivate(text: string): boolean {
  return PRIVATE.test(fold(text)) || DATA.test(text);
}

export class SpeechPrivacy {
  private approved: string[] = [];
  private privateUntil = 0;
  constructor(private now: () => number = Date.now) {}
  /** Call once per finished reply, before it is spoken. */
  review(reply: string, prompt: string | undefined, usedTool: boolean): boolean {
    const text = flat(reply);
    const secret = !text || !prompt?.trim() || usedTool || looksPrivate(prompt) || looksPrivate(reply) || namesSomeone(text);
    if (secret) {
      // "¿Y después?" may continue a private answer without saying so.
      this.privateUntil = this.now() + FOLLOW_UP_MS;
      // The same words may have been harmless before; the newest verdict wins.
      this.approved = this.approved.filter(item => item !== text);
      return false;
    }
    if (this.now() < this.privateUntil) return false;
    this.approved = [...this.approved.filter(item => item !== text), text].slice(-20);
    return true;
  }
  /** Fixed sentences written in this program, with nothing about him. */
  approve(text: string) { this.approved = [...this.approved, flat(text)].slice(-20); }
  allows(phrase: string): boolean {
    const text = flat(phrase);
    return Boolean(text) && !looksPrivate(phrase) && this.approved.some(item => ` ${item} `.includes(` ${text} `));
  }
}
