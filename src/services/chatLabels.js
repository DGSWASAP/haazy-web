import { memberLabel } from "./chatNames.js";
export { memberLabel, roomOptions } from "./chatNames.js";

// Name-only screens should not instantiate the conversation formatters.
const seoulFormat = (options) => new Intl.DateTimeFormat("ko-KR", { timeZone: "Asia/Seoul", ...options });
const shortDate = /* @__PURE__ */ seoulFormat({ month: "short", day: "numeric" });
const fullDate = /* @__PURE__ */ seoulFormat({ dateStyle: "full" });
const clock = /* @__PURE__ */ seoulFormat({ hour: "2-digit", minute: "2-digit" });

function chatTimestamp(value) {
  if (!value) return null;
  // Offset-free chat timestamps are Seoul wall time, even on a device abroad.
  const local = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/i.test(value);
  const millis = Date.parse(local ? value + "+09:00" : value);
  return Number.isFinite(millis) ? millis : null;
}

export function roomDate(value) {
  const stamp = chatTimestamp(value);
  return stamp === null ? "" : shortDate.format(stamp);
}

// Formatting is independent of the active search, but a day divider depends
// on the preceding visible row. Never keep a conversation alive for labels.
const labels = /* @__PURE__ */ new WeakMap();
function messageDate(message) {
  const saved = labels.get(message);
  if (saved && saved.createdAt === message.createdAt) return saved;
  const stamp = chatTimestamp(message.createdAt);
  const next = {
    createdAt: message.createdAt,
    day: stamp === null ? null : fullDate.format(stamp),
    time: stamp === null ? "" : clock.format(stamp),
  };
  labels.set(message, next);
  return next;
}

export function datedMessages(messages) {
  let previousDay = null;
  return messages.map((message) => {
    const { day, time } = messageDate(message);
    const divider = day === previousDay ? null : day;
    if (day) previousDay = day;
    return { message, divider, time };
  });
}

export function messageSender(message, members = []) {
  const id = message.senderId;
  const name = typeof message.senderNickname === "string" ? message.senderNickname.trim() : "";
  if (!id) return { id: null, label: name && message.senderAvailable !== false ? name : "발신자 정보 없음" };
  const member = members.find((item) => item.id === id);
  if (message.senderAvailable === false || member?.available === false)
    return { id: null, label: "탈퇴한 사용자" };

  const nickname = name || member?.nickname;
  if (!nickname) return { id: null, label: "발신자 정보 없음" };
  return {
    id,
    label: member?.nickname === nickname ? memberLabel(member, members) : nickname,
    avatarId: message.senderAvatarId && message.senderAvatarId !== "default"
      ? message.senderAvatarId
      : member?.avatarId || "default",
  };
}

const graphemes = typeof Intl.Segmenter === "function"
  ? /* @__PURE__ */ new Intl.Segmenter("ko", { granularity: "grapheme" })
  : null;

export function roomInitial(name) {
  const text = name.trim();
  if (!text) return "H";
  return graphemes ? graphemes.segment(text).containing(0).segment : String.fromCodePoint(text.codePointAt(0));
}
