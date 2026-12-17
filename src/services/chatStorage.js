// The shared marker is a random login generation, never a credential. A fresh
// tab without the existing tab session cannot adopt the current generation.
const scope = import.meta.env?.MODE === "connected" ? "connected" : "web";
const prefix = `haazy.${scope}.chat.v1:`;
export const ownerKey = prefix + "active";
const tabKey = prefix + "tab";
const ttl = 7 * 86400000;
let verified;
let failed = false;
const notify = () => window.dispatchEvent(new Event("chat-storage"));

export function storageFailed() { return failed; }

function failure() {
  if (failed) return;
  failed = true;
  verified = undefined;
  notify();
}

export function beginChatSession() {
  if (typeof window === "undefined") return;
  verified = undefined;
  failed = false;
  try {
    const old = localStorage.getItem(ownerKey);
    if (old) {
      localStorage.removeItem(ownerKey);
      localStorage.removeItem(prefix + old);
    }
    const id = crypto.randomUUID();
    localStorage.setItem(ownerKey, id);
    sessionStorage.setItem(tabKey, id);
    sessionStorage.removeItem(tabKey + ".check");
  } catch {
    failure();
  }
}

export function endChatSession() {
  if (typeof window === "undefined") return;
  const known = verified?.id;
  verified = undefined;
  try {
    const id = sessionStorage.getItem(tabKey) || known;
    if (id && id === localStorage.getItem(ownerKey)) {
      localStorage.removeItem(ownerKey);
      localStorage.removeItem(prefix + id);
    }
    sessionStorage.removeItem(tabKey);
    sessionStorage.removeItem(tabKey + ".check");
  } catch {
    failure();
  }
}

export function superseded() {
  try {
    const id = sessionStorage.getItem(tabKey);
    return !!id && id !== localStorage.getItem(ownerKey);
  } catch {
    return false;
  }
}

// Bind the separate tab marker to the exact existing session, including
// replacement of the session record during navigation. The salted check
// stays in this tab only. The chat store never receives the token or check.
export async function bindChatSession(session, current) {
  if (!session || failed) return;
  try {
    if (!sessionStorage.getItem(tabKey) && !localStorage.getItem(ownerKey)) beginChatSession();
    const id = sessionStorage.getItem(tabKey);
    if (!id || superseded() || !navigator.locks) return failure();
    const bytes = new TextEncoder().encode(JSON.stringify([id, session.accessToken, session.expiresAt]));
    const check = String(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)));
    if (!current() || id !== sessionStorage.getItem(tabKey) || superseded()) return;
    const previous = sessionStorage.getItem(tabKey + ".check");
    if (previous && previous !== check) {
      endChatSession();
      return failure();
    }
    if (!previous) {
      localStorage.removeItem(prefix + id);
      sessionStorage.setItem(tabKey + ".check", check);
    }
    return id;
  } catch {
    failure();
  }
}

const validId = value => typeof value === "string" && /^[1-9]\d{0,18}$/.test(value);
function validMessage(row) {
  return validId(row?.id) && typeof row.text === "string" && row.text.length <= 1000 &&
    typeof row.sender === "string" && row.sender.length <= 60 &&
    typeof row.photo === "boolean" && typeof row.deleted === "boolean" &&
    Number.isSafeInteger(row.revision);
}

function read(id, prune = false) {
  const data = JSON.parse(localStorage.getItem(prefix + id) || "null");
  if (!data) return;
  if (data.id !== id || !Array.isArray(data.rooms) || data.rooms.length > 20 || !validId(data.member) || typeof data.epoch !== "string")
    throw Error("잘못된 저장 형식");
  const now = Date.now();
  let expired = false;
  const fresh = time => Number.isSafeInteger(time) && time <= now && now - time < ttl;
  data.rooms = data.rooms.filter(room => {
    if (!validId(room?.id) || typeof room.name !== "string" || room.name.length > 100 ||
        (room.messages && (!Array.isArray(room.messages) || room.messages.length > 50 ||
          !room.messages.every(validMessage)))) throw Error("잘못된 대화 형식");
    if (!fresh(room.updated)) {
      expired = true;
      return false;
    }
    if (room.messages && !fresh(room.saved)) {
      expired = true;
      delete room.saved;
      delete room.messages;
    }
    return true;
  });
  if (expired) {
    if (prune) put(data);
    else locked(id, () => {});
  }
  return data;
}

function active(id) {
  return !failed && id && id === sessionStorage.getItem(tabKey) && !superseded();
}

function locked(id, action) {
  if (!id || failed) return;
  return Promise.resolve().then(() => navigator.locks.request(ownerKey, () => {
    if (active(id)) return action(read(id, true));
  })).catch(() => {
    try { localStorage.removeItem(prefix + id); } catch { /* storage blocked */ }
    failure();
  });
}

function put(data) {
  const key = prefix + data.id;
  // Bound serialized size as well as room and row counts.
  let budget = 700000;
  const limit = data.rooms.findIndex(room => (budget -= JSON.stringify(room).length) < 0);
  if (limit >= 0) data.rooms.length = limit;
  if (!active(data.id)) return;
  localStorage.setItem(key, JSON.stringify(data));
  if (!active(data.id)) localStorage.removeItem(key);
  notify();
}

export function confirmMember(id, member, current) {
  return locked(id, data => {
    if (!current()) return;
    if (data && data.member !== member) {
      endChatSession();
      return failure();
    }
    data ??= { id, member, epoch: crypto.randomUUID(), rooms: [] };
    put(data);
    verified = { id, member, epoch: data.epoch };
  });
}

export function clearChats(id = verified?.id) {
  try {
    id ??= sessionStorage.getItem(tabKey);
    if (!id) return false;
    if (id !== sessionStorage.getItem(tabKey) || superseded()) return false;
    localStorage.removeItem(prefix + id);
    // Also run behind an already executing writer in another document.
    // Later reads captured before this clear cannot recreate a missing epoch.
    if (navigator.locks) {
      navigator.locks.request(ownerKey, () => {
        if (active(id)) localStorage.removeItem(prefix + id);
      }).catch(failure);
    }
    verified = undefined;
    notify();
    return true;
  } catch {
    failure();
    return false;
  }
}

export function offlineRooms(id) {
  try {
    if (!active(id)) return [];
    const data = read(id);
    if (!data || (verified && verified.member !== data.member)) return [];
    return data.rooms;
  } catch {
    failure();
    return [];
  }
}

const stamp = () => performance.timeOrigin + performance.now();
export function chatRead() {
  return verified && { ...verified, started: stamp() };
}

function text(value, limit) {
  if (typeof value !== "string") return "";
  return value.replace(/(?:https?:\/\/|data:|blob:)\S+/gi, "[링크]").slice(0, limit);
}

function recent(rows, previous, patch) {
  const known = new Map(previous?.map(row => [row.id, row]));
  const byId = new Map(patch ? known : []);
  for (const row of rows) {
    const old = byId.get(row.id) || known.get(row.id);
    const deleted = !!(row.contentDeletedAt || row.photo?.deletedAt);
    const photo = row.kind === "PHOTO" && !!row.photo && !row.photo.deletedAt;
    const next = {
      id: row.id, revision: row.revision, deleted, photo,
      sender: text(row.senderNickname, 60),
      text: deleted || photo || row.kind !== "TEXT" ? "" : text(row.text, 1000),
    };
    byId.set(row.id, old && (old.revision > next.revision ||
      (old.revision === next.revision && old.deleted && !deleted)) ? old : next);
  }
  return [...byId.values()].sort((a, b) =>
    a.id.length - b.id.length || a.id.localeCompare(b.id)).slice(-50);
}

// Capture the generation and start time BEFORE the request. Recheck both
// inside the cross-tab lock. A clear or logout invalidates queued work.
export function saveChats(ticket, rooms, messages, confirmed = false) {
  if (!ticket) return;
  return locked(ticket.id, data => {
    if (data?.epoch !== ticket.epoch || data.member !== ticket.member) return;
    const now = Date.now();
    const entries = new Map(data.rooms.map(room => [room.id, room]));
    for (const { id, name } of rooms) {
      const room = entries.get(id) || { id, name: "채팅방 " + id };
      if (name && !(room.named > ticket.started)) {
        room.name = text(name, 100);
        room.named = ticket.started;
      }
      if (messages && !(room.fetched > ticket.started)) {
        room.messages = recent(messages, room.messages, confirmed);
        room.saved = confirmed && room.saved ? room.saved : now;
        room.fetched = confirmed ? stamp() : ticket.started;
      }
      room.updated = now;
      entries.set(id, room);
    }
    data.rooms = [...entries.values()].sort((a, b) =>
      (b.saved || 0) - (a.saved || 0) || b.updated - a.updated).slice(0, 20);
    put(data);
  });
}
