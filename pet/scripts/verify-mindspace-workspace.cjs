const { _electron } = require('playwright');
const { mkdtemp, readFile, rm } = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');

async function launch(profile) {
    return _electron.launch({
        executablePath: require('electron'),
        args: [path.join(__dirname, 'mindspace-workspace.cjs')],
        env: { ...process.env, KAREN_WORKSPACE_PROFILE: profile },
    });
}

async function verify(profile, screenshot) {
    const app = await launch(profile);
    const download = path.join(profile, 'report.txt');
    try {
        const page = await app.firstWindow();
        const errors = [];
        page.on('pageerror', error => errors.push(error.message));
        await page.locator('#plan-text').fill('Estado del equipo');
        await page.getByRole('button', {name: 'Revisar alcance'}).click();
        await page.getByText('0 proyectos, 0 tareas pendientes. Sin ejecutor activo.', {exact: true}).waitFor();
        await page.locator('#plan-text').fill('Investiga y prepara un informe');
        await page.getByRole('button', {name: 'Revisar alcance'}).click();
        await page.getByText('Investigación con un entregable adicional · Aqua → Rebecca → Karen', {exact: true}).waitFor();
        await page.getByRole('button', {name: 'Crear proyecto', exact: true}).click();
        await page.getByRole('heading', {name: 'Investiga y prepara un informe', exact: true}).waitFor();
        await page.getByText('Dispositivos', {exact:true}).click();
        await page.getByRole('button', {name:'Observar este equipo'}).click();
        await page.getByText('Windows · equipo actual · Observado', {exact:true}).waitFor();
        await page.getByRole('button', { name: 'Crear ensayo financiero' }).click();
        await page.getByRole('heading', { name: 'Comparación mensual de gastos' }).waitFor();
        for (const stage of [1, 2, 3]) {
            await page.getByRole('button', { name: 'Ejecutar siguiente etapa' }).click();
            await page.waitForFunction(expected =>
                [...document.querySelectorAll('#tasks small')].filter(el => el.textContent === 'Completada').length === expected,
            stage);
        }
        await page.getByRole('heading', { name: 'Informe', exact: true }).waitFor();
        assert.match(await page.locator('#report-text').textContent(), /DOP 25.00/);
        await app.evaluate(({ BrowserWindow }, target) => {
            const view = BrowserWindow.getAllWindows()[0].webContents;
            if (!view.getLastWebPreferences().sandbox) throw Error('Renderer without sandbox');
            view.session.once('will-download', (_event, item) => item.setSavePath(target));
        }, download);
        await page.getByRole('button', { name: 'Descargar informe' }).click();
        await expectFile(download);
        if (screenshot) await page.screenshot({ path: screenshot, fullPage: true });
        await app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].setContentSize(445, 800));
        await page.waitForFunction(() => matchMedia('(max-width: 760px)').matches);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
        await page.getByRole('link', { name: 'Mindspace V4', exact: true }).click();
        await page.locator('#world-stage').waitFor({ state: 'visible' });
        await page.waitForFunction(() => document.querySelector('#world-stage').dataset.artReady === 'true');
        assert.deepEqual(errors, []);
        const processes = await app.evaluate(({ app }) => app.getAppMetrics().map(({ type, memory }) => ({type, memory})));
        console.log(JSON.stringify({ processes }, null, 2));
    } finally {
        await app.close();
    }
    const reopened = await launch(profile);
    try {
        const page = await reopened.firstWindow();
        await page.getByRole('heading', { name: 'Informe', exact: true }).waitFor();
        assert.match(await page.locator('#report-text').textContent(), /DOP 25.00/);
    } finally {
        await reopened.close();
    }
}

async function expectFile(filename) {
    let lastError;
    for (let attempt = 0; attempt < 30; attempt++) {
        try {
            assert.match(await readFile(filename, 'utf8'), /DOP 25.00/);
            return;
        } catch (error) {
            lastError = error;
            await new Promise(resolve => setTimeout(resolve, 100));
        }
    }
    throw lastError;
}

(async () => {
    const profile = await mkdtemp(path.join(os.tmpdir(), 'karen-workspace-qa-'));
    try {
        await verify(profile, process.argv[2]);
        console.log('Sala de trabajo: ventana, persistencia, informe, descarga, vista móvil y Mindspace V4 verificados.');
    } finally {
        await rm(profile, { recursive: true, maxRetries: 5, retryDelay: 100 });
    }
})().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
