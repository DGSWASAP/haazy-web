import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import { stripServerWhitespace } from "../wireText";
import { notice } from "./noticeList";

export { listNotices } from "./noticeList";

export const NOTICE_LENGTH_ERROR =
  "앞뒤 공백을 빼고 제목은 1~100자, 본문은 1~5,000자로 입력해주세요.";

export function validateNoticeDraft({ title, content }) {
  const body = { title: stripServerWhitespace(title), content: stripServerWhitespace(content) };
  const overLimit = body.title.length > 100 || body.content.length > 5000;
  return { body, overLimit, ready: Boolean(body.title && body.content && !overLimit) };
}

export async function getNotice(noticeId, token, signal) {
  const id = positiveId(noticeId);
  const value = notice(
    await request(`/api/notices/${id}`, token, { signal, json: integerJson }),
    true
  );
  if (value.id !== id) throw new Error("다른 공지의 응답을 받았습니다.");
  return value;
}

async function write(id, draft, token, signal) {
  const { body, ready } = validateNoticeDraft(draft);
  if (!ready) throw new Error(NOTICE_LENGTH_ERROR);
  const value = notice(
    await request(`/api/admin/notices${id ? `/${id}` : ""}`, token, {
      method: id ? "PUT" : "POST",
      body,
      signal,
      json: integerJson,
    }),
    true
  );
  if ((id && value.id !== id) || value.title !== body.title || value.content !== body.content)
    throw new Error("공지 저장 결과를 확인하지 못했습니다. 목록에서 최신 내용을 확인해주세요.");
  return value;
}
export const createNotice = (draft, token, signal) => write(null, draft, token, signal);
export const updateNotice = (id, draft, token, signal) =>
  write(positiveId(id), draft, token, signal);
export const deleteNotice = (id, token, signal) =>
  request(`/api/admin/notices/${positiveId(id)}`, token, {
    method: "DELETE",
    signal,
    json: integerJson,
  });
