// Access survives a reload in this tab. Revocation credentials stay in memory.
const key = import.meta.env?.MODE === "connected" ? "haazy.web.connected.session.v1" : "haazy.web.session.v1";
const listeners = new Set();
let refreshToken = null;
let revision = 0;
let timer;
function change(reason) {
  const changedRevision = ++revision;
  for (const listener of listeners)
    listener(getSession()?.accessToken, { reason });
  return changedRevision;
}
export function signOut() {
  sessionStorage.removeItem(key);
  clearTimeout(timer);
  refreshToken = null;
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
  const raw = sessionStorage.getItem(key);
  if (!raw) return null;
  const record = JSON.parse(raw);
  if (record.expiresAt && Date.now() >= record.expiresAt) {
    signOut();
    return null;
  }
  schedule(record.expiresAt);
  if (expected && expected !== record.accessToken) return null;
  return { ...record, revision, refreshToken };
}
export async function saveSession(tokens, signal) {
  if (signal?.aborted) return false;
  if (!tokens.accessToken) throw Error("로그인 정보를 확인해주세요.");
  refreshToken = tokens.refreshToken || null;
  const expiresAt =
    tokens.expiresIn > 0 ? Date.now() + tokens.expiresIn * 1000 : null;
  sessionStorage.setItem(
    key,
    JSON.stringify({ accessToken: tokens.accessToken, expiresAt }),
  );
  change("login");
  return true;
}
