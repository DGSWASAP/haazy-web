import { request } from "../api";
import { getSession, getSessionRevision } from "../../session";
import { integerJson } from "../integerJson";
import { positiveId } from "../id";
import { isPageRequest, matchesPage } from "../pagination";

export const REPORT_STATUSES = { PENDING: "대기", RESOLVED: "해결", DISMISSED: "기각" };
export const INQUIRY_STATUSES = { OPEN: "접수", ANSWERED: "답변 완료", CLOSED: "종료" };
const text = value => typeof value === "string";
function optionalId(value) {
  try {
    return positiveId(value);
  } catch {
    return null;
  }
}
function partyNickname(userId, profile) {
  // Older responses omit profiles. An explicit null means no profile is available.
  if (profile === undefined) return undefined;
  return userId && optionalId(profile?.id) === userId && text(profile.nickname)
    ? profile.nickname.trim() : null;
}
function invalid() {
  throw new Error("신고·문의 정보를 확인해주세요.");
}
function inquiry(value) {
  if (
    !value ||
    !text(value.title) ||
    !text(value.content) ||
    !Object.hasOwn(INQUIRY_STATUSES, value.status) ||
    (value.answer != null && !text(value.answer))
  )
    invalid();
  return { ...value, id: positiveId(value.id) };
}
function report(value) {
  const item = value?.report;
  if (
    !item ||
    !text(item.targetType) ||
    !text(item.reason) ||
    !Object.hasOwn(REPORT_STATUSES, item.status) ||
    (value.resolutionNote != null && !text(value.resolutionNote))
  )
    invalid();
  const reporterId = optionalId(value.reporterId);
  const targetAuthorId = optionalId(value.targetAuthorId);
  return {
    ...item,
    id: positiveId(item.id),
    targetId: positiveId(item.targetId),
    reporterId,
    targetAuthorId,
    reporterNickname: partyNickname(reporterId, value.reporter),
    targetAuthorNickname: partyNickname(targetAuthorId, value.targetAuthor),
    processedBy: value.processedBy,
    resolutionNote: value.resolutionNote ?? "",
  };
}
async function list(kind, { page = 0, size = 20, status } = {}, token, signal) {
  if (
    !isPageRequest(page, size) ||
    (status && (kind !== "reports" || !Object.hasOwn(REPORT_STATUSES, status)))
  )
    invalid();
  const result = await request(`/api/admin/${kind}`, token, {
    json: integerJson,
    query: { page, size, status: status || undefined },
    signal,
  });
  if (!matchesPage(result, page, size)) invalid();
  return { ...result, content: result.content.map(kind === "reports" ? report : inquiry) };
}
export const listAdminReports = (options, token, signal) => list("reports", options, token, signal);
export const listAdminInquiries = (options, token, signal) =>
  list("inquiries", options, token, signal);

export async function getAdminReport(reportId, token, signal) {
  const id = positiveId(reportId);
  const value = await request(`/api/admin/reports/${id}`, token, { signal, json: integerJson });
  const item = report(value?.summary);
  if (
    item.id !== id ||
    typeof value.target?.available !== "boolean" ||
    (value.target.title != null && !text(value.target.title)) ||
    (value.target.text != null && !text(value.target.text))
  )
    invalid();
  const reviewPostId = item.targetType === "COMMUNITY_POST" ? item.targetId
    : item.targetType === "COMMUNITY_COMMENT" ? optionalId(item.containerId) : null;
  return { ...item, target: value.target, reviewPostId };
}
// A submitted write can finish after the user leaves its detail screen.
// Wait for that write on re-entry, without sharing any inquiry data.
const inquiryWrites = new Map();
export async function getAdminInquiry(inquiryId, token, signal) {
  const id = positiveId(inquiryId);
  const revision = getSessionRevision();
  const active = inquiryWrites.get(revision + ":" + id);
  if (active) {
    await active;
    signal?.throwIfAborted();
    if (getSession()?.revision !== revision) throw new Error("로그인 정보를 다시 확인해 주세요.");
  }
  const value = inquiry(await request(`/api/admin/inquiries/${id}`, token, { signal, json: integerJson }));
  if (value.id !== id) invalid();
  return value;
}
export async function processReport(reportId, { status, resolutionNote }, token) {
  const id = positiveId(reportId);
  if (
    !["RESOLVED", "DISMISSED"].includes(status) ||
    !text(resolutionNote) ||
    resolutionNote.length > 1000
  )
    invalid();
  const value = report(
    await request(`/api/admin/reports/${id}`, token, {
      json: integerJson,
      method: "PATCH",
      body: { status, resolutionNote: resolutionNote.trim() },
    })
  );
  if (value.id !== id || value.status !== status) invalid();
  return value;
}
function validateInquiry({ status, answer }) {
  if (
    !Object.hasOwn(INQUIRY_STATUSES, status) ||
    !text(answer) ||
    answer.length > 5000
  )
    invalid();
  if (status === "ANSWERED" && !answer.trim())
    throw new Error("답변 완료로 처리하려면 답변을 입력해 주세요.");
}

export async function processInquiry(inquiryId, { status, answer }, token) {
  const id = positiveId(inquiryId);
  validateInquiry({ status, answer });
  const value = inquiry(
    await request(`/api/admin/inquiries/${id}`, token, {
      json: integerJson,
      method: "PATCH",
      body: { status, answer: answer.trim() },
    })
  );
  if (value.id !== id || value.status !== status) invalid();
  return value;
}

// The API has no conditional PATCH. Detect a changed answer before sending,
// but a second administrator can still write between the GET and PATCH.
export async function saveReviewedInquiry(previous, draft, revision, signal) {
  validateInquiry(draft);
  const session = getSession();
  if (!session || session.revision !== revision) throw new Error("로그인 정보를 다시 확인해 주세요.");
  const { id } = previous;
  const current = await getAdminInquiry(id, session.accessToken, signal);
  signal.throwIfAborted();
  if (current.updatedAt !== previous.updatedAt || current.status !== previous.status ||
      current.answer !== previous.answer) return { changed: current };

  const key = revision + ":" + id;
  if (inquiryWrites.has(key)) throw new Error("앞선 저장 결과를 기다려 주세요.");
  const write = processInquiry(id, draft, session.accessToken);
  // A failed PATCH still needs a fresh read if its response was lost.
  inquiryWrites.set(key, write.then(() => {}, () => {}));
  try {
    return { saved: await write };
  } finally {
    inquiryWrites.delete(key);
  }
}
