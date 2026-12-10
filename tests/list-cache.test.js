import assert from "node:assert/strict";
import test from "node:test";
import { ListCache } from "../src/services/listCache.js";

const turn = () => new Promise(resolve => setImmediate(resolve));
const deferred = () => Promise.withResolvers();

test("an active list reloads after a write; an aborted read resolving last cannot replace it", async () => {
  const store = new ListCache();
  const old = deferred(), latest = deferred();
  const replies = [old, latest];
  let signal;
  store.watch("lost","home",s => {signal ??= s; return replies.shift().promise;},()=>{});
  store.watch("lost","home",()=>assert.fail("parallel duplicate"),()=>{});
  store.invalidate("lost");
  assert.equal(signal.aborted,true);
  latest.resolve(["new"]);await turn();
  old.resolve(["old"]);await turn();
  assert.deepEqual(store.snapshot("home"), {data:["new"]});
});

test("permission failure discards other presentations of that board, even after an old read resolves", async () => {
  const store = new ListCache(), denied = deferred(), old = deferred();
  store.watch("community","a",()=>denied.promise,()=>{});
  store.watch("community","b",()=>old.promise,()=>{});
  const leave=store.watch("community","inactive",async()=>["previous"],()=>{});
  await turn();leave();
  const error=Object.assign(new Error("denied"),{status:403});
  denied.reject(error);await turn();old.resolve(["late"]);await turn();
  assert.deepEqual(store.snapshot("a"),{error});
  assert.deepEqual(store.snapshot("b"),{error});
  assert.deepEqual(store.snapshot("inactive"),{busy:true});
});

test("a fresh empty page is reusable; a disposed login cannot be filled by an outstanding request", async () => {
  const store=new ListCache(), old=deferred();
  const leave=store.watch("errands","q",async()=>[],()=>{});
  await turn();leave();
  store.watch("errands","q",()=>assert.fail("fresh empty page"),()=>{});
  assert.deepEqual(store.snapshot("q"),{data:[]});
  store.watch("errands","other",()=>old.promise,()=>{});
  store.dispose();old.resolve(["old account"]);await turn();
  assert.deepEqual(store.snapshot("q"),{busy:true});
  assert.deepEqual(store.snapshot("other"),{busy:true});
});

test("many search terms cannot retain more than 32 inactive list results", async () => {
  const store=new ListCache();
  for(let i=0;i<40;i++) {
    const leave=store.watch("errands",String(i),async()=>i,()=>{});
    await turn();leave();
  }
  assert.equal(store.entries.size,32);
  assert.deepEqual(store.snapshot("0"),{busy:true});
  assert.deepEqual(store.snapshot("39"),{data:39});
});
