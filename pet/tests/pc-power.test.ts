import { EventEmitter } from 'node:events';
import { PassThrough } from 'node:stream';
import { describe, expect, it, vi } from 'vitest';
import { cancelsShutdown, parseOrder, PcPower, powerArguments, shutdownArguments } from '../electron/pc-power.js';

const id = '11111111-2222-3333-4444-555555555555', config = { host: 'karen-local', container: 101, port: 1, remotePort: 1 };
function fake() {
  const child = Object.assign(new EventEmitter(), { stdin: new PassThrough(), stdout: new PassThrough(), kill: vi.fn() });
  const sent: string[] = [];
  child.stdin.on('data', d => sent.push(String(d)));
  return { child, sent };
}
const settle = () => new Promise(r => setTimeout(r, 20));

describe('power orders from the server', () => {
  it('understands only its two words', () => {
    expect(parseOrder(JSON.stringify({ id, op: 'shutdown' }))?.op).toBe('shutdown');
    expect(parseOrder(JSON.stringify({ id, op: 'cancel' }))?.op).toBe('cancel');
    for (const op of ['restart', 'shutdown /f', '', null, ['shutdown']]) expect(parseOrder(JSON.stringify({ id, op }))?.op).toBeUndefined();
    expect(parseOrder('x')).toBeUndefined();
    expect(parseOrder('{"id":"a;b","op":"shutdown"}')).toBeUndefined();
  });
  it('leaves a minute to change his mind', () => {
    expect(shutdownArguments('shutdown').slice(0, 3)).toEqual(['/s', '/t', '60']);
    expect(shutdownArguments('cancel')).toEqual(['/a']);
    expect(powerArguments(config).at(-1)).toBe('pct exec 101 -- nc -U /var/lib/karen/pc-power/pc.sock');
  });
  it('runs an order and answers it; a dry run only answers', async () => {
    for (const dryRun of [false, true]) {
      const { child, sent } = fake(), run = vi.fn(async () => true);
      const power = new PcPower(config, { dryRun, run, connect: () => child as never });
      power.start();
      child.stdout.write(JSON.stringify({ id, op: 'shutdown' }) + '\n' + JSON.stringify({ id, op: 'format' }) + '\n');
      await settle();
      expect(run).toHaveBeenCalledTimes(dryRun ? 0 : 1);
      expect(sent.join('')).toContain(`"status":"${dryRun ? 'test' : 'ok'}"`);
      expect(sent.join('')).toContain('"status":"refused"');
      power.stop();
      expect(child.kill).toHaveBeenCalled();
    }
  });
  it('hears "cancela el apagado" and nothing similar', () => {
    for (const text of ['Cancela el apagado', 'Karen, cancela el apagado por favor', 'No apagues la PC']) expect(cancelsShutdown(text)).toBe(true);
    for (const text of ['cancela', 'apaga la pc', 'no apagues la luz', 'cancela el apagado del abanico']) expect(cancelsShutdown(text)).toBe(false);
  });
});
