import { spawn, type ChildProcess } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { createServer, type Server, type Socket } from 'node:net';
import { join } from 'node:path';

export interface TunnelConfig { host: string; container?: number; port: number; remotePort: number }

/** server-tunnel.json holds only an SSH alias and ports; never a command or a key. */
export function parseTunnel(text: string): TunnelConfig {
  const raw = JSON.parse(text) as Record<string, unknown>;
  const port = (value: unknown) => Number.isInteger(value) && Number(value) >= 1024 && Number(value) <= 65535;
  if (typeof raw.host !== 'string' || !/^[a-z0-9][a-z0-9._-]{0,62}$/i.test(raw.host) || !port(raw.port) || !port(raw.remotePort) ||
      (raw.container !== undefined && !(Number.isInteger(raw.container) && Number(raw.container) >= 100 && Number(raw.container) <= 999999)))
    throw new Error('Configuración del túnel inválida.');
  return { host: raw.host, container: raw.container as number | undefined, port: Number(raw.port), remotePort: Number(raw.remotePort) };
}

export function tunnelArguments(config: TunnelConfig): string[] {
  const relay = `nc 127.0.0.1 ${config.remotePort}`;
  return ['-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=3',
    config.host, config.container ? `pct exec ${config.container} -- ${relay}` : relay];
}

/** Carry this PC's loopback port to the server's loopback Gateway through SSH. */
export class ServerTunnel {
  private server?: Server;
  private readonly open = new Map<Socket, ChildProcess>();
  constructor(private readonly config: TunnelConfig, private readonly log: (message: string) => void = () => {}) {}
  static load(directory: string, log?: (message: string) => void): ServerTunnel | undefined {
    let text: string;
    try { text = readFileSync(join(directory, 'server-tunnel.json'), 'utf8'); } catch { return undefined; }
    return new ServerTunnel(parseTunnel(text), log);
  }
  start(): Promise<void> {
    const server = createServer(socket => this.relay(socket));
    this.server = server;
    return new Promise((resolve, reject) => {
      server.once('error', reject);
      server.listen({ host: '127.0.0.1', port: this.config.port, exclusive: true }, () => {
        server.off('error', reject);
        server.on('error', () => this.log('El túnel con el servidor falló.'));
        resolve();
      });
    });
  }
  private relay(socket: Socket) {
    // One pet needs one connection; a small margin covers its reconnections.
    if (this.open.size >= 4) { socket.destroy(); return; }
    const child = spawn('ssh', tunnelArguments(this.config), { windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'] });
    this.open.set(socket, child);
    const close = () => {
      if (!this.open.delete(socket)) return;
      socket.destroy();
      child.kill();
    };
    child.once('error', () => { this.log('No se pudo iniciar SSH para llegar al servidor.'); close(); });
    child.once('exit', close);
    socket.once('error', close);
    socket.once('close', close);
    child.stdin.on('error', close);
    socket.pipe(child.stdin);
    child.stdout.pipe(socket);
  }
  stop() {
    this.server?.close();
    this.server = undefined;
    for (const [socket, child] of this.open) { socket.destroy(); child.kill(); }
    this.open.clear();
  }
}
