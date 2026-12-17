import { request } from "./api";
import { normalizeErrand } from "./errand/errandApi";
import { isPageRequest, matchesPage } from "./pagination";
import { positiveId } from "./id";
import { integerJson } from "./integerJson";

/**
 * 1. 마이페이지 내 정보 조회 (GET /api/users/me)
 */
export async function getMyProfile(token, signal) {
  return normalizeProfile(await request("/api/users/me", token, { signal, json: integerJson }));
}
const PROFILE_TIERS = new Map([
  ["BRONZE", "브론즈"],
  ["SILVER", "실버"],
  ["GOLD", "골드"],
  ["VIP", "VIP"],
  ["ADMIN", "관리자"],
]);

const activityCount = value => (Number.isSafeInteger(value) && value >= 0 ? value : null);

export function normalizeProfile(res, publicProfile = false) {
  if (
    (!publicProfile &&
      (typeof res?.email !== "string" ||
        !res.email.trim())) ||
    typeof res?.nickname !== "string" ||
    !res.nickname.trim()
  ) {
    throw new Error("사용자 정보를 확인하지 못했습니다. 다시 시도해주세요.");
  }
  if (res.pointBalance != null && !Number.isSafeInteger(res.pointBalance))
    throw new Error("포인트 잔액 응답이 올바르지 않습니다. 다시 확인해주세요.");
  return {
    id: positiveId(res.id),
    ...(!publicProfile && { name: res.name, email: res.email, createdAt: res.createdAt }),
    nickname: res.nickname,
    grade: res.grade || "미등급",
    tier: PROFILE_TIERS.get(res.grade) ?? "미등급",
    pointBalance: res.pointBalance ?? null,
    avatarId: typeof res.avatarId === "string" ? res.avatarId : "default",
    introduction: typeof res.introduction === "string" ? res.introduction : "",
    completedErrandCount: activityCount(res.completedErrandCount),
    communityPostCount: activityCount(res.communityPostCount),
  };
}

export async function getPublicProfile(userId, { page = 0, size = 20 } = {}, token, signal) {
  const id = positiveId(userId);
  if (!isPageRequest(page, size)) throw new Error("회원 또는 페이지 정보를 확인해주세요.");
  const res = await request(`/api/users/${id}/profile`, token, {
    query: { page, size },
    signal,
    json: integerJson,
  });
  const profile = normalizeProfile(res, true);
  const list = res.recruitingErrands;
  if (
    String(profile.id) !== id ||
    !matchesPage(list, page, size) ||
    typeof list.hasNext !== "boolean"
  )
    throw new Error("공개 프로필 응답이 올바르지 않습니다.");
  return { ...profile, recruitingErrands: { ...list, content: list.content.map(normalizeErrand) } };
}

function readPointSummary(token, signal) {
  return request("/api/points/me/summary", token, { signal });
}

// The same authenticated snapshot covers all pages. A malformed field must
// not hide other valid metrics or replace them with the sign-in snapshot.
export async function getMyProfileStats(token, signal) {
  const res = await readPointSummary(token, signal);
  return {
    pointBalance: Number.isSafeInteger(res?.confirmedBalance) ? res.confirmedBalance : null,
    completedErrandCount: activityCount(res?.completedErrandCount),
    communityPostCount: activityCount(res?.communityPostCount),
  };
}

/**
 * 내 포인트 잔액·보관액 요약 (GET /api/points/me/summary)
 * 서버가 계산할 수 없다고 null을 준 값은 0으로 바꾸지 않고 '미확인'으로 둔다.
 */
export async function getMyPointSummary(token, signal) {
  const res = await readPointSummary(token, signal);
  const amount = value => (Number.isSafeInteger(value) ? value : null);
  if (!res || amount(res.confirmedBalance) === null)
    throw new Error("포인트 요약 응답이 올바르지 않습니다.");
  return {
    confirmedBalance: res.confirmedBalance,
    reservedPoints: amount(res.reservedPoints),
    availableBalance: res.balanceConsistent === false ? null : amount(res.availableBalance),
    pendingRewardPoints:
      res.pendingRewardPointsKnown === false ? null : amount(res.pendingRewardPoints),
  };
}
