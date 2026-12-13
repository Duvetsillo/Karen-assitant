// Supported Chromium History API, disposable profile only. No personal browser reads.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const assert=require('node:assert/strict');
const {chromium}=require('../../pet/node_modules/playwright');
const temporary=fs.mkdtempSync(path.join(os.tmpdir(),'karen-history-api-'));
const extension=path.join(temporary,'extension');
fs.cpSync(path.resolve(__dirname,'../browser_companion/extension'),extension,{recursive:true});
const manifest=JSON.parse(fs.readFileSync(path.join(extension,'manifest.json')));
// The test fixture predeclares permission. Product keeps history optional and requires the user's gesture.
manifest.permissions.push('history');
manifest.optional_permissions=manifest.optional_permissions.filter(value=>value!=='history');
fs.writeFileSync(path.join(extension,'manifest.json'),JSON.stringify(manifest));
let context;
(async()=>{
 context=await chromium.launchPersistentContext(path.join(temporary,'profile'),{channel:'chromium',headless:true,
  args:['--disable-extensions-except='+extension,'--load-extension='+extension]});
 const worker=context.serviceWorkers()[0]||await context.waitForEvent('serviceworker');
 const page=await context.newPage();
 await page.goto('chrome-extension://'+new URL(worker.url()).hostname+'/popup.html');
 const proof=await page.evaluate(async()=>{
  const {newJob,scanSlice}=await import(chrome.runtime.getURL('history.mjs'));
  const {sanitize}=await import(chrome.runtime.getURL('privacy.mjs'));
  const policy=await(await fetch(chrome.runtime.getURL('policy.json'))).json();
  for(const url of ['https://docs.python.org/3/library/asyncio.html','https://docs.python.org/3/library/sqlite3.html','https://mail.google.com/']) {
   await chrome.history.addUrl({url}); // Records a synthetic visit without navigating or fetching the site.
  }
  let calls=0,job=newJob(0,Date.now()+1),rows=[];
  const api={search:q=>chrome.history.search(q),getVisits:async value=>{
   if(value.url.startsWith('https://mail.google.com/'))throw Error('Excluded source read');
   calls++;return chrome.history.getVisits(value);
  }};
  const filter=value=>sanitize(value,['docs.python.org'],[],policy,Date.now(),0);
  for(let step=0;step<10&&job.status==='running';step++) {
   const result=await scanSlice(job,api,'disposable-api-fixture',filter,1);job=result.job;rows.push(...result.rows);
  }
  const persisted=await chrome.storage.local.get(['mode','consent']);
  return {state:job.status,visits:rows.length,unique:new Set(rows.map(row=>row.id)).size,
   calls,excludedBeforeVisits:job.filtered>=1,metadataOnly:rows.every(row=>Object.keys(row).length===7),
   productCaptureActive:Boolean(persisted.consent),noNetworkNavigation:true};
 });
 assert.equal(proof.state,'complete');assert.equal(proof.visits,2);assert.equal(proof.unique,2);
 assert.ok(proof.excludedBeforeVisits);assert.ok(proof.metadataOnly);assert.equal(proof.productCaptureActive,false);
 console.log(JSON.stringify({...proof,source:'real History API with newly seeded synthetic URLs',personalProfileRead:false,
  optionalPermissionUiTested:false,fixtureDirectory:temporary}));
})().catch(error=>{console.error(error.message);process.exitCode=1;}).finally(async()=>{if(context)await context.close();});
