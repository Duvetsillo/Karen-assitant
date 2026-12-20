const { app, BrowserWindow, dialog, session } = require('electron');
const { spawn } = require('node:child_process');
const { existsSync, mkdirSync, readFileSync } = require('node:fs');
const path = require('node:path');

const runtime = path.resolve(__dirname, '../../runtime');
const profile = process.env.KAREN_WORKSPACE_PROFILE || path.join(process.env.LOCALAPPDATA, 'KarenWorkspace');
const python = process.env.KAREN_WORKSPACE_PYTHON || path.join(process.env.LOCALAPPDATA,
    'Python', 'pythoncore-3.14-64', 'python.exe');
mkdirSync(profile, { recursive: true });
app.setPath('userData', profile);
app.setName('Karen · Sala de trabajo');
let backend, window;

function startBackend() {
    const data = path.join(profile, 'mindspace');
    const env = { ...process.env };
    delete env.KAREN_OBSIDIAN_CONFIG;
    delete env.MINDSPACE_OBSIDIAN_INDEX;
    return new Promise((resolve, reject) => {
        backend = spawn(python, ['-B', '-m', 'mindspace.preview', '--data', data, '--port', '0'], {
            cwd: runtime, env, windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'],
        });
        let output = '';
        const timer = setTimeout(() => reject(new Error('El Core local no inició a tiempo.')), 10000);
        backend.once('error', () => {
            clearTimeout(timer);
            reject(new Error('No se pudo iniciar Python para la Sala de trabajo.'));
        });
        backend.once('exit', () => {
            clearTimeout(timer);
            reject(new Error('El Core local cerró durante el inicio.'));
        });
        backend.stdout.on('data', chunk => {
            output += chunk.toString();
            const match = output.match(/Local v4: (http:\/\/127\.0\.0\.1:\d+)\/v4/);
            if (!match) return;
            clearTimeout(timer);
            backend.stdout.removeAllListeners('data');
            backend.stdout.resume();
            try {
                const token = readFileSync(path.join(data, 'operator.key'), 'utf8').trim();
                resolve({ origin: match[1], token });
            } catch {
                reject(new Error('No se pudo leer la credencial de la Sala de trabajo.'));
            }
        });
    });
}

async function openWorkspace() {
    if (!existsSync(python)) throw new Error('Falta el intérprete local de Karen.');
    const { origin, token } = await startBackend();
    const browser = session.fromPartition('karen-workspace');
    browser.setPermissionRequestHandler((_contents, _permission, callback) => callback(false));
    browser.setPermissionCheckHandler(() => false);
    browser.webRequest.onBeforeRequest((details, callback) => {
        const url = new URL(details.url);
        callback({ cancel: url.origin !== origin });
    });
    browser.webRequest.onBeforeSendHeaders({ urls: [origin + '/api/*'] }, (details, callback) => {
        const headers = { ...details.requestHeaders };
        for (const name of Object.keys(headers)) {
            if (name.toLowerCase() === 'authorization') delete headers[name];
        }
        if (details.webContentsId === window?.webContents.id) headers.Authorization = 'Bearer ' + token;
        callback({ requestHeaders: headers });
    });
    window = new BrowserWindow({
        width: 1260, height: 920, minWidth: 430, minHeight: 640, show: false, autoHideMenuBar: true,
        icon: path.resolve(__dirname, '../assets/karen.ico'),
        backgroundColor: '#15161c',
        webPreferences: { session: browser, sandbox: true, contextIsolation: true, nodeIntegration: false },
    });
    window.setMenu(null);
    window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    window.webContents.on('will-navigate', (event, target) => {
        const url = new URL(target);
        if (url.origin !== origin || !['/', '/v4', '/v4.html', '/workspace'].includes(url.pathname)) event.preventDefault();
    });
    window.webContents.on('before-input-event', (event, input) => {
        if (input.type === 'keyDown' && input.alt && input.key === 'ArrowLeft') {
            event.preventDefault();
            if (window.webContents.navigationHistory.canGoBack()) window.webContents.navigationHistory.goBack();
        }
    });
    window.once('ready-to-show', () => window.show());
    await window.loadURL(origin + '/workspace');
}

if (!app.requestSingleInstanceLock()) {
    app.quit();
} else {
    app.on('second-instance', () => {
        if (!window || window.isDestroyed()) return;
        if (window.isMinimized()) window.restore();
        window.focus();
    });
    app.on('window-all-closed', () => app.quit());
    app.on('before-quit', () => {
        if (backend?.exitCode === null) backend.kill();
    });
    app.whenReady().then(openWorkspace).catch(error => {
        dialog.showErrorBox('Sala de trabajo de Karen', error.message);
        app.quit();
    });
}
