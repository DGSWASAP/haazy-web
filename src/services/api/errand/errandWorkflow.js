import { request } from "../api";
import { integerJson } from "../integerJson";
import { matchesRequestedPage, normalizeWorkflow, pathId, requestKey, text } from "./errandShared";

export async function randomMatchErrand(errandId, token, signal) {
  const id = pathId(errandId);
  const value = await request(`/api/errands/${id}/random-match`, token, {
    method: "POST",
    signal,
    json: integerJson,
  });
  if (
    pathId(value?.errandId) !== id ||
    typeof value.status !== "string" ||
    ![
      "IN_PROGRESS",
      "COMPLETION_PENDING",
      "CANCELLATION_PENDING",
      "UNDER_REVIEW",
      "COMPLETED",
      "CANCELLED",
    ].includes(value.workflowStatus) ||
    typeof value.newlyMatched !== "boolean" ||
    typeof value.nickname !== "string"
  )
    throw new Error("매칭 결과를 확인하지 못했습니다. 최신 상태를 다시 조회해주세요.");
  return { ...value, errandId: id, performerId: pathId(value.performerId) };
}

export async function selectErrandApplication(errandId, applicationId, token) {
  return normalizeWorkflow(
    await request(
      `/api/errands/${pathId(errandId)}/applications/${pathId(applicationId)}/select`,
      token,
      { method: "POST" }
    )
  );
}
export async function requestErrandCompletion(errandId, { requestId, reason } = {}, token) {
  const body = {
    requestId: requestKey(requestId),
    reason: text(reason, { max: 1000, required: false, label: "완료 요청 사유" }),
  };
  return normalizeWorkflow(
    await request(`/api/errands/${pathId(errandId)}/completion-requests`, token, {
      method: "POST",
      body,
    })
  );
}
export async function requestErrandCancellation(errandId, { requestId, reason } = {}, token) {
  const body = {
    requestId: requestKey(requestId),
    reason: text(reason, { max: 1000, required: true, label: "취소 사유" }),
  };
  return normalizeWorkflow(
    await request(`/api/errands/${pathId(errandId)}/cancellation-requests`, token, {
      method: "POST",
      body,
    })
  );
}
export async function respondToErrandAction(errandId, actionId, { decision, reason } = {}, token) {
  if (decision !== "AGREE" && decision !== "DISAGREE")
    throw new Error("동의 또는 이견 중 하나를 선택해주세요.");
  const body = {
    decision,
    reason: text(reason, { max: 1000, required: decision === "DISAGREE", label: "이견 사유" }),
  };
  return normalizeWorkflow(
    await request(`/api/errands/${pathId(errandId)}/actions/${pathId(actionId)}/respond`, token, {
      method: "POST",
      body,
    })
  );
}

function normalizeOpinion(opinion) {
  if (!opinion || !/^[1-9]\d*$/.test(String(opinion.id)) || typeof opinion.content !== "string")
    throw new Error("검토 의견 정보가 올바르지 않습니다.");
  return { ...opinion, id: String(opinion.id) };
}
export async function requestErrandReview(errandId, actionId, { reason }, token) {
  const id = pathId(errandId);
  const action = pathId(actionId);
  const body = { reason: text(reason, { max: 1000, required: true, label: "검토 요청 사유" }) };
  const workflow = normalizeWorkflow(
    await request(`/api/errands/${id}/actions/${action}/review`, token, {
      method: "POST",
      body,
      json: integerJson,
    })
  );
  if (
    workflow.errandId !== id ||
    String(workflow.currentAction?.id) !== action ||
    workflow.workflowStatus !== "UNDER_REVIEW"
  )
    throw new Error("검토 요청 결과를 확인하지 못했습니다. 최신 상태를 다시 조회해주세요.");
  return workflow;
}

export async function listErrandActionOpinions(
  errandId,
  actionId,
  { page = 0, size = 50 } = {},
  token,
  signal
) {
  const response = await request(
    `/api/errands/${pathId(errandId)}/actions/${pathId(actionId)}/opinions`,
    token,
    { query: { page, size }, signal, json: integerJson }
  );
  if (!matchesRequestedPage(response, page))
    throw new Error("검토 의견 목록 응답이 올바르지 않습니다.");
  return {
    ...response,
    content: response.content.map(normalizeOpinion),
    page,
  };
}
export async function submitErrandActionOpinion(
  errandId,
  actionId,
  { requestId, content } = {},
  token
) {
  const body = {
    requestId: requestKey(requestId),
    content: text(content, { max: 2000, required: true, label: "검토 의견" }),
  };
  const opinion = normalizeOpinion(
    await request(`/api/errands/${pathId(errandId)}/actions/${pathId(actionId)}/opinions`, token, {
      method: "POST",
      body,
      json: integerJson,
    })
  );
  if (opinion.content !== body.content)
    throw new Error("검토 의견의 저장 결과를 확인하지 못했습니다. 작성 내용을 확인해주세요.");
  return opinion;
}
