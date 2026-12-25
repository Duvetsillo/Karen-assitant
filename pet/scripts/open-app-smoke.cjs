// Asks the packaged pet to open Spotify, with a temporary profile and no server.
const { _electron: electron } = require('@playwright/test');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path'), assert = require('node:assert/strict');
(async () => {
  const env = { ...process.env, KAREN_QA_PROFILE: fs.mkdtempSync(path.join(os.tmpdir(), 'karen-open-app-')) };
  for (const key of ['ELECTRON_RUN_AS_NODE', 'KAREN_CORE_DB', 'KAREN_TASKS_DB']) delete env[key];
  fs.writeFileSync(path.join(env.KAREN_QA_PROFILE, 'settings.json'), JSON.stringify({ fullscreenHide: false, introEnabled: false, voiceEnabled: false, mode: 'normal', gatewayUrl: 'ws://127.0.0.1:1', authSource: 'stored' }));
  const packaged = process.env.KAREN_SMOKE_EXECUTABLE;
  const app = await electron.launch({ ...(packaged ? { executablePath: packaged, args: ['--qa'] } : { args: [path.resolve(__dirname, '..'), '--qa'] }), env, timeout: 30000 });
  try {
    await new Promise(done => setTimeout(done, 1700));
    const panel = app.windows().find(w => w.url().includes('view=settings'));
    assert(panel, 'El panel debe arrancar');
    await panel.waitForSelector('h1');
    panel.setDefaultTimeout(6000);
    await panel.keyboard.press('Control+k');
    const field = panel.getByRole('searchbox', { name: 'Buscar sección' });
    await field.fill('Conversación'); await field.press('Enter');
    const box = panel.locator('textarea:visible').first();
    await box.fill('Karen, abre Spotify'); await box.press('Enter');
    await panel.getByText('Listo, Spotify está abierto.').first().waitFor({ timeout: 12000 });
    console.log('ok: respondió «Listo, Spotify está abierto.»');
    await panel.screenshot({ path: process.env.KAREN_SMOKE_SHOT || 'qa/open-app.png' });
  } catch (error) {
    await app.windows().find(w => w.url().includes('view=settings'))?.screenshot({ path: process.env.KAREN_SMOKE_SHOT || 'qa/open-app.png' });
    throw error;
  } finally { await app.close(); fs.rmSync(env.KAREN_QA_PROFILE, { recursive: true, force: true }); }
})().catch(error => { console.error(String(error).slice(0, 600)); process.exitCode = 1; });
