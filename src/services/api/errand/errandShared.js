export const LOCATION_MARKER = "\u2063";

export function matchesRequestedPage(response, page) {
  return Array.isArray(response?.content) &&
    Number.isSafeInteger(response.totalPages) && response.totalPages >= 0 &&
    (response.number === undefined || response.number === page) &&
    (response.page === undefined || response.page === page);
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function pathId(value) {
  if (!/^[1-9]\d*$/.test(String(value))) throw new Error("요청 대상 ID가 올바르지 않습니다.");
  return encodeURIComponent(String(value));
}
// 재시도 시 같은 요청으로 처리되도록 화면이 만든 requestId를 그대로 재사용한다.
export function requestKey(requestId) {
  if (typeof requestId !== "string" || !UUID.test(requestId))
    throw new Error("요청 ID가 올바르지 않습니다. 다시 시도해주세요.");
  return requestId;
}
export function text(value, { max, required, label }) {
  if (value === undefined || value === null || (!required && value === "")) {
    if (required) throw new Error(`${label}을(를) 입력해주세요.`);
    return undefined;
  }
  if (typeof value !== "string") throw new Error(`${label}은(는) 글자로 입력해주세요.`);
  const trimmed = value.trim();
  if (required && !trimmed) throw new Error(`${label}을(를) 입력해주세요.`);
  if (trimmed.length > max) throw new Error(`${label}은(는) ${max}자 이하로 입력해주세요.`);
  return trimmed || undefined;
}

export function normalizePhoto(photo, errandId) {
  if (
    !photo ||
    !/^[1-9]\d*$/.test(String(photo.id)) ||
    photo.url !== `/api/errands/${errandId}/photos/${photo.id}`
  )
    throw new Error("심부름 사진 정보가 올바르지 않습니다.");
  return { ...photo, id: String(photo.id) };
}

// 심부름 진행: 신청 → 선정 → 완료/취소 요청 → 응답. 상태·권한은 서버 workflow 응답을 따른다.
const WORKFLOW_STATUSES = [
  "MATCHING",
  "IN_PROGRESS",
  "COMPLETION_PENDING",
  "CANCELLATION_PENDING",
  "UNDER_REVIEW",
  "COMPLETED",
  "CANCELLED",
];
const PERMISSION_KEYS = [
  "canRequestCompletion",
  "canRequestCancellation",
  "canRespond",
  "canSubmitOpinion",
  "canResolveReview",
];

export function normalizeWorkflow(workflow) {
  if (
    !workflow ||
    !/^[1-9]\d*$/.test(String(workflow.errandId)) ||
    !WORKFLOW_STATUSES.includes(workflow.workflowStatus)
  )
    throw new Error("심부름 진행 정보가 올바르지 않습니다.");
  // 권한 값이 없으면 버튼을 보여주지 않도록 false로 둔다.
  const permissions = Object.fromEntries(
    PERMISSION_KEYS.map(key => [key, workflow.permissions?.[key] === true])
  );
  return { ...workflow, errandId: String(workflow.errandId), permissions };
}
