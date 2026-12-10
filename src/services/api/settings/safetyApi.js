import { LosslessNumber } from "lossless-json";
import { request } from "../api";
import { integerJson } from "../integerJson";
import { positiveId as safetyId } from "../id";
import { isPageRequest, matchesPage } from "../pagination";
export { positiveId as safetyId } from "../id";

export const REPORT_LABELS = { PENDING: "대기", RESOLVED: "해결", DISMISSED: "기각" };
export const REPORT_TARGETS = {
  USER: "사용자",
  COMMUNITY_POST: "게시글",
  COMMUNITY_COMMENT: "댓글",
  ERRAND: "심부름",
  LOST_ITEM: "분실물",
  CHAT_MESSAGE: "채팅 메시지",
};
const member = "/api/users/me";
const UUID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

function report(value) {
  if (
    !Object.hasOwn(REPORT_TARGETS, value?.targetType) ||
    !Object.hasOwn(REPORT_LABELS, value?.status) ||
    typeof value.reason !== "string"
  )
    throw new Error("신고 정보를 확인하지 못했습니다.");
  return {
    ...value,
    id: safetyId(value.id),
    targetId: safetyId(value.targetId),
    containerId: value.containerId == null ? null : safetyId(value.containerId),
  };
}

function blocked(value) {
  if (typeof value?.nickname !== "string") throw new Error("차단 정보를 확인하지 못했습니다.");
  return { ...value, userId: safetyId(value.userId) };
}

async function list(kind, normalize, { page = 0, size = 20 } = {}, token, signal) {
  if (!isPageRequest(page, size)) throw new Error("조회할 페이지를 확인해주세요.");
  const value = await request(`${member}/${kind}`, token, {
    query: { page, size },
    signal,
    json: integerJson,
  });
  if (!matchesPage(value, page, size) || typeof value.hasNext !== "boolean")
    throw new Error("목록 정보를 확인하지 못했습니다.");
  return { ...value, content: value.content.map(normalize) };
}

export const listMyReports = (options, token, signal) =>
  list("reports", report, options, token, signal);
export const listBlockedUsers = (options, token, signal) =>
  list("blocks", blocked, options, token, signal);

export async function getMyReport(id, token, signal) {
  const key = safetyId(id);
  const value = report(
    await request(`${member}/reports/${key}`, token, { signal, json: integerJson })
  );
  if (value.id !== key) throw new Error("다른 신고의 응답을 받았습니다.");
  return value;
}

export async function createReport({ requestId, targetType, targetId, reason }, token, signal) {
  const id = safetyId(targetId);
  if (
    !UUID.test(requestId || "") ||
    !Object.hasOwn(REPORT_TARGETS, targetType) ||
    typeof reason !== "string" ||
    !reason.trim() ||
    reason.length > 1000
  )
    throw new Error("신고 대상과 사유(1~1,000자)를 확인해주세요.");
  const body = { requestId, targetType, targetId: new LosslessNumber(id), reason: reason.trim() };
  const value = report(
    await request(`${member}/reports`, token, { method: "POST", body, signal, json: integerJson })
  );
  if (value.targetType !== targetType || value.targetId !== id || value.reason !== body.reason)
    throw new Error("신고 접수 결과를 확인하지 못했습니다. 같은 내용으로 재시도해주세요.");
  return value;
}

export async function blockUser(userId, token, signal) {
  const id = safetyId(userId);
  const value = blocked(
    await request(`${member}/blocks/${id}`, token, { method: "PUT", signal, json: integerJson })
  );
  if (value.userId !== id) throw new Error("차단 결과를 확인하지 못했습니다.");
  return value;
}

export function unblockUser(userId, token, signal) {
  return request(`${member}/blocks/${safetyId(userId)}`, token, { method: "DELETE", signal });
}
