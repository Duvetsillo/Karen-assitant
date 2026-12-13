import assert from 'node:assert/strict';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {newJob, scanSlice, visitUUID, MAX_PAGES} from '../browser_companion/extension/history.mjs';
import {sanitize, trimQueue} from '../browser_companion/extension/privacy.mjs';
const policy = JSON.parse(readFileSync(new URL('../browser_companion/extension/policy.json', import.meta.url)));
const now = Date.now(), old = now - 80 * 86400000;
const filter = raw => sanitize(raw, ['docs.python.org'], [], policy, now, 0);

test('retrospective uses real visits, stable IDs and no raw URL in persisted cursor', async () => {
  const api = {search: async () => [{id: '1', url: 'https://docs.python.org/3/?token=EXAMPLE_ONLY', title: 'Python guide'}],
    getVisits: async () => [{visitId: 'old', visitTime: old}, {visitId: 'latest', visitTime: now - 10}]};
  let result = await scanSlice(newJob(0, now), api, 'device', filter, 1);
  assert.equal(result.rows.length, 1); assert.equal(result.job.status, 'running');
  assert.equal(result.rows[0].url, 'https://docs.python.org/3/');
  const first = result.rows[0].id;
  result = await scanSlice(result.job, api, 'device', filter, 1);
  assert.equal(result.job.status, 'complete'); assert.notEqual(result.rows[0].id, first);
  assert.equal(Date.parse(result.rows[0].at), old);
  assert.equal(JSON.stringify(result.job).includes('token'), false);
  assert.equal(JSON.stringify(result.job).includes('https'), false);
  assert.equal(await visitUUID('device', 'latest'), first);
  assert.notEqual(await visitUUID('other-device', 'latest'), first);
});

test('filtering happens before reading visits of excluded pages', async () => {
  let calls = 0;
  const api = {search: async () => [{id: 'private', url: 'https://mail.google.com/', title: 'Mail'}],
    getVisits: async () => { calls++; return []; }};
  const result = await scanSlice(newJob(now - 1, now), api, 'device', filter);
  assert.equal(calls, 0); assert.equal(result.rows.length, 0); assert.equal(result.job.filtered, 1);
});

test('a source cap pauses visibly instead of pretending all history was imported', async () => {
  const api = {search: async () => Array(MAX_PAGES + 1).fill({}), getVisits: async () => []};
  const result = await scanSlice(newJob(now - 1, now), api, 'device', filter);
  assert.equal(result.job.status, 'paused_limit'); assert.equal(result.rows.length, 0);
  assert.match(result.job.notice, /no se declara cobertura completa/);
});

test('queue TTL is time since capture, not the age of a historic source', () => {
  assert.equal(trimQueue([{at: new Date(old).toISOString(), queued_at: now}], 7).length, 1);
  assert.throws(() => sanitize({url: 'https://docs.python.org/3/', at: new Date(old).toISOString(), kind: 'history'}, ['docs.python.org'], [], policy, now));
});

test('source errors do not advance the committed cursor', async () => {
  const job = newJob(0, now), original = structuredClone(job);
  const api = {search: async () => [{id: '1', url: 'https://docs.python.org/3/'}], getVisits: async () => { throw new Error('offline'); }};
  await assert.rejects(scanSlice(job, api, 'device', filter));
  assert.deepEqual(job, original);
});

test('large history splits into windows and preserves every page across boundaries', async () => {
  const start = now - 100000;
  const pages = Array.from({length:MAX_PAGES+1}, (_,i) => ({id:String(i),
    url:'https://docs.python.org/page/' + i, title:'Python guide', lastVisitTime:start + i*10}));
  const api = {search:async q => pages.filter(p => p.lastVisitTime >= q.startTime && p.lastVisitTime <= q.endTime).slice(0,q.maxResults),
    getVisits:async ({url}) => {const i=Number(url.split('/').at(-1));return [{visitId:String(i),visitTime:pages[i].lastVisitTime}];}};
  let job=newJob(start,now), ids=new Set();
  for(let step=0; step<200 && job.status==='running'; step++) {
    const result=await scanSlice(job,api,'device',filter,100);job=result.job;
    for(const row of result.rows) ids.add(row.id);
    assert.ok(job.completed.length<=MAX_PAGES);assert.ok(job.pendingWindows.length<=64);
  }
  assert.equal(job.status,'complete');assert.equal(ids.size,pages.length);assert.ok(job.windowsDone>1);
  assert.equal(JSON.stringify(job).includes('https://'),false);
});

test('more than fifty thousand prior visits do not terminate an all-history job', async () => {
  const job = newJob(0, now);job.produced=50000;
  const api={search:async()=>[{id:'1',url:'https://docs.python.org/3/'}],
    getVisits:async()=>[{visitId:'next',visitTime:now-10}]};
  const result=await scanSlice(job,api,'device',filter);
  assert.equal(result.job.produced,50001);assert.equal(result.job.status,'complete');
});

test('all-history partition uses observed dates rather than scanning empty decades first', async () => {
  const oldest=now-86400000;
  const api={search:async()=>Array.from({length:MAX_PAGES+1},(_,i)=>({lastVisitTime:oldest+i})),getVisits:async()=>[]};
  const result=await scanSlice(newJob(0,now),api,'device',filter);
  assert.ok(result.job.window.start>=oldest);
  assert.equal(result.job.pendingWindows[0].start,0);
  assert.equal(result.job.status,'running');
});

test('filtered visits still consume the bounded slice budget and resume', async () => {
  const api={search:async()=>[{id:'1',url:'https://docs.python.org/3/'}],
    getVisits:async()=>Array.from({length:1001},(_,i)=>({visitId:String(i),visitTime:now-i-1}))};
  const rejectVisits = raw => {if(Date.parse(raw.at)!==now) throw Error('fixture excluded');return raw;};
  const first=await scanSlice(newJob(0,now),api,'device',rejectVisits);
  assert.equal(first.job.filtered,1000);assert.equal(first.job.status,'running');
  const second=await scanSlice(first.job,api,'device',rejectVisits);
  assert.equal(second.job.filtered,1001);assert.equal(second.job.status,'complete');
});
