import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";

export const MAX_POINT_CHARGE = 2_147_483_647;

export async function searchUsers(email, token, signal) {
  const query = email.trim();
  if (query.length < 2 || query.length > 254) throw new Error("이메일 검색어를 확인해주세요.");
  const normalizedQuery = query.toLowerCase();
  const users = await request("/auth/admin/users", token, {
    query: { email: query },
    signal,
    json: integerJson,
  });
  if (!Array.isArray(users)) throw new Error("회원 검색 결과를 확인할 수 없습니다.");
  return users.map(user => {
    if (
      typeof user?.email !== "string" ||
      !user.email.toLowerCase().includes(normalizedQuery) ||
      typeof user.name !== "string" ||
      !user.name.trim()
    )
      throw new Error("회원 검색 결과를 확인할 수 없습니다.");
    return { id: positiveId(user.id), email: user.email, name: user.name };
  });
}

export function chargeUserPoints(userId, { amount, requestId }, token, signal) {
  if (!Number.isInteger(amount) || amount <= 0 || amount > MAX_POINT_CHARGE)
    throw new Error("충전할 포인트를 확인해주세요.");
  return request(`/auth/admin/users/${positiveId(userId)}/points`, token, {
    method: "POST",
    body: { amount, requestId },
    signal,
  });
}

export async function createUser({ email, password, name, nickname, grade }, token) {
  return validateUser(
    await request("/auth/admin/users", token, {
      method: "POST",
      body: { email, password, name, nickname, grade },
      json: integerJson,
    }),
    email
  );
}
export async function getUser(email, token, signal) {
  return validateUser(
    await request(`/auth/admin/users/${encodeURIComponent(email)}`, token, { signal, json: integerJson }),
    email
  );
}
export async function updateUser(email, { name, nickname, grade }, token) {
  return validateUser(
    await request(`/auth/admin/users/${encodeURIComponent(email)}`, token, {
      method: "PATCH",
      body: { name, nickname, grade },
      json: integerJson,
    }),
    email
  );
}
export function deleteUser(email, token) {
  return request(`/auth/admin/users/${encodeURIComponent(email)}`, token, { method: "DELETE" });
}

function validateUser(user, email) {
  let id;
  try {
    id = positiveId(user?.id);
  } catch {
    id = null;
  }
  if (
    !id ||
    typeof user.email !== "string" ||
    user.email.toLowerCase() !== email.toLowerCase() ||
    typeof user.name !== "string" ||
    typeof user.nickname !== "string" ||
    !["BRONZE", "SILVER", "GOLD", "VIP", "ADMIN"].includes(user.grade)
  )
    throw Object.assign(new Error("서버 응답을 확인할 수 없습니다. 이메일로 다시 조회해주세요."), {
      code: "INVALID_ADMIN_USER_RESPONSE",
    });
  return { ...user, id };
}
