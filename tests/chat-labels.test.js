import test from "node:test";
import assert from "node:assert/strict";
import { datedMessages, memberLabel, messageSender, roomDate, roomInitial, roomOptions } from "../src/services/chatLabels.js";

test("messages use sender IDs to distinguish names and recover missing room avatars", () => {
  const members = [
    { id: "9007199254740992", nickname: "봄", avatarId: "heart" },
    { id: "9007199254740993", nickname: "봄", avatarId: "star" },
  ];
  const sender = messageSender({ senderId: members[1].id, senderNickname: "봄", senderAvatarId: "default" }, members);
  assert.equal(sender.id, members[1].id);
  assert.equal(sender.label, memberLabel(members[1], members));
  assert.equal(sender.avatarId, "star");
  const fresh = messageSender({ senderId: members[0].id, senderNickname: "봄", senderAvatarId: "clover" }, members);
  assert.equal(fresh.avatarId, "clover");
  assert.notEqual(sender.label, fresh.label);
  assert.equal(messageSender({ senderId: "15", senderNickname: "가을" }).label, "가을");
});

test("unknown and unavailable senders have no profile target or personal avatar", () => {
  const message = { senderId: "42", senderNickname: "봄", senderAvatarId: "star" };
  const withdrawn = { id: null, label: "탈퇴한 사용자" };
  assert.deepEqual(messageSender({ ...message, senderAvailable: false }), withdrawn);
  assert.deepEqual(messageSender(message, [{ id: "42", available: false }]), withdrawn);
  assert.deepEqual(messageSender({ senderId: null, senderAvailable: false, username: "옛 계정" }),
    { id: null, label: "발신자 정보 없음" });
  assert.deepEqual(messageSender({ senderNickname: "봄" }), { id: null, label: "봄" });
  assert.deepEqual(messageSender({ senderNickname: 42 }), { id: null, label: "발신자 정보 없음" });
});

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

test("filtering, replacing and editing messages recomputes Seoul day boundaries", () => {
  const first = { id: "42", createdAt: "2027-01-01T00:01" };
  const second = { id: "43", createdAt: "2027-01-01T00:02" };
  const day = "2027년 1월 1일 금요일";
  assert.equal(datedMessages([first, second])[1].divider, null);
  assert.equal(datedMessages([second])[0].divider, day);
  assert.equal(datedMessages([second, first])[1].divider, null);
  const changed = { ...second, createdAt: "2027-01-02T00:03" };
  assert.equal(datedMessages([first, changed])[1].divider, "2027년 1월 2일 토요일");
  assert.equal(datedMessages([second])[0].time, "오전 12:02");
  second.createdAt = null;
  assert.deepEqual(datedMessages([second])[0], { message: second, divider: null, time: "", continued: false });
  second.createdAt = "2027-01-01T01:00";
  assert.equal(datedMessages([second])[0].time, "오전 01:00");
});

test("group adjacent messages by exact ID and room, including the three-minute boundary", () => {
  const base = { chatRoomId: "5", senderId: "9007199254740992", senderNickname: "별" };
  const at = (time, extra = {}) => ({ ...base, createdAt: "2026-12-15T" + time, ...extra });
  const rows = datedMessages([
    at("13:00:00.123456"), at("13:03:00.123456", { kind: "PHOTO" }),
    at("13:06:00.123456"), at("13:09:00.123457"), at("13:09:00.123456"),
    at("13:09:01", { senderId: "9007199254740993" }), at("13:09:02"),
    at("13:09:03", { chatRoomId: "6" }), at("13:09:04"),
    at("13:09:05", { system: true }), at("13:09:06"),
    at("13:09:07", { senderId: null }), at("13:09:08", { senderId: null }),
  ]);
  assert.deepEqual(rows.map(row => row.continued), [
    false, true, true, false, false, false, false, false, false, false, false, false, false,
  ]);
});

test("Seoul midnight, missing or invalid timestamps and filtered gaps start new groups", () => {
  const at = createdAt => ({ createdAt, senderId: "4", chatRoomId: "7" });
  const rows = datedMessages([
    at("2026-12-31T14:59:59Z"), at("2026-12-31T15:00:00Z"), at("2027-01-01T00:03:00"),
    at(null), at("2027-01-01T00:04"), at("2027-02-30T10:00"), at("2027-03-02T10:01"),
    at("invalid"), at("2027-03-02T10:02"),
  ]);
  assert.deepEqual(rows.map(row => row.continued), [false, false, true, false, false, false, false, false, false]);
  const message = at("2027-01-01T00:00");
  assert.equal(datedMessages([message, message])[1].continued, true);
  const visible = datedMessages([message, { ...message, senderId: "9" }, message], m => m.senderId === "4");
  assert.equal(visible[1].continued, false);
});
