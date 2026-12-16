import { request } from "../api";
import { positiveId } from "../id";
import { integerJson } from "../integerJson";
import { isPageRequest, matchesPage } from "../pagination";
import { requestPhoto } from "../photoResponse";

const root = "/api/admin/community";
const size = 20;
const text = (value) => typeof value === "string" && value.trim();
const instant = (value) => text(value) && Number.isFinite(Date.parse(value));

function invalid() {
  throw new Error("게시글 검토 정보를 확인하지 못했습니다.");
}

function record(entry, expectedPostId) {
  const notice = entry?.notice;
  if (!notice || !text(notice.rule) || !text(notice.reason) || !instant(notice.createdAt) ||
      typeof entry.canRestore !== "boolean") invalid();
  const postId = positiveId(notice.postId);
  if (expectedPostId && postId !== expectedPostId) invalid();
  const restored = notice.restoredAt != null;
  if (restored
    ? !instant(notice.restoredAt) || !text(notice.restoreReason) || entry.canRestore
    : notice.restoreReason != null || entry.restoredBy != null) invalid();
  return {
    id: positiveId(notice.id), postId, rule: notice.rule, reason: notice.reason,
    hiddenBy: positiveId(entry.hiddenBy), createdAt: notice.createdAt,
    restoredAt: notice.restoredAt, restoreReason: notice.restoreReason,
    restoredBy: restored ? positiveId(entry.restoredBy) : null,
  };
}

async function inspect(postId, signal) {
  try {
    const post = await request(root + "/posts/" + postId, undefined, { signal, json: integerJson });
    if (!text(post?.title) || typeof post.content !== "string" || typeof post.hidden !== "boolean" ||
        !Array.isArray(post.photoIds)) invalid();
    const photoIds = post.photoIds.map(positiveId);
    if (new Set(photoIds).size !== photoIds.length) invalid();
    return { title: post.title, content: post.content, hidden: post.hidden, photoIds };
  } catch (error) {
    // The history may outlive the original post.
    if (error.status === 404) return null;
    throw error;
  }
}

export async function readPostHistory(id, page, signal) {
  if (!isPageRequest(page, size)) invalid();
  const postId = id == null ? undefined : positiveId(id);
  const [result, post] = await Promise.all([
    request(root + "/moderation", undefined, {
      query: { page, size, postId }, signal, json: integerJson,
    }),
    postId ? inspect(postId, signal) : null,
  ]);
  if (!matchesPage(result, page, size) || typeof result.hasNext !== "boolean" ||
      result.content.length > size) invalid();
  const content = result.content.map(item => record(item, postId));
  if (new Set(content.map(item => item.id)).size !== content.length) invalid();
  return { post, page, content, more: result.hasNext };
}

export function readReviewPhoto(postId, photoId, signal) {
  return requestPhoto(root + "/posts/" + positiveId(postId) + "/photos/" + positiveId(photoId),
    undefined, signal, "검토용 사진을 확인하지 못했습니다.");
}
