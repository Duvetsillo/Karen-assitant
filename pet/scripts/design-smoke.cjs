/* Capturas del panel, la mascota y la cápsula con un perfil temporal; comprueba navegación y desbordes. */
const { _electron: electron } = require('@playwright/test');
const fs = require('node:fs'), path = require('node:path'), os = require('node:os'), assert = require('node:assert/strict');
(async () => {
  const env = { ...process.env }; delete env.ELECTRON_RUN_AS_NODE; delete env.KAREN_CORE_DB; delete env.KAREN_TASKS_DB;
  const profile = env.KAREN_QA_PROFILE = fs.mkdtempSync(path.join(os.tmpdir(), 'karen-design-'));
  fs.writeFileSync(path.join(profile, 'settings.json'), JSON.stringify({ fullscreenHide: false, introEnabled: false, mode: 'normal', gatewayUrl: 'ws://127.0.0.1:1', authSource: 'stored' }));
  fs.mkdirSync('qa/design', { recursive: true });
  const app = await electron.launch({ args: [path.resolve(__dirname, '..'), '--qa'], env, timeout: 30000 });
  const errors = [], shot = (page, name) => page.screenshot({ path: `qa/design/${name}.png` });
  try {
    await new Promise(r => setTimeout(r, 1800));
    const panel = app.windows().find(w => w.url().includes('view=settings')), pet = app.windows().find(w => w.url().includes('view=pet'));
    assert(panel && pet);
    for (const w of [panel, pet]) w.on('pageerror', e => errors.push(e.message));
    await panel.waitForSelector('h1', { timeout: 8000 });
    const open = async name => {
      await panel.keyboard.press('Control+k'); const field = panel.getByRole('searchbox', { name: 'Buscar sección' });
      await field.fill(name); await panel.getByRole('navigation').getByRole('button', { name, exact: true }).click(); await panel.waitForTimeout(200);
    };
    const resize = (width, height) => app.evaluate(({ BrowserWindow }, size) => BrowserWindow.getAllWindows().find(w => w.webContents.getURL().includes('view=settings')).setSize(...size), [width, height]);
    const all = ['Presencia', 'Conversación', 'Centro de control', 'Apariencia', 'Comportamiento', 'Voz', 'Iniciativa', 'Música', 'OpenClaw', 'Percepción', 'Privacidad', 'Sistema', 'Diagnóstico', 'Memoria'];
    for (const [prefix, width, height] of [['', 1180, 820], ['min-', 820, 620]]) {
      await resize(width, height);
      for (const name of all) {
        await open(name);
        assert(await panel.evaluate(() => { const b = document.querySelector('.page-body'); return b.scrollWidth <= b.clientWidth + 1; }), `${prefix}${name} se desborda`);
        await shot(panel, prefix + name);
      }
    }
    await resize(1180, 820); await open('Conversación');
    await panel.getByRole('textbox', { name: 'Mensaje para Karen' }).fill('/tareas'); await panel.getByRole('button', { name: 'Enviar mensaje', exact: true }).click();
    await panel.locator('.message.assistant').first().waitFor(); await panel.waitForTimeout(500);
    await shot(panel, 'mensajes'); await shot(pet, 'globo');
    await open('Música'); await panel.getByRole('button', { name: 'Abrir reproductor', exact: true }).click(); await panel.waitForTimeout(900);
    const music = app.windows().find(w => w.url().includes('view=music')); assert(music, 'La cápsula debe abrirse'); await shot(music, 'capsula');
    await pet.getByRole('button', { name: 'Abrir mensaje', exact: true }).evaluate(node => { node.click(); node.focus(); }); await pet.waitForTimeout(400); await shot(pet, 'mascota');
    assert.deepEqual(errors, []); console.log('Diseño: correcto');
  } finally { await app.close(); fs.rmSync(profile, { recursive: true, force: true }); }
})().catch(error => { console.error(error); process.exitCode = 1; });
