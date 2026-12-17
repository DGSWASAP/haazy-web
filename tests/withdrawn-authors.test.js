import test from "node:test";
import assert from "node:assert/strict";
import { isWithdrawnAuthor, rememberWithdrawal } from "../src/services/withdrawnAuthors.js";
import { signOut } from "../src/services/session.js";

test("only a confirmed withdrawal masks the same ID across boards until logout", () => {
  const cached = { authorId: "9007199254740993", authorNickname: "탈퇴한 회원" };
  for (const value of [false, undefined, "true", 1]) {
    rememberWithdrawal({ ...cached, authorWithdrawn: value });
    assert.equal(isWithdrawnAuthor(cached), false);
  }
  rememberWithdrawal({ requesterId: cached.authorId, authorWithdrawn: true });
  assert.equal(isWithdrawnAuthor(cached), true);
  assert.equal(isWithdrawnAuthor({ authorId: "9007199254740992" }), false);
  rememberWithdrawal({ authorId: null, authorWithdrawn: true });
  assert.equal(isWithdrawnAuthor({ authorId: null }), false);
  signOut();
  assert.equal(isWithdrawnAuthor(cached), false);
});
