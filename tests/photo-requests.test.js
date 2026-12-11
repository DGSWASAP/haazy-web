import assert from "node:assert/strict";
import { afterEach, beforeEach, test } from "node:test";
import { getSession, saveSession, signOut } from "../src/services/session.js";
import {
  forgetChangedPhotoReads,
  isShareablePhotoRead,
  sharePhotoRead,
} from "../src/services/api/photoRequests.js";

const storage = new Map();
globalThis.sessionStorage = {
  getItem: key => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, value),
  removeItem: key => storage.delete(key),
};

const photo = "/api/errands/6/photos/1";
const other = "/api/errands/60/photos/1";

function controlledRead() {
  const result = Promise.withResolvers();
  const signals = [];
  return {
    signals,
    ...result,
    load: signal => {
      signals.push(signal);
      return result.promise;
    },
  };
}

function read(load, signal, path = photo) {
  return sharePhotoRead(path, getSession(), signal, load);
}

beforeEach(() => saveSession({ accessToken: "test-account-a" }));
afterEach(signOut);

test("only authenticated photo GETs with matching default request conditions can share", () => {
  assert.equal(isShareablePhotoRead(photo, { responseType: "blob" }), true);
  assert.equal(isShareablePhotoRead(photo, { method: "GET", responseType: "blob" }), true);
  for (const options of [
    { responseType: "bytes" },
    { responseType: "blob", method: "DELETE" },
    { responseType: "blob", method: null },
    { responseType: "blob", authenticated: false },
    { responseType: "blob", query: { large: 1 } },
    { responseType: "blob", timeoutMs: 5 },
  ]) assert.equal(isShareablePhotoRead(photo, options), false);
  assert.equal(isShareablePhotoRead("/api/chat/rooms/6/photos/1", { responseType: "blob" }), false);
});

test("overlapping readers share one request and one can cancel while the other gets its body", async () => {
  const upstream = controlledRead();
  const first = new AbortController();
  const canceled = read(upstream.load, first.signal);
  const active = read(upstream.load);
  await Promise.resolve();
  assert.equal(upstream.signals.length, 1);
  first.abort();
  await assert.rejects(canceled, { name: "AbortError" });
  assert.equal(upstream.signals[0].aborted, false);
  upstream.resolve(new Blob(["first"]));
  assert.equal(await (await active).text(), "first");
  assert.equal(await (await read(() => new Blob(["fresh"]))).text(), "fresh");
});

test("when all readers leave, their fetch and a late completion cannot affect the next read", async () => {
  const upstream = controlledRead();
  const first = new AbortController();
  const second = new AbortController();
  const a = read(upstream.load, first.signal);
  const b = read(upstream.load, second.signal);
  await Promise.resolve();
  first.abort();
  second.abort();
  await Promise.all([a, b].map(result => assert.rejects(result, { name: "AbortError" })));
  assert.equal(upstream.signals[0].aborted, true);

  const next = controlledRead();
  const fresh = read(next.load);
  upstream.resolve(new Blob(["stale"]));
  await new Promise(resolve => setImmediate(resolve));
  const joined = read(() => assert.fail("late cleanup detached the newer read"));
  next.resolve(new Blob(["new"]));
  assert.deepEqual(await Promise.all([fresh, joined].map(async result => (await result).text())), ["new", "new"]);
});

test("authorization failure reaches each reader and another attempt starts a fresh request", async () => {
  const denial = Object.assign(new Error("denied"), { status: 403 });
  const upstream = controlledRead();
  const a = read(upstream.load);
  const b = read(upstream.load);
  upstream.reject(denial);
  await Promise.all([a, b].map(result => assert.rejects(result, error => error === denial)));
  assert.equal(upstream.signals.length, 1);
  assert.equal(await read(() => "authorized"), "authorized");

  const expired = Object.assign(new Error("expired"), { status: 401 });
  await assert.rejects(read(() => {
    signOut();
    throw expired;
  }), error => error === expired);
});

test("logout and a second login isolate an old request even if it ignores abort", async () => {
  const old = controlledRead();
  const previous = read(old.load);
  await Promise.resolve();
  signOut();
  await saveSession({ accessToken: "test-account-b" });
  assert.equal(old.signals[0].aborted, true);
  const current = read(() => "account-b");
  old.resolve("account-a");
  await assert.rejects(previous, { name: "AbortError" });
  assert.equal(await current, "account-b");
});

test("a photo change or deletion detaches only reads for that resource from future readers", async () => {
  const old = controlledRead();
  const unrelated = controlledRead();
  const r1 = read(old.load);
  const r2 = read(unrelated.load, undefined, other);
  forgetChangedPhotoReads("/api/errands/6/photos/1", "DELETE");
  forgetChangedPhotoReads("/api/errands/6/photos", "POST");
  assert.equal(await read(() => "new photo"), "new photo");
  const r3 = read(() => assert.fail("unrelated photo read was removed"), undefined, other);
  old.resolve("already open");
  unrelated.resolve("unchanged");
  assert.deepEqual(await Promise.all([r1, r2, r3]), ["already open", "unchanged", "unchanged"]);
});
