import { API_ENDPOINTS } from "../../../constants/api";
import { getSessionRevision, saveSession } from "../../session";
import { request, retryPreviousSessionLogouts } from "../api";
export { logoutCurrentSession } from "../api";

const publicRequest = (path, options) => request(path, null, { ...options, authenticated: false });

export function normalizeAccessToken(value) {
  let token = (value || "").trim();
  try {
    const parsed = JSON.parse(token);
    token = typeof parsed === "string" ? parsed : parsed?.accessToken || parsed?.data?.accessToken;
  } catch {
    /* Raw token */
  }
  if (typeof token !== "string") throw new Error("응답에서 accessToken을 찾을 수 없습니다.");
  token = token
    .trim()
    .replace(/^Bearer\s+/i, "")
    .trim();
  if (!token || /\s|["{}]/.test(token)) throw new Error("유효한 accessToken을 입력해주세요.");
  return token;
}

let latestLogin = 0;

async function authenticate(path, body, signal) {
  if (signal?.aborted) return null;
  const attempt = ++latestLogin;
  const revision = getSessionRevision();
  const isCurrent = () =>
    attempt === latestLogin && revision === getSessionRevision() && !signal?.aborted;
  let response;
  try {
    response = await publicRequest(path, { method: "POST", body, signal });
  } catch (error) {
    if (!isCurrent()) return null;
    throw error;
  }
  if (!isCurrent()) return null;
  const accessToken = normalizeAccessToken(response?.accessToken || "");
  if (!(await saveSession({ ...response, accessToken }, signal))) return null;
  retryPreviousSessionLogouts();
  return accessToken;
}

export function login(email, password, signal) {
  return authenticate(API_ENDPOINTS.LOGIN.BASE, { email: email.trim(), password }, signal);
}

export function signup({ email, emailVerificationToken, password, name, nickname, termsVersion }, signal) {
  return publicRequest(API_ENDPOINTS.SIGNUP, {
    method: "POST",
    signal,
    body: {
      email: email.trim(),
      emailVerificationToken,
      password,
      name: name.trim(),
      nickname: nickname.trim(),
      ...(termsVersion != null ? { termsVersion } : {}),
    },
  });
}

export function sendEmailVerification(email, signal) {
  return publicRequest(API_ENDPOINTS.VERIFY.EMAIL_SEND, {
    method: "POST",
    signal,
    body: { email: email.trim() },
  });
}

export function confirmEmailVerification(email, code, signal) {
  return publicRequest(API_ENDPOINTS.VERIFY.EMAIL_CONFIRM, {
    method: "POST",
    signal,
    body: { email: email.trim(), code },
  });
}

export function sendPasswordReset(email, signal) {
  return publicRequest("/auth/user/password-reset/otp/send", { method: "POST", body: { email }, signal });
}

export function verifyPasswordReset(email, code, signal) {
  return publicRequest("/auth/user/password-reset/otp/verify", {
    method: "POST", body: { email, code }, signal,
  });
}

export function completePasswordReset(email, resetToken, newPassword, signal) {
  return publicRequest("/auth/user/password-reset/otp/complete", {
    method: "POST", body: { email, resetToken, newPassword }, signal,
  });
}

export function googleLogin(googleIdToken, signal) {
  return authenticate(API_ENDPOINTS.LOGIN.GOOGLE, { googleIdToken }, signal);
}

export function getGoogleConfig(signal) {
  return publicRequest("/auth/user/google-config", { signal });
}

export async function linkGoogleAccount({ currentPassword, googleIdToken }, token, signal) {
  let passwordBytes = Infinity;
  if (typeof currentPassword === "string") {
    try {
      passwordBytes = encodeURIComponent(currentPassword).replace(/%[0-9A-F]{2}/g, "x").length;
    } catch {
      // 잘못된 서로게이트 문자는 비밀번호로 전송하지 않는다.
    }
  }
  if (!currentPassword || passwordBytes > 72)
    throw new Error("현재 비밀번호를 입력해주세요. UTF-8 기준 최대 72바이트입니다.");
  if (typeof googleIdToken !== "string" || !googleIdToken.trim() || googleIdToken.length > 8192)
    throw new Error("Google 인증을 다시 진행해주세요.");
  return request("/api/users/me/social/google", token, {
    method: "POST",
    body: { currentPassword, googleIdToken },
    signal,
  });
}
