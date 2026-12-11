/* Local browser acceptance. Synthetic presence stays in the dedicated QA server. */
const {chromium}=require('../../pet/node_modules/playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const runtime=path.dirname(__dirname);
const output=path.resolve(runtime,'../.private/mindspace-v4-qa');
fs.mkdirSync(output,{recursive:true});
const child=spawn(process.env.KAREN_QA_PYTHON||'python',[path.join(__dirname,'serve_mindspace_v4_fixture.py'),'--library-fixture'],
  {cwd:runtime,windowsHide:true,stdio:['ignore','pipe','pipe']});
let server,browser;
const errors=[],evidence=[],calls=[];
async function state(scenario) {
  const response=await fetch(server.url+'/__qa/state',{method:'POST',
    headers:{Authorization:'Bearer '+server.token,'Content-Type':'application/json'},body:JSON.stringify({scenario})});
  assert.equal(response.status,200);
}
async function login(page) {
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(r.method()==='POST')calls.push(new URL(r.url()).pathname);});
  await page.goto(server.url+'/v4');await page.locator('#token').fill(server.token);
  await page.locator('#login button').click();await page.locator('#workspace').waitFor({state:'visible'});
  await page.waitForFunction(()=>document.querySelector('#world-stage').dataset.room==='office' && document.querySelector('#world-stage').dataset.artReady==='true');
}
async function position(page){return page.locator('#world-stage').evaluate(s=>({x:+s.dataset.playerX,y:+s.dataset.playerY,room:s.dataset.room}));}
async function go(page,axis,target) {
  const start=await position(page),positive=target>start[axis];
  if(Math.abs(target-start[axis])<2)return;
  const key=axis==='x'?(positive?'ArrowRight':'ArrowLeft'):(positive?'ArrowDown':'ArrowUp');
  await page.keyboard.down(key);
  try { await page.waitForFunction(({axis,target,positive})=>{
    const s=document.querySelector('#world-stage'),value=+(axis==='x'?s.dataset.playerX:s.dataset.playerY);
    return positive?value>=target-1:value<=target+1;
  },{axis,target,positive},{timeout:10000}); }
  finally {await page.keyboard.up(key);}
}
async function point(page,x,y){await go(page,'x',x);await go(page,'y',y);}
async function expectGate(page,value){await page.waitForFunction(v=>document.querySelector('#world-stage').dataset.serverOpen===String(v),value);}
async function main() {
  let buffer='';
  server=await new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(new Error('QA server startup timed out')),10000);
    child.once('error',reject);child.once('exit',code=>{if(!server)reject(new Error('QA server exited '+code));});
    child.stdout.on('data',chunk=>{buffer+=chunk.toString();if(buffer.includes('\n')){clearTimeout(timer);resolve(JSON.parse(buffer.split('\n')[0]));}});
  });
  browser=await chromium.launch({headless:true});
  const page=await browser.newPage({viewport:{width:1440,height:1100}});
  await login(page);assert.equal((await position(page)).room,'office');
  await page.screenshot({path:path.join(output,'desktop.png'),fullPage:true});
  evidence.push('real browser: office spawn and independent map/actor canvases');
  assert.ok([2,3].includes(await page.locator('#world-stage canvas').count()));
  const staticMap=await page.locator('#world-map').evaluate(c=>c.toDataURL());
  const resting=await page.locator('#world-stage').evaluate(s=>JSON.parse(s.dataset.residents).map(({id,x,y,moving})=>({id,x,y,moving})));
  await page.waitForTimeout(600);
  assert.deepEqual(await page.locator('#world-stage').evaluate(s=>JSON.parse(s.dataset.residents).map(({id,x,y,moving})=>({id,x,y,moving}))),resting);
  assert.ok(resting.every(a=>!a.moving));assert.equal(await page.locator('#world-actors').getAttribute('data-dayver-draws'),'1');
  await point(page,134,280);
  const walkEvidence=[];
  for(const [key,direction,row] of [['ArrowRight','right',2],['ArrowDown','down',0],['ArrowLeft','left',1],['ArrowUp','up',3]]){
    await page.keyboard.down(key);await page.waitForTimeout(90);
    const first=await page.locator('#world-stage').evaluate(s=>({facing:s.dataset.facing,walking:s.dataset.walking,frame:+s.dataset.walkFrame}));
    const observed=await page.evaluate(async()=>{
      const seen=new Set(),until=performance.now()+180;
      while(performance.now()<until){seen.add(document.querySelector('#world-stage').dataset.walkFrame);await new Promise(resolve=>requestAnimationFrame(resolve));}
      return [...seen];
    });
    assert.equal(first.facing,direction);assert.equal(first.walking,'true');
    assert.equal(Math.floor(first.frame/4),row);assert.ok(observed.length>1);
    await page.keyboard.up(key);
    const stopped=await page.locator('#world-stage').evaluate(s=>({facing:s.dataset.facing,walking:s.dataset.walking,frame:+s.dataset.walkFrame,x:s.dataset.playerX,y:s.dataset.playerY}));
    assert.equal(stopped.facing,direction);assert.equal(stopped.walking,'false');assert.equal(stopped.frame,row*4);
    await page.waitForTimeout(100);assert.deepEqual(await page.locator('#world-stage').evaluate(s=>({facing:s.dataset.facing,walking:s.dataset.walking,frame:+s.dataset.walkFrame,x:s.dataset.playerX,y:s.dataset.playerY})),stopped);
    walkEvidence.push(direction);
  }
  evidence.push('directional walk: real frames in all four directions, stationary last-facing idle');
  assert.ok(await page.locator('#world-map').evaluate(c=>c.toDataURL())===staticMap,'Static map changed during movement');
  if(process.argv.includes('--walk-only')){
    assert.deepEqual(errors,[]);console.log(JSON.stringify({walkCheckpoint:true,directions:walkEvidence,errors:0}));return;
  }
  const ambientStart=await page.locator('#world-stage').getAttribute('data-ambient');
  await page.waitForTimeout(300);assert.notEqual(await page.locator('#world-stage').getAttribute('data-ambient'),ambientStart);
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.waitForFunction(()=>document.querySelector('#world-stage').dataset.ambient==='paused');
  assert.equal(await page.locator('#world-ambient').evaluate(c=>c.getContext('2d').getImageData(0,0,c.width,c.height).data.some((value,index)=>index%4===3&&value>0)),false);
  await page.emulateMedia({reducedMotion:'no-preference'});
  await page.waitForFunction(()=>document.querySelector('#world-stage').dataset.ambient!=='paused');
  evidence.push('ambient: separate layer, slow effects, reduced-motion clears animation');
  if(process.argv.includes('--ambient-only')){
    assert.deepEqual(errors,[]);console.log(JSON.stringify({ambientCheckpoint:true,errors:0,modelRequests:0}));return;
  }
  await point(page,134,290);
  for(const [x,y,room] of [[177,194,'karen'],[383,194,'aqua'],[584,194,'rebecca'],[618,401,'meetings'],[134,456,'office']]) {
    await point(page,x,290);await go(page,'y',y);assert.equal((await position(page)).room,room);
    if(room==='karen'){
      await page.waitForFunction(()=>JSON.parse(document.querySelector('#world-stage').dataset.residents).find(a=>a.id==='karen').facing==='right');
    }
    await go(page,'y',290);
  }
  evidence.push('keyboard: all free rooms entered and exited through doors');
  await go(page,'x',394);await page.keyboard.down('ArrowDown');await page.waitForTimeout(1200);await page.keyboard.up('ArrowDown');
  assert.notEqual((await position(page)).room,'servers');
  evidence.push('idle: Servers visible and entry blocked, Meetings accessible');
  await state('individual');await expectGate(page,true);await go(page,'y',420);
  assert.equal((await position(page)).room,'servers');
  await page.waitForFunction(()=>document.querySelector('[data-agent-location="karen"]').dataset.location==='servers');
  assert.equal(await page.locator('[data-agent-location="karen"]').getAttribute('data-expression-source'),'activity');
  await page.waitForFunction(()=>{
    const k=JSON.parse(document.querySelector('#world-stage').dataset.residents).find(a=>a.id==='karen');
    return Math.hypot(k.x-376,k.y-448)<1;
  },undefined,{timeout:15000});
  evidence.push('residents: disconnected stay put; proximity turns; confirmed work transfer reaches Servers through doors');
  await state('idle');await expectGate(page,false);await go(page,'y',290);
  assert.equal((await position(page)).room,'hall');
  evidence.push('individual fixture: entry on work, completion closes entry without trapping player');
  await state('group');await page.waitForFunction(()=>[...document.querySelectorAll('#v4-presence li')].filter(li=>li.dataset.location==='meetings').length===2);
  await expectGate(page,false);await point(page,618,401);assert.equal((await position(page)).room,'meetings');
  await state('unrelated');await page.waitForFunction(()=>[...document.querySelectorAll('#v4-presence li')].filter(li=>li.dataset.location==='servers').length===2);
  assert.equal(await page.locator('[data-location="meetings"]').count(),0);
  evidence.push('QA group: same-task confirmation required; unrelated simultaneous jobs stay in Servers');
  await go(page,'y',290);await point(page,394,420);
  await state('outage');await expectGate(page,false);await go(page,'y',290);
  evidence.push('source outage: stale evidence expires and exit remains free');
  await state('idle');await expectGate(page,false);
  const before=await position(page);await page.locator('#message').evaluate(e=>{e.disabled=false;e.focus();});
  await page.keyboard.type('wasd e');assert.deepEqual(await position(page),before);
  await page.locator('#world-actors').focus();await page.keyboard.down('ArrowRight');await page.waitForTimeout(150);
  await page.evaluate(()=>window.dispatchEvent(new Event('blur')));const stopped=await position(page);
  await page.waitForTimeout(150);assert.deepEqual(await position(page),stopped);await page.keyboard.up('ArrowRight');
  evidence.push('typing does not walk; blur clears held keys');
  await page.locator('#logout').click();await page.locator('#workspace').waitFor({state:'hidden'});
  await login(page);assert.equal((await position(page)).room,'office');
  await page.getByText('Apariencia y expresiones',{exact:true}).click();
  const original=await page.locator('#visual-preview').evaluate(c=>c.toDataURL());
  await page.locator('#visual-hair').selectOption('loose');
  assert.notEqual(await page.locator('#visual-preview').evaluate(c=>c.toDataURL()),original);
  await page.locator('#visual-style').selectOption('hologram');await page.locator('#visual-expression').selectOption('happy');
  assert.equal(await page.locator('[data-agent-location="karen"]').getAttribute('data-expression-source'),'user');
  await page.screenshot({path:path.join(output,'appearance.png'),fullPage:true});
  await page.locator('#visual-agent').selectOption('aqua');assert.equal(await page.locator('#visual-style').inputValue(),'pixel');
  await login(page);assert.equal(await page.locator('#visual-hair').inputValue(),'loose');
  assert.equal(await page.locator('#visual-style').inputValue(),'hologram');
  await page.getByText('Apariencia y expresiones',{exact:true}).click();
  await page.locator('#visual-hair').selectOption('ponytail');await page.locator('#visual-style').selectOption('pixel');await page.locator('#visual-expression').selectOption('auto');
  evidence.push('appearance: loose hair, independent skins, manual expression labels, persistence and automatic work pose');
  const old=await page.request.get(server.url+'/');assert.equal(old.status(),200);
  assert.ok((await old.text()).includes('La residencia'));evidence.push('logout resets player; previous view retained');
  const context=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true});
  const mobile=await context.newPage();await login(mobile);
  assert.equal(await mobile.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  const up=mobile.locator('[data-direction="up"]');await up.scrollIntoViewIfNeeded();
  const cdp=await context.newCDPSession(mobile);
  for(const direction of ['right','down','left','up']){
    const button=mobile.locator('[data-direction="'+direction+'"]');await button.scrollIntoViewIfNeeded();const b=await button.boundingBox();
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:b.x+b.width/2,y:b.y+b.height/2,id:1}]});
    await mobile.waitForTimeout(180);await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    assert.equal(await mobile.locator('#world-stage').getAttribute('data-facing'),direction);
    assert.equal(await mobile.locator('#world-stage').getAttribute('data-walking'),'false');
  }
  await up.scrollIntoViewIfNeeded();const box=await up.boundingBox();
  const start=await position(mobile),touch={x:box.x+box.width/2,y:box.y+box.height/2,id:1};
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[touch]});await mobile.waitForTimeout(2600);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await mobile.waitForTimeout(80);
  const end=await position(mobile);assert.ok(end.y<start.y-150);assert.equal(end.room,'hall');
  await mobile.waitForTimeout(120);assert.deepEqual(await position(mobile),end);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[touch]});await mobile.waitForTimeout(100);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchCancel',touchPoints:[]});await mobile.waitForTimeout(80);
  const cancelled=await position(mobile);await mobile.waitForTimeout(120);assert.deepEqual(await position(mobile),cancelled);
  await mobile.screenshot({path:path.join(output,'mobile.png'),fullPage:true});
  evidence.push('390px mobile: actual CDP touch movement/release/cancel, no horizontal overflow');
  // The original navigation, presence and gate checks above remain unchanged.
  await page.locator('#world-actors').focus();
  await go(page,'x',134);await go(page,'y',280);await go(page,'x',790);await go(page,'x',1008);
  assert.equal((await position(page)).room,'library');await page.keyboard.press('e');
  await page.locator('#library-dialog').waitFor({state:'visible'});
  await page.locator('#library-sources article').first().waitFor();
  assert.equal(await page.locator('#library-sources section').count(),2);
  await page.waitForFunction(()=>document.querySelectorAll('#library-sources article').length===21);
  assert.ok((await page.locator('#library-sources').innerText()).includes('Aqua (QA)'));
  assert.ok((await page.locator('#library-sources').innerText()).includes('2026-12-11'));
  assert.equal(await page.locator('#library-preview').innerText(),'');
  await page.locator('#library-sources section').first().getByText('Ver vista previa',{exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('#library-preview').textContent.includes('No es una actividad real'));
  await page.locator('#library-sources section').nth(1).getByText('Siguiente',{exact:true}).click();
  await page.waitForFunction(()=>document.querySelectorAll('#library-sources section:nth-child(2) article').length===4);
  await page.locator('#library-query').fill('Library-23');await page.locator('#library-search button').click();
  await page.waitForFunction(()=>document.querySelectorAll('#library-sources article').length===1);
  await page.locator('#library-sources').getByText('Ver vista previa',{exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('#library-preview').textContent.includes('autorizado 23'));
  assert.ok(!(await page.locator('#library-sources').innerText()).includes('Denied'));
  const forbidden=await page.request.get(server.url+'/api/library/preview?source=obsidian&id=Denied%2FHidden.md',{headers:{Authorization:'Bearer '+server.token}});
  assert.equal(forbidden.status(),403);
  await page.keyboard.press('Escape');await go(page,'x',790);await go(page,'x',134);await go(page,'y',456);
  assert.equal((await position(page)).room,'office');
  evidence.push('library keyboard: entrance/exit, E catalogue, both fixture sources, provenance, pagination, search, preview and denied path');
  async function touchGo(direction,axis,target){
    const button=mobile.locator('[data-direction="'+direction+'"]');await button.scrollIntoViewIfNeeded();const b=await button.boundingBox();
    const before=await position(mobile),positive=target>before[axis];
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:b.x+b.width/2,y:b.y+b.height/2,id:1}]});
    try{await mobile.waitForFunction(({axis,target,positive})=>{const s=document.querySelector('#world-stage'),v=+(axis==='x'?s.dataset.playerX:s.dataset.playerY);return positive?v>=target-1:v<=target+1;},{axis,target,positive},{timeout:15000});}
    finally{await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});}
  }
  await touchGo('down','y',280);await touchGo('right','x',790);await touchGo('right','x',1008);
  assert.equal((await position(mobile)).room,'library');await mobile.locator('#v4-interact').tap();
  await mobile.locator('#library-dialog').waitFor({state:'visible'});await mobile.locator('#library-close').tap();
  await touchGo('left','x',790);await touchGo('left','x',134);await touchGo('down','y',456);
  assert.equal((await position(mobile)).room,'office');
  evidence.push('library mobile: CDP touch entrance/exit and catalogue interaction, no iPhone hardware claim');
  await page.screenshot({path:path.join(output,'library-desktop.png'),fullPage:true});
  assert.deepEqual(errors,[]);assert.equal(calls.includes('/api/chat'),false);
  fs.writeFileSync(path.join(output,'results.json'),JSON.stringify({passed:true,evidence,errors,modelRequests:0},null,2));
  console.log(JSON.stringify({passed:true,checks:evidence.length,errors:errors.length,modelRequests:0,artifacts:output}));
}
main().catch(error=>{console.error(error.message);process.exitCode=1;}).finally(async()=>{
  if(browser)await browser.close();
  if(server){try{await fetch(server.url+'/__qa/shutdown',{method:'POST',headers:{Authorization:'Bearer '+server.token,'Content-Type':'application/json'},body:'{}'});}catch{}}
  const timer=setTimeout(()=>child.kill(),2500);timer.unref();
  if(child.exitCode===null)await once(child,'exit');clearTimeout(timer);
});
