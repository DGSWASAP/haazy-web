import { request } from "../api";
import { appendPhoto, validateDraftImage } from "../photoFormData";
import { integerJson } from "../integerJson";
import { LOCATION_MARKER, normalizePhoto, pathId, requestKey } from "./errandShared";

function fields({ categoryId, title, content, price, location }) {
  if (!Number.isSafeInteger(categoryId) || categoryId < 0)
    throw new Error("유효한 카테고리를 선택해주세요.");
  if (typeof title !== "string" || !title.trim() || title.trim().length > 100)
    throw new Error("제목은 1~100자로 입력해주세요.");
  if (!Number.isInteger(price) || price < 0 || price > 2147483647)
    throw new Error("보상은 0 이상의 유효한 정수로 입력해주세요.");
  if (content !== undefined && typeof content !== "string")
    throw new Error("상세 내용은 글자로 입력해주세요.");
  if (
    location !== undefined &&
    (typeof location !== "string" || location.length > 255 || /[\r\n]/.test(location))
  )
    throw new Error("장소는 한 줄에 255자 이하로 입력해주세요.");
  // shortcut: 장소는 기존 본문에 구분자를 붙여 저장하며, 서버에 장소 필드가 추가되면 전환한다.
  const place = location?.trim();
  let bodyContent = content;
  if (place) bodyContent = `${LOCATION_MARKER}장소: ${place}\n\n${content ?? ""}`;
  else if (content?.startsWith(LOCATION_MARKER)) bodyContent = LOCATION_MARKER + content;
  if (bodyContent?.length > 10000)
    throw new Error("장소를 포함한 상세 내용은 10,000자 이하로 입력해주세요.");
  return {
    categoryId,
    title: title.trim(),
    price,
    content: bodyContent,
  };
}
export function createErrand(body, token) {
  return request("/api/errands", token, { method: "POST", body: fields(body), json: integerJson });
}
export function updateErrand(errandId, body, token) {
  return request(`/api/errands/${encodeURIComponent(errandId)}`, token, {
    method: "PATCH",
    body: fields(body),
    json: integerJson,
  });
}
export function deleteErrand(errandId, token) {
  return request(`/api/errands/${encodeURIComponent(errandId)}`, token, { method: "DELETE" });
}

// 심부름 사진: 모집 중인 글의 작성자만 첨부·삭제하고, 로그인한 사용자는 Bearer 헤더로 조회한다.
export const MAX_ERRAND_PHOTOS = 5;
const MAX_PHOTO_PIXELS = 20_000_000;

export function validateErrandPhoto(image) {
  const { type } = validateDraftImage(image);
  if (
    !Number.isSafeInteger(image.width) ||
    image.width <= 0 ||
    !Number.isSafeInteger(image.height) ||
    image.height <= 0
  )
    throw new Error("해상도를 확인할 수 있는 사진을 선택해주세요.");
  if (image.width * image.height > MAX_PHOTO_PIXELS)
    throw new Error("2,000만 화소 이하의 사진을 선택해주세요.");
  return type;
}

export async function uploadErrandPhoto(errandId, image, { requestId } = {}, token) {
  validateErrandPhoto(image);
  const id = pathId(errandId);
  const body = new FormData();
  body.append("requestId", requestKey(requestId));
  appendPhoto(body, image);
  const photo = normalizePhoto(
    await request(`/api/errands/${id}/photos`, token, {
      method: "POST",
      body,
      json: integerJson,
      timeoutMs: 60000,
    }),
    id
  );
  if (photo.requestId != null && photo.requestId !== requestId)
    throw new Error("사진 첨부 결과를 확인하지 못했습니다. 같은 사진으로 재시도해주세요.");
  return photo;
}
export function deleteErrandPhoto(errandId, photoId, token) {
  return request(`/api/errands/${pathId(errandId)}/photos/${pathId(photoId)}`, token, {
    method: "DELETE",
  });
}
