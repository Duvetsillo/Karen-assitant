// Reuse the audited byte transport. No inference or secrets on the PC.
const {spawn}=require('node:child_process');
const {createRelay,SSH_ARGS}=require('./server-relay.cjs');
const MINDSPACE_SSH_ARGS=Object.freeze([...SSH_ARGS.slice(0,-1),'8780']);
function createMindspaceRelay(spawnSSH=spawn){
  return createRelay((executable,_gatewayArgs,options)=>spawnSSH(executable,[...MINDSPACE_SSH_ARGS],options));
}
module.exports={createMindspaceRelay,MINDSPACE_SSH_ARGS};
if(require.main===module){
  const server=createMindspaceRelay();
  server.on('error',()=>{process.stderr.write('Mindspace relay unavailable\n');process.exitCode=1;});
  server.listen(8780,'127.0.0.1');
}
