import { LosslessNumber } from "lossless-json";
import { integerJson } from "../integerJson";
import { positiveId } from "../id";
import { BASE_URL } from "../../../constants/api";
import { request } from "../api";
import { stripServerWhitespace } from "../wireText";
import { isPageRequest, matchesPage } from "../pagination";

export const CHAT_MESSAGE_LIMIT = 1000;
export const CHAT_ALBUM_LIMIT = 5;
export const CHAT_REFRESH_INTERVAL_MS = 10000;
export const CHAT_LOOKUP_LIMIT = 100;
export const CHAT_HISTORY_PAGE_SIZE = 100;
export const CHAT_RECENT_LIMIT = 500;
export const MAX_GROUP_PARTICIPANTS = 19;
const CHAT_REQUEST_ID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

export { parseIntegerJson as parseChatJson } from "../integerJson";

export function normalizeChatRequestId(value) {
  return typeof value === "string" && CHAT_REQUEST_ID.test(value) ? value.toLowerCase() : null;
}

function requestChat(path, token, options) {
  return request(path, token, { ...options, json: integerJson });
}

function roomId(value) {
  try {
    return positiveId(value);
  } catch {
    throw new Error("채팅방 정보를 확인해주세요.");
  }
}
export function compareChatIds(left, right) {
  if (left.length !== right.length) return left.length - right.length;
  return left === right ? 0 : left < right ? -1 : 1;
}

function readPosition(value) {
  return value == null || String(value) === "0" ? "0" : roomId(value);
}

function timestamp(value) {
  if (value == null) return null;
  if (typeof value !== "string" || !Number.isFinite(Date.parse(value)))
    throw new Error("채팅 시각 정보가 올바르지 않습니다.");
  return value;
}
function previewText(message) {
  if (!message) return null;
  if (message.contentDeletedAt) return message.photo?.url && !message.photo.deletedAt ? "사진" : "삭제된 메시지";
  if (message.kind !== "PHOTO") return message.content || null;
  // Old servers can send internal PHOTO placeholders as content.
  if (Array.isArray(message.additionalPhotos) && typeof message.content === "string" && message.content)
    return message.content;
  return message.photo?.deletedAt ? "삭제된 사진" : "사진";
}
function toConversation(raw) {
  if (
    !raw ||
    typeof raw.name !== "string" ||
    (raw.participants != null &&
      (!Array.isArray(raw.participants) ||
        raw.participants.some(
          value => typeof value !== "string" || !value.trim() || value.length > 254
        ))) ||
    (raw.members != null && !Array.isArray(raw.members))
  )
    throw new Error("채팅방 응답이 올바르지 않습니다.");
  return {
    id: roomId(raw.id),
    kind: raw.kind ?? null,
    albumSupported: raw.albumSupported === true,
    replyReferenceSupported: raw.replyReferenceSupported === true,
    ...(typeof raw.canInvite === "boolean" ? { canInvite: raw.canInvite } : {}),
    contextId: raw.contextId == null ? null : roomId(raw.contextId),
    name: raw.name || "채팅방",
    // Legacy identifiers may be email addresses. The UI only needs a count
    // when an older response doesn't include displayable member profiles.
    participantCount: raw.members?.length || raw.participants?.length || 0,
    createdAt: timestamp(raw.createdAt),
    avatar: null,
    lastMessage: previewText(raw.lastMessage),
    unread: Number.isSafeInteger(raw.unreadCount) ? raw.unreadCount > 0 : null,
    updatedAt: timestamp(raw.lastMessage?.createdAt),
    lastReadMessageId: readPosition(raw.lastReadMessageId),
    members: (raw.members ?? []).map(member => ({
      id: roomId(member?.id),
      nickname:
        member.available === false
          ? "탈퇴한 사용자"
          : typeof member.nickname === "string" && member.nickname.trim()
            ? member.nickname
            : "참가자 정보 미제공",
      avatarId: typeof member.avatarId === "string" ? member.avatarId : "default",
      available: typeof member.available === "boolean" ? member.available : null,
      lastReadMessageId: readPosition(member.lastReadMessageId),
    })),
  };
}
// An optional reference must never break history or point forward. Keep BIGINTs as strings.
function replyReference(value, id) {
  if (value == null) return null;
  try {
    const target = positiveId(value);
    return compareChatIds(target, id) < 0 ? target : null;
  } catch {
    return null;
  }
}

export function toMessage(raw, conversationId) {
  if (
    !raw ||
    roomId(raw.chatRoomId) !== conversationId ||
    (raw.revision != null && (!Number.isSafeInteger(raw.revision) || raw.revision < 0)) ||
    (raw.kind !== "PHOTO" && typeof raw.content !== "string")
  )
    throw new Error("메시지 응답이 올바르지 않습니다.");
  const id = roomId(raw.id);
  const contentDeletedAt = timestamp(raw.contentDeletedAt);
  let photo = null, additionalPhotos = null, caption = "";
  if (raw.kind === "PHOTO") {
    const deletedAt = timestamp(raw.photo?.deletedAt);
    const path = `/api/chat/rooms/${conversationId}/messages/${id}/photo`;
    if (!raw.photo || (!deletedAt && raw.photo.url !== path))
      throw new Error("채팅 사진 정보가 올바르지 않습니다.");
    photo = { ...raw.photo, deletedAt, url: deletedAt ? null : path };
    // Only the new server explicitly supports captions. Legacy PHOTO.content
    // may contain a client placeholder and is not displayed as a caption.
    if (raw.additionalPhotos != null) {
      const parts = raw.additionalPhotos;
      if (!Array.isArray(parts) || parts.length >= CHAT_ALBUM_LIMIT || (deletedAt && parts.length) ||
          parts.some((part, i) => part?.deletedAt || part?.url !== path + "/" + (i + 2)))
        throw new Error("사진 묶음 정보를 확인하지 못했어요.");
      if (parts.length) additionalPhotos = parts;
      if (!contentDeletedAt && typeof raw.content === "string") caption = raw.content;
    }
  }
  return {
    id,
    chatRoomId: conversationId,
    replyToMessageId: contentDeletedAt ? null : replyReference(raw.replyToMessageId, id),
    kind: raw.kind ?? "TEXT",
    system: raw.username === "system" || (raw.kind != null && !["TEXT", "PHOTO"].includes(raw.kind)),
    text: contentDeletedAt ? (photo && !photo.deletedAt ? "사진" : "삭제된 메시지")
      : photo ? caption || (photo.deletedAt ? "삭제된 사진" : "사진") : raw.content,
    additionalPhotos,
    caption,
    contentDeletedAt,
    textDeleteUntil: Number.isSafeInteger(raw.textDeleteUntil) ? raw.textDeleteUntil : null,
    photoDeleteUntil: Number.isSafeInteger(raw.photoDeleteUntil) ? raw.photoDeleteUntil : null,
    senderId: raw.senderId == null ? null : roomId(raw.senderId),
    senderNickname: raw.senderNickname || null,
    senderAvatarId: raw.senderAvatarId || "default",
    senderAvailable: typeof raw.senderAvailable === "boolean" ? raw.senderAvailable : null,
    photo,
    revision: raw.revision ?? 0,
    from: "unknown",
    createdAt: typeof raw.createdAt === "string" ? raw.createdAt : null,
    readAt: null,
    imageUrl: null,
  };
}
export function getChatApiConfigError() {
  return !BASE_URL || BASE_URL === "https://api.example.com"
    ? "채팅 서버에 연결할 수 없습니다."
    : null;
}
export async function fetchConversations({ accessToken, signal } = {}) {
  const response = await requestChat("/api/chat/rooms/my", accessToken, { signal });
  if (!Array.isArray(response)) throw new Error("채팅방 목록 응답이 올바르지 않습니다.");
  return response.map(toConversation);
}
export async function fetchConversationPage({ accessToken, signal, page = 0, size = 20 } = {}) {
  if (!isPageRequest(page, size)) throw new Error("대화 목록 페이지를 확인해주세요.");
  const value = await requestChat("/api/chat/rooms/my/page", accessToken, {
    query: { page, size },
    signal,
  });
  if (!matchesPage(value, page, size) || typeof value.hasNext !== "boolean")
    throw new Error("대화 목록을 확인하지 못했습니다.");
  return { ...value, content: value.content.map(toConversation) };
}

export async function openDirectChat(recipientId, token, signal) {
  const id = roomId(recipientId);
  const room = toConversation(
    await requestChat("/api/chat/rooms/direct", token, {
      method: "POST",
      body: { recipientId: new LosslessNumber(id) },
      signal,
    })
  );
  if (room.kind !== "DIRECT" || !room.members.some(member => String(member.id) === id))
    throw new Error("대화 상대를 확인하지 못했습니다.");
  return room;
}

async function openInquiry(route, kind, contextId, token, signal) {
  const id = roomId(contextId);
  const room = toConversation(
    await requestChat(`/api/chat/rooms/inquiries/${route}/${id}`, token, { method: "POST", signal })
  );
  if (room.kind !== kind || room.contextId !== id)
    throw new Error("문의 대상 게시글을 확인하지 못했습니다.");
  return room;
}

export const openErrandInquiry = (id, token, signal) =>
  openInquiry("errands", "ERRAND", id, token, signal);
export const openLostItemInquiry = (id, token, signal) =>
  openInquiry("lost-items", "LOST_ITEM", id, token, signal);
export async function getChatRoom(conversationId, accessToken, signal) {
  const id = roomId(conversationId);
  const response = await requestChat(`/api/chat/rooms/${id}`, accessToken, { signal });
  const room = toConversation(response);
  if (room.id !== id) throw new Error("다른 채팅방의 응답을 받았습니다.");
  // Use a server sample from this room only. The server always rechecks on DELETE.
  const clockOffset = Number.isSafeInteger(response.serverTimeMs) && response.serverTimeMs > 0
    ? response.serverTimeMs - Date.now() : 0;
  return { ...room, clockOffset };
}
export function leaveChatRoom(conversationId, token, signal) {
  return requestChat(`/api/chat/rooms/${roomId(conversationId)}/participants/me`, token, {
    method: "DELETE",
    signal,
  });
}

export async function fetchChatMessages({ conversationId, accessToken, signal }) {
  const id = roomId(conversationId);
  const response = await requestChat(`/api/chat/rooms/${id}/messages`, accessToken, { signal });
  if (!Array.isArray(response)) throw new Error("메시지 목록 응답이 올바르지 않습니다.");
  return response.map(message => toMessage(message, id));
}

// beforeId is exclusive. Validate the whole page before exposing a new cursor.
export async function fetchChatHistoryPage({ conversationId, beforeId, signal }) {
  const id = roomId(conversationId);
  const before = roomId(beforeId);
  const rows = await requestChat(`/api/chat/rooms/${id}/messages`, undefined, {
    query: { limit: CHAT_HISTORY_PAGE_SIZE, beforeId: before }, signal,
  });
  if (!Array.isArray(rows) || rows.length > CHAT_HISTORY_PAGE_SIZE)
    throw new Error("메시지 목록 응답이 올바르지 않습니다.");
  const messages = rows.map(row => toMessage(row, id));
  let previous = "0";
  for (const message of messages) {
    if (compareChatIds(message.id, previous) <= 0 || compareChatIds(message.id, before) >= 0)
      throw new Error("이전 메시지의 순서가 올바르지 않습니다.");
    previous = message.id;
  }
  return messages;
}
export async function createChatRoom({ name, participants }, accessToken, signal) {
  if (
    typeof name !== "string" ||
    !name.trim() ||
    name.length > 100 ||
    (participants !== undefined &&
      (!Array.isArray(participants) ||
        participants.some(
          value => typeof value !== "string" || !value.trim() || value.length > 254
        ) ||
        new Set(participants).size !== participants.length))
  )
    throw new Error("채팅방 이름과 참가자 정보를 확인해주세요.");
  return toConversation(
    await requestChat("/api/chat/rooms", accessToken, {
      method: "POST",
      signal,
      body: { name, ...(participants === undefined ? {} : { participants }) },
    })
  );
}
export async function addChatParticipant(conversationId, { username }, accessToken, signal) {
  const id = roomId(conversationId);
  if (typeof username !== "string" || !username.trim() || username.length > 254)
    throw new Error("참가자 정보를 확인해주세요.");
  const room = toConversation(
    await requestChat(`/api/chat/rooms/${id}/participants`, accessToken, {
      method: "POST",
      signal,
      body: { username },
    })
  );
  if (room.id !== id) throw new Error("다른 채팅방의 응답을 받았습니다.");
  return room;
}
function candidates(value) {
  if (
    !Array.isArray(value) ||
    value.some(item => typeof item?.nickname !== "string" || !item.nickname.trim())
  )
    throw new Error("회원 목록을 확인하지 못했습니다.");
  return value.map(item => ({
    id: positiveId(item.id),
    nickname: item.nickname,
    avatarId: item.avatarId,
  }));
}

export async function listPendingChatInvites(conversationId, token, signal) {
  return candidates(
    await requestChat(`/api/chat/rooms/${roomId(conversationId)}/invitations`, token, { signal })
  );
}

export async function searchChatCandidates(name, token, signal) {
  const query = name.trim();
  if (!query || query.length > 100) throw new Error("검색할 이름을 입력해주세요.");
  return candidates(
    await requestChat("/api/chat/rooms/candidates", token, { query: { name: query }, signal })
  );
}

export async function createChatRoomByIds({ name, participantIds }, token, signal) {
  if (!name?.trim() || name.length > 100 || !participantIds?.length || participantIds.length > MAX_GROUP_PARTICIPANTS)
    throw new Error("채팅방 이름과 참가자 정보를 확인해주세요.");
  const ids = participantIds.map(positiveId);
  if (new Set(ids).size !== ids.length) throw new Error("중복된 참여자가 있습니다.");
  const room = toConversation(
    await requestChat("/api/chat/rooms/by-members", token, {
      method: "POST",
      body: { name, participantIds: ids.map(id => new LosslessNumber(id)) },
      signal,
    })
  );
  if (room.kind != null && room.kind !== "GROUP")
    throw new Error("그룹 채팅방의 응답을 확인하지 못했습니다.");
  return room;
}

function invitationReceipt(value) {
  if (!["PENDING", "ACCEPTED", "DECLINED"].includes(value?.status))
    throw new Error("초대 결과를 확인하지 못했습니다.");
  return { id: positiveId(value.id), roomId: positiveId(value.roomId), status: value.status };
}

export async function inviteChatParticipant(room, recipient, token, signal) {
  const roomId = positiveId(room);
  const receipt = invitationReceipt(
    await requestChat(`/api/chat/rooms/${roomId}/invitations`, token, {
      method: "POST",
      body: { recipientId: new LosslessNumber(positiveId(recipient)) },
      signal,
    })
  );
  if (receipt.roomId !== roomId || receipt.status !== "PENDING")
    throw new Error("초대 결과를 확인하지 못했습니다.");
  return receipt;
}

export async function getChatInvitation(id, token, signal) {
  const value = await requestChat(`/api/chat/invitations/${positiveId(id)}`, token, { signal });
  if (typeof value?.roomName !== "string") throw new Error("초대 정보를 확인하지 못했습니다.");
  return { roomName: value.roomName, members: candidates(value.members) };
}

export async function decideChatInvitation(id, status, token, signal) {
  const invitationId = positiveId(id);
  if (!["ACCEPTED", "DECLINED"].includes(status)) throw new Error("초대 처리 상태를 확인해주세요.");
  const receipt = invitationReceipt(
    await requestChat(`/api/chat/invitations/${invitationId}/decision`, token, {
      method: "PUT",
      body: { status },
      signal,
    })
  );
  if (receipt.id !== invitationId || receipt.status !== status)
    throw new Error("초대 결과를 확인하지 못했습니다.");
  return receipt;
}
export async function syncChatMessages({ conversationId, afterId, signal }) {
  const id = roomId(conversationId);
  const cursor = afterId === "0" ? afterId : roomId(afterId);
  const response = await requestChat(`/api/chat/rooms/${id}/messages/sync`, undefined, {
    query: { afterId: cursor, size: 100 },
    signal,
  });
  if (!Array.isArray(response?.content) || typeof response.hasMore !== "boolean")
    throw new Error("메시지 동기화 응답이 올바르지 않습니다.");
  const messages = response.content.map(message => toMessage(message, id));
  let next = cursor;
  for (const message of messages) {
    if (compareChatIds(message.id, next) <= 0) throw new Error("메시지 순서가 올바르지 않습니다.");
    next = message.id;
  }
  if (String(response.nextCursor) !== next || (response.hasMore && next === cursor))
    throw new Error("메시지 동기화 위치가 올바르지 않습니다.");
  return { messages, nextCursor: next, hasMore: response.hasMore };
}

export async function markChatRead(conversationId, messageId, signal) {
  const id = roomId(conversationId);
  const lastReadMessageId = new LosslessNumber(roomId(messageId));
  await requestChat(`/api/chat/rooms/${id}/read`, undefined, {
    method: "PUT",
    body: { lastReadMessageId },
    signal,
  });
}

export async function lookupChatMessages(conversationId, messageIds, signal) {
  const id = roomId(conversationId);
  const ids = [...new Set(messageIds.map(roomId))];
  if (!ids.length || ids.length > CHAT_LOOKUP_LIMIT)
    throw new Error("조회할 메시지 ID를 확인해주세요.");
  const response = await requestChat(`/api/chat/rooms/${id}/messages/lookup`, undefined, {
    query: { ids: ids.join(",") },
    signal,
  });
  if (!Array.isArray(response) || response.length !== ids.length)
    throw new Error("메시지 조회 응답이 올바르지 않습니다.");
  return response.map((raw, index) => {
    const message = toMessage(raw, id);
    if (message.id !== ids[index]) throw new Error("다른 메시지의 응답을 받았습니다.");
    return message;
  });
}

export function normalizeChatText(content) {
  return stripServerWhitespace(
    typeof content === "string"
      ? content.replace(/\p{Cc}/gu, char => ("\n\t".includes(char) ? char : ""))
      : ""
  );
}

export async function createChatMessage({
  conversationId,
  content,
  replyToMessageId,
  requestId,
  accessToken,
  signal,
}) {
  const id = roomId(conversationId);
  const text = normalizeChatText(content);
  if (!text || text.length > CHAT_MESSAGE_LIMIT)
    throw new Error("메시지를 1~1000자로 입력해주세요.");
  const key = normalizeChatRequestId(requestId);
  if (!key) throw new Error("메시지 요청 ID를 확인해주세요.");
  const response = await requestChat(`/api/chat/rooms/${id}/messages`, accessToken, {
    method: "POST",
    body: { content: text, requestId: key, ...(replyToMessageId && { replyToMessageId: positiveId(replyToMessageId) }) },
    signal,
  });
  const message = toMessage(response, id);
  if (message.text !== text || response.requestId !== key)
    throw new Error("전송한 메시지의 응답을 확인하지 못했습니다.");
  return message;
}

export async function deleteChatText(conversationId, messageId, signal) {
  const id = roomId(conversationId);
  const target = roomId(messageId);
  const response = await requestChat(`/api/chat/rooms/${id}/messages/${target}/text`, undefined,
    { method: "DELETE", signal });
  const message = toMessage(response, id);
  if (message.id !== target || !message.contentDeletedAt || message.revision < 1)
    throw new Error("글 삭제 결과를 확인하지 못했어요. 대화를 다시 확인해 주세요.");
  return message;
}
