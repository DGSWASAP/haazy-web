import { test } from "node:test";
import assert from "node:assert/strict";
import { canReplyTo, matchesReply, quotedText, readReply, replyExcerpt } from "../src/services/chatReply.js";

test("a plain text quote survives reload and does not accumulate nested quotes", () => {
  const excerpt = replyExcerpt("  한 줄\n둘째\t줄 「강조」\u202e ");
  assert.equal(excerpt, "한 줄 둘째 줄 강조");
  const content = quotedText(excerpt, "좋아요 https://example.com/?q=a");
  assert.deepEqual(readReply(content), { quote: excerpt, body: "좋아요 https://example.com/?q=a" });
  assert.equal(replyExcerpt(content), "좋아요 https://example.com/?q=a");
  assert.equal(quotedText(null, "↪ 그대로"), "↪ 그대로");
});

test("quote boundaries are bounded, literal and single-level", () => {
  for (const value of ["↪ 「」\n내용", "↪ 「사진」\n ", "↪ 「사진」\n첫줄\n다음줄",
    "↪ 「기존」다른」\n내용", "↪ 「x\u202ey」\n내용", "일반 ↪ 「사진」\n내용",
    "↪ 「" + "가".repeat(81) + "」\n내용"]) assert.equal(readReply(value), null);
  const excerpt = replyExcerpt("👋".repeat(90));
  assert.equal(excerpt, "👋".repeat(79) + "…");
  assert.equal(readReply(quotedText(excerpt, "확인")).quote, excerpt);
});

test("reply eligibility uses deletion metadata and the selected room, ID and revision", () => {
  const message = { id: "1", chatRoomId: "2", revision: 0, text: "삭제된 메시지" };
  const target = { room: "2", id: "1", revision: 0 };
  assert.ok(matchesReply(target, message));
  for (const changed of [{ id: "2" }, { chatRoomId: "3" }, { revision: 1 }])
    assert.equal(matchesReply(target, { ...message, ...changed }), false);
  const photo = { deletedAt: "2026-12-17T13:30:00" };
  const contentDeletedAt = photo.deletedAt;
  for (const removed of [null, { ...message, photo }, { ...message, contentDeletedAt },
    { ...message, contentDeletedAt, photo: { url: "/photo" } }, { ...message, contentDeletedAt, photo }]) {
    assert.equal(canReplyTo(removed), false);
    assert.equal(matchesReply(target, removed), false);
  }
});
