import test from "node:test";
import assert from "node:assert/strict";
import { memberLabel, roomInitial, roomOptions } from "../src/services/chatLabels.js";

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
