import { getValidAccessToken, request } from "./api";
import { listPosts } from "./community/communityApi";
import { getErrandRole, normalizeErrand } from "./errand/errandApi";
import { validateNewPassword } from "../../constants/password";
import { AVATAR_PRESETS } from "../../constants/profile";
import { integerJson } from "./integerJson";
import { confirmPatch, unconfirmedPatch } from "./patchResult";
import { getMyProfile, normalizeProfile } from "./profileApi";
import { requestedTotal } from "../myActivity";
import { isTemporaryReadError } from "../listCache";

export { getMyProfile, getMyProfileStats, getMyPointSummary, getPublicProfile } from "./profileApi";

/**
 * 2. 내 정보 수정 (PATCH /api/users/me)
 * 생략/null은 유지하고 빈 introduction은 삭제한다.
 */
export async function updateProfile({ name, nickname, avatarId, introduction } = {}, token) {
  const body = {};
  for (const [field, value] of Object.entries({ name, nickname, introduction })) {
    if (value == null) continue;
    const limit = field === "introduction" ? 500 : 30;
    if (
      typeof value !== "string" ||
      value.length > limit ||
      (field !== "introduction" && !value.trim())
    )
      throw new Error(
        `${field === "introduction" ? "자기소개는 500자" : "이름과 닉네임은 1~30자"}로 입력해주세요.`
      );
    body[field] = value.trim();
  }
  if (avatarId != null) {
    if (!AVATAR_PRESETS.some(item => item.id === avatarId))
      throw new Error("기본 이미지를 선택해주세요.");
    body.avatarId = avatarId;
  }
  if (!Object.keys(body).length) throw new Error("수정할 값을 입력해주세요.");
  let received = false;
  try {
    const response = await request("/api/users/me", token, {
      method: "PATCH", body, json: integerJson,
    });
    received = true;
    const saved = normalizeProfile(response);
    // Display defaults can look like a confirmed clear or default avatar.
    // Check the submitted fields against the actual PATCH response.
    confirmPatch(body, response);
    return saved;
  } catch (error) {
    // Invalid JSON rejects with a 2xx status. An empty or invalid profile
    // fails normalization after the request has already succeeded.
    if (received || (error.status >= 200 && error.status < 300)) throw unconfirmedPatch(error);
    throw error;
  }
}

/**
 * 3. 내 비밀번호 변경 (PATCH /api/users/me/password)
 * currentPassword, newPassword 전달
 */
export async function changePassword({ currentPassword, newPassword }, token) {
  if (typeof currentPassword !== "string" || !currentPassword || currentPassword.length > 72)
    throw new Error("현재 비밀번호를 1~72자로 입력해주세요.");
  validateNewPassword(newPassword);
  return request("/api/users/me/password", token, {
    method: "PATCH",
    body: { currentPassword, newPassword },
  });
}

/**
 * 4. 로그아웃 (POST /auth/user/logout)
 */
export async function logoutUser({ refreshToken = "" } = {}, token) {
  return request("/auth/user/logout", token, {
    authenticated: false,
    method: "POST",
    body: { refreshToken },
  });
}

/**
 * 5. 내 포인트 거래 내역 조회 (GET /api/points/me/transactions)
 * Swagger 설명: 내 포인트 거래를 최신순으로 반환. amount가 양수면 적립, 음수면 차감.
 */
export async function listMyPointTransactions({ page = 0, size = 20 } = {}, token, signal) {
  if (!Number.isSafeInteger(page) || page < 0 || !Number.isSafeInteger(size) || size <= 0)
    throw new Error("포인트 내역 페이지를 확인해주세요.");
  const res = await request("/api/points/me/transactions", token, {
    query: { page, size },
    signal,
  });
  const items = Array.isArray(res) ? res : res?.content;
  if (!Array.isArray(items)) throw new Error("포인트 내역 응답이 올바르지 않습니다.");
  const number = Array.isArray(res) ? page : (res.number ?? page);
  const totalPages = Array.isArray(res) ? page + 1 : res.totalPages;
  if (
    !Number.isSafeInteger(number) ||
    number !== page ||
    !Number.isSafeInteger(totalPages) ||
    totalPages < 0
  )
    throw new Error("포인트 내역 페이지 응답이 올바르지 않습니다.");
  const content = items.map(item => {
    if (item.id == null || !Number.isSafeInteger(item.amount))
      throw new Error("포인트 거래 정보가 올바르지 않습니다.");
    return {
      id: String(item.id),
      title: item.description || (item.amount > 0 ? "포인트 적립" : "포인트 사용"),
      type: item.amount > 0 ? "earn" : "spend",
      amount: item.amount,
      balance: Number.isSafeInteger(item.balance) ? item.balance : null,
      date: item.createdAt
        ? new Date(item.createdAt).toLocaleString("ko-KR", {
            month: "2-digit",
            day: "2-digit",
            hour: "2-digit",
            minute: "2-digit",
          })
        : "시간 정보 없음",
      createdAt: item.createdAt,
    };
  });
  return { content, number, totalPages };
}

export async function getMyPointTransactions(options, token, signal) {
  return (await listMyPointTransactions(options, token, signal)).content;
}

// 하위 호환 별칭
export const getPointHistory = getMyPointTransactions;

export async function getMyRequestedCount(userId, signal) {
  const response = await request("/api/errands/me", undefined, {
    query: { page: 0, size: 1 }, signal, json: integerJson,
  });
  return requestedTotal(response, userId);
}

/**
 * 6. 내 심부름 내역 (GET /api/errands/me/history)
 * Swagger 설명: 내가 요청했거나 수행자로 지정된 심부름을 등록 최신순으로 반환.
 * requesterId는 요청자, performerId는 수행자.
 */
export function getMyErrandsHistory(options = {}, token, signal) {
  return myErrandItems("/api/errands/me/history", false, options, token, signal);
}

export function getMyErrands(options = {}, token, signal) {
  return myErrandItems("/api/errands/me", true, options, token, signal);
}

async function myErrandItems(path, requestedOnly, { page = 0, size = 20 }, token, signal) {
  const [profile, response] = await Promise.all([
    getMyProfile(token, signal),
    request(path, token, { query: { page, size }, signal }),
  ]);
  const items = Array.isArray(response) ? response : response?.content;
  if (!Array.isArray(items)) throw new Error("심부름 내역 응답이 올바르지 않습니다.");
  return items
    .map(normalizeErrand)
    .filter(item =>
      requestedOnly
        ? getErrandRole(item, profile.id) === "requested"
        : getErrandRole(item, profile.id)
    )
    .map(item => ({
      ...item,
      category: item.categoryId == null ? "카테고리 미제공" : `카테고리 ${item.categoryId}`,
      role: getErrandRole(item, profile.id),
      date: item.createdAt ? new Date(item.createdAt).toLocaleDateString("ko-KR") : "",
    }));
}

/**
 * 8. 내가 작성한 게시글 목록 조회
 */
export async function getMyPosts(token, signal, currentUserId, countHint) {
  const accessToken = token ?? (await getValidAccessToken());
  const author = String(currentUserId ?? (await getMyProfile(accessToken, signal)).id);
  const mine = new Map();
  const seen = new Set();
  // A login snapshot can be stale. Use its count only to decide when to ask
  // for a fresh one, never to skip a page by itself.
  let expected = countHint;
  for (let page = 0; ; page += 1) {
    const posts = await listPosts(accessToken, signal, { page, size: 100 });
    let added = 0;
    for (const post of posts) {
      if (!seen.has(post.id)) added += 1;
      seen.add(post.id);
      if (String(post.authorId) === author) mine.set(post.id, post);
    }
    if (posts.length < 100) break;
    if (!added) throw new Error("게시글 페이지가 진행되지 않습니다. 다시 조회해주세요.");
    if (mine.size === expected) {
      let profile;
      try {
        profile = await getMyProfile(accessToken, signal);
      } catch (error) {
        if (signal?.aborted || !isTemporaryReadError(error)) throw error;
      }
      if (profile && profile.id !== author) throw Error("로그인 정보를 다시 확인해주세요.");
      if (profile?.communityPostCount === expected) break;
      // A changed or unavailable count falls back to the original full scan.
      expected = null;
    }
  }
  return [...mine.values()];
}
