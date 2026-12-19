const { existsSync, readFileSync, rmSync } = require('node:fs');
const { join } = require('node:path');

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
  if (!existsSync(endpoint) && existsSync(marker)) {
    console.log('El cierre completo ya está registrado.');
    return;
  }
  const {port, token} = JSON.parse(readFileSync(endpoint, 'utf8'));
  if (!Number.isInteger(port) || port < 1 || port > 65535 || !/^[\w-]{43}$/.test(token))
    throw new Error('Archivo de control inválido.');
  const response = await fetch('http://127.0.0.1:' + port + '/shutdown', {
    method: 'POST',
    headers: {Authorization: 'Bearer ' + token},
    signal: AbortSignal.timeout(3000),
    redirect: 'error',
  });
  if (response.status !== 202) throw new Error('El Pet no aceptó el cierre.');
  console.log('Cierre completo registrado.');
}

main().catch(error => {
  console.error(error.code === 'ENOENT' ? 'El Pet no tiene un control local disponible.' : error.message);
  process.exitCode = 1;
});
