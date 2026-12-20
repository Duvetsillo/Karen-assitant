import {BrowserWindow, session} from 'electron';
import {randomBytes, randomUUID, timingSafeEqual} from 'node:crypto';
import {appendFileSync} from 'node:fs';
import {createServer} from 'node:http';
import {connect, type Socket} from 'node:net';
import {setTimeout as delay} from 'node:timers/promises';
import {publicAddress, publicUrl, webTextScript} from './public-web.js';

const TIMEOUT_MS = 12000;
const MAX_BYTES = 12 * 1024 * 1024;
const MAX_REQUESTS = 70;

/** A per-page proxy resolves once and dials the validated address, preserving browser TLS. */
async function startProxy() {
  const password = randomBytes(24).toString('base64url');
  const secret = Buffer.from('Basic ' + Buffer.from('karen:' + password).toString('base64'));
  const sockets = new Set<Socket>();
  let bytes = 0;
  const server = createServer({requestTimeout: 3000, headersTimeout: 2000, maxHeaderSize: 4096}, (_, response) => {
    response.writeHead(403).end();
  });
  const track = (socket: Socket) => {
    sockets.add(socket);
    socket.on('close', () => sockets.delete(socket));
    socket.on('error', () => socket.destroy());
    socket.setTimeout(TIMEOUT_MS, () => socket.destroy());
  };
  const close = () => {
    server.close();
    for (const socket of sockets) socket.destroy();
  };
  server.maxConnections = 16;
  server.on('connection', track);
  server.on('connect', async (request, stream, head) => {
    const socket = stream as Socket;
    const actual = Buffer.from(request.headers['proxy-authorization'] ?? '');
    if (actual.length !== secret.length || !timingSafeEqual(actual, secret)) {
      socket.end('HTTP/1.1 407 Proxy Authentication Required\r\nProxy-Authenticate: Basic realm="Karen"\r\nConnection: close\r\nContent-Length: 0\r\n\r\n');
      return;
    }
    try {
      if (!/^[a-z0-9.-]+:443$/i.test(request.url ?? '')) throw new Error('invalid_connect');
      const target = publicUrl('https://' + request.url);
      const address = await publicAddress(target.hostname);
      if (socket.destroyed) return;
      const upstream = connect({host: address, port: 443}, () => {
        if (socket.destroyed) { upstream.destroy(); return; }
        socket.write('HTTP/1.1 200 Connection Established\r\n\r\n');
        if (head.length) upstream.write(head);
        upstream.pipe(socket);
        socket.pipe(upstream);
      });
      track(upstream);
      upstream.on('close', () => socket.destroy());
      socket.on('close', () => upstream.destroy());
      for (const peer of [socket, upstream]) peer.on('data', (data: Buffer) => {
        bytes += data.length;
        if (bytes > MAX_BYTES) close();
      });
    } catch {
      socket.end('HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: 0\r\n\r\n');
    }
  });
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  const address = server.address();
  if (!address || typeof address === 'string') { close(); throw new Error('No se pudo abrir el lector local.'); }
  return {port: address.port, password, close};
}

export class WebReader {
  private controller?: AbortController;
  constructor(private readonly audit: string) {}

  stop() { this.controller?.abort(); }

  async search(query: string) {
    const term = encodeURIComponent(query.trim().slice(0, 240));
    const general = await this.read('https://www.google.com/search?gbv=1&q=' + term);
    if (general.text.trim() && !/unusual traffic|captcha|enable javascript|enable JavaScript/i.test(general.text))
      return general;
    const fallback = await this.read('https://en.wikipedia.org/w/api.php?action=opensearch&format=json&limit=5&search=' + term);
    const rows: unknown = JSON.parse(fallback.text);
    if (!Array.isArray(rows) || !Array.isArray(rows[1]) || !Array.isArray(rows[3]))
      throw new Error('La búsqueda pública no devolvió resultados utilizables.');
    const titles: unknown[] = rows[1];
    const links: unknown[] = rows[3];
    const text = titles.slice(0, 5).flatMap((title, index) => {
      const link = links[index];
      if (typeof title !== 'string' || typeof link !== 'string' || !link.startsWith('https://en.wikipedia.org/wiki/'))
        return [];
      return ['- ' + title.slice(0, 120) + ' · ' + link.slice(0, 400)];
    }).join('\n');
    return {source: fallback.source, title: 'Búsqueda alternativa en Wikipedia', text: text || 'Sin resultados.'};
  }

  async read(input: string) {
    if (this.controller) throw new Error('El lector ya está ocupado.');
    const url = publicUrl(input);
    const controller = new AbortController();
    this.controller = controller;
    const timeout = setTimeout(() => controller.abort(), TIMEOUT_MS);
    let window: BrowserWindow | undefined;
    let proxy: Awaited<ReturnType<typeof startProxy>> | undefined;
    let profile: ReturnType<typeof session.fromPartition> | undefined;
    try {
      proxy = await startProxy();
      const credential = proxy;
      controller.signal.throwIfAborted();
      profile = session.fromPartition('karen-reader-' + randomUUID(), {cache: false});
      let requests = 0;
      profile.setPermissionRequestHandler((_, _permission, callback) => callback(false));
      profile.setPermissionCheckHandler(() => false);
      profile.on('will-download', event => event.preventDefault());
      profile.webRequest.onBeforeRequest((details, callback) => {
        try {
          const requested = publicUrl(details.url);
          const cancel = ++requests > MAX_REQUESTS || controller.signal.aborted ||
            !['GET', 'HEAD'].includes(details.method) ||
            (details.resourceType === 'mainFrame' && requested.href !== url.href);
          callback({cancel});
        } catch { callback({cancel: true}); }
      });
      await profile.setProxy({
        mode: 'fixed_servers', proxyRules: 'http=127.0.0.1:' + proxy.port + ';https=127.0.0.1:' + proxy.port,
        proxyBypassRules: '<-loopback>',
      });
      controller.signal.throwIfAborted();
      window = new BrowserWindow({show: false, webPreferences: {
        session: profile, sandbox: true, contextIsolation: true, nodeIntegration: false, devTools: false,
      }});
      const main = window.webContents;
      main.setWebRTCIPHandlingPolicy('disable_non_proxied_udp');
      main.setWindowOpenHandler(() => ({action: 'deny'}));
      main.on('will-navigate', event => event.preventDefault());
      main.on('will-redirect', event => event.preventDefault());
      main.on('login', (event, _details, auth, callback) => {
        event.preventDefault();
        if (auth.isProxy && auth.host === '127.0.0.1' && auth.port === credential.port)
          callback('karen', credential.password);
        else callback();
      });
      controller.signal.addEventListener('abort', () => {
        if (window && !window.isDestroyed()) window.destroy();
      }, {once: true});
      appendFileSync(this.audit, JSON.stringify({at: new Date().toISOString(), origin: url.origin}) + '\n');
      await window.loadURL(url.href);
      await delay(600, undefined, {signal: controller.signal});
      const result = await main.executeJavaScriptInIsolatedWorld(1, [{code: webTextScript}]);
      return {source: url.origin, title: String(result.title).slice(0, 200), text: String(result.text).slice(0, 12000)};
    } catch {
      throw new Error(controller.signal.aborted ? 'Lectura cancelada o tiempo agotado.' : 'No se pudo leer la página pública.');
    } finally {
      clearTimeout(timeout);
      if (window && !window.isDestroyed()) window.destroy();
      proxy?.close();
      if (profile) {
        profile.webRequest.onBeforeRequest(null);
        void profile.clearStorageData().catch(() => {});
      }
      this.controller = undefined;
    }
  }
}
