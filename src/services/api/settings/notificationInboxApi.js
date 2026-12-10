import { request } from "../api";
import { ROUTES } from "../../../routes/routes";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import { isPageRequest } from "../pagination";

const inbox = "/api/users/me/notifications";
const sources = ["EVENT", "NOTICE"];

function date(value) {
  if (typeof value !== "string" || !Number.isFinite(Date.parse(value)))
    throw new Error("알림 시각을 확인하지 못했습니다.");
  return value;
}

export async function listNotifications({ page = 0, size = 20 } = {}, token, signal) {
  if (!isPageRequest(page, size)) throw new Error("알림 페이지를 확인해주세요.");
  const value = await request(inbox, token, { query: { page, size }, signal, json: integerJson });
  if (!Array.isArray(value?.content) || typeof value.hasNext !== "boolean" || value.page !== page)
    throw new Error("알림 목록을 확인하지 못했습니다.");
  return {
    ...value,
    newUntil: value.newUntil == null ? null : date(value.newUntil),
    content: value.content.map(item => {
      if (
        !sources.includes(item?.source) ||
        typeof item.type !== "string" ||
        (item.title != null && typeof item.title !== "string") ||
        (item.source === "NOTICE") !== (item.type === "NOTICE") ||
        (item.type === "CHAT_INVITATION" &&
          !["PENDING", "ACCEPTED", "DECLINED"].includes(item.invitationStatus))
      )
        throw new Error("알림 내용을 확인하지 못했습니다.");
      return {
        ...item,
        id: positiveId(item.id),
        targetId: positiveId(item.targetId),
        createdAt: date(item.createdAt),
        readAt: item.readAt == null ? null : date(item.readAt),
      };
    }),
  };
}

export function markNotificationRead({ source, id }, token, signal) {
  if (!sources.includes(source)) throw new Error("알림 정보를 확인해주세요.");
  return request(`${inbox}/${source}/${positiveId(id)}/read`, token, { method: "PUT", signal });
}

export function notificationTarget(item) {
  if (item.type === "NOTICE")
    return { pathname: ROUTES.NOTICES, params: { noticeId: item.targetId } };
  if (item.type === "CHAT_MESSAGE")
    return { pathname: ROUTES.CHAT_ROOM, params: { conversationId: item.targetId } };
  if (item.type.startsWith("ERRAND_"))
    return { pathname: ROUTES.ERRAND_DETAIL, params: { id: item.targetId } };
  return null;
}
