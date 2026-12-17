import { clearChats, chatRead } from "../chatStorage.js";
import { getSession, signOut } from "../session";
import { hideDeniedLists, invalidateAfterWrite } from "../listCache.js";
import { ApiError, sendRequest } from "./http";
import { forgetChangedPhotoReads, isShareablePhotoRead, sharePhotoRead } from "./photoRequests.js";
export { ApiError, apiUrl } from "./http";
export function retryPreviousSessionLogouts() {}
export async function getValidAccessToken() {
  const token = getSession()?.accessToken;
  if (!token) throw new ApiError("다시 로그인해주세요.",401);
  return token;
}
export async function request(path, expected, options={}) {
  if (!path.startsWith("/") || path.startsWith("//") || /[\\\r\n]/.test(path)) throw Error("요청 경로를 확인해주세요.");
  if (options.authenticated === false) return sendRequest(path,null,options);
  const session = getSession(expected);
  if (!session) throw new ApiError("다시 로그인해주세요.",401);
  const chat = path.startsWith("/api/chat/");
  if ((chat || options.body?.targetType === "CHAT_MESSAGE") && navigator.onLine === false)
    throw Object.assign(new ApiError("오프라인에서는 채팅을 읽을 수만 있어요.", 0), { code: "NETWORK_ERROR" });
  const ticket = chatRead();
  try {
    const value = isShareablePhotoRead(path, options)
      ? await sharePhotoRead(path, session, options.signal, signal =>
          sendRequest(path, session.accessToken, { ...options, signal }),
        )
      : await sendRequest(path,session.accessToken,options);
    if (getSession()?.revision !== session.revision) throw Object.assign(new ApiError("계정이 변경되었습니다.",401), {code:"SESSION_CHANGED"});
    if (chat && options.method === "DELETE" && path.endsWith("/participants/me"))
      clearChats(ticket?.id);
    forgetChangedPhotoReads(path, options.method);
    invalidateAfterWrite(path, options.method);
    return value;
  } catch(e) {
    if (getSession()?.revision === session.revision) {
      if ([401, 403].includes(e.status) || (chat && e.status === 404 && /^\/api\/chat\/rooms\/\d+(?:\/messages)?$/.test(path)))
        clearChats(ticket?.id);
      if (chat && (options.method ?? "GET") === "GET" && !options.signal?.aborted && ["NETWORK_ERROR", "REQUEST_TIMEOUT"].includes(e.code) &&
          /^\/api\/chat\/rooms\/(my\/page|\d+(?:\/messages)?)$/.test(path) && !options.query?.beforeId)
        window.dispatchEvent(new Event("chat-disconnected"));
    }
    if (e.status === 403 && (options.method ?? "GET") === "GET" && !options.signal?.aborted && getSession()?.revision === session.revision) hideDeniedLists(path, e);
    if (e.status === 401 && getSession()?.revision === session.revision && !["INVALID_CREDENTIALS","INVALID_GOOGLE_TOKEN","PUSH_LOGIN_REQUIRED"].includes(e.data?.code)) signOut();
    throw e;
  }
}
export function logoutCurrentSession(expected) {
  const session = getSession(expected);
  if (!session) return;

  // Clear the UI and caches now. The request uses only the captured credentials,
  // and its response never clears or modifies a subsequent login.
  const revision = signOut();
  const revoke = session.refreshToken
    ? sendRequest("/auth/user/logout", null, {
        authenticated: false, method: "POST", body: { refreshToken: session.refreshToken },
      })
    : sendRequest("/auth/user/logout/current", session.accessToken, { method: "POST" });
  return revoke.then(
    () => ({ revision, remoteConfirmed: true }),
    () => ({ revision, remoteConfirmed: false }),
  );
}
