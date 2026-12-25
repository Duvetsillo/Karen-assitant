import { afterEach, describe, expect, it, vi } from 'vitest';
import { EventEmitter, once } from 'node:events';
import { connect, createServer } from 'node:net';
import { PassThrough } from 'node:stream';
import { spawn } from 'node:child_process';
import { ServerTunnel, parseTunnel, tunnelArguments } from '../electron/server-tunnel';
vi.mock('node:child_process', async original => ({ ...await original<typeof import('node:child_process')>(), spawn: vi.fn() }));
afterEach(() => vi.clearAllMocks());

const freePort = async () => {
  const server = createServer().listen(0, '127.0.0.1');
  await once(server, 'listening');
  const { port } = server.address() as { port: number };
  server.close();
  await once(server, 'close');
  return port;
};

describe('túnel con la Karen del servidor', () => {
  it('solo acepta un alias SSH y puertos', () => {
    const config = parseTunnel('{"host":"mi-servidor","container":101,"port":18791,"remotePort":18789}');
    expect(tunnelArguments(config).slice(-2)).toEqual(['mi-servidor', 'pct exec 101 -- nc 127.0.0.1 18789']);
    for (const bad of ['{"host":"-oProxyCommand=calc","port":18791,"remotePort":18789}', '{"host":"a b","port":18791,"remotePort":18789}',
      '{"host":"a","port":80,"remotePort":18789}', '{"host":"a","port":18791,"remotePort":"18789; rm"}',
      '{"host":"a","container":"1;id","port":18791,"remotePort":18789}'])
      expect(() => parseTunnel(bad)).toThrow('inválida');
  });
  it('sin archivo de configuración no hace nada', () => {
    expect(ServerTunnel.load('Z:/no-existe')).toBeUndefined();
  });
  it('lleva los datos en ambos sentidos y cierra SSH con la conexión', async () => {
    const child = Object.assign(new EventEmitter(), { stdin: new PassThrough(), stdout: new PassThrough(), kill: vi.fn() });
    vi.mocked(spawn).mockReturnValue(child as never);
    const port = await freePort();
    const tunnel = new ServerTunnel({ host: 'a', port, remotePort: 18789 });
    await tunnel.start();
    try {
      const socket = connect(port, '127.0.0.1');
      await once(socket, 'connect');
      socket.write('hola');
      expect(String((await once(child.stdin, 'data'))[0])).toBe('hola');
      child.stdout.write('respuesta');
      expect(String((await once(socket, 'data'))[0])).toBe('respuesta');
      socket.destroy();
      await vi.waitFor(() => expect(child.kill).toHaveBeenCalled());
    } finally { tunnel.stop(); }
  });
});
