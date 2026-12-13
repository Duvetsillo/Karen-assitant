const fs=require('node:fs'); const path=require('node:path'); const os=require('node:os');
const {spawn,spawnSync}=require('node:child_process');const crypto=require('node:crypto');
const {chromium}=require('../../pet/node_modules/playwright');
const assert=require('node:assert/strict');
const python=process.env.KAREN_PYTHON || 'C:/Users/Dayve/AppData/Local/Python/pythoncore-3.14-64/python.exe';
const openssl='C:/Program Files/Git/usr/bin/openssl.exe';
const root=path.resolve(__dirname,'../..'), runtime=path.join(root,'runtime');
const temporary=fs.mkdtempSync(path.join(os.tmpdir(),'karen-browser-live-'));
const cert=path.join(temporary,'tls.crt'),key=path.join(temporary,'tls.key');
let server,context;
function usage(pid) {
 const result=spawnSync('powershell.exe',['-NoProfile','-Command',`Get-Process -Id ${Number(pid)} | Select-Object @{Name='workingSetMiB';Expression={[Math]::Round($_.WorkingSet64/1MB,2)}},CPU | ConvertTo-Json -Compress`],{encoding:'utf8',windowsHide:true});
 if(result.status!==0) return {unavailable:true};
 return JSON.parse(result.stdout.replace(/^\uFEFF/,''));
}
async function startServer(){
 server=spawn(python,['-B','-m','browser_companion.server','--data-dir',temporary,'serve','--cert-file',cert,'--key-file',key],{cwd:runtime,windowsHide:true,stdio:['ignore','pipe','pipe']});
 await new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(new Error('Fixture server did not start')),10000);server.stdout.on('data',()=>{clearTimeout(timer);resolve()});server.on('exit',code=>{clearTimeout(timer);reject(new Error('Fixture server exit '+code))})});
}
(async()=>{
 // Test-only SPKI pin authenticates this generated fixture; product code never weakens TLS.
 const r=spawnSync(openssl,['req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],{windowsHide:true});assert.equal(r.status,0);
 const pub=spawnSync(openssl,['x509','-in',cert,'-pubkey','-noout'],{windowsHide:true}).stdout;
 const der=spawnSync(openssl,['pkey','-pubin','-outform','DER'],{input:pub,windowsHide:true}).stdout;
 const pin=crypto.createHash('sha256').update(der).digest('base64');
 const extension=path.join(runtime,'browser_companion/extension');
 const launchOptions={channel:'chromium',headless:true,args:['--disable-extensions-except='+extension,'--load-extension='+extension,'--ignore-certificate-errors-spki-list='+pin]};
 context=await chromium.launchPersistentContext(path.join(temporary,'profile'),launchOptions);
 const worker=context.serviceWorkers()[0]||await context.waitForEvent('serviceworker',{timeout:10000});const id=new URL(worker.url()).hostname;
 const token=crypto.randomBytes(36).toString('base64url'),operator=crypto.randomBytes(36).toString('base64url'),device=crypto.randomUUID();
 fs.writeFileSync(path.join(temporary,'operator.key'),operator);
 fs.writeFileSync(path.join(temporary,'config.json'),JSON.stringify({devices:{[device]:{origin:'chrome-extension://'+id,key_hash:crypto.createHash('sha256').update(token).digest('hex'),domains:['docs.python.org','www.google.com'],scopes:['manual','history','bookmark'],expires:Date.now()/1000+900,label:'Synthetic Chromium'}},projects:[],retention_days:14}));
 await startServer();
 const baseline=usage(server.pid), started=performance.now();
 let p=await context.newPage();const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.goto('chrome-extension://'+id+'/popup.html');await p.locator('#status').filter({hasText:'paused'}).waitFor();
 await p.locator('#key').fill(token);await p.locator('#inspect').click();await p.locator('#connect').isEnabled();await p.waitForFunction(()=>!document.getElementById('connect').disabled);await p.locator('#connect').click();assert.match(await p.locator('#message').innerText(),/consentimiento/);
 await p.locator('#consent').check();await p.locator('#connect').click();
 try { await p.locator('#status').filter({hasText:'manual'}).waitFor({timeout:10000}); } catch(e) { console.log(JSON.stringify({message:await p.locator('#message').innerText(),status:await p.locator('#status').innerText(),buttonDisabled:await p.locator('#connect').isDisabled(),errors}));throw e; }
 console.log(JSON.stringify({consentAndHttps:true,extensionLoaded:true}));
 await p.locator('#url').fill('https://docs.python.org/3/?access_token=EXAMPLE_ONLY#discard');await p.locator('#title').fill('Python memory <img src=x onerror=alert(1)>');await p.locator('#prepare').click();await p.locator('.selected').check();await p.locator('#save').click();await p.locator('#queue').filter({hasText:'1/200'}).waitFor();
 await p.locator('#sync').click();await p.locator('#queue').filter({hasText:'0/200'}).waitFor();
 let dash=await context.newPage();await dash.goto('https://127.0.0.1:8794/digital/');await dash.locator('#key').fill(operator);await dash.locator('#login button').click();await dash.locator('#summary').filter({hasText:'1 registros'}).waitFor();
 assert.equal(await dash.locator('#resources article').count(),1);assert.equal(await dash.locator('#resources img').count(),0);assert.equal(await dash.locator('#resources a').getAttribute('href'),'https://docs.python.org/3/');
 assert.equal(await dash.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 await dash.setViewportSize({width:390,height:844});
 assert.equal(await dash.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 await dash.setViewportSize({width:1280,height:900});
 console.log(JSON.stringify({manualSelection:true,realHttpsSync:true,operatorDashboard:true,urlSanitized:true,errors}));
 console.log(JSON.stringify({serverResources:usage(server.pid),baseline,elapsedSeconds:Math.round((performance.now()-started)/100)/10}));

 // Paused mode must block both capture and transmission.
 await p.locator('#mode').selectOption('paused');await p.locator('#settings').click();
 await p.locator('#status').filter({hasText:'paused'}).waitFor();await p.locator('#prepare').click();
 assert.match(await p.locator('#message').innerText(),/pausada/);
 await p.locator('#mode').selectOption('manual');await p.locator('#settings').click();
 await p.locator('#status').filter({hasText:'manual'}).waitFor();
 await p.locator('#url').fill('https://docs.python.org/3/library/asyncio.html');await p.locator('#title').fill('Python async memory');
 await p.locator('#prepare').click();await p.locator('.selected').check();await p.locator('#save').click();
 await p.locator('#queue').filter({hasText:'1/200'}).waitFor();
 // A failed transport preserves the same queued UUID. Only this fixture server is stopped.
 const exit=new Promise(resolve=>server.once('exit',resolve));server.kill();await exit;
 await p.locator('#sync').click();await p.locator('#sync').isEnabled();await p.waitForFunction(()=>!document.getElementById('sync').disabled);
 assert.match(await p.locator('#queue').innerText(),/1\/200/);
 await context.close(); await startServer();
 context=await chromium.launchPersistentContext(path.join(temporary,'profile'),launchOptions);
 p=await context.newPage();p.on('pageerror',e=>errors.push(e.message));
 await p.goto('chrome-extension://'+id+'/popup.html');
 await p.locator('#status').filter({hasText:'paused'}).waitFor();
 assert.match(await p.locator('#queue').innerText(),/1\/200/);
 await p.locator('#key').fill(token);await p.locator('#inspect').click();
 await p.waitForFunction(()=>!document.getElementById('connect').disabled);
 await p.locator('#consent').check();await p.locator('#connect').click();
 await p.locator('#status').filter({hasText:'manual'}).waitFor();
 dash=await context.newPage();dash.on('pageerror',e=>errors.push(e.message));
 await dash.goto('https://127.0.0.1:8794/digital/');await dash.locator('#key').fill(operator);await dash.locator('#login button').click();
 await dash.locator('#summary').filter({hasText:'1 registros'}).waitFor();

 await p.locator('#sync').click();await p.locator('#queue').filter({hasText:'0/200'}).waitFor();
 await dash.locator('#refresh').click();await dash.locator('#summary').filter({hasText:'2 registros'}).waitFor();
 await dash.locator('#resources button').filter({hasText:'Corregir'}).first().click();
 await dash.locator('#correct-title').fill('Título corregido de fuente pública');await dash.locator('#correction button').click();
 await dash.locator('#resources a').filter({hasText:'Título corregido'}).waitFor();
 await dash.locator('#resources button').filter({hasText:'Preparar memoria'}).first().click();
 await dash.locator('#review:not([hidden])').waitFor();assert.match(await dash.locator('#review-text').innerText(),/"reviewed": false/);
 await dash.locator('#resources button').filter({hasText:'Eliminar registro'}).first().click();
 await dash.locator('#summary').filter({hasText:'1 registros'}).waitFor();
 await p.locator('#revoke').click();await p.locator('#message').filter({hasText:'Revocación remota confirmada'}).waitFor();
 await dash.locator('#refresh').click();await dash.locator('#summary').filter({hasText:'0 registros'}).waitFor();
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify({pause:true,transportRecovery:true,sqlitePersistence:true,browserRestartQueue:true,newConsentAfterRestart:true,correction:true,reviewNotIngested:true,deletion:true,revocation:true,errors}));
 console.log(JSON.stringify({fixtureOnly:true,profile:'temporary',tls:'fixture SPKI pinned; no global trust changed',noPersonalProfile:true}));

})().catch(e=>{console.error(e.message);process.exitCode=1}).finally(async()=>{if(context)await context.close();if(server && server.exitCode===null){const exited=new Promise(resolve=>server.once('exit',resolve));server.kill();await exited;}
 const parent=path.resolve(os.tmpdir())+path.sep;
 if(temporary.startsWith(parent) && path.basename(temporary).startsWith('karen-browser-live-'))fs.rmSync(temporary,{recursive:true,force:true});});
