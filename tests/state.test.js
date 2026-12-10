import test from "node:test";
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
import { submitCharge } from "../src/services/pointCharge.js";
import {
  getSession,
  saveSession,
  signOut,
  subscribeSession,
} from "../src/services/session.js";
import { getLostStatusLabel } from "../src/constants/lostFound.js";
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
