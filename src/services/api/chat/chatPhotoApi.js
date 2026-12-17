import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import { appendPhoto, validateDraftImage } from "../photoFormData";
import { requestPhoto } from "../photoResponse";
import { CHAT_ALBUM_LIMIT, normalizeChatRequestId, toMessage } from "./chatApi";

// A legacy message can have a downloadable photo without usable dimensions.
export function hasChatPhotoSize({ width, height }) {
  return Number.isSafeInteger(width) && width > 0 &&
    Number.isSafeInteger(height) && height > 0 && width * height <= 20000000;
}

export function validateChatPhoto(image) {
  validateDraftImage(image);
  if (!hasChatPhotoSize(image))
    throw new Error("해상도를 확인할 수 있는 2천만 화소 이하의 사진을 선택해주세요.");
}

export async function sendChatPhoto({ conversationId, image, requestId, signal }) {
  const id = positiveId(conversationId);
  validateChatPhoto(image);
  const key = normalizeChatRequestId(requestId);
  if (!key) throw new Error("사진 요청 ID를 확인해주세요.");
  const body = new FormData();
  body.append("requestId", key);
  appendPhoto(body, image);
  const response = await request(`/api/chat/rooms/${id}/photos`, undefined, {
    method: "POST",
    body,
    signal,
    timeoutMs: 60000,
    json: integerJson,
  });
  const message = toMessage(response, id);
  if (message.kind !== "PHOTO" || message.photo.deletedAt || response.requestId !== key)
    throw new Error("사진 전송 결과를 확인하지 못했습니다. 같은 사진으로 다시 시도해주세요.");
  return message;
}

export async function sendChatAlbum({ conversationId, images, content, replyToMessageId, requestId, signal }) {
  const id = positiveId(conversationId);
  const key = normalizeChatRequestId(requestId);
  if (!key || !images.length || images.length > CHAT_ALBUM_LIMIT ||
      images.reduce((size, image) => size + image.file.size, 0) > 5 * 1024 * 1024)
    throw new Error("사진은 최대 5장, 합계 5 MiB까지 보낼 수 있어요.");
  const body = new FormData();
  body.append("requestId", key);
  if (content) body.append("content", content);
  if (replyToMessageId) body.append("replyToMessageId", positiveId(replyToMessageId));
  for (const image of images) {
    validateChatPhoto(image);
    appendPhoto(body, image, "images");
  }
  const response = await request(`/api/chat/rooms/${id}/albums`, undefined, {
    method: "POST", body, signal, timeoutMs: 60000, json: integerJson,
  });
  const message = toMessage(response, id);
  if (response.requestId !== key || !message.photo || message.photo.deletedAt ||
      message.contentDeletedAt || message.caption !== content ||
      1 + (message.additionalPhotos?.length ?? 0) !== images.length)
    throw new Error("묶음 전송 결과를 확인하지 못했어요. 같은 내용으로 다시 시도해 주세요.");
  return message;
}

export async function getChatPhoto(conversationId, messageId, signal, position = 1) {
  return requestPhoto(
    `/api/chat/rooms/${positiveId(conversationId)}/messages/${positiveId(messageId)}/photo` +
      (position === 1 ? "" : "/" + positiveId(position)),
    undefined,
    signal,
    "채팅 사진 응답을 확인하지 못했습니다."
  );
}

export async function deleteChatPhoto(conversationId, messageId, signal) {
  const id = positiveId(conversationId),
    photoId = positiveId(messageId);
  const response = await request(`/api/chat/rooms/${id}/messages/${photoId}/photo`, undefined, {
    method: "DELETE",
    signal,
    json: integerJson,
  });
  const message = toMessage(response, id);
  if (message.id !== photoId || message.kind !== "PHOTO" || !message.photo.deletedAt)
    throw new Error("사진 삭제 결과를 확인하지 못했습니다. 최신 대화를 다시 조회해주세요.");
  return message;
}
