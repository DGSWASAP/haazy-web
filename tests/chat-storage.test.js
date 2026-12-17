import assert from "node:assert/strict";
import test from "node:test";
import {
  beginChatSession, bindChatSession, chatRead, clearChats, confirmMember,
  endChatSession, offlineRooms, saveChats, storageFailed, superseded,
} from "../src/services/chatStorage.js";

function storage() {
  const entries = new Map();
  return {
    getItem: key => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, value),
    removeItem: key => entries.delete(key),
    dump: () => [...entries.values()].join(""),
  };
}
globalThis.window = new EventTarget();
globalThis.localStorage = storage();
globalThis.sessionStorage = storage();
Object.defineProperty(navigator, "locks", { value: { request: async (_, fn) => fn() } });
const session = { accessToken: "synthetic-access", expiresAt: null };
const room = [{ id: "1", name: "합성 방", participants: ["private-address"] }];
const message = (id, text, revision = 0) => ({ id: String(id), kind: "TEXT", text, revision });
const current = () => true;
async function start() {
  beginChatSession();
  const id = await bindChatSession(session, current);
  await confirmMember(id, "101", current);
  return id;
}

test("bounded projection, no media, no credentials, no renewal on list reads", async t => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.now() });
  const id = await start();
  const rows = Array.from({ length: 70 }, (_, i) => message(i + 1, "합성 " + i));
  rows.push({ ...message(71, "private-photo"), kind: "PHOTO", photo: { url: "signed-secret" } });
  rows.push(message(72, "https://example.invalid/?signed-secret"));
  await saveChats(chatRead(), room, rows);
  await saveChats(chatRead(), rows.map(({ id }) => ({ id, name: "방 " + id })));
  const rooms = offlineRooms(id);
  assert.equal(rooms.length, 20);
  assert.equal(rooms[0].messages.length, 50);
  assert.equal(rooms[0].messages[0].id, "23");
  assert.doesNotMatch(localStorage.dump(), /private-|synthetic-access|signed-secret/);
  t.mock.timers.tick(6 * 86400000);
  await saveChats(chatRead(), room);
  t.mock.timers.tick(86400000);
  assert.equal(offlineRooms(id)[0].messages, undefined);
  t.mock.timers.tick(6 * 86400000);
  assert.deepEqual(offlineRooms(id), []);
});

test("late poll, confirmed write, authoritative removal, clear and session replacement", async () => {
  const id = await start();
  const stale = chatRead();
  await saveChats(chatRead(), room, [message(1, "이전")]);
  await saveChats(chatRead(), room, [message(2, "확인")], true);
  await saveChats(stale, room, []);
  assert.equal(offlineRooms(id)[0].messages.length, 2);
  await saveChats(chatRead(), room, [message(2, "정정", 1), message(2, "확인")]);
  assert.deepEqual(offlineRooms(id)[0].messages.map(m => m.text), ["정정"]);
  const pending = saveChats(chatRead(), room, [message(3, "이전")]);
  clearChats(id);
  await pending;
  assert.deepEqual(offlineRooms(id), []);
  await confirmMember(id, "101", current);
  await saveChats(stale, room, [message(4, "이전")]);
  assert.deepEqual(offlineRooms(id), []);
  await saveChats(chatRead(), room, [message(5, "계정 A")]);
  const old = sessionStorage;
  globalThis.sessionStorage = storage();
  const next = await start();
  globalThis.sessionStorage = old;
  assert.equal(superseded(), true);
  endChatSession();
  assert.doesNotMatch(localStorage.dump(), /계정 A/);
  assert.ok(localStorage.dump().includes(next));
});

test("storage failure drops outdated content without rejecting the online read", async () => {
  const id = await start();
  await saveChats(chatRead(), room, [message(1, "이전")]);
  localStorage.setItem = () => { throw new DOMException("full", "QuotaExceededError"); };
  await saveChats(chatRead(), room, []);
  assert.equal(storageFailed(), true);
  assert.deepEqual(offlineRooms(id), []);
  assert.doesNotMatch(localStorage.dump(), /이전/);
});
