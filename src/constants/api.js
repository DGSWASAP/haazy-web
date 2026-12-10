/*
백엔드 요청 경로, 타임아웃 설정, 기본 도메인 주소를 모아둡니다.
(단, API Key나 Secret Key, 서버 주소 같은 환경 정보는 .env로 관리합니다.)
*/

function configuredBaseUrl(value) {
  const address = value?.trim();
  if (!address || !/^https?:\/\//i.test(address) || /[?#]/.test(address)) return "";
  try {
    const url = new URL(address);
    if (!url.hostname || url.username || url.password) return "";
    return url.href.replace(/\/+$/, "");
  } catch {
    return "";
  }
}

export const BASE_URL = configuredBaseUrl(import.meta.env.VITE_API_ORIGIN || window.location.origin);

export const API_ENDPOINTS = {
  SIGNUP: "/auth/user/signup",
  LOGIN: {
    BASE: "/auth/user/login",
    GOOGLE: "/auth/user/google-login",
  },
  VERIFY: {
    EMAIL_SEND: "/auth/user/email-verification/send",
    EMAIL_CONFIRM: "/auth/user/email-verification/confirm",
  },
};
