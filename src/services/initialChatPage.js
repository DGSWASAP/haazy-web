import { getSession } from "./session";

export const chatPageSize = 20;
let prepared;

export function prepareChatPage(session) {
  const controller = new AbortController();
  const promise = import("./api/chat/chatApi").then(({ fetchConversationPage }) => {
    if (controller.signal.aborted) throw controller.signal.reason;
    return fetchConversationPage({
      page: 0,
      size: chatPageSize,
      signal: controller.signal,
      accessToken: session.accessToken,
    });
  });
  promise.catch(() => {});
  const entry = { revision: session.revision, controller, promise };
  prepared = entry;
  return () => {
    if (prepared === entry) prepared = undefined;
    controller.abort();
  };
}

export function takeChatPage(signal) {
  const entry = prepared;
  if (!entry || getSession()?.revision !== entry.revision) return;
  prepared = undefined;
  const abort = () => entry.controller.abort();
  if (signal.aborted) abort();
  else signal.addEventListener("abort", abort, { once: true });
  return entry.promise.then(data => {
    if (entry.controller.signal.aborted || getSession()?.revision !== entry.revision)
      throw new DOMException("채팅 목록 조회가 취소되었습니다.", "AbortError");
    return data;
  }).finally(() => signal.removeEventListener("abort", abort));
}
