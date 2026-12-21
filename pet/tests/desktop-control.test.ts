import {mkdtemp, mkdir, readFile, rm, stat} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';
import {DesktopControl, drainTurn, shutdownGrace} from '../electron/desktop-control.js';

let root: string;
let control: DesktopControl;
let bridge: string;
beforeEach(async () => {
  root = await mkdtemp(join(tmpdir(), 'karen-close-'));
  bridge = join(root, 'bridge');
  await mkdir(bridge);
  control = new DesktopControl(root, bridge);
});
afterEach(async () => {
  control.stop();
  await rm(root, {recursive: true, force: true});
});

test('requires local bearer and rejects browser origin', async () => {
  const close = vi.fn();
  await control.listen(close);
  const {port, token} = JSON.parse(await readFile(join(root, 'desktop-control.json'), 'utf8'));
  const url = 'http://127.0.0.1:' + port + '/shutdown';
  const headers = {Authorization: 'Bearer ' + token};
  expect((await fetch(url, {method: 'POST'})).status).toBe(403);
  expect((await fetch(url, {method: 'POST', headers: {...headers, Origin: 'https://example.org'}})).status).toBe(403);
  expect(close).not.toHaveBeenCalled();
  expect(control.closed).toBe(false);
  expect((await fetch(url, {method: 'POST', headers})).status).toBe(202);
  expect(close).toHaveBeenCalledOnce();
});

test('commits the marker before draining and shuts down once', async () => {
  const stopIntake = vi.fn(() => expect(control.closed).toBe(true));
  const drain = vi.fn(async () => { await stat(join(bridge, 'stop')); });
  const finish = vi.fn();
  const actions = {stopIntake, drain, finish};
  const first = control.shutdown(actions);
  expect(control.shutdown(actions)).toBe(first);
  await first;
  expect(stopIntake).toHaveBeenCalledOnce();
  expect(drain).toHaveBeenCalledOnce();
  expect(finish).toHaveBeenCalledOnce();
  expect(new DesktopControl(root).closed).toBe(true);
});

test('manual GPU pause does not resume a stopped bridge', async () => {
  await control.shutdown({stopIntake() {}, async drain() {}, finish() {}});
  control.setGpuPaused(true);
  expect(control.gpuPaused).toBe(true);
  control.setGpuPaused(false);
  expect(control.gpuPaused).toBe(false);
  expect(control.gpuAllowed).toBe(true);
  await stat(join(bridge, 'stop'));
});

test('direct resume clears the complete-shutdown marker and GPU permission is explicit', async () => {
  await control.shutdown({stopIntake() {}, async drain() {}, finish() {}});
  expect(control.closed).toBe(true);
  control.resume();
  expect(control.closed).toBe(false);
  expect(control.gpuAllowed).toBe(true);
  control.setGpuPaused(true);
  expect(control.gpuAllowed).toBe(false);
  control.setGpuPaused(false);
  expect(control.gpuAllowed).toBe(true);
});

test('drains finished turns and cancels an active turn at the deadline', async () => {
  const cancel = vi.fn(async () => {});
  await drainTurn(() => false, cancel, 0);
  expect(cancel).not.toHaveBeenCalled();
  await drainTurn(() => true, cancel, 0);
  expect(cancel).toHaveBeenCalledOnce();
  expect(shutdownGrace('7000')).toBe(7000);
  expect(shutdownGrace('-1')).toBe(5000);
});
