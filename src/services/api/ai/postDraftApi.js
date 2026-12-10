import { ApiError, request } from "../api";
import { appendPhoto } from "../photoFormData";

export function validateDraftImage(image) {
  const type = image?.file?.type || image?.mimeType;
  const size = image?.file?.size ?? image?.fileSize;
  if (
    !image?.uri ||
    !["image/jpeg", "image/png"].includes(type) ||
    !Number.isSafeInteger(size) ||
    size <= 0 ||
    size > 5 * 1024 * 1024 ||
    !image.file
  )
    throw new Error(
      "5MiB 이하의 JPEG 또는 PNG 사진을 선택해주세요. 크기를 확인할 수 없는 사진은 사용할 수 없습니다."
    );
  return { type, size };
}

export async function generatePostDraft(image, postType, context, token, signal) {
  validateDraftImage(image);
  if (
    !["COMMUNITY", "LOST", "FOUND", "ERRAND"].includes(postType) ||
    typeof context !== "string" ||
    context.length > 1000
  )
    throw new Error("게시글 유형과 추가 설명(최대 1,000자)을 확인해주세요.");
  const body = new FormData();
  appendPhoto(body, image);
  const draft = await request("/api/ai/post-drafts", token, {
    method: "POST",
    body,
    query: { postType, context },
    signal,
    // 서버는 첫 응답과 언어 재시도를 포함해 브라우저에서 65초를 기다리도록 설계한다.
    timeoutMs: 65000,
  });
  if (
    !draft ||
    typeof draft.title !== "string" ||
    !draft.title.trim() ||
    draft.title.length > 100 ||
    typeof draft.content !== "string" ||
    !draft.content.trim() ||
    draft.content.length > 2000
  )
    throw new ApiError("AI 초안 응답이 올바르지 않습니다. 기존 글은 유지됩니다.", 502);
  return { title: draft.title.trim(), content: draft.content.trim() };
}

export function draftErrorMessage(error) {
  return (
    {
      401: "로그인이 만료되었거나 계정이 변경되었습니다. 다시 로그인해주세요.",
      413: "사진이 너무 큽니다. 5MiB 이하 사진을 선택해주세요.",
      422: "AI가 이 사진을 처리하지 못했습니다. 다른 사진을 선택해주세요.",
      429: "요청이 많습니다. 10초 이상 기다린 뒤 다시 시도해주세요.",
      503: "AI 서비스를 사용할 수 없습니다. 잠시 후 다시 시도해주세요.",
      504: "AI 응답 시간이 초과되었습니다. 잠시 후 다시 시도해주세요.",
    }[error.status] ||
    error.message ||
    "초안을 만들지 못했습니다. 기존 글은 유지됩니다."
  );
}
