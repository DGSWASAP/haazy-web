import { BASE_URL } from "../../constants/api";

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}
export function apiUrl(path, query = {}) {
  if (!BASE_URL) {
    throw new ApiError(
      "API 서버 주소(VITE_API_ORIGIN)에 올바른 HTTP 또는 HTTPS 주소를 설정해주세요.",
      0
    );
  }
  const params = Object.entries(query)
    .filter(([, value]) => value !== undefined && value !== null && value !== "")
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(value)}`)
    .join("&");
  return `${BASE_URL}${path}${params ? `?${params}` : ""}`;
}

export async function sendRequest(
  path,
  token,
  {
    method = "GET",
    body,
    signal,
    authenticated = true,
    query,
    timeoutMs = 10000,
    responseType = "json",
    redirect,
    json = JSON,
  } = {}
) {
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
  const binary = responseType === "blob" || responseType === "bytes";
  const url = apiUrl(path, query);
  const requestBody = body === undefined || isFormData ? body : json.stringify(body);
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (signal?.aborted) abort();
  else signal?.addEventListener("abort", abort, { once: true });
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  try {
    const response = await fetch(url, {
      method,
      redirect: "error",
      cache: "no-store",
      credentials: "omit",
      signal: controller.signal,
      headers: {
        ...(authenticated ? { Authorization: `Bearer ${token}` } : {}),
        ...(body !== undefined && !isFormData ? { "Content-Type": "application/json" } : {}),
      },
      ...(body !== undefined ? { body: requestBody } : {}),
    });
    if (response.ok && responseType === "blob") return await response.blob();
    if (response.ok && responseType === "bytes") {
      const bytes = new Uint8Array(await response.arrayBuffer());
      const type = (response.headers.get("content-type") ?? "").split(";")[0].trim().toLowerCase();
      return { bytes, type, size: bytes.byteLength };
    }
    const text = await response.text();
    let payload = null;
    if (text) {
      try {
        payload = json.parse(text);
      } catch {
        if (response.ok)
          throw new ApiError(
            `서버 응답이 JSON 형식이 아닙니다. (HTTP ${response.status})`,
            response.status
          );
        payload = text;
      }
    }
    if (!response.ok) {
      const fallback = {
        400: "입력값을 확인해주세요.",
        401: "이메일과 비밀번호를 확인하거나 다시 로그인해주세요.",
        403: "이 작업을 수행할 권한이 없습니다.",
        404: "요청한 데이터를 찾을 수 없습니다.",
        409: "이미 처리되었거나 중복된 요청입니다.",
        429: "요청이 너무 많습니다. 잠시 후 다시 시도해주세요.",
        503: "서비스를 일시적으로 사용할 수 없습니다.",
      };
      throw new ApiError(
        payload?.message ||
          fallback[response.status] ||
          `요청에 실패했습니다. (HTTP ${response.status})`,
        response.status,
        payload
      );
    }
    return payload && typeof payload === "object" && Object.hasOwn(payload, "data")
      ? payload.data
      : payload;
  } catch (error) {
    if (timedOut && !signal?.aborted)
      throw Object.assign(new ApiError("요청 시간이 초과되었습니다. 다시 시도해주세요.", 0), {
        code: "REQUEST_TIMEOUT",
      });
    // Expo's native fetch prefixes transport errors, while the RN and web polyfills use TypeError.
    const transportFailed = error?.name === "TypeError" || /^fetch failed:/.test(error?.message);
    if (!controller.signal.aborted && transportFailed)
      throw Object.assign(new ApiError("서버에 연결할 수 없습니다. 네트워크를 확인해주세요.", 0), {
        code: "NETWORK_ERROR",
      });
    throw error;
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener("abort", abort);
  }
}
