import { communityCategoryLabel } from "../../../constants/community";
import { request } from "../api";
import { positiveId } from "../id";
import { requestPhoto } from "../photoResponse";
import { integerJson } from "../integerJson";

export function requestCommunity(path, token, options) {
  return request(path, token, { ...options, json: integerJson });
}

export function isPostPhoto(path, postId) {
  return (
    typeof path === "string" &&
    /^\/community\/posts\/[1-9]\d*\/photos\/[1-9]\d*(?![\s\S])/.test(path) &&
    path.startsWith(`/community/posts/${postId}/photos/`)
  );
}

export async function getCommunityPhoto(postId, path, signal) {
  if (!isPostPhoto(path, positiveId(postId)))
    throw new Error("게시글 사진 주소가 올바르지 않습니다.");
  return requestPhoto(path, undefined, signal, "게시글 사진 응답을 확인하지 못했습니다.");
}

export function normalizePost(post) {
  if (
    !post ||
    post.id == null ||
    typeof post.title !== "string" ||
    typeof post.content !== "string"
  )
    throw new Error("게시글 응답에 id, title, content가 필요합니다.");
  const authorWithdrawn = post.authorWithdrawn === true;
  const authorNickname = authorWithdrawn ? "탈퇴한 회원" : post.authorNickname || post.author?.nickname || post.nickname;
  return {
    id: String(post.id),
    authorId: post.authorId,
    authorNickname,
    authorWithdrawn,
    authorAvatarId: authorWithdrawn ? null : post.authorAvatarId ?? post.author?.avatarId,
    categoryId: post.categoryId,
    title: post.title,
    body: post.content,
    name:
      authorNickname ||
      post.authorName ||
      post.author?.name ||
      post.name ||
      (post.authorId == null ? "작성자 미제공" : `사용자 ${post.authorId}`),
    time: post.createdAt ? new Date(post.createdAt).toLocaleDateString("ko-KR") : "",
    category: communityCategoryLabel(post),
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
  const post = normalizePost(await requestCommunity(`/community/posts/${encodeURIComponent(postId)}`, token, { signal }));
  if (post.id !== String(postId)) throw new Error("요청한 게시글을 확인하지 못했습니다. 다시 조회해주세요.");
  return post;
}
