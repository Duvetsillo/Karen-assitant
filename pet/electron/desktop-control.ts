import { randomBytes, timingSafeEqual } from 'node:crypto';
import { appendFileSync, closeSync, existsSync, mkdirSync, openSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { createServer, type Server } from 'node:http';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

export class DesktopControl {
  private server?: Server;
  private operation?: Promise<void>;
  private readonly marker: string;
  private readonly endpoint: string;

  constructor(private readonly directory: string, private readonly bridgeDirectory?: string) {
    this.marker = join(directory, 'closed-by-user');
    this.endpoint = join(directory, 'desktop-control.json');
  }

  get closed() { return existsSync(this.marker); }
  get closing() { return this.operation !== undefined; }
  get bridgeInstalled() { return Boolean(this.bridgeDirectory && existsSync(this.bridgeDirectory)); }
  get gpuPaused() { return this.bridgeInstalled && existsSync(join(this.bridgeDirectory!, 'paused')); }
  get gpuAllowed() { return this.bridgeInstalled && !this.gpuPaused; }

  resume() {
    rmSync(this.marker, {force: true});
  }

  setGpuPaused(paused: boolean) {
    if (!this.bridgeInstalled) throw new Error('El puente GPU no está instalado.');
    const path = join(this.bridgeDirectory!, 'paused');
    if (paused) closeSync(openSync(path, 'a'));
    else rmSync(path, {force: true});
  }

  async listen(onClose: () => void) {
    const token = randomBytes(32).toString('base64url');
    const expected = Buffer.from('Bearer ' + token);
    const server = createServer({ requestTimeout: 3000, headersTimeout: 2000, maxHeaderSize: 2048 }, (req, res) => {
      const actual = Buffer.from(req.headers.authorization ?? '');
      if (req.method !== 'POST' || req.url !== '/shutdown' ||
          req.headers.origin || req.headers['transfer-encoding'] ||
          (req.headers['content-length'] && req.headers['content-length'] !== '0') ||
          actual.length !== expected.length || !timingSafeEqual(actual, expected)) {
        res.writeHead(403, {Connection: 'close'}).end();
        return;
      }
      try {
        onClose();
        res.writeHead(202, {Connection: 'close'}).end();
      } catch {
        res.writeHead(500, {Connection: 'close'}).end();
      }
    });
    server.setTimeout(3000, socket => socket.destroy());
    server.maxConnections = 8;
    await new Promise<void>((resolve, reject) => {
      server.once('error', reject);
      server.listen(0, '127.0.0.1', () => {
        server.off('error', reject);
        resolve();
      });
    });
    this.server = server;
    try {
      const address = server.address();
      if (!address || typeof address === 'string') throw new Error('El control local no tiene puerto.');
      mkdirSync(this.directory, {recursive: true});
      const temporary = this.endpoint + '.tmp';
      writeFileSync(temporary, JSON.stringify({port: address.port, token, pid: process.pid}), {mode: 0o600});
      renameSync(temporary, this.endpoint);
    } catch (error) {
      this.stop();
      throw error;
    }
  }

  shutdown(actions: { stopIntake: () => void; drain: () => Promise<void>; finish: () => void }) {
    if (this.operation) return this.operation;
    mkdirSync(this.directory, {recursive: true});
    closeSync(openSync(this.marker, 'a'));
    this.operation = Promise.resolve().then(async () => {
      this.log('cierre_registrado');
      if (this.bridgeInstalled) {
        try {
          closeSync(openSync(join(this.bridgeDirectory!, 'stop'), 'a'));
          this.log('puente_orden_de_parada');
        } catch { this.log('puente_marcador_error'); }
      }
      try {
        actions.stopIntake();
        await actions.drain();
        this.log('turno_cerrado');
      } catch { this.log('turno_cierre_incompleto'); }
      finally {
        this.stop();
        this.log('cierre_pet');
        actions.finish();
      }
    });
    return this.operation;
  }

  stop() {
    if (!this.server) return;
    this.server.close();
    this.server.closeAllConnections();
    this.server = undefined;
    try { rmSync(this.endpoint, {force: true}); } catch { this.log('control_archivo_pendiente'); }
  }

  private log(step: string) {
    try { appendFileSync(join(this.directory, 'desktop-lifecycle.log'), new Date().toISOString() + ' ' + step + '\n'); }
    catch { /* Logging failure must not prevent closure. */ }
  }
}

export async function drainTurn(isBusy: () => boolean, cancel: () => Promise<void>, graceMs: number) {
  const deadline = performance.now() + graceMs;
  while (isBusy() && performance.now() < deadline) await delay(50);
  if (!isBusy()) return;
  const timer = new AbortController();
  try {
    await Promise.race([cancel(), delay(1000, undefined, {signal: timer.signal})]);
  } finally { timer.abort(); }
}

export function shutdownGrace(value?: string) {
  const milliseconds = Number(value ?? '5000');
  return Number.isInteger(milliseconds) && milliseconds >= 0 && milliseconds <= 15000 ? milliseconds : 5000;
}
