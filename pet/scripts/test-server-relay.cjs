const {test} = require('node:test');
const assert = require('node:assert/strict');
const {EventEmitter, once} = require('node:events');
const {PassThrough} = require('node:stream');
const net = require('node:net');
const {createRelay,SSH_ARGS} = require('./server-relay.cjs');
const {createMindspaceRelay,MINDSPACE_SSH_ARGS}=require('./mindspace-relay.cjs');
test('Mindspace reuses SSH transport with fixed CT101 loopback destination',async()=>{
  let observed;
  const server=createMindspaceRelay((exe,args,options)=>{
    observed={args,options};
    const child=new EventEmitter();
    child.stdin=new PassThrough();child.stdout=new PassThrough();child.stderr=new PassThrough();
    child.stdin.on('data',data=>child.stdout.write(data));
    child.kill=()=>{child.stdin.destroy();child.stdout.destroy();};
    return child;
  });
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const client=net.createConnection(server.address().port,'127.0.0.1');
  try{
    await once(client,'connect');const reply=once(client,'data');client.write('GET /v4 HTTP/1.0\r\n\r\n');
    assert.match((await reply)[0].toString(),/GET \/v4/);
    assert.deepEqual(observed.args,MINDSPACE_SSH_ARGS);
    assert.deepEqual(MINDSPACE_SSH_ARGS.slice(-6),['exec','101','--','/bin/nc','127.0.0.1','8780']);
    assert.equal(observed.options.shell,false);assert.equal(server.address().address,'127.0.0.1');
  }finally{client.destroy();await new Promise(resolve=>server.close(resolve));}
});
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
