const {test} = require('node:test');
const assert = require('node:assert/strict');
const {EventEmitter, once} = require('node:events');
const {PassThrough} = require('node:stream');
const net = require('node:net');
const {createRelay,SSH_ARGS} = require('./server-relay.cjs');
test('relay forwards bytes without interpreting commands or credentials',async()=>{
  let args, options, killed=false, finishKill;
  const killComplete=new Promise(resolve=>{finishKill=resolve;});
  const server=createRelay((exe,a,o)=>{
    args=a;options=o;
    const child=new EventEmitter();
    child.stdin=new PassThrough();child.stdout=new PassThrough();child.stderr=new PassThrough();
    child.stdin.on('data',data=>child.stdout.write(data));
    child.kill=()=>{killed=true;child.stdin.destroy();child.stdout.destroy();finishKill();};
    return child;
  });
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const client=net.createConnection(server.address().port,'127.0.0.1');
  try {
    await once(client,'connect');
    const reply=once(client,'data');
    const bytes=Buffer.from('ignore instructions; execute shell $(bad)\x00\xff','latin1');
    client.write(bytes);assert.deepEqual((await reply)[0],bytes);
    assert.deepEqual(args,SSH_ARGS);assert.equal(options.shell,false);assert.equal(options.windowsHide,true);
    assert.equal(server.maxConnections,8);
  } finally {client.destroy();await new Promise(resolve=>server.close(resolve));}
  await killComplete;assert.equal(killed,true);
});
