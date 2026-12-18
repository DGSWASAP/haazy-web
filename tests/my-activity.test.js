import test from "node:test";
import assert from "node:assert/strict";
import { completedPages, postTotal, requestedTotal } from "../src/services/myActivity.js";

const me = "9007199254740993";
const page = { number: 0, size: 1, content: [{ requesterId: me }], totalElements: 104 };
const signal = new AbortController().signal;

test("post totals use both complete counts, including a verified zero", () => {
  assert.equal(postTotal(6, requestedTotal(page, me)), 110);
  assert.equal(postTotal(0, requestedTotal({ ...page, totalElements: 0, content: [] }, me)), 0);
  assert.equal(postTotal(0, undefined), null);
  assert.equal(postTotal(null, 4), null);
  assert.equal(postTotal(Number.MAX_SAFE_INTEGER, 1), null);
  for (const invalid of [{ totalElements: null }, { totalElements: -1 }, { number: 1 },
    { content: [] }, { content: [{ requesterId: "9007199254740992" }] }]) {
    assert.throws(() => requestedTotal({ ...page, ...invalid }, me));
  }
});

test("completed results skip requests, pending work and duplicate IDs and page by matches", async () => {
  const done = id => ({ id, status: "COMPLETED", performerId: me });
  const calls = [];
  const rows = [
    [{ ...done("1"), requesterId: me, performerId: "9007199254740992" },
      { ...done("2"), status: "IN_PROGRESS", workflowStatus: "COMPLETED" }],
    [done("3"), done("4"), done("5")],
    [done("5"), done("6")],
  ];
  const load = completedPages(me, async ({ page, size }) => {
    calls.push(page);
    assert.equal(size, 100);
    return { content: rows[page], totalPages: rows.length };
  });
  const read = page => load({ page, size: 2 }, undefined, signal);
  const first = await read(0);
  assert.deepEqual(first.content, [done("3"), done("4")]);
  assert.equal(first.hasNext, true);
  assert.deepEqual(calls, [0, 1]);
  const second = await read(1);
  assert.deepEqual(second.content, [done("5"), done("6")]);
  assert.equal(second.hasNext, false);
  assert.deepEqual(await read(0), first);
  assert.deepEqual(calls, [0, 1, 2]);
});

test("a failed history page can be retried without losing or duplicating earlier results", async () => {
  const calls = [];
  const load = completedPages(me, async ({ page }) => {
    calls.push(page);
    if (calls.length === 2) throw Error("offline");
    return { content: [{ id: String(page + 1), performerId: me, status: "COMPLETED" }], totalPages: 2 };
  });
  const read = () => load({ page: 0, size: 20 }, undefined, signal);
  await assert.rejects(read, /offline/);
  assert.deepEqual((await read()).content.map(x => x.id), ["1", "2"]);
  assert.deepEqual(calls, [0, 1, 1]);
});

test("aborted or repeating history pages never produce a false empty list", async () => {
  const controller = new AbortController();
  const load = completedPages(me, async () => {
    controller.abort();
    return { content: [{ id: "1", status: "CANCELLED" }], totalPages: 5 };
  });
  await assert.rejects(load({ page: 0, size: 20 }, undefined, controller.signal), { name: "AbortError" });
  await assert.rejects(load({ page: 0, size: 20 }, undefined, signal), /활동 내역/);
});
