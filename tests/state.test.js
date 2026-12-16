import test from "node:test";
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
import { submitCharge } from "../src/services/pointCharge.js";
import { confirmPatch } from "../src/services/api/patchResult.js";
import {
  getSession,
  saveSession,
  sessionCleanupFailed,
  signOut,
  subscribeSession,
} from "../src/services/session.js";
import { getLostStatusLabel } from "../src/constants/lostFound.js";

test("a partial update must confirm each sent field, including false and empty values", () => {
  const saved = { chatEnabled: false, noticeEnabled: true, introduction: "" };
  assert.equal(confirmPatch({ chatEnabled: false }, saved), saved);
  assert.equal(confirmPatch({ introduction: "" }, saved), saved);
  for (const changes of [{ chatEnabled: false, noticeEnabled: false }, { errandEnabled: false }])
    assert.throws(() => confirmPatch(changes, saved), { code: "UNCONFIRMED_PATCH" });
});

function storage() {
  const m = new Map();
  return {
    getItem: (k) => m.get(k) ?? null,
    setItem: (k, v) => m.set(k, v),
    removeItem: (k) => m.delete(k),
  };
}
test("tab session scopes a request to its original account and clears on logout", async () => {
  globalThis.sessionStorage = storage();
  const events = [];
  const stop = subscribeSession((t) => events.push(t));
  await saveSession({ accessToken: "demo-a", refreshToken: "one" });
  const first = getSession();
  await saveSession({ accessToken: "demo-b" });
  assert.equal(getSession("demo-a"), null);
  assert.notEqual(getSession().revision, first.revision);
  assert.equal(
    JSON.parse(sessionStorage.getItem("haazy.web.session.v1")).refreshToken,
    undefined,
  );
  signOut();
  stop();
  assert.deepEqual(events, ["demo-a", "demo-b", undefined]);
  assert.equal(getSession(), null);
});
test("session storage errors leave no live session and a later sign-in can recover", async () => {
  const tab = storage();
  const unavailable = () => { throw new Error("storage unavailable"); };
  const events = [];
  const unsubscribe = subscribeSession((token, event) => events.push([!!token, event.reason]));
  const login = () => saveSession({ accessToken: webcrypto.randomUUID(), refreshToken: webcrypto.randomUUID() });
  try {
    globalThis.sessionStorage = tab;
    await login();
    const before = getSession().revision;
    globalThis.sessionStorage = { getItem: unavailable, setItem: unavailable, removeItem: unavailable };
    assert.equal(getSession(), null);
    assert.equal(sessionCleanupFailed(), true);
    globalThis.sessionStorage = tab;
    assert.equal(getSession(), null);
    assert.deepEqual(events, [[true, "login"], [false, "logout"]]);
    await login();
    assert.equal(sessionCleanupFailed(), false);
    assert.ok(getSession().revision > before);

    globalThis.sessionStorage = { ...tab, setItem: unavailable };
    await assert.rejects(login(), /저장하지 못했어요/);
    assert.equal(getSession(), null);
    assert.equal(events.at(-1)[1], "logout");
    globalThis.sessionStorage = tab;
    await saveSession({ accessToken: webcrypto.randomUUID() });
    assert.equal(getSession().refreshToken, null);
  } finally {
    unsubscribe();
    globalThis.sessionStorage = tab;
    signOut();
  }
});

test("returning to a cached document reconciles the tab login exactly once", async () => {
  globalThis.sessionStorage = storage();
  const key = "haazy.web.session.v1";
  const events = [];
  const stop = subscribeSession((_, event) => events.push(event.reason));
  try {
    const first = webcrypto.randomUUID(), second = webcrypto.randomUUID();
    await saveSession({ accessToken: first, refreshToken: webcrypto.randomUUID() });
    const previous = getSession();
    assert.equal(getSession().refreshToken, previous.refreshToken);
    // A later document in this tab replaced the session during navigation.
    sessionStorage.setItem(key, JSON.stringify({ accessToken: second }));
    assert.equal(getSession(first), null);
    const restored = getSession(second);
    assert.ok(restored.revision > previous.revision);
    assert.equal(restored.refreshToken, null);
    sessionStorage.removeItem(key);
    assert.equal(getSession(), null);
    assert.equal(getSession(), null);
    sessionStorage.setItem(key, JSON.stringify({ accessToken: first }));
    assert.equal(getSession().refreshToken, null);
    assert.deepEqual(events, ["login", "login", "logout", "login"]);
  } finally {
    stop();
    signOut();
  }
});

test("clearing a damaged or expired tab record never reuses the previous login", async () => {
  const key = "haazy.web.session.v1";
  const tab = storage();
  globalThis.sessionStorage = tab;
  for (const record of ["{", "null", "{}", JSON.stringify({ accessToken: webcrypto.randomUUID(), expiresAt: 1 })]) {
    tab.setItem(key, record);
    assert.equal(getSession(), null);
    assert.equal(tab.getItem(key), null);
  }
  await saveSession({ accessToken: webcrypto.randomUUID() });
  globalThis.sessionStorage = { ...tab, removeItem: () => { throw new Error("unavailable"); } };
  signOut();
  assert.equal(tab.getItem(key), "");
  assert.equal(sessionCleanupFailed(), false);
  assert.equal(getSession(), null);
});

test("uncertain point response reuses a request id across a new submission", async () => {
  globalThis.localStorage = storage();
  Object.defineProperty(globalThis, "crypto", {
    configurable: true,
    value: webcrypto,
  });
  Object.defineProperty(globalThis, "navigator", {
    configurable: true,
    value: { locks: { request: async (k, opt, cb) => cb({ name: k }) } },
  });
  const seen = [],
    options = {
      origin: "http://localhost",
      admin: 3,
      recipient: 2,
      amount: 5,
      current: () => true,
    };
  await assert.rejects(
    submitCharge({
      ...options,
      submit: async (id) => {
        seen.push(id);
        throw Error("연결 중단");
      },
    }),
  );
  await submitCharge({ ...options, submit: async (id) => seen.push(id) });
  await submitCharge({ ...options, submit: async (id) => seen.push(id) });
  assert.equal(seen[0], seen[1]);
  assert.notEqual(seen[1], seen[2]);
  await assert.rejects(
    submitCharge({
      ...options,
      current: () => false,
      submit: () => assert.fail(),
    }),
  );
});
test("a charge needs durable retry storage but cleanup cannot turn a confirmed charge into a failure", async () => {
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: webcrypto });
  Object.defineProperty(globalThis, "navigator", {
    configurable: true,
    value: { locks: { request: async (k, opt, cb) => cb({ name: k }) } },
  });
  const unavailable = () => { throw Error("storage unavailable"); };
  let submitted = 0;
  const charge = () => submitCharge({
    origin: "http://localhost", admin: 4, recipient: 2, amount: 30,
    current: () => true, submit: async () => { submitted++; },
  });
  for (const operation of ["getItem", "setItem"]) {
    globalThis.localStorage = { ...storage(), [operation]: unavailable };
    await assert.rejects(charge(), /충전 요청을 보내지 않았어요/);
    assert.equal(submitted, 0);
  }
  globalThis.localStorage = { ...storage(), removeItem: unavailable };
  assert.equal((await charge()).cleanupFailed, true);
  assert.equal(submitted, 1);
});
test("completed lost and found articles preserve their distinct labels", () => {
  assert.equal(
    getLostStatusLabel({ type: "LOST", status: "COMPLETED" }),
    "찾았어요",
  );
  assert.equal(
    getLostStatusLabel({ type: "FOUND", status: "COMPLETED" }),
    "반환 완료",
  );
});
import { mergedBoardPage } from "../src/services/boardOrder.js";
test("mixed-board pagination preserves microseconds and source-local IDs", () => {
  const row = (id, micros) => ({
    id,
    createdAt: "2026-12-01T10:00:00." + micros + "Z",
  });
  const errands = [row(1, "000999"), row(2, "000456")];
  const found = [row(1, "001000"), row(2, "000500"), row(3, "000100")];
  const pages = [0, 1, 2].map((page) =>
    mergedBoardPage(errands, found, page, 2),
  );
  assert.deepEqual(
    pages.flatMap((p) => p.items.map((i) => i.k + i.x.id)),
    ["lost1", "errands1", "lost2", "errands2", "lost3"],
  );
  assert.deepEqual(
    pages.map((p) => p.more),
    [true, true, false],
  );
});

test("mixed-board order keeps equal instants, invalid dates and page shapes stable", () => {
  const first = { id: "1", createdAt: "2026-12-01T10:00:00.000000001+09:00" };
  const tie = { id: "1", createdAt: "2026-12-01T01:00:00.000000001Z" };
  const newer = { id: "2", createdAt: "2026-12-01T01:00:00.000000002Z" };
  const noDate = { id: "3" };
  const invalid = { id: "4", createdAt: "invalid" };
  const errands = Object.freeze([first, noDate]);
  const found = Object.freeze([tie, newer, invalid]);
  assert.deepEqual(mergedBoardPage(errands, found, 0, 3), {
    items: [
      { x: newer, k: "lost" },
      { x: first, k: "errands" },
      { x: tie, k: "lost" },
    ],
    more: true,
  });
  assert.deepEqual(mergedBoardPage(errands, found, 1, 3), {
    items: [{ x: noDate, k: "errands" }, { x: invalid, k: "lost" }],
    more: false,
  });
});
