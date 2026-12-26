import { execFile, spawn } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';
import { APPS, type AppName } from '../shared/app-commands.js';
import { isSpotifyTrack } from './spotify-library.js';

const running = (image: string) => new Promise<boolean>(resolve =>
  execFile('tasklist.exe', ['/FI', `IMAGENAME eq ${image}`, '/NH', '/FO', 'CSV'], { windowsHide: true, timeout: 5000 },
    (error, output) => resolve(!error && output.toLowerCase().includes(`"${image.toLowerCase()}"`))));
const explorer = (target: string) => new Promise<void>((resolve, reject) => {
  // Explorer reports failure even when it opens the app, so the process list decides.
  const child = spawn('explorer.exe', [target], { stdio: 'ignore', detached: true });
  child.once('error', reject);
  child.once('spawn', () => { child.unref(); resolve(); });
});

const launch = (id: string) => explorer(`shell:AppsFolder\\${id}`);
export const openTrack = async (uri: string) => {
  if (!isSpotifyTrack(uri)) throw new Error('Canción inválida.');
  await explorer(uri);
};

/** Open one app from the fixed list and say what Windows really shows. */
export async function openApp(name: AppName, system = { launch, running, wait: () => delay(500) }): Promise<string> {
  const app = APPS[name];
  try { await system.launch(app.id); }
  catch { return `Windows no me dejó abrir ${app.name}.`; }
  for (let attempt = 0; attempt < 16; attempt++) {
    if (await system.running(app.process)) return `Listo, ${app.name} está abierto.`;
    await system.wait();
  }
  return `Le pedí a Windows que abriera ${app.name}, pero no lo veo abierto.`;
}
