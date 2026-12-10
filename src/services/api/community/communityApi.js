import { request } from "../api";
import { positiveId } from "../id";
import { appendPhoto } from "../photoFormData";
import { photoResponseType } from "../photoResponse";
import { validateDraftImage } from "../ai/postDraftApi";
import { integerJson } from "../integerJson";

function requestCommunity(path, token, options) {
  return request(path, token, { ...options, json: integerJson });
}

const id = value => encodeURIComponent(value);
export const COMMUNITY_CONTENT_LIMIT = 10000;
export const COMMUNITY_PHOTO_LIMIT = 5;
const MAX_PHOTO_BYTES = 5 * 1024 * 1024;

function isPostPhoto(path, postId) {
  return (
    typeof path === "string" &&
    /^\/community\/posts\/[1-9]\d*\/photos\/[1-9]\d*(?![\s\S])/.test(path) &&
    path.startsWith(`/community/posts/${postId}/photos/`)
  );
}

export function validateCommunityPhotos(photos) {
  if (photos.length > COMMUNITY_PHOTO_LIMIT)
    throw new Error("사진은 최대 5장까지 첨부할 수 있습니다.");
  const total = photos.reduce((sum, photo) => sum + validateDraftImage(photo).size, 0);
  if (total > MAX_PHOTO_BYTES) throw new Error("첨부 사진의 전체 크기는 5MiB 이하여야 합니다.");
}

export async function getCommunityPhoto(postId, path, signal) {
  if (!isPostPhoto(path, positiveId(postId)))
    throw new Error("게시글 사진 주소가 올바르지 않습니다.");
  const photo = await request(path, undefined, { responseType: photoResponseType, signal });
  if (
    photo?.type !== "image/jpeg" ||
    !Number.isSafeInteger(photo.size) ||
    photo.size <= 0 ||
    photo.size > MAX_PHOTO_BYTES
  ) {
    photo?.close?.();
    throw new Error("게시글 사진 응답을 확인하지 못했습니다.");
  }
  return photo;
}

function validatePost(title, content) {
  if (typeof title !== "string" || !title.trim() || title.length > 100)
    throw new Error("게시글 제목은 1~100자로 입력해주세요.");
  if (typeof content !== "string" || !content.trim() || content.length > COMMUNITY_CONTENT_LIMIT)
    throw new Error("게시글 내용은 1~10,000자로 입력해주세요.");
}
export function normalizePost(post) {
  if (
    !post ||
    post.id == null ||
    typeof post.title !== "string" ||
    typeof post.content !== "string"
  )
    throw new Error("게시글 응답에 id, title, content가 필요합니다.");
  return {
    id: String(post.id),
    authorId: post.authorId,
    categoryId: post.categoryId,
    title: post.title,
    body: post.content,
    name:
      post.authorNickname ||
      post.author?.nickname ||
      post.nickname ||
      post.authorName ||
      post.author?.name ||
      post.name ||
      (post.authorId == null ? "작성자 미제공" : `사용자 ${post.authorId}`),
    time: post.createdAt ? new Date(post.createdAt).toLocaleDateString("ko-KR") : "",
    category: post.categoryName || post.category?.name || `카테고리 ${post.categoryId}`,
    likesCount: post.likesCount ?? post.likeCount,
    commentsCount: post.commentsCount ?? post.commentCount,
    imageUrls: Array.isArray(post.imageUrls)
      ? post.imageUrls.filter(path => isPostPhoto(path, String(post.id)))
      : [],
  };
}
export async function listPosts(token, signal, { page, size } = {}) {
  const data = await requestCommunity("/community/posts", token, { query: { page, size }, signal });
  if (!Array.isArray(data)) throw new Error("게시글 목록이 배열이 아닙니다.");
  return data.map(normalizePost);
}
export async function getPost(postId, token, signal) {
  return normalizePost(await requestCommunity(`/community/posts/${id(postId)}`, token, { signal }));
}
export function createPost(title, content, token, categoryId) {
  if (!Number.isInteger(categoryId) || categoryId < 0)
    throw new Error("카테고리 ID를 입력해주세요.");
  validatePost(title, content);
  return requestCommunity("/community/posts", token, {
    method: "POST",
    body: { categoryId, title, content },
  });
}
export async function createPostWithPhotos(title, content, token, categoryId, photos) {
  if (!Number.isInteger(categoryId) || categoryId < 0)
    throw new Error("카테고리 ID를 입력해주세요.");
  validatePost(title, content);
  validateCommunityPhotos(photos);
  if (!photos.length) throw new Error("첨부할 사진을 선택해주세요.");
  const body = new FormData();
  const post = new Blob([JSON.stringify({ categoryId, title, content })], {
    type: "application/json",
  });
  let result;
  try {
    body.append("post", post, "post.json");
    for (const photo of photos) appendPhoto(body, photo, "photos");
    try {
      result = await requestCommunity("/community/posts/with-photos", token, {
        method: "POST",
        body,
        timeoutMs: 60000,
        redirect: "error",
      });
    } catch (error) {
      if ([405, 415].includes(error?.status))
        throw new Error(
          "현재 서버에서 사진 첨부 등록을 사용할 수 없습니다. 작성 내용은 유지됩니다."
        );
      if (error?.status >= 400 && error.status < 500 && error.status !== 408) throw error;
      throw Object.assign(new Error(UNCERTAIN_CREATE_MESSAGE), { code: "INVALID_CREATE_RESPONSE" });
    }
  } finally {
    post.close?.();
  }
  const valid =
    result &&
    result.id != null &&
    /^[1-9]\d*$/.test(String(result.id)) &&
    Array.isArray(result.imageUrls) &&
    result.imageUrls.length === photos.length &&
    new Set(result.imageUrls).size === photos.length &&
    result.imageUrls.every(path => isPostPhoto(path, String(result.id)));
  if (!valid)
    throw Object.assign(new Error("등록 응답을 확인하지 못했습니다."), {
      code: "INVALID_CREATE_RESPONSE",
    });
  return result;
}

export const UNCERTAIN_CREATE_MESSAGE =
  "등록 결과를 확인하지 못했습니다. 이미 등록됐을 수 있으니 게시글 목록을 먼저 확인해주세요.";

export function isUncertainCreate(error) {
  const status = error?.status;
  return (
    ["INVALID_CREATE_RESPONSE", "SESSION_CHANGED", "REQUEST_TIMEOUT", "NETWORK_ERROR"].includes(
      error?.code
    ) ||
    error?.name === "AbortError" ||
    status === 0 ||
    status === 408 ||
    status >= 500 ||
    (status >= 200 && status < 300)
  );
}

export function updatePost(postId, title, content, token) {
  validatePost(title, content);
  return requestCommunity(`/community/posts/${id(postId)}`, token, {
    method: "PATCH",
    body: { title, content },
  });
}
export function deletePost(postId, token) {
  return requestCommunity(`/community/posts/${id(postId)}`, token, { method: "DELETE" });
}
export function listComments(postId, token, signal) {
  return requestCommunity(`/community/posts/${id(postId)}/comments`, token, { signal });
}
export function createComment(postId, content, token) {
  return requestCommunity(`/community/posts/${id(postId)}/comments`, token, {
    method: "POST",
    body: { content },
  });
}
export function updateComment(postId, commentId, content, token) {
  return requestCommunity(`/community/posts/${id(postId)}/comments/${id(commentId)}`, token, {
    method: "PATCH",
    body: { content },
  });
}
export function deleteComment(postId, commentId, token) {
  return requestCommunity(`/community/posts/${id(postId)}/comments/${id(commentId)}`, token, {
    method: "DELETE",
  });
}
export function listReplies(postId, commentId, token, signal) {
  return requestCommunity(
    `/community/posts/${id(postId)}/comments/${id(commentId)}/replies`,
    token,
    {
      signal,
    }
  );
}
export function createReply(postId, commentId, content, token) {
  return requestCommunity(
    `/community/posts/${id(postId)}/comments/${id(commentId)}/replies`,
    token,
    {
      method: "POST",
      body: { content },
    }
  );
}
export function deleteReply(postId, commentId, replyId, token) {
  return requestCommunity(
    `/community/posts/${id(postId)}/comments/${id(commentId)}/replies/${id(replyId)}`,
    token,
    { method: "DELETE" }
  );
}
export function likePost(postId, token, signal) {
  return requestCommunity(`/community/posts/${id(postId)}/likes`, token, {
    method: "POST",
    signal,
  });
}
export function unlikePost(postId, token, signal) {
  return requestCommunity(`/community/posts/${id(postId)}/likes`, token, {
    method: "DELETE",
    signal,
  });
}
export async function getMyLike(postId, token, signal) {
  const result = await requestCommunity(`/community/posts/${id(postId)}/likes/me`, token, {
    signal,
  });
  if (typeof result?.likedByMe !== "boolean")
    throw new Error("내 좋아요 상태를 확인하지 못했습니다.");
  return result.likedByMe;
}
export async function getLikeCount(postId, token, signal) {
  const result = await requestCommunity(`/community/posts/${id(postId)}/likes/count`, token, {
    signal,
  });
  if (!Number.isSafeInteger(result?.count) || result.count < 0)
    throw new Error("좋아요 수를 확인하지 못했습니다.");
  return { count: result.count };
}
