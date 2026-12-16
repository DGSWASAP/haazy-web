import { E, Safety } from "../data";
import { positiveId } from "./api/id";

// A recommendation is a read. POST /:id/random-match instead selects an applicant
// for an errand owned by the current user.
async function readPages(load, token, signal, visit) {
  const seen = new Set();
  let pages = 1;
  for (let page = 0; page < pages; page++) {
    signal.throwIfAborted();
    const result = await load({ page, size: 100 }, token, signal);
    signal.throwIfAborted();
    const { content, number, totalPages, hasNext } = result;
    if ((number ?? result.page) !== page ||
        (hasNext !== undefined && hasNext !== (page + 1 < totalPages))) {
      throw Error("추천에 필요한 목록을 확인하지 못했어요. 다시 시도해 주세요.");
    }
    // Bound the traversal to the original page count even if new posts arrive.
    pages = page === 0 ? totalPages : Math.min(pages, totalPages);
    const before = seen.size;
    for (const item of content) {
      seen.add(positiveId(item.id ?? item.userId));
      visit(item);
    }
    if (content.length && seen.size === before) {
      throw Error("목록이 반복돼요. 잠시 후 다시 시도해 주세요.");
    }
  }
}

function recruiting(item) {
  return item.status === "MATCHING" && (item.workflowStatus ?? "MATCHING") === "MATCHING" &&
    item.performerId == null;
}

export async function recruitingDetail({ id, requesterId }, token, signal) {
  signal.throwIfAborted();
  try {
    const item = await E.getErrand(id, token, signal);
    signal.throwIfAborted();
    if (!recruiting(item) || positiveId(item.requesterId) !== positiveId(requesterId)) return null;
    if (!item.title.trim() || (item.content != null && typeof item.content !== "string"))
      throw Error("심부름 내용을 확인하지 못했어요. 다시 시도해 주세요.");
    return item;
  } catch (error) {
    if (error.status !== 404) throw error;
    return null;
  }
}

export async function recommendErrand(userId, token, signal) {
  const excluded = new Set([positiveId(userId)]);
  const applied = new Set();
  await Promise.all([
    readPages(Safety.listBlockedUsers, token, signal, member => excluded.add(member.userId)),
    readPages(E.listMyErrandApplications, token, signal, application => {
      if (application.status === "APPLIED") applied.add(application.errandId);
    }),
  ]);

  const candidates = new Map();
  await readPages(E.listErrands, token, signal, item => {
    const { id } = item;
    if (!recruiting(item) || item.requesterId == null || applied.has(id)) {
      candidates.delete(id);
      return;
    }
    const requesterId = positiveId(item.requesterId);
    if (excluded.has(requesterId)) candidates.delete(id);
    else candidates.set(id, requesterId);
  });

  // Offset pages can overlap. Sample unique ids without replacement, dropping
  // posts that disappeared or closed while we were reading the other pages.
  const ids = [...candidates.keys()];
  while (ids.length) {
    const index = Math.floor(Math.random() * ids.length);
    const id = ids[index];
    ids[index] = ids.at(-1);
    ids.pop();
    const item = await recruitingDetail({ id, requesterId: candidates.get(id) }, token, signal);
    if (item) return item;
  }
  return null;
}
