import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import { appendPhoto } from "../photoFormData";
import { requestPhoto } from "../photoResponse";

function itemId(value) {
  if (
    (typeof value === "number" && !Number.isSafeInteger(value)) ||
    !/^[1-9]\d*$/.test(String(value))
  )
    throw new Error("게시글 정보를 확인해주세요.");
  return String(value);
}
function calendarDate(value) {
  const date =
    typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
      ? new Date(`${value}T00:00:00Z`)
      : null;
  if (!date || !Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== value)
    throw new Error("날짜를 YYYY-MM-DD 형식의 실제 날짜로 입력해주세요.");
  return value;
}
function localTime(value) {
  if (value === "") return undefined;
  if (
    typeof value !== "string" ||
    !/^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,9})?)?$/.test(value)
  )
    throw new Error("시간을 00:00~23:59 범위로 입력해주세요.");
  return value.length === 5 ? `${value}:00` : value;
}
function text(value, label, maxLength) {
  if (typeof value !== "string" || !value.trim() || value.trim().length > maxLength)
    throw new Error(`${label}을(를) 올바르게 입력해주세요.`);
  return value.trim();
}
function fields(payload) {
  const { type, categoryId, occurredDate, occurredTime = "", characteristics = "" } = payload;
  if (!["LOST", "FOUND"].includes(type)) throw new Error("분실·습득 유형을 선택해주세요.");
  if (!Number.isSafeInteger(categoryId) || categoryId < 0) throw new Error("분류를 선택해주세요.");
  if (typeof characteristics !== "string" || characteristics.trim().length > 1000)
    throw new Error("특징은 1,000자 이하로 입력해주세요.");
  const time = localTime(typeof occurredTime === "string" ? occurredTime.trim() : occurredTime);
  return {
    type,
    categoryId,
    title: text(payload.title, "제목", 100),
    content: text(payload.content, "설명", Infinity),
    location: text(payload.location, "장소", 255),
    occurredDate: calendarDate(occurredDate),
    ...(time === undefined ? {} : { occurredTime: time }),
    characteristics: characteristics.trim(),
  };
}
function normalizeItem(raw, expectedId) {
  if (
    !raw ||
    !["LOST", "FOUND"].includes(raw.type) ||
    typeof raw.title !== "string" ||
    !Number.isSafeInteger(raw.categoryId) ||
    raw.categoryId < 0
  )
    throw new Error("분실물 정보가 올바르지 않습니다.");
  const id = itemId(raw.id);
  if (expectedId !== undefined && id !== expectedId)
    throw new Error("다른 게시글의 응답을 받았습니다.");
  for (const name of ["content", "location", "characteristics", "status", "occurredTime"])
    if (raw[name] != null && typeof raw[name] !== "string")
      throw new Error("분실물 정보가 올바르지 않습니다.");
  if (!Array.isArray(raw.photos ?? [])) throw new Error("사진 정보가 올바르지 않습니다.");
  return {
    id,
    type: raw.type,
    authorId: raw.authorId == null ? null : positiveId(raw.authorId),
    authorNickname: raw.authorNickname,
    authorAvatarId: raw.authorAvatarId,
    categoryId: raw.categoryId,
    title: raw.title,
    content: raw.content ?? null,
    location: raw.location ?? null,
    occurredDate: raw.occurredDate == null ? null : calendarDate(raw.occurredDate),
    occurredTime: raw.occurredTime ?? null,
    characteristics: raw.characteristics ?? null,
    status: raw.status ?? null,
    createdAt: raw.createdAt ?? null,
    updatedAt: raw.updatedAt ?? null,
    completedAt: raw.completedAt ?? null,
    statusLabel: raw.statusLabel ?? null,
    photos: (raw.photos ?? []).map(photo => normalizePhoto(photo, id)),
  };
}
export async function listLostItems(token, signal) {
  const items = new Map();
  const size = 100;
  for (let page = 0; ; page += 1) {
    if (signal?.aborted) throw new Error("분실물 목록 조회가 취소되었습니다.");
    const batch = await request("/lost/items", token, { query: { page, size }, signal, json: integerJson });
    if (!Array.isArray(batch)) throw new Error("분실물 목록 응답이 올바르지 않습니다.");
    const before = items.size;
    for (const raw of batch) {
      const item = normalizeItem(raw);
      items.set(item.id, item);
    }
    if (batch.length < size) return [...items.values()];
    if (items.size === before)
      throw new Error("분실물 목록이 반복돼요. 잠시 후 다시 시도해주세요.");
  }
}
export async function getLostItem(id, token, signal) {
  const key = itemId(id);
  return normalizeItem(await request(`/lost/items/${key}`, token, { signal, json: integerJson }), key);
}
export async function getLostCategories(token, signal) {
  const categories = await request("/lost/items/categories", token, { signal });
  if (!Array.isArray(categories)) throw new Error("분류 목록 응답이 올바르지 않습니다.");
  return categories.map(category => {
    if (
      !Number.isSafeInteger(category?.id) ||
      category.id < 0 ||
      typeof category.name !== "string" ||
      !category.name.trim()
    )
      throw new Error("분류 정보가 올바르지 않습니다.");
    return { id: category.id, name: category.name };
  });
}
export async function createLostItem(payload, token) {
  const response = await request("/lost/items", token, {
    method: "POST",
    body: fields(payload),
    json: integerJson,
  });
  try {
    return normalizeItem(response);
  } catch (error) {
    error.code = "INVALID_CREATE_RESPONSE";
    throw error;
  }
}
export async function updateLostItem(id, payload, token) {
  const key = itemId(id);
  return normalizeItem(
    await request(`/lost/items/${key}`, token, { method: "PATCH", body: fields(payload), json: integerJson }),
    key
  );
}
export function deleteLostItem(id, token) {
  return request(`/lost/items/${itemId(id)}`, token, { method: "DELETE" });
}

function normalizePhoto(photo, parentId) {
  const id = itemId(photo?.id);
  if (photo.url !== `/lost/items/${parentId}/photos/${id}`)
    throw new Error("사진 주소가 올바르지 않습니다.");
  return { ...photo, id };
}

export async function completeLostItem(id, token, signal) {
  const key = itemId(id);
  const item = normalizeItem(
    await request(`/lost/items/${key}/complete`, token, { method: "PATCH", signal, json: integerJson }),
    key
  );
  if (item.status !== "COMPLETED")
    throw new Error("완료 결과를 확인하지 못했습니다. 다시 조회해주세요.");
  return item;
}

export async function uploadLostPhoto(id, asset, requestId, token, signal) {
  const key = itemId(id);
  const type = asset?.file?.type || asset?.mimeType;
  const size = asset?.file?.size ?? asset?.fileSize;
  if (!/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(requestId || ""))
    throw new Error("사진 요청 ID를 확인해주세요.");
  if (
    !asset?.uri ||
    !["image/jpeg", "image/png"].includes(type) ||
    !Number.isSafeInteger(size) ||
    size <= 0 ||
    size > 5 * 1024 * 1024 ||
    !Number.isSafeInteger(asset.width) ||
    asset.width <= 0 ||
    !Number.isSafeInteger(asset.height) ||
    asset.height <= 0 ||
    asset.width * asset.height > 20000000 ||
    !asset.file
  )
    throw new Error(
      "JPEG·PNG 사진을 선택해주세요. 최대 5MiB·2천만 화소이며 크기를 확인할 수 있어야 합니다."
    );
  const body = new FormData();
  body.append("requestId", requestId);
  appendPhoto(body, asset);
  const photo = normalizePhoto(
    await request(`/lost/items/${key}/photos`, token, {
      method: "POST",
      body,
      signal,
      json: integerJson,
      timeoutMs: 60000,
    }),
    key
  );
  if (photo.requestId !== requestId)
    throw new Error("사진 첨부 결과를 확인하지 못했습니다. 같은 사진으로 재시도해주세요.");
  return photo;
}

export function getLostPhoto(id, photoId, token, signal) {
  return requestPhoto(`/lost/items/${itemId(id)}/photos/${itemId(photoId)}`, token, signal);
}

export function deleteLostPhoto(id, photoId, token, signal) {
  return request(`/lost/items/${itemId(id)}/photos/${itemId(photoId)}`, token, {
    method: "DELETE",
    signal,
  });
}
