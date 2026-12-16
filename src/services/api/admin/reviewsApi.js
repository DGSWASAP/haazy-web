import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import { normalizeWorkflow } from "../errand/errandApi";
import { isPageRequest, matchesPage } from "../pagination";

export async function listErrandReviews({ page = 0, size = 20 } = {}, token, signal) {
  if (!isPageRequest(page, size)) throw new Error("검토 목록 페이지를 확인해주세요.");
  const value = await request("/auth/admin/errand-reviews", token, {
    query: { page, size },
    signal,
    json: integerJson,
  });
  if (!matchesPage(value, page, size) || typeof value.hasNext !== "boolean")
    throw new Error("검토 목록을 확인하지 못했습니다.");
  return {
    ...value,
    content: value.content.map(item => {
      if (
        typeof item.title !== "string" ||
        !["COMPLETION", "CANCELLATION"].includes(item.kind) ||
        !["TIMEOUT", "DISAGREEMENT"].includes(item.cause)
      )
        throw new Error("검토 사건을 확인하지 못했습니다.");
      return { ...item, actionId: positiveId(item.actionId), errandId: positiveId(item.errandId) };
    }),
  };
}

export async function resolveErrandReview(actionId, { decision, reason }, token, signal) {
  const id = positiveId(actionId);
  if (
    !["COMPLETE", "CANCEL"].includes(decision) ||
    typeof reason !== "string" ||
    !reason.trim() ||
    reason.length > 2000
  )
    throw new Error("판정과 사유(1~2,000자)를 확인해주세요.");
  const response = await request(`/auth/admin/errand-reviews/${id}/resolve`, token, {
    method: "POST",
    body: { decision, reason: reason.trim() },
    signal,
    json: integerJson,
  });
  let value;
  try {
    value = normalizeWorkflow(response);
  } catch {
    // The write may have succeeded even when the response was empty.
    value = null;
  }
  if (
    !value ||
    String(value.currentAction?.id) !== id ||
    value.workflowStatus !== (decision === "COMPLETE" ? "COMPLETED" : "CANCELLED")
  )
    throw Object.assign(new Error("판정 결과를 확인하지 못했습니다. 최신 상태를 다시 조회해주세요."), {
      code: "UNCONFIRMED_REVIEW",
    });
  return value;
}
