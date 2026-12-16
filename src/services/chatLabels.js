const seoulFormat = (options) => new Intl.DateTimeFormat("ko-KR", { timeZone: "Asia/Seoul", ...options });
const shortDate = seoulFormat({ month: "short", day: "numeric" });
const fullDate = seoulFormat({ dateStyle: "full" });
const clock = seoulFormat({ hour: "2-digit", minute: "2-digit" });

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
const labels = new WeakMap();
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

// Show a distinguishing number only when the visible names would otherwise match.
// Old participant arrays may contain email addresses. Never render their values.
export function memberLabel(member, peers) {
  const duplicate = peers.some((peer) => peer.id !== member.id && peer.nickname === member.nickname);
  return duplicate ? `${member.nickname} · 회원 번호 ${member.id}` : member.nickname;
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
  ? new Intl.Segmenter("ko", { granularity: "grapheme" })
  : null;

export function roomInitial(name) {
  const text = name.trim();
  if (!text) return "H";
  return graphemes ? graphemes.segment(text).containing(0).segment : String.fromCodePoint(text.codePointAt(0));
}

export function roomOptions(rooms) {
  const counts = new Map();
  for (const room of rooms) counts.set(room.name, (counts.get(room.name) || 0) + 1);
  return rooms.map((room) => {
    if (counts.get(room.name) === 1) return [room.id, room.name];
    const type = { DIRECT: "1:1", GROUP: "그룹", LOST_ITEM: "분실물", ERRAND: "심부름" }[room.kind];
    const count = room.participantCount ? room.participantCount + "명" : "";
    const label = [`방 번호 ${room.id}`, type, count, room.name].filter(Boolean).join(" · ");
    return [room.id, label];
  });
}
