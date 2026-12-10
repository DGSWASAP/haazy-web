import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import { appendPhoto } from "../photoFormData";
import { photoResponseType } from "../photoResponse";
import { validateDraftImage } from "../ai/postDraftApi";
import { normalizeChatRequestId, toMessage } from "./chatApi";

export function validateChatPhoto(image) {
  validateDraftImage(image);
  if (
    !Number.isSafeInteger(image.width) ||
    image.width <= 0 ||
    !Number.isSafeInteger(image.height) ||
    image.height <= 0 ||
    image.width * image.height > 20000000
  )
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

export async function getChatPhoto(conversationId, messageId, signal) {
  const photo = await request(
    `/api/chat/rooms/${positiveId(conversationId)}/messages/${positiveId(messageId)}/photo`,
    undefined,
    { responseType: photoResponseType, signal }
  );
  if (
    photo?.type !== "image/jpeg" ||
    !Number.isSafeInteger(photo.size) ||
    photo.size <= 0 ||
    photo.size > 5 * 1024 * 1024
  ) {
    photo?.close?.();
    throw new Error("채팅 사진 응답을 확인하지 못했습니다.");
  }
  return photo;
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
