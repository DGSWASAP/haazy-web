import { validateDraftImage } from "../ai/postDraftApi";
import { request } from "../api";
import { appendPhoto } from "../photoFormData";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";

const LOCATION_MARKER = "\u2063";
const LOCATION_HEADER = /^\u2063장소: ([^\r\n]{1,255})\n\n/;

// These reads feed links and follow-up actions. Keep large numeric IDs exact.
function readErrands(path, token, signal, query) {
  return request(path, token, { query, signal, json: integerJson });
}

export async function listErrands(
  { keyword, categoryId, page = 0, size = 20 } = {},
  token,
  signal
) {
  return readPage(
    await readErrands("/api/errands", token, signal, { keyword, categoryId, page, size }),
    page
  );
}
export async function listMyErrands({ page = 0, size = 20 } = {}, token, signal) {
  return readPage(await readErrands("/api/errands/me", token, signal, { page, size }), page);
}
export async function listMyErrandsHistory({ page = 0, size = 20 } = {}, token, signal) {
  return readPage(
    await readErrands("/api/errands/me/history", token, signal, { page, size }),
    page
  );
}
export async function getErrand(errandId, token, signal) {
  const id = pathId(errandId);
  const item = normalizeErrand(await readErrands(`/api/errands/${id}`, token, signal));
  if (item.id !== id) throw new Error("요청한 심부름을 확인하지 못했습니다. 다시 조회해주세요.");
  return item;
}
export function normalizeErrand(item) {
  if (
    !item ||
    !/^[1-9]\d*$/.test(String(item.id)) ||
    typeof item.title !== "string" ||
    !Number.isSafeInteger(item.price) ||
    item.price < 0
  )
    throw new Error("심부름 정보가 올바르지 않습니다.");
  const normalized = { ...item, id: String(item.id) };
  if (typeof item.content !== "string") return normalized;
  const match = LOCATION_HEADER.exec(item.content);
  if (match) {
    normalized.location = match[1];
    normalized.content = item.content.slice(match[0].length);
  } else if (item.content.startsWith(LOCATION_MARKER.repeat(2))) {
    normalized.content = item.content.slice(1);
  }
  return normalized;
}
export function getErrandRole(item, currentUserId) {
  let id;
  try {
    id = positiveId(currentUserId);
  } catch {
    return null;
  }
  if (String(item.requesterId) === id) return "requested";
  if (String(item.performerId) === id) return "performed";
  return null;
}
function matchesRequestedPage(response, page) {
  return Array.isArray(response?.content) &&
    Number.isSafeInteger(response.totalPages) && response.totalPages >= 0 &&
    (response.number === undefined || response.number === page) &&
    (response.page === undefined || response.page === page);
}
function readPage(response, requestedPage) {
  if (Array.isArray(response))
    return {
      content: response.map(normalizeErrand),
      number: 0,
      totalPages: 1,
      totalElements: response.length,
    };
  if (!matchesRequestedPage(response, requestedPage))
    throw new Error("심부름 목록 응답이 올바르지 않습니다.");
  return {
    ...response,
    content: response.content.map(normalizeErrand),
    number: response.number ?? requestedPage,
  };
}
function fields({ categoryId, title, content, price, location }) {
  if (!Number.isSafeInteger(categoryId) || categoryId < 0)
    throw new Error("유효한 카테고리를 선택해주세요.");
  if (typeof title !== "string" || !title.trim() || title.trim().length > 100)
    throw new Error("제목은 1~100자로 입력해주세요.");
  if (!Number.isInteger(price) || price < 0 || price > 2147483647)
    throw new Error("보상은 0 이상의 유효한 정수로 입력해주세요.");
  if (content !== undefined && typeof content !== "string")
    throw new Error("상세 내용은 글자로 입력해주세요.");
  if (
    location !== undefined &&
    (typeof location !== "string" || location.length > 255 || /[\r\n]/.test(location))
  )
    throw new Error("장소는 한 줄에 255자 이하로 입력해주세요.");
  // shortcut: 장소는 기존 본문에 구분자를 붙여 저장하며, 서버에 장소 필드가 추가되면 전환한다.
  const place = location?.trim();
  let bodyContent = content;
  if (place) bodyContent = `${LOCATION_MARKER}장소: ${place}\n\n${content ?? ""}`;
  else if (content?.startsWith(LOCATION_MARKER)) bodyContent = LOCATION_MARKER + content;
  if (bodyContent?.length > 10000)
    throw new Error("장소를 포함한 상세 내용은 10,000자 이하로 입력해주세요.");
  return {
    categoryId,
    title: title.trim(),
    price,
    content: bodyContent,
  };
}
export function createErrand(body, token) {
  return request("/api/errands", token, { method: "POST", body: fields(body), json: integerJson });
}
export function updateErrand(errandId, body, token) {
  return request(`/api/errands/${encodeURIComponent(errandId)}`, token, {
    method: "PATCH",
    body: fields(body),
    json: integerJson,
  });
}
export function deleteErrand(errandId, token) {
  return request(`/api/errands/${encodeURIComponent(errandId)}`, token, { method: "DELETE" });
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
const APPLICATION_STATUSES = ["APPLIED", "WITHDRAWN", "SELECTED", "REJECTED"];
const PERMISSION_KEYS = [
  "canRequestCompletion",
  "canRequestCancellation",
  "canRespond",
  "canSubmitOpinion",
  "canResolveReview",
];
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function pathId(value) {
  if (!/^[1-9]\d*$/.test(String(value))) throw new Error("요청 대상 ID가 올바르지 않습니다.");
  return encodeURIComponent(String(value));
}
// 재시도 시 같은 요청으로 처리되도록 화면이 만든 requestId를 그대로 재사용한다.
function requestKey(requestId) {
  if (typeof requestId !== "string" || !UUID.test(requestId))
    throw new Error("요청 ID가 올바르지 않습니다. 다시 시도해주세요.");
  return requestId;
}
function text(value, { max, required, label }) {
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
function normalizeApplication(application) {
  if (
    !application ||
    !/^[1-9]\d*$/.test(String(application.id)) ||
    !/^[1-9]\d*$/.test(String(application.errandId)) ||
    !APPLICATION_STATUSES.includes(application.status)
  )
    throw new Error("심부름 신청 정보가 올바르지 않습니다.");
  return { ...application, id: String(application.id), errandId: String(application.errandId) };
}
function readApplicationPage(response, requestedPage, errandId) {
  if (!matchesRequestedPage(response, requestedPage))
    throw new Error("심부름 신청 목록 응답이 올바르지 않습니다.");
  const content = response.content.map(normalizeApplication);
  if (errandId && content.some(item => item.errandId !== errandId))
    throw new Error("요청한 심부름의 신청 목록을 확인하지 못했습니다. 다시 조회해주세요.");
  return {
    ...response,
    content,
    page: requestedPage,
  };
}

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

export async function getErrandWorkflow(errandId, token, signal) {
  const id = pathId(errandId);
  const workflow = normalizeWorkflow(await readErrands(`/api/errands/${id}/workflow`, token, signal));
  if (workflow.errandId !== id)
    throw new Error("요청한 심부름의 진행 정보를 확인하지 못했습니다. 다시 조회해주세요.");
  return workflow;
}
export async function listErrandApplications(
  errandId,
  { page = 0, size = 20 } = {},
  token,
  signal
) {
  const id = pathId(errandId);
  return readApplicationPage(
    await readErrands(`/api/errands/${id}/applications`, token, signal, { page, size }),
    page,
    id
  );
}
export async function listMyErrandApplications({ page = 0, size = 20 } = {}, token, signal) {
  return readApplicationPage(
    await readErrands("/api/errands/me/applications", token, signal, { page, size }),
    page
  );
}
export async function applyToErrand(errandId, { requestId, message } = {}, token, signal) {
  const body = {
    requestId: requestKey(requestId),
    message: text(message, { max: 500, required: false, label: "신청 메시지" }),
  };
  return normalizeApplication(
    await request(`/api/errands/${pathId(errandId)}/applications`, token, {
      method: "POST",
      body,
      signal,
      json: integerJson,
    })
  );
}
export async function withdrawErrandApplication(errandId, applicationId, token) {
  return normalizeApplication(
    await request(
      `/api/errands/${pathId(errandId)}/applications/${pathId(applicationId)}/withdraw`,
      token,
      { method: "POST" }
    )
  );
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

// 심부름 사진: 모집 중인 글의 작성자만 첨부·삭제하고, 로그인한 사용자는 Bearer 헤더로 조회한다.
export const MAX_ERRAND_PHOTOS = 5;
const MAX_PHOTO_PIXELS = 20_000_000;

export function validateErrandPhoto(image) {
  const { type } = validateDraftImage(image);
  if (
    !Number.isSafeInteger(image.width) ||
    image.width <= 0 ||
    !Number.isSafeInteger(image.height) ||
    image.height <= 0
  )
    throw new Error("해상도를 확인할 수 있는 사진을 선택해주세요.");
  if (image.width * image.height > MAX_PHOTO_PIXELS)
    throw new Error("2,000만 화소 이하의 사진을 선택해주세요.");
  return type;
}
function normalizePhoto(photo, errandId) {
  if (
    !photo ||
    !/^[1-9]\d*$/.test(String(photo.id)) ||
    photo.url !== `/api/errands/${errandId}/photos/${photo.id}`
  )
    throw new Error("심부름 사진 정보가 올바르지 않습니다.");
  return { ...photo, id: String(photo.id) };
}
/** 상세·목록 응답의 photos에서 표시 가능한 사진만 남긴다. */
export function getErrandPhotos(item) {
  if (!Array.isArray(item?.photos)) return [];
  return item.photos.flatMap(photo => {
    try {
      return [normalizePhoto(photo, item.id)];
    } catch {
      return [];
    }
  });
}
export async function uploadErrandPhoto(errandId, image, { requestId } = {}, token) {
  validateErrandPhoto(image);
  const id = pathId(errandId);
  const body = new FormData();
  body.append("requestId", requestKey(requestId));
  appendPhoto(body, image);
  const photo = normalizePhoto(
    await request(`/api/errands/${id}/photos`, token, {
      method: "POST",
      body,
      json: integerJson,
      timeoutMs: 60000,
    }),
    id
  );
  if (photo.requestId != null && photo.requestId !== requestId)
    throw new Error("사진 첨부 결과를 확인하지 못했습니다. 같은 사진으로 재시도해주세요.");
  return photo;
}
export function deleteErrandPhoto(errandId, photoId, token) {
  return request(`/api/errands/${pathId(errandId)}/photos/${pathId(photoId)}`, token, {
    method: "DELETE",
  });
}
