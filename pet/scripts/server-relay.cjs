// SSH transports bytes only. Gateway authentication and device pairing remain
// end-to-end; no tokens, prompts or private keys are read by this relay.
const net = require('node:net');
const { spawn } = require('node:child_process');
const { join } = require('node:path');
const SSH_ARGS = Object.freeze(['-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
  '-o','ConnectTimeout=8','-o','ServerAliveInterval=20','-o','ServerAliveCountMax=2',
  'karen-local','pct','exec','101','--','/bin/nc','127.0.0.1','18789']);

function createRelay(spawnSSH = spawn) {
  const server = net.createServer(socket => {
    const executable = process.platform === 'win32' ?
      join(process.env.SystemRoot || 'C:\\Windows','System32','OpenSSH','ssh.exe') : 'ssh';
    const child = spawnSSH(executable, [...SSH_ARGS], {windowsHide:true,stdio:['pipe','pipe','pipe'],shell:false});
    socket.setTimeout(300000, () => socket.destroy());
    socket.setKeepAlive(true,15000);
    socket.on('error', () => {});
    child.stdin.on('error', () => socket.destroy());
    child.stdout.on('error', () => socket.destroy());
    child.stderr.resume(); // SSH may emit infrastructure details; never log bodies.
    child.on('error', () => socket.destroy());
    child.on('exit', () => socket.destroy());
    socket.once('close', () => child.kill());
    socket.pipe(child.stdin);
    child.stdout.pipe(socket);
  });
  server.maxConnections = 8;
  return server;
}
module.exports = {createRelay, SSH_ARGS};
if (require.main === module) {
  const server = createRelay();
  server.on('error', () => { process.stderr.write('Karen relay unavailable\n');process.exitCode=1; });
  server.listen(18790,'127.0.0.1');
}
