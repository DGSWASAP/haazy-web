import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import { isPageRequest, matchesPage } from "../pagination";

function invalid() {
  throw new Error("게시글 조치 내역을 확인하지 못했습니다.");
}

const nonEmpty = (value) => typeof value === "string" && value.trim().length > 0;
const instant = (value) => typeof value === "string" && Number.isFinite(Date.parse(value));

function notice(record) {
  if (!nonEmpty(record?.rule) || !nonEmpty(record.reason) || !instant(record.createdAt)) invalid();
  const { id, postId, rule, reason, createdAt, restoredAt, restoreReason } = record;
  if (restoredAt == null ? restoreReason != null : !instant(restoredAt) || !nonEmpty(restoreReason))
    invalid();
  return {
    id: positiveId(id), postId: positiveId(postId),
    rule, reason, createdAt, restoredAt, restoreReason,
  };
}

export async function listMyModeration({ page = 0, size = 20 } = {}, token, signal) {
  if (!isPageRequest(page, size)) invalid();
  const result = await request("/api/users/me/community-moderation", token, {
    query: { page, size }, signal, json: integerJson,
  });
  if (!matchesPage(result, page, size) || typeof result.hasNext !== "boolean" ||
      result.content.length > size) invalid();
  const content = result.content.map(notice);
  if (new Set(content.map((item) => item.id)).size !== content.length) invalid();
  return { ...result, content };
}
