import { spawn, type ChildProcess } from 'node:child_process';
import type { TunnelConfig } from './server-tunnel.js';

export const SHUTDOWN_SECONDS = 60;
export type PowerOrder = 'shutdown' | 'cancel';
const SOCKET = '/var/lib/karen/pc-power/pc.sock';

export function powerArguments(config: TunnelConfig): string[] {
  const relay = `nc -U ${SOCKET}`;
  return ['-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=3',
    config.host, config.container ? `pct exec ${config.container} -- ${relay}` : relay];
}

/** Only two words are understood; anything else from the server is refused. */
export function parseOrder(line: string): { id: string; op?: PowerOrder } | undefined {
  try {
    const { id, op } = JSON.parse(line) as Record<string, unknown>;
    if (typeof id !== 'string' || !/^[0-9a-f-]{36}$/.test(id)) return undefined;
    return { id, op: op === 'shutdown' || op === 'cancel' ? op : undefined };
  } catch { return undefined; }
}

export function shutdownArguments(op: PowerOrder): string[] {
  return op === 'cancel' ? ['/a'] : ['/s', '/t', String(SHUTDOWN_SECONDS), '/c', 'Karen: apagado pedido por ti. Para cancelarlo, dile «cancela el apagado».'];
}

/** "cancela el apagado", as spoken to the pet. */
export function cancelsShutdown(text: string): boolean {
  const said = text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[¿?¡!.,:;]+/g, ' ').replace(/\s+/g, ' ').trim();
  return /^(?:(?:oye|hey) )?(?:karen )?(?:cancelar? (?:el )?apagado|no apagues (?:la|mi) (?:pc|computadora))(?: (?:karen|por favor))*$/.test(said);
}

export function runShutdown(op: PowerOrder): Promise<boolean> {
  return new Promise(resolve => {
    const child = spawn(`${process.env.SystemRoot || 'C:\\Windows'}\\System32\\shutdown.exe`, shutdownArguments(op), { windowsHide: true, stdio: 'ignore' });
    child.once('error', () => resolve(false));
    child.once('exit', code => resolve(code === 0));
  });
}

/** Hold one outbound connection to the server and carry out its two power orders. */
export class PcPower {
  private child?: ChildProcess;
  private timer?: NodeJS.Timeout;
  private stopped = false;
  private retry = 5000;
  constructor(private readonly config: TunnelConfig, private readonly options: {
    dryRun?: boolean;
    run?: (op: PowerOrder) => Promise<boolean>;
    onOrder?: (op: PowerOrder) => void;
    log?: (message: string) => void;
    connect?: (config: TunnelConfig) => ChildProcess;
  } = {}) {}
  start() {
    if (this.stopped || this.child) return;
    const child = this.options.connect?.(this.config) ?? spawn('ssh', powerArguments(this.config), { windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'] });
    this.child = child;
    const since = Date.now();
    let data = '';
    const again = () => {
      if (this.child !== child) return;
      this.child = undefined;
      child.kill();
      if (this.stopped) return;
      this.retry = Date.now() - since > 60000 ? 5000 : Math.min(this.retry * 2, 120000);
      this.timer = setTimeout(() => this.start(), this.retry);
    };
    child.once('error', again);
    child.once('exit', again);
    child.stdin!.on('error', again);
    child.stdin!.write('{"hello":"karen-pc"}\n');
    child.stdout!.setEncoding('utf8');
    child.stdout!.on('data', (chunk: string) => {
      data += chunk;
      if (data.length > 2000) { again(); return; }
      for (let at: number; (at = data.indexOf('\n')) >= 0; data = data.slice(at + 1)) void this.obey(child, data.slice(0, at));
    });
  }
  private async obey(child: ChildProcess, line: string) {
    const order = parseOrder(line);
    if (!order) return;
    let status = 'refused';
    if (order.op) {
      if (this.options.dryRun) status = 'test';
      else if (await (this.options.run ?? runShutdown)(order.op)) { status = 'ok'; this.options.onOrder?.(order.op); }
      this.options.log?.(`Orden de energía: ${order.op} (${status}).`);
    }
    if (this.child === child) child.stdin!.write(JSON.stringify({ id: order.id, status }) + '\n');
  }
  stop() {
    this.stopped = true;
    clearTimeout(this.timer);
    this.child?.kill();
    this.child = undefined;
  }
}
