const { _electron } = require('playwright');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');

async function verify() {
  const temporary = await fs.mkdtemp(path.join(os.tmpdir(), 'personal-pet-'));
  const profile = path.join(temporary, 'profile');
  const data = path.join(temporary, 'mindspace');
  const runtime = path.resolve(__dirname, '../../runtime');
  await fs.mkdir(profile);
  await fs.writeFile(path.join(profile, 'settings.json'), JSON.stringify({
    introEnabled: false, voiceEnabled: false, sttEnabled: false, wakeWordEnabled: false,
  }));
  const service = spawn('python', ['-B', '-m', 'mindspace.preview', '--data', data, '--port', '0'],
    {cwd: runtime, windowsHide: true, stdio: ['ignore', 'pipe', 'inherit']});
  let app;
  try {
    const port = await new Promise((resolve, reject) => {
      let received = '';
      const timer = setTimeout(() => reject(Error('Core did not start')), 10000);
      service.stdout.on('data', part => {
        received += part;
        const match = received.match(/127\.0\.0\.1:(\d+)\/v4/);
        if (match) { clearTimeout(timer); resolve(match[1]); }
      });
      service.once('error', reject);
    });
    const tokenFile = path.join(data, 'operator.key');
    const token = (await fs.readFile(tokenFile, 'utf8')).trim();
    const base = 'http://127.0.0.1:' + port;
    const api = async (route, body) => {
      const res = await fetch(base + route, {
        headers: {Authorization: 'Bearer ' + token, 'Content-Type': 'application/json'},
        method: body ? 'POST' : 'GET', body: body ? JSON.stringify(body) : undefined,
      });
      assert.ok(res.ok);
      return res.json();
    };
    if (process.argv.includes('--proxmox')) {
      const probe = spawn('python', ['-B', '-m', 'mindspace.discover_proxmox', '--ssh-profile', 'karen-local',
        '--guest', '101', '--core-port', port, '--operator-file', tokenFile],
      {cwd: runtime, windowsHide: true, stdio: ['ignore', 'inherit', 'inherit']});
      assert.equal((await once(probe, 'exit'))[0], 0);
    } else {
      await api('/api/devices', {action: 'observe-local'});
    }
    const settings = {...process.env, KAREN_QA_PROFILE: profile, KAREN_CORE_DB: path.join(temporary, 'protected.sqlite'),
      KAREN_PERSONAL_CORE_PORT: port, KAREN_PERSONAL_CORE_TOKEN_FILE: tokenFile};
    delete settings.ELECTRON_RUN_AS_NODE;
    app = await _electron.launch({args: [path.resolve(__dirname,'..'), '--qa', '--desktop-client'], env: settings});
    const page = await app.firstWindow();
    await page.waitForFunction(() => typeof window.karen?.send === 'function');
    await page.evaluate(() => {
      window.personalReplies = [];
      window.karen.event(event => {
        if (event.type === 'chat' && event.final) window.personalReplies.push(event.message.text);
      });
    });
    async function ask(text, expected) {
      await page.evaluate(value => window.karen.send(value), text);
      await page.waitForFunction(value => window.personalReplies.some(reply => reply.includes(value)), expected);
    }
    await ask('¿Qué dispositivos están conectados?', process.argv.includes('--proxmox') ? 'CT 101' : 'Windows');
    assert.equal((await api('/api/projects')).projects.length, 0);
    await ask('Karen, dile agua que investigue la capacidad del servidor.', 'Guardé el plan');
    const [project] = (await api('/api/projects')).projects;
    const info = await api('/api/project?id=' + project.id);
    assert.deepEqual(info.tasks.map(task => task.agent), ['aqua','karen']);
    await ask('Estado del último trabajo', 'Aqua: pendiente');
    if (process.env.KAREN_PET_SCREENSHOT) await page.screenshot({path: process.env.KAREN_PET_SCREENSHOT});
    await ask('Cancela el proyecto ' + project.id, 'Registré la cancelación');
    assert.ok((await api('/api/project?id=' + project.id)).tasks.every(task => task.state === 'cancelled'));
    console.log('PET nativo: consulta, delegación persistente, seguimiento y cancelación por el Core.');
  } finally {
    if (app) await app.close();
    if (service.exitCode === null && service.pid) {
      const ended = once(service, 'close');
      service.kill();
      await ended;
    }
    await fs.rm(temporary, {recursive:true, maxRetries:5, retryDelay:100});
  }
}

verify().catch(error => { console.error(error); process.exitCode = 1; });
