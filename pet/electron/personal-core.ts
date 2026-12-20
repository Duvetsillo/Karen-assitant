import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { isAbsolute } from 'node:path';

export function personalIntent(input: string): 'turn' | 'command-center' | undefined {
  const text = input.trim().toLowerCase().normalize('NFD').replace(/\p{M}/gu, '')
    .replace(/^karen(?:[,.:]\s*|\s+)/, '').replace(/^[¿¡]+|[.!?]+$/g, '').trim();
  if (/^abre (?:el )?command center$/.test(text)) return 'command-center';
  if (/^(?:investiga|analiza|(?:dile|pidele|delega) a (?:aqua|agua|rebecca|rebeca)|(?:dile|pidele) (?:aqua|agua|rebecca|rebeca) que)\b/.test(text) ||
      /^(?:estado|resultado)(?: del)? (?:ultimo(?: proyecto| trabajo)?|[a-f0-9-]{36})$/.test(text) ||
      /^cancela (?:el )?(?:trabajo|proyecto) [a-f0-9-]{36}$/.test(text) ||
      /^(?:que dispositivos estan conectados|dispositivos conectados|(?:muestrame )?que estan haciendo las demas|actividad del equipo|(?:muestrame el )?estado del (?:equipo|ejecutor)|proyectos pendientes|cuanto gaste este mes|gastos de este mes|prepara mi computadora|enciende mi computadora)$/.test(text)) {
    return 'turn';
  }
}

function loopbackPort(value: string | undefined) {
  if (!value || !/^\d{1,5}$/.test(value)) return undefined;
  const port = Number(value);
  return port >= 1 && port <= 65535 ? port : undefined;
}

export function commandCenterUrl(env = process.env) {
  const port = loopbackPort(env.KAREN_COMMAND_CENTER_PORT);
  return port ? `http://127.0.0.1:${port}/command-center/` : undefined;
}

export class PersonalCore {
  private controller?: AbortController;

  constructor(private readonly env = process.env) {}

  configured() {
    const path = this.env.KAREN_PERSONAL_CORE_TOKEN_FILE;
    return Boolean(loopbackPort(this.env.KAREN_PERSONAL_CORE_PORT) && path && isAbsolute(path));
  }

  abort() { this.controller?.abort(); }

  async turn(text: string) {
    const port = loopbackPort(this.env.KAREN_PERSONAL_CORE_PORT);
    const path = this.env.KAREN_PERSONAL_CORE_TOKEN_FILE;
    if (!port || !path || !isAbsolute(path)) throw new Error('El perfil de PET aún no tiene el enlace privado con Mindspace Core.');
    let token: string;
    try { token = readFileSync(path, 'utf8').trim(); }
    catch { throw new Error('No se pudo leer la credencial privada de Mindspace Core.'); }
    if (!/^[!-~]{32,256}$/.test(token)) throw new Error('La credencial de Mindspace Core no es válida.');
    if (text.trim().length > 800) throw new Error('Resume la solicitud en hasta 800 caracteres.');
    this.abort();
    const controller = this.controller = new AbortController();
    try {
      const response = await fetch(`http://127.0.0.1:${port}/api/personal/turn`, {
        method: 'POST', redirect: 'error', signal: AbortSignal.any([controller.signal, AbortSignal.timeout(6000)]),
        headers: {Authorization: 'Bearer ' + token, 'Content-Type': 'application/json'},
        body: JSON.stringify({id: randomUUID(), text}),
      });
      const size = Number(response.headers.get('Content-Length'));
      if (response.status === 403) throw new Error('Guardian bloqueó este trabajo.');
      if (!response.ok || response.headers.get('Content-Length') === null || !Number.isInteger(size) || size < 2 || size > 8192) {
        throw new Error('Mindspace Core no confirmó la operación.');
      }
      const payload: unknown = await response.json();
      if (typeof payload !== 'object' || !payload || !('text' in payload) ||
          typeof payload.text !== 'string' || !payload.text.trim() || payload.text.length > 4500) {
        throw new Error('Mindspace Core no devolvió una respuesta válida.');
      }
      return payload.text;
    } finally {
      if (this.controller === controller) this.controller = undefined;
    }
  }
}
