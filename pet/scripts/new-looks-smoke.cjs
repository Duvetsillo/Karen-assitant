// Capturas reales de los seis estilos nuevos en la app, con perfil desechable y sin servidor.
const { _electron: electron } = require('@playwright/test');
const { createCoreQaProfile } = require('./core-qa-profile.cjs');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
(async () => {
  const { directory, profile, cleanup } = createCoreQaProfile('karen-native-looks-');
  const prefs = path.join(profile, 'settings.json');
  fs.writeFileSync(prefs, JSON.stringify({ ...JSON.parse(fs.readFileSync(prefs, 'utf8')), fullscreenHide: false }));
  const core = path.join(directory, 'core.sqlite3');
  execFileSync('python', ['-c', 'from conversations import Conversations; import sys; Conversations(sys.argv[1]).current()', core], { cwd: path.resolve('../runtime') });
  const env = { ...process.env, KAREN_QA_PROFILE: profile, KAREN_CORE_DB: core }; delete env.ELECTRON_RUN_AS_NODE;
  const app = await electron.launch({ args: [path.resolve('.'), '--qa'], env }), errors = [];
  fs.mkdirSync('qa/looks', { recursive: true });
  try {
    await app.firstWindow();
    const find = view => app.windows().find(w => w.url().includes(view));
    const panel = find('view=settings') || await app.waitForEvent('window', { predicate: w => w.url().includes('view=settings') });
    await panel.waitForSelector('h1'); const pet = find('view=pet'); await pet.waitForSelector('canvas');
    for (const page of app.windows()) page.on('pageerror', e => errors.push(e.message));
    const settings = v => panel.evaluate(v => window.karen.settings(v), v);
    await settings({ voiceEnabled: false, sttEnabled: false, wakeWordEnabled: false, scale: 1.6, animations: true, particles: true, cursorTracking: false, sleepAfter: 3600, idleActivities: false });
    for (const style of ['crystal', 'renewed', 'cape', 'nebula', 'fox', 'axolotl', 'dragon']) {
      await settings({ petStyle: style });
      for (const state of ['IDLE', 'HAPPY', 'LISTENING', 'SLEEPING']) {
        await panel.evaluate(s => window.karen.demo(s), state); await pet.waitForTimeout(state === 'SLEEPING' ? 1800 : 1100);
        await pet.locator('canvas').screenshot({ path: `qa/looks/${style}-${state.toLowerCase()}.png`, omitBackground: true });
      }
      assert.equal((await panel.evaluate(() => window.karen.snapshot())).settings.petStyle, style);
    }
    await panel.keyboard.press('Control+k'); await panel.getByRole('searchbox', { name: 'Buscar sección' }).fill('Apariencia'); await panel.keyboard.press('Enter');
    await panel.getByRole('radio', { name: /Dragoncita/ }).focus();
    await panel.screenshot({ path: 'qa/looks/selector.png' });
    assert.deepEqual(errors, []); console.log('Estilos nuevos: correcto');
  } finally { await app.close(); cleanup(); }
  process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
