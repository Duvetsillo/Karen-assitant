import { execFile, spawn } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';
import { APPS, type AppName } from '../shared/app-commands.js';

const running = (image: string) => new Promise<boolean>(resolve =>
  execFile('tasklist.exe', ['/FI', `IMAGENAME eq ${image}`, '/NH', '/FO', 'CSV'], { windowsHide: true, timeout: 5000 },
    (error, output) => resolve(!error && output.toLowerCase().includes(`"${image.toLowerCase()}"`))));
const launch = (id: string) => new Promise<void>((resolve, reject) => {
  // Explorer reports failure even when it opens the app, so the process list decides.
  const child = spawn('explorer.exe', [`shell:AppsFolder\\${id}`], { stdio: 'ignore', detached: true });
  child.once('error', reject);
  child.once('spawn', () => { child.unref(); resolve(); });
});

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
