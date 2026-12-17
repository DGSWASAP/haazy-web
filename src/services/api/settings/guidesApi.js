import { request } from "../api";

function guide(value) {
  if (!value || !["CONFIGURED", "UNCONFIGURED", "INVALID_CONFIGURATION"].includes(value.status))
    throw new Error("안내 문서 정보를 확인하지 못했습니다.");
  if (value.status !== "CONFIGURED") {
    if (value.url !== null) throw new Error("안내 문서 주소가 올바르지 않습니다.");
    return value;
  }
  let url;
  try {
    url = new URL(value.url);
  } catch {
    throw new Error("안내 문서 주소가 올바르지 않습니다.");
  }
  if (url.protocol !== "https:" || !url.hostname || url.username || url.password)
    throw new Error("안내 문서 주소가 올바르지 않습니다.");
  return value;
}

export async function getPublicGuides(signal) {
  const value = await request("/api/info/public", null, { authenticated: false, signal });
  return { terms: guide(value?.terms), privacy: guide(value?.privacy) };
}

export async function getSignupTerms(signal) {
  const value = await request("/api/info/public", null, { authenticated: false, signal });
  const terms = guide(value?.terms);
  const version = value.termsVersion;
  // Only a successful, versionless guide response can use the server's legacy flow.
  if (version == null) return { version: null };
  if (terms.status !== "CONFIGURED" || typeof version !== "string" || !/^[A-Za-z0-9._-]{1,64}$/.test(version))
    throw new Error("가입 약관 정보를 확인하지 못했습니다.");
  return { version, url: terms.url };
}

export async function getMemberGuides(token, signal) {
  const value = await request("/api/info/member", token, { signal });
  return { notices: guide(value?.notices) };
}
