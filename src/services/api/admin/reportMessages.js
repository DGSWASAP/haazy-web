import { request } from "../api";
import { integerJson } from "../integerJson";
import { positiveId } from "../id";
import { isPageRequest, matchesPage } from "../pagination";
import { requestPhoto } from "../photoResponse";

const size = 20;
function invalid() {
  throw Error("신고 대화 기록을 확인할 수 없습니다.");
}

function sender(value) {
  if (value == null) return null;
  if (typeof value.nickname !== "string" || !value.nickname.trim() ||
      (value.avatarId != null && typeof value.avatarId !== "string")) invalid();
  return { id: positiveId(value.id), nickname: value.nickname.trim(), avatarId: value.avatarId };
}

// The server resolves the conversation from this report. Never send a room id.
const path = (id) => `/api/admin/reports/${positiveId(id)}/messages`;

export async function listReportMessages(reportId, page, signal) {
  if (!isPageRequest(page, size)) invalid();
  const result = await request(path(reportId), undefined, {
    query: { page, size }, signal, json: integerJson,
  });
  if (!matchesPage(result, page, size) || typeof result.hasNext !== "boolean" ||
      result.content.length > size) invalid();
  const ids = new Set();
  const content = result.content.map((row) => {
    const id = positiveId(row?.id);
    if (ids.has(id) || !["TEXT", "PHOTO"].includes(row.kind) ||
        (row.kind === "TEXT" && typeof row.content !== "string") ||
        typeof row.createdAt !== "string" || typeof row.photoAvailable !== "boolean") invalid();
    ids.add(id);
    return {
      id, kind: row.kind, sender: sender(row.sender), createdAt: row.createdAt,
      content: row.kind === "TEXT" ? row.content : "", photoAvailable: row.photoAvailable,
    };
  });
  return { content, page, hasNext: result.hasNext };
}

export function getReportChatPhoto(reportId, messageId, signal) {
  return requestPhoto(`${path(reportId)}/${positiveId(messageId)}/photo`, undefined, signal);
}
