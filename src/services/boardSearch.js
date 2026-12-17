import { isWithdrawnAuthor } from "./withdrawnAuthors";
import { listErrands } from "./api/errand/errandApi";

export function matchesBoardText(item, query) {
  const term = query.trim().toLowerCase();
  const name = isWithdrawnAuthor(item) ? "탈퇴한 회원" : item.name;
  return !term || [item.title, item.body, item.content, item.location, name].some(
    (text) => typeof text === "string" && text.toLowerCase().includes(term),
  );
}

// Changing the query releases its list subscription and cancels this short delay.
export async function readErrandPage(page, size, keyword, signal) {
  if (page === 0 && keyword) {
    await new Promise((resolve) => {
      const timer = setTimeout(finish, 200);
      function finish() {
        clearTimeout(timer);
        signal.removeEventListener("abort", finish);
        resolve();
      }
      signal.addEventListener("abort", finish, { once: true });
    });
    signal.throwIfAborted();
  }
  return listErrands({ page, size, keyword }, undefined, signal);
}

// Offset pages can overlap when a new errand is posted between two reads.
// Keep the next API page separate from the page of distinct cards being shown.
export async function readErrandPrefix(page, size, keyword, signal, previous) {
  if (previous && !previous.more) return previous;
  const rows = new Map(previous?.content.map(item => [item.id, item]));
  let nextPage = previous?.nextPage ?? 0;
  let more = true;
  while (more && rows.size < (page + 1) * size) {
    const data = await readErrandPage(nextPage, size, keyword, signal);
    const before = rows.size;
    for (const item of data.content) rows.set(item.id, item);
    nextPage += 1;
    more = nextPage < data.totalPages;
    if (rows.size === before && (more || data.content.length))
      throw Error("심부름 목록이 반복돼요. 잠시 후 다시 시도해주세요.");
  }
  return { content: [...rows.values()], more, nextPage };
}
