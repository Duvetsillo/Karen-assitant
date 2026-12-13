const {chromium}=require('../../pet/node_modules/playwright');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const keyFile = process.env.HINDSIGHT_DASHBOARD_KEY_FILE;
if (!keyFile) throw new Error('Define HINDSIGHT_DASHBOARD_KEY_FILE with the private access-key file path.');
(async()=>{
 const browser=await chromium.launch({headless:true});const proof={};
 try {
  for(const mobile of [false,true]){
   const context=await browser.newContext({ignoreHTTPSErrors:true,viewport:mobile?{width:390,height:844}:{width:1440,height:1000},hasTouch:mobile,isMobile:mobile,reducedMotion:mobile?'reduce':'no-preference'});
   const p=await context.newPage();const errors=[];p.on('pageerror',e=>errors.push(e.message));
   await p.goto('https://192.168.100.115:19443/brain/');
   await p.locator('#key').fill(fs.readFileSync(keyFile,'utf8').trim());
   await p.locator('#login-form button').click();await p.locator('#documents').filter({hasText:'542'}).waitFor();
   const pixels=()=>p.locator('#pulses').evaluate(c=>c.toDataURL());
   if(!mobile){const before=await pixels();await p.waitForTimeout(250);assert.notEqual(await pixels(),before);await p.locator('#motion').click();await p.waitForTimeout(100);const paused=await pixels();await p.waitForTimeout(200);assert.equal(await pixels(),paused);await p.locator('#motion').click();}
   else {const still=await pixels();await p.waitForTimeout(250);assert.equal(await pixels(),still);}
   // Source previews stay in browser memory; no screenshots or note contents are exported.
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
   await p.locator('.accessible-memories summary').click();
   if(mobile) await p.locator('#node-list button').first().tap();
   else {await p.locator('#node-list button').first().focus();await p.keyboard.press('Enter');}
   await p.locator('#detail:not([hidden])').waitFor();
   assert.ok((await p.locator('#detail-text').innerText()).length>0);
   await p.locator('#query').fill('OpenClaw canales scheduler');await p.locator('#query').press('Enter');
   await p.locator('#results button').first().waitFor();
   const results=await p.locator('#results button').count();
   if(mobile) await p.locator('[data-bank=aqua]').tap();else await p.locator('[data-bank=aqua]').click();
   await p.locator('#graph-empty:not([hidden])').waitFor();assert.equal(await p.locator('#documents').innerText(),'0');
   const motion=await p.locator('#motion').isDisabled();assert.equal(motion,mobile);
   await context.route('**/brain/api/overview?bank=rebecca',r=>r.fulfill({status:503,contentType:'application/json',body:'{}'}));
   await p.locator('[data-bank=rebecca]').click();await p.locator('#connection').filter({hasText:'Sin conexión'}).waitFor();
   await p.locator('#logout').click();await p.locator('#login:not([hidden])').waitFor();
   assert.equal(await p.locator('#detail-text').innerText(),'');
   proof[mobile?'mobile_emulation':'desktop']={login:true,documents542:true,nodeKeyboardOrTouch:true,searchResults:results,emptyBank:true,reducedMotion:motion,animationPauseOrReduced:true,offline:true,logout:true,overflow:false,errors};
   assert.deepEqual(errors,[]);await context.close();
  }
  console.log(JSON.stringify(proof));
 } finally {await browser.close();}
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
