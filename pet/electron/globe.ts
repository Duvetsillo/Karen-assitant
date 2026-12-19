import {BrowserWindow, session} from 'electron';
import {execFile, spawn, type ChildProcess} from 'node:child_process';
import {randomUUID} from 'node:crypto';
import {join} from 'node:path';
import {promisify} from 'node:util';
import {describePass, santoDomingo, type GlobeCommand} from '../shared/globe-command.js';

export const GLOBE_COMMIT = '10c6918f1e6e2d5b3bb99e9d59ab9e58b9ab0351';
const BASE = 'http://127.0.0.1:4173';
const execute = promisify(execFile);
const BOOT = [
  'import {createServer} from "vite";',
  'const server=await createServer({server:{host:"127.0.0.1",port:4173,strictPort:true,hmr:false}});',
  'process.once("disconnect",async()=>{await server.close();process.exit(0)});',
  'await server.listen();process.send("ready");',
].join('\n');

class GlobeMcp {
  private counter = 0;
  private buffer = '';
  private readonly pending = new Map<number, {receive(value: unknown): void; fail(): void}>();

  constructor(private readonly child: ChildProcess) {
    child.stdin?.on('error', () => this.rejectPending());
    child.on('error', () => this.rejectPending());
    child.on('close', () => this.rejectPending());
    child.stdout?.setEncoding('utf8').on('data', (data: string) => {
      this.buffer += data;
      if (this.buffer.length > 1024 * 1024) { this.close(); return; }
      let end: number;
      while ((end = this.buffer.indexOf('\n')) !== -1) {
        const line = this.buffer.slice(0, end);
        this.buffer = this.buffer.slice(end + 1);
        try {
          const message = JSON.parse(line);
          const request = this.pending.get(message.id);
          if (!request) continue;
          if (message.error || !message.result) request.fail();
          else request.receive(message.result);
        } catch { this.close(); return; }
      }
    });
  }

  private rejectPending() { for (const request of this.pending.values()) request.fail(); }
  close() {
    this.rejectPending();
    this.child.stdin?.end();
    const timer = setTimeout(() => {
      if (this.child.exitCode === null && this.child.signalCode === null) this.child.kill();
    }, 500);
    timer.unref();
  }

  request<T>(method: string, params: unknown, timeoutMs = 12000): Promise<T> {
    const id = ++this.counter;
    return new Promise<T>((resolve, reject) => {
      const finish = () => { clearTimeout(timer); this.pending.delete(id); };
      const fail = () => {
        finish();
        reject(new Error('God’s Eye View no devolvió un resultado utilizable.'));
      };
      const timer = setTimeout(() => {
        this.notify('notifications/cancelled', {requestId: id});
        fail();
      }, timeoutMs);
      this.pending.set(id, {receive: result => { finish(); resolve(result as T); }, fail});
      if (!this.child.stdin?.writable) { fail(); return; }
      this.child.stdin.write(JSON.stringify({jsonrpc: '2.0', id, method, params}) + '\n');
    });
  }
  notify(method: string, params: unknown = {}) {
    if (this.child.stdin?.writable) this.child.stdin.write(JSON.stringify({jsonrpc: '2.0', method, params}) + '\n');
  }
}

export function globeViewUrl(value: unknown) {
  if (typeof value !== 'string' || value.length > 4096) throw new Error('Vista local inválida.');
  const url = new URL(value);
  if (url.origin !== BASE || url.pathname !== '/' || url.username || url.password)
    throw new Error('Vista local inválida.');
  return url.href;
}

export class DesktopGlobe {
  private server?: ChildProcess;
  private mcp?: GlobeMcp;
  private window?: BrowserWindow;
  private running = false;
  private starting?: AbortController;
  private place = 'Santo Domingo';
  private layers = new Set<string>();
  constructor(private readonly folder: string, private readonly profile: string) {}

  stop() {
    this.starting?.abort();
    const window = this.window;
    this.window = undefined;
    if (window && !window.isDestroyed()) window.destroy();
    this.mcp?.close();
    this.mcp = undefined;
    const server = this.server;
    if (server?.connected) server.disconnect();
    if (server) {
      const force = setTimeout(() => {
        if (server.exitCode === null && server.signalCode === null) server.kill();
      }, 1000);
      force.unref();
    }
    this.server = undefined;
  }

  private async start() {
    if (this.server?.exitCode === null && this.mcp) return this.mcp;
    this.stop();
    const controller = new AbortController();
    this.starting = controller;
    const {stdout} = await execute('git', ['-C', this.folder, 'rev-parse', 'HEAD'], {windowsHide: true, timeout: 3000});
    if (stdout.trim() !== GLOBE_COMMIT) throw new Error('La versión de God’s Eye View no coincide con el commit fijado.');
    await execute('git', ['-C', this.folder, 'diff', '--quiet', 'HEAD', '--'], {windowsHide: true, timeout: 3000});
    controller.signal.throwIfAborted();
    const env = Object.fromEntries(Object.entries(process.env).filter(([name]) =>
      /^(PATH|SystemRoot|SystemDrive|TEMP|TMP|LOCALAPPDATA|APPDATA|USERPROFILE|windir)$/i.test(name)));
    Object.assign(env, {HOST: '127.0.0.1', PORT: '4173', OPENAI_API_KEY: '', GEMINI_API_KEY: '',
      CODEX_HOME: join(this.profile, 'globe-no-codex'), GEV_KEY_SETUP_TRUSTED_PEERS: 'none'});
    const server = spawn('node', ['--input-type=module', '--eval', BOOT], {
      cwd: this.folder, env, windowsHide: true, stdio: ['ignore', 'ignore', 'ignore', 'ipc'],
    });
    this.server = server;
    try {
      await new Promise<void>((resolve, reject) => {
        const fail = () => { clearTimeout(timer); reject(new Error('God’s Eye View no abrió el puerto local 4173.')); };
        const timer = setTimeout(fail, 12000);
        controller.signal.addEventListener('abort', fail, {once: true});
        server.once('error', fail);
        server.once('exit', fail);
        server.once('message', message => {
          if (message !== 'ready') { fail(); return; }
          clearTimeout(timer);
          controller.signal.removeEventListener('abort', fail);
          resolve();
        });
      });
      controller.signal.throwIfAborted();
      const child = spawn('node', ['server/mcp/stdio.js', '--api-base', BASE], {
        cwd: this.folder, env, windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'],
      });
      const mcp = new GlobeMcp(child);
      this.mcp = mcp;
      await mcp.request('initialize', {protocolVersion: '2025-06-18', capabilities: {},
        clientInfo: {name: 'karen-desktop', version: '1'}});
      mcp.notify('notifications/initialized');
      return mcp;
    } catch (error) { this.stop(); throw error; }
  }

  async run(command: GlobeCommand) {
    if (this.running) throw new Error('El globo aún está procesando el comando anterior.');
    this.running = true;
    try {
      const mcp = await this.start();
      if (command.kind === 'pass') {
        const location = command.place.toLowerCase() === 'santo domingo' ? santoDomingo : {place: command.place};
        const station = /^(?:iss|25544)$/i.test(command.name);
        const result = await mcp.request<{structuredContent?: Parameters<typeof describePass>[0]; isError?: boolean}>('tools/call', {
          name: 'next_satellite_pass', arguments: {location, hours: 48,
            ...(station ? {group: 'stations'} : {satellite: command.name})},
        }, 22000);
        if (result.isError || !result.structuredContent)
          throw new Error('La fuente de satélites no confirmó un pase.');
        return describePass(result.structuredContent, command.name, command.place);
      }
      const place = command.kind === 'open' ? command.place || this.place : this.place;
      const layers = new Set(this.layers);
      if (command.kind === 'layer') {
        if (command.enabled) layers.add(command.layer);
        else layers.delete(command.layer);
      }
      const area = place.toLowerCase() === 'santo domingo' ? {...santoDomingo, radius_km: 20} : {place};
      const view = await mcp.request<{structuredContent?: {url: string}}>('tools/call', {
        name: 'show_in_gods_eye_view', arguments: {area, layers: [...layers]},
      });
      await this.show(globeViewUrl(view.structuredContent?.url));
      this.place = place;
      this.layers = layers;
      return command.kind === 'layer' ? 'Actualicé las capas del globo.' : 'Abrí el globo en ' + place + '.';
    } finally { this.running = false; }
  }

  private async show(url: string) {
    if (!this.window || this.window.isDestroyed()) {
      const profile = session.fromPartition('karen-globe-' + randomUUID());
      profile.setPermissionRequestHandler((_, _permission, callback) => callback(false));
      profile.setPermissionCheckHandler(() => false);
      profile.on('will-download', event => event.preventDefault());
      profile.webRequest.onBeforeRequest((request, callback) => {
        const target = new URL(request.url);
        callback({cancel: (target.origin === BASE && (
          request.method !== 'GET' && request.method !== 'HEAD' ||
          /^\/api\/(?:openai|gemini|realtime)(?:\/|$)/.test(target.pathname)
        )) || /(?:^|\.)(?:openai\.com|googleapis\.com)$/.test(target.hostname) &&
          /generativelanguage|openai|aiplatform/.test(target.hostname)});
      });
      this.window = new BrowserWindow({title: 'Karen · God’s Eye View', width: 1150, height: 740,
        webPreferences: {session: profile, sandbox: true, nodeIntegration: false, contextIsolation: true}});
      this.window.webContents.setWindowOpenHandler(() => ({action: 'deny'}));
      this.window.webContents.on('will-navigate', event => event.preventDefault());
      this.window.webContents.on('will-redirect', event => event.preventDefault());
      const window = this.window;
      window.on('closed', () => { if (this.window === window) this.stop(); });
    }
    await this.window.loadURL(url);
  }
}
