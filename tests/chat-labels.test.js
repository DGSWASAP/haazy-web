import test from "node:test";
import assert from "node:assert/strict";
import { datedMessages, memberLabel, roomDate, roomInitial, roomOptions } from "../src/services/chatLabels.js";

test("chat times, room previews and day boundaries agree at midnight in Seoul", () => {
  const messages = [
    { createdAt: "2026-12-31T14:59:59.999999Z" },
    { createdAt: "2026-12-31T15:00:00Z" },
    { createdAt: "2026-12-31T10:03:00-05:00" },
    { createdAt: "2027-01-01T00:04:00.123456" },
    { createdAt: "2027-01-01T09:00:00+09:00" },
  ];
  const rows = datedMessages(messages);
  assert.deepEqual(rows.map((row) => row.message), messages);
  assert.deepEqual(rows.map((row) => row.divider), [
    "2026년 12월 31일 목요일", "2027년 1월 1일 금요일", null, null, null,
  ]);
  assert.deepEqual(rows.map((row) => row.time), [
    "오후 11:59", "오전 12:00", "오전 12:03", "오전 12:04", "오전 09:00",
  ]);
  assert.equal(roomDate(messages[1].createdAt), "1월 1일");
});

test("undated messages neither invent a date nor restart the current day", () => {
  const dated = { createdAt: "2027-01-01T00:00" };
  const missing = { createdAt: null };
  const rows = datedMessages([missing, dated, missing, dated]);
  assert.deepEqual(rows.map((row) => row.divider), [null, "2027년 1월 1일 금요일", null, null]);
  assert.equal(rows[0].time, "");
  assert.equal(roomDate(null), "");
  assert.deepEqual(datedMessages([]), []);
});

test("room initials preserve a whole emoji or Korean grapheme", () => {
  for (const initial of ["📚", "👩‍💻", "🇰🇷", "한", "한".normalize("NFD")])
    assert.equal(roomInitial(`  ${initial} 모임`), initial);
  assert.equal(roomInitial("  "), "H");
});

test("same-name members remain distinguishable without changing a unique nickname", () => {
  const members = [
    { id: "1", nickname: "별" },
    { id: "2", nickname: "별" },
    { id: "3", nickname: "달" },
  ];
  assert.notEqual(memberLabel(members[0], members), memberLabel(members[1], members));
  assert.equal(memberLabel(members[2], members), "달");
});

test("room choices distinguish identical names and retain exact IDs without participant data", () => {
  const shared = { name: "모임", kind: "GROUP", participantCount: 3, participants: ["legacy"] };
  const rooms = [
    { ...shared, id: "9007199254740992" },
    { ...shared, id: "9007199254740993" },
    { id: "42", name: "공부방" },
  ];
  const options = roomOptions(rooms);
  assert.deepEqual(options.map(([id]) => id), rooms.map((room) => room.id));
  assert.notEqual(options[0][1], options[1][1]);
  assert.ok(options.every(([, label]) => !label.includes("legacy")));
  assert.equal(options[2][1], "공부방");
});
