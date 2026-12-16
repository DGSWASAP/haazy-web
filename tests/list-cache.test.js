import assert from "node:assert/strict";
import test from "node:test";
import { ListCache, listKey } from "../src/services/listCache.js";

const turn = () => new Promise(resolve => setImmediate(resolve));
const deferred = () => Promise.withResolvers();

test("a prepared read hands off its response or error without repeating the request", async () => {
  const store = new ListCache();
  const denied = Object.assign(new Error("denied"), { status: 403 });
  const cancel = store.prepare("community", "page", async () => { throw denied; });
  await turn();
  assert.deepEqual(store.snapshot("page"), { error: denied });
  let reads = 0;
  store.watch("community", "page", async () => {
    reads++;
    return ["fresh"];
  }, () => {});
  cancel();
  assert.equal(reads, 0);
  assert.deepEqual(store.snapshot("page"), { error: denied });
  await store.retry("page");
  assert.equal(reads, 1);
  assert.deepEqual(store.snapshot("page"), { data: ["fresh"] });
});

test("canceling a prepared navigation discards completed and late data", async () => {
  const store = new ListCache();
  const done = store.prepare("community", "complete", async () => ["unseen"]);
  await turn();
  done();
  assert.deepEqual(store.snapshot("complete"), { busy: true });

  const response = deferred();
  let signal;
  const cancel = store.prepare("community", "pending", s => {
    signal = s;
    return response.promise;
  });
  cancel();
  assert.equal(signal.aborted, true);
  response.resolve(["late"]);
  await turn();
  assert.deepEqual(store.snapshot("pending"), { busy: true });
});

test("a write invalidates a prepared community read through the same list cache", async () => {
  const store = new ListCache();
  const old = deferred();
  let oldSignal, reads = 0;
  const cancel = store.prepare("community", "page", signal => {
    if (++reads > 1) return ["after write"];
    oldSignal = signal;
    return old.promise;
  });
  store.invalidate("community");
  store.watch("community", "page", () => assert.fail("extra request"), () => {});
  await turn();
  assert.equal(oldSignal.aborted, true);
  old.resolve(["before write"]);
  await turn();
  cancel();
  assert.deepEqual(store.snapshot("page"), { data: ["after write"] });
});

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

test("a repeated retry shares one read and keeps the last page until it settles", async () => {
  const store = new ListCache(), pending = deferred();
  const offline = Object.assign(new Error("offline"), { status: 0 });
  let calls = 0;
  store.watch("community", "page", async () => {
    calls++;
    if (calls === 1) return ["saved"];
    if (calls === 2) throw offline;
    return pending.promise;
  }, () => {});
  await turn();
  await store.retry("page");
  assert.deepEqual(store.snapshot("page"), { data: ["saved"], refreshError: offline });
  const retry = store.retry("page");
  await store.retry("page");
  assert.equal(calls, 3);
  assert.deepEqual(store.snapshot("page"), { data: ["saved"], refreshError: offline, refreshing: true });
  pending.resolve(["new"]);
  await retry;
  assert.deepEqual(store.snapshot("page"), { data: ["new"] });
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

test("manual refresh keeps the visible rows, drops older prefixes and combines repeated clicks", async () => {
  const store = new ListCache();
  const query = ["explore", 0, 12, ""];
  const key = listKey("errands", query);
  const detach = store.watch("errands", key, async () => ["old"], () => {});
  store.watch("errands", "second", async () => ["visible"], () => {});
  const leave = store.watch("lost", "other", async () => ["retained"], () => {});
  await turn();
  detach();
  leave();
  const next = deferred();
  let attempts = 0;
  function load(signal, reuse) {
    attempts++;
    assert.equal(reuse(query), undefined);
    return next.promise;
  }
  const pending = store.refresh("second", load);
  store.refresh("second", load);
  assert.equal(attempts, 1);
  assert.deepEqual(store.snapshot("second"), { data: ["visible"], refreshing: true });
  assert.deepEqual(store.snapshot(key), { busy: true });
  assert.deepEqual(store.snapshot("other"), { data: ["retained"] });
  next.resolve(["new"]);
  await pending;
  assert.deepEqual(store.snapshot("second"), { data: ["new"] });
});

test("temporary failure after a manual refresh retains data but a denial removes it", async () => {
  const store = new ListCache();
  store.watch("community", "home", async () => [1], () => {});
  await turn();
  const fail = Object.assign(new Error("offline"), { status: 503 });
  await store.refresh("home", async () => { throw fail; });
  assert.deepEqual(store.snapshot("home"), { data: [1], refreshError: fail });
  const denied = Object.assign(new Error("denied"), { status: 403 });
  await store.refresh("home", async () => { throw denied; });
  assert.deepEqual(store.snapshot("home"), { error: denied });
});

test("page reuse inherits the source age and respects query, domain and expiry", async () => {
  const store = new ListCache();
  const query = ["explore", 0, 12, "찾기"];
  const key = listKey("errands", query);
  const leave = store.watch("errands", key, async () => ["first"], () => {});
  await turn();
  leave();
  const age = store.entries.get(key).updated;
  store.watch("errands", "next", async (_, reuse) => reuse(query), () => {});
  store.watch("errands", "different", async (_, reuse) => reuse([...query, "other"]), () => {});
  store.watch("lost", "other", async (_, reuse) => reuse(query), () => {});
  await turn();
  assert.deepEqual(store.snapshot("next"), { data: ["first"] });
  assert.equal(store.entries.get("next").updated, age);
  for (const page of ["different", "other"]) assert.deepEqual(store.snapshot(page), { data: undefined });
  store.entries.get(key).updated = performance.now() - 3001;
  await store.retry("next");
  assert.deepEqual(store.snapshot("next"), { data: undefined });
});

test("a write clears every prefix before subscribed pages reload, regardless of visit order", async () => {
  const store = new ListCache();
  const prefix = ["explore", 0];
  const key = listKey("errands", prefix);
  const read = async () => ["original"];
  const leave = store.watch("errands", key, read, () => {});
  await turn();
  leave();
  store.watch("errands", "next", async (_, reuse) => reuse(prefix) ?? ["reloaded"], () => {});
  await turn();
  assert.deepEqual(store.snapshot("next"), { data: ["original"] });
  store.watch("errands", key, read, () => {})();
  store.invalidate("errands");
  await turn();
  assert.deepEqual(store.snapshot("next"), { data: ["reloaded"] });
});

test("the destination retains an in-flight home read through an unmount gap", async () => {
  const store = new ListCache();
  const pending = deferred();
  let signal, reads = 0;
  const load = (current) => {
    reads++;
    signal = current;
    return pending.promise;
  };
  const leaveHome = store.watch("lost", "items", load, () => {});
  const cancel = store.prepare("lost", "items", load);
  leaveHome();
  assert.equal(signal.aborted, false);
  const leaveList = store.watch("lost", "items", load, () => {});
  cancel();
  pending.resolve(["item"]);
  await turn();
  assert.equal(reads, 1);
  assert.deepEqual(store.snapshot("items"), { data: ["item"] });
  leaveList();
});

test("canceling a shared navigation releases only its own pending read", async () => {
  const store = new ListCache();
  const pending = deferred();
  let signal;
  const leaveHome = store.watch("lost", "items", (current) => {
    signal = current;
    return pending.promise;
  }, () => {});
  const cancel = store.prepare("lost", "items", () => assert.fail("unexpected second read"));
  cancel();
  assert.equal(signal.aborted, false);
  pending.resolve(["home"]);
  await turn();
  leaveHome();
  assert.deepEqual(store.snapshot("items"), { data: ["home"] });
});

test("an abandoned transfer aborts when neither screen needs the pending result", async () => {
  const store = new ListCache();
  const pending = deferred();
  let signal;
  const leaveHome = store.watch("lost", "items", (current) => {
    signal = current;
    return pending.promise;
  }, () => {});
  const cancel = store.prepare("lost", "items", () => assert.fail("unexpected second read"));
  leaveHome();
  cancel();
  assert.equal(signal.aborted, true);
  pending.resolve(["late"]);
  await turn();
  assert.deepEqual(store.snapshot("items"), { busy: true });
});

test("a transferred read completed between screens is discarded if the destination never mounts", async () => {
  const store = new ListCache();
  const pending = deferred();
  const leaveHome = store.watch("lost", "items", () => pending.promise, () => {});
  const cancel = store.prepare("lost", "items", () => assert.fail("unexpected second read"));
  leaveHome();
  pending.resolve(["unseen"]);
  await turn();
  cancel();
  assert.deepEqual(store.snapshot("items"), { busy: true });
});

test("a list can extend its own fresh prefix without lending in-flight data or extending its age", async () => {
  const store = new ListCache();
  const query = ["items"];
  const key = listKey("lost", query);
  const result = deferred();
  let prefix;
  store.watch("lost", key, async (_, reuse) => {
    prefix = reuse(query);
    return prefix ? result.promise : ["first"];
  }, () => {});
  await turn();
  assert.equal(prefix, undefined);
  const age = store.entries.get(key).updated;
  const next = store.retry(key);
  assert.deepEqual(prefix, ["first"]);
  store.watch("lost", "other", async (_, reuse) => reuse(query) ?? [], () => {});
  await turn();
  assert.deepEqual(store.snapshot("other"), { data: [] });
  result.resolve(["first", "second"]);
  await next;
  assert.equal(store.entries.get(key).updated, age);
  assert.deepEqual(store.snapshot(key), { data: ["first", "second"] });
  store.entries.get(key).updated = performance.now() - 3001;
  await store.retry(key);
  assert.equal(prefix, undefined);
});
