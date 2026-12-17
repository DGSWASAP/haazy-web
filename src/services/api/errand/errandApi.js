import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import {
  LOCATION_MARKER, matchesRequestedPage, normalizePhoto, normalizeWorkflow, pathId, requestKey, text,
} from "./errandShared";

export { normalizeWorkflow } from "./errandShared";
export {
  createErrand, deleteErrand, deleteErrandPhoto, MAX_ERRAND_PHOTOS,
  updateErrand, uploadErrandPhoto, validateErrandPhoto,
} from "./errandEdit";
export {
  listErrandActionOpinions, randomMatchErrand,
  requestErrandCancellation, requestErrandCompletion, requestErrandReview,
  respondToErrandAction, selectErrandApplication, submitErrandActionOpinion,
} from "./errandWorkflow";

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
  if (item.authorWithdrawn === true) {
    normalized.requesterNickname = "탈퇴한 회원";
    normalized.requesterAvatarId = null;
    delete normalized.requester;
  }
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

const APPLICATION_STATUSES = ["APPLIED", "WITHDRAWN", "SELECTED", "REJECTED"];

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
