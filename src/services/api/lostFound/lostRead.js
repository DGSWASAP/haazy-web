import { request } from "../api";
import { optionalId, positiveId } from "../id";
import { requestPhoto } from "../photoResponse";
import { integerJson } from "../integerJson";

export function itemId(value) {
  if (
    (typeof value === "number" && !Number.isSafeInteger(value)) ||
    !/^[1-9]\d*$/.test(String(value))
  )
    throw new Error("게시글 정보를 확인해주세요.");
  return String(value);
}
export function calendarDate(value) {
  const date =
    typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
      ? new Date(`${value}T00:00:00Z`)
      : null;
  if (!date || !Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== value)
    throw new Error("날짜를 YYYY-MM-DD 형식의 실제 날짜로 입력해주세요.");
  return value;
}

export function normalizeItem(raw, expectedId) {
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
    authorWithdrawn: raw.authorWithdrawn === true,
    authorNickname: raw.authorWithdrawn === true ? "탈퇴한 회원" : raw.authorNickname,
    authorAvatarId: raw.authorWithdrawn === true ? null : raw.authorAvatarId,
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

export async function readLostPage(page, token, signal) {
  const size = 100;
  if (signal?.aborted) throw new Error("분실물 목록 조회가 취소되었습니다.");
  const batch = await request("/lost/items", token, { query: { page, size }, signal, json: integerJson });
  if (!Array.isArray(batch)) throw new Error("분실물 목록 응답이 올바르지 않습니다.");
  const items = new Map();
  for (const raw of batch) {
    const item = normalizeItem(raw);
    items.set(item.id, item);
  }
  return { content: [...items.values()], more: batch.length >= size };
}

export async function listLostItems(token, signal, firstPage, preview) {
  const items = new Map();
  for (let page = 0; ; page += 1) {
    const batch = page === 0 && firstPage ? firstPage : await readLostPage(page, token, signal);
    const before = items.size;
    for (const item of batch.content) items.set(item.id, item);
    if (!batch.more) return [...items.values()];
    if (items.size === before)
      throw new Error("분실물 목록이 반복돼요. 잠시 후 다시 시도해주세요.");
    if (preview && firstPage && !signal?.aborted && items.size >= preview.required) {
      preview.show({ source: firstPage, items: [...items.values()], signal });
      preview = null;
    }
  }
}

export function normalizePhoto(photo, parentId) {
  const id = itemId(photo?.id);
  if (photo.url !== `/lost/items/${parentId}/photos/${id}`)
    throw new Error("사진 주소가 올바르지 않습니다.");
  return { ...photo, id };
}

export function getLostPhoto(id, photoId, token, signal) {
  return requestPhoto(`/lost/items/${itemId(id)}/photos/${itemId(photoId)}`, token, signal);
}

export async function getLostItem(id, token, signal) {
  const key = itemId(id);
  const item = await request(`/lost/items/${key}`, token, { signal, json: integerJson });
  return normalizeItem({ ...item, authorId: optionalId(item?.authorId) }, key);
}
