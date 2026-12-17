// /errands/me is scoped to the requester. The first row alone is not a count.
export function requestedTotal(result, userId) {
  const total = result?.totalElements;
  if (
    !Number.isSafeInteger(total) || total < 0 ||
    (result.number ?? result.page) !== 0 || result.size !== 1 ||
    !Array.isArray(result.content) || result.content.length !== Math.min(1, total) ||
    result.content.some(row => String(row?.requesterId) !== String(userId))
  ) throw Error("요청한 심부름 수를 확인하지 못했어요.");
  return total;
}

export function postTotal(community, requested) {
  if (!Number.isSafeInteger(community) || !Number.isSafeInteger(requested)) return null;
  const total = community + requested;
  return Number.isSafeInteger(total) ? total : null;
}

// History mixes requests and assignments. Read until the visible page and
// one more match are known, keeping the cursor only for this mounted list.
export function completedPages(userId, readHistory) {
  const seen = new Set();
  const completed = [];
  let next = 0;
  return async ({ page, size }, token, signal) => {
    const end = (page + 1) * size;
    while (next !== null && completed.length <= end) {
      signal.throwIfAborted();
      const batch = await readHistory({ page: next, size: 100 }, token, signal);
      signal.throwIfAborted();
      const more = next + 1 < batch.totalPages;
      const before = seen.size;
      for (const item of batch.content) {
        if (seen.has(item.id)) continue;
        seen.add(item.id);
        if (String(item.performerId) === String(userId) && item.status === "COMPLETED")
          completed.push(item);
      }
      if (more && seen.size === before) throw Error("활동 내역을 더 불러오지 못했어요.");
      next = more ? next + 1 : null;
    }
    return {
      page, content: completed.slice(page * size, end),
      hasNext: completed.length > end, totalPages: Math.ceil(completed.length / size),
    };
  };
}
