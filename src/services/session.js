import { beginChatSession, endChatSession, superseded, ownerKey } from "./chatStorage.js";
// Access survives a reload in this tab. Revocation credentials stay in memory.
const key = import.meta.env?.MODE === "connected" ? "haazy.web.connected.session.v1" : "haazy.web.session.v1";
const listeners = new Set();
let refreshToken = null;
let revision = 0;
let timer;
// undefined before the first read, null once this document is signed out.
let activeToken;
let cleanupFailed = false;
export const sessionCleanupFailed = () => cleanupFailed;

function change(reason, accessToken) {
  const changedRevision = ++revision;
  for (const listener of listeners) listener(accessToken, { reason });
  return changedRevision;
}

function clearStoredSession() {
  try {
    sessionStorage.removeItem(key);
  } catch {
    try {
      sessionStorage.setItem(key, "");
    } catch {
      return false;
    }
  }
  return true;
}

export function signOut() {
  clearTimeout(timer);
  refreshToken = null;
  activeToken = null;
  // Do not restore an uncleared browser record in this tab.
  endChatSession();
  cleanupFailed = !clearStoredSession();
  return change("logout");
}
export const getSessionRevision = () => revision;
export function subscribeSession(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
function schedule(deadline) {
  clearTimeout(timer);
  if (deadline)
    timer = setTimeout(
      () => getSession(),
      Math.min(2147483647, Math.max(0, deadline - Date.now())),
    );
}
export function getSession(expected) {
  if (cleanupFailed) return null;
  let record;
  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) {
      if (activeToken) signOut();
      else activeToken = null;
      return null;
    }
    record = JSON.parse(raw);
  } catch {
    signOut();
    return null;
  }
  if (
    superseded() || typeof record?.accessToken !== "string" || !record.accessToken.trim() ||
    (record.expiresAt != null && (!Number.isFinite(record.expiresAt) || Date.now() >= record.expiresAt))
  ) {
    signOut();
    return null;
  }
  // A restored document shares tab storage with the page that replaced it,
  // but its in-memory credentials and caches belong to the earlier login.
  const replaced = activeToken !== undefined && activeToken !== record.accessToken;
  activeToken = record.accessToken;
  if (replaced) {
    refreshToken = null;
    change("login", activeToken);
  }
  schedule(record.expiresAt);
  if (expected && expected !== record.accessToken) return null;
  return { ...record, revision, refreshToken };
}
export async function saveSession(tokens, signal) {
  if (signal?.aborted) return false;
  if (!tokens.accessToken) throw Error("로그인 정보를 확인해주세요.");
  const expiresAt =
    tokens.expiresIn > 0 ? Date.now() + tokens.expiresIn * 1000 : null;
  try {
    sessionStorage.setItem(key, JSON.stringify({ accessToken: tokens.accessToken, expiresAt }));
  } catch {
    signOut();
    throw Error("로그인 정보를 저장하지 못했어요. 브라우저의 사이트 데이터 설정을 확인해 주세요.");
  }
  beginChatSession();
  activeToken = tokens.accessToken;
  cleanupFailed = false;
  refreshToken = tokens.refreshToken || null;
  schedule(expiresAt);
  change("login", tokens.accessToken);
  return true;
}

if (typeof window !== "undefined") {
  window.addEventListener("storage", event => {
    if (!event.key || event.key === ownerKey) getSession();
  });
  window.addEventListener("focus", () => getSession());
  document.addEventListener("visibilitychange", () => getSession());
}
