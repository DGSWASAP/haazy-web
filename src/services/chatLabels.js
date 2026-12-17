import { memberLabel } from "./chatNames.js";
export { memberLabel, roomOptions } from "./chatNames.js";

// Name-only screens should not instantiate the conversation formatters.
const seoulFormat = (options) => new Intl.DateTimeFormat("ko-KR", { timeZone: "Asia/Seoul", ...options });
const shortDate = /* @__PURE__ */ seoulFormat({ month: "short", day: "numeric" });
const fullDate = /* @__PURE__ */ seoulFormat({ dateStyle: "full" });
const clock = /* @__PURE__ */ seoulFormat({ hour: "2-digit", minute: "2-digit" });

// The server stores microseconds. Keep the sub-millisecond remainder so
// 3:00.000001 never rounds down to a three-minute interval.
function chatTimestamp(value) {
  if (typeof value !== "string") return null;
  const match = /^(\d{4}-\d{2}-\d{2})[T ]([01]\d|2[0-3]):([0-5]\d)(?::([0-5]\d)(?:\.(\d{1,9}))?)?(Z|[+-]\d{2}:\d{2})?$/i.exec(value);
  if (!match) return null;
  const [, date, hours, minutes, seconds = "00", digits = "", offset = "+09:00"] = match;
  const fraction = digits.padEnd(9, "0");
  const day = new Date(date);
  if (!Number.isFinite(day.valueOf()) || !day.toISOString().startsWith(date)) return null;
  const stamp = Date.parse(date + "T" + hours + ":" + minutes + ":" + seconds + "." + fraction.slice(0, 3) + offset);
  return Number.isFinite(stamp) ? { stamp, remainder: Number(fraction.slice(3)) } : null;
}

export function roomDate(value) {
  const instant = chatTimestamp(value);
  return instant ? shortDate.format(instant.stamp) : "";
}

// Formatting is independent of the active search, but a day divider depends
// on the preceding visible row. Never keep a conversation alive for labels.
const labels = /* @__PURE__ */ new WeakMap();
function messageDate(message) {
  const saved = labels.get(message);
  if (saved && saved.createdAt === message.createdAt) return saved;
  const instant = chatTimestamp(message.createdAt);
  const next = {
    createdAt: message.createdAt,
    instant,
    day: instant ? fullDate.format(instant.stamp) : null,
    time: instant ? clock.format(instant.stamp) : "",
  };
  labels.set(message, next);
  return next;
}

function continues(previous, message, date) {
  if (!previous || !message.senderId || message.senderId !== previous.senderId ||
      !message.chatRoomId || message.chatRoomId !== previous.chatRoomId ||
      message.system || previous.system || !date.instant) return false;
  const before = messageDate(previous);
  if (before.day !== date.day) return false;
  const elapsed = date.instant.stamp - before.instant.stamp;
  const fraction = date.instant.remainder - before.instant.remainder;
  return (elapsed > 0 || (elapsed === 0 && fraction >= 0)) &&
    (elapsed < 180000 || (elapsed === 180000 && fraction <= 0));
}

export function datedMessages(messages, include) {
  let previousDay = null;
  let previous = null;
  const rows = [];
  for (const message of messages) {
    if (include && !include(message)) {
      // Never join across an intervening sender hidden by search.
      previous = null;
      continue;
    }
    const date = messageDate(message);
    const divider = date.day === previousDay ? null : date.day;
    if (date.day) previousDay = date.day;
    rows.push({ message, divider, time: date.time, continued: continues(previous, message, date) });
    previous = message;
  }
  return rows;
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
