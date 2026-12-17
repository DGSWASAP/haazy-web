// A reply is a readable, untrusted text quotation. It never identifies an author,
// grants access or supplies a lookup ID. Only a selected message can do that.
const quotation = /^↪ 「([^「」\p{Cc}\p{Bidi_Control}\u2028\u2029]{1,80})」\n([^\r\n]+)$/u;

export function readReply(text) {
  const match = quotation.exec(text);
  if (!match || !match[1].trim() || !match[2].trim()) return null;
  return { quote: match[1], body: match[2] };
}

export function replyExcerpt(visibleText) {
  // Quote just the most recent response. Flatten delimiters and avoid splitting emoji.
  const text = readReply(visibleText)?.body ?? visibleText;
  const cleaned = text.replace(/[「」\p{Bidi_Control}]/gu, "")
    .replace(/[\s\p{Cc}]+/gu, " ").trim();
  const points = Array.from(cleaned);
  return points.length > 80 ? points.slice(0, 79).join("") + "…" : cleaned || "메시지";
}

export function quotedText(excerpt, body) {
  return excerpt ? `↪ 「${excerpt}」\n${body}` : body;
}

// Deleted captions and deleted photos are still tombstones even when the other
// part of the message remains visible. Ordinary text can say "삭제된 메시지".
export function canReplyTo(message) {
  return !!message && !message.contentDeletedAt && !message.photo?.deletedAt;
}

export function matchesReply(target, message) {
  return canReplyTo(message) && message.id === target.id &&
    message.chatRoomId === target.room && message.revision === target.revision;
}
