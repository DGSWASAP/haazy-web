import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import { stripServerWhitespace } from "../wireText";
import { isPageRequest, matchesPage } from "../pagination";

export function notice(value, detail = false) {
  if (
    !stripServerWhitespace(value?.title) ||
    (detail && typeof value.content !== "string") ||
    [value.createdAt, value.updatedAt].some(
      date => typeof date !== "string" || !Number.isFinite(Date.parse(date))
    )
  )
    throw new Error("공지 정보를 확인하지 못했습니다.");
  return { ...value, id: positiveId(value.id) };
}

export async function listNotices({ page = 0, size = 20 } = {}, token, signal) {
  if (!isPageRequest(page, size)) throw new Error("공지 목록 페이지를 확인해주세요.");
  const value = await request("/api/notices", token, {
    query: { page, size },
    signal,
    json: integerJson,
  });
  if (!matchesPage(value, page, size) || typeof value.hasNext !== "boolean")
    throw new Error("공지 목록을 확인하지 못했습니다.");
  return { ...value, content: value.content.map(item => notice(item)) };
}
