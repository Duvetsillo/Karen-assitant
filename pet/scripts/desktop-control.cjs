const { existsSync, readFileSync, rmSync } = require('node:fs');
const { join } = require('node:path');
const { pathToFileURL } = require('node:url');

async function registerOffline(profile) {
  const entry = pathToFileURL(join(__dirname, '../dist-electron/electron/desktop-control.js')).href;
  const {DesktopControl} = await import(entry);
  const bridge = process.env.LOCALAPPDATA && process.env.KAREN_QA_PROFILE !== profile
    ? join(process.env.LOCALAPPDATA, 'KarenGpuBridge') : undefined;
  const control = new DesktopControl(profile, bridge);
  await control.shutdown({stopIntake() {}, async drain() {}, finish() {}});
  if (control.bridgeInstalled && !existsSync(join(bridge, 'stop')))
    throw new Error('Se registró el cierre del Pet, pero falta el marcador de parada del puente.');
  console.log('Cierre registrado para el Pet.' + (control.bridgeInstalled ? ' Orden de parada enviada al puente.' : ''));
}

async function main() {
  const [command, profile = join(process.env.APPDATA ?? '', 'karen-desktop-pet')] = process.argv.slice(2);
  if (process.platform !== 'win32' && !process.argv[3]) throw new Error('Indica el perfil de Karen.');
  const marker = join(profile, 'closed-by-user');
  if (command === 'resume') {
    rmSync(marker, {force: true});
    console.log('Abre Karen Desktop Pet con su acceso directo. El puente conserva su parada.');
    return;
  }
  if (command !== 'shutdown') throw new Error('Uso: node scripts/desktop-control.cjs shutdown|resume [perfil]');
  const endpoint = join(profile, 'desktop-control.json');
  if (!existsSync(endpoint)) return registerOffline(profile);
  const {port, token, pid} = JSON.parse(readFileSync(endpoint, 'utf8'));
  if (!Number.isInteger(port) || port < 1 || port > 65535 || !/^[\w-]{43}$/.test(token) ||
      !Number.isInteger(pid) || pid < 1)
    throw new Error('Archivo de control inválido.');
  let response;
  try {
    response = await fetch('http://127.0.0.1:' + port + '/shutdown', {
      method: 'POST',
      headers: {Authorization: 'Bearer ' + token},
      signal: AbortSignal.timeout(3000),
      redirect: 'error',
    });
  } catch (error) {
    try { process.kill(pid, 0); }
    catch (probe) { if (probe.code === 'ESRCH') return registerOffline(profile); }
    throw error;
  }
  if (response.status !== 202) throw new Error('El Pet no aceptó el cierre.');
  console.log('Cierre completo registrado.');
}

main().catch(error => {
  console.error(error.code === 'ENOENT' ? 'El Pet no tiene un control local disponible.' : error.message);
  process.exitCode = 1;
});
