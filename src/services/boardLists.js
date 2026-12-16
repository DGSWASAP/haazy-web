import { listPosts } from "./api/community/communityApi";
import { listLostItems } from "./api/lostFound/lostFoundApi";
import { readErrandPage, readErrandPrefix } from "./boardSearch";
import { currentListCache, listKey } from "./listCache";

export const boardPageSize = 12;
export const boardQuery = (kind, page, keyword) =>
  kind === "lost" ? ["items"] : ["board", page, boardPageSize, kind === "errands" ? keyword : ""];
export const exploreQuery = (page, keyword) => ["explore", page, boardPageSize, keyword];

export async function readBoardPage(kind, page, keyword, signal) {
  if (kind === "lost") return listLostItems(undefined, signal);
  if (kind === "community") {
    const items = await listPosts(undefined, signal, { page, size: boardPageSize });
    return { items, more: items.length === boardPageSize };
  }
  const data = await readErrandPage(page, boardPageSize, keyword, signal);
  return { items: data.content, more: page + 1 < data.totalPages };
}

// Only a link that starts a new list visit uses these defaults. History
// navigation restores its own query and subscribes through the screen itself.
export function prepareBoardList(kind) {
  const key = listKey(kind, boardQuery(kind, 0, ""));
  return currentListCache().prepare(kind, key, (signal) => readBoardPage(kind, 0, "", signal));
}

export function prepareExplore() {
  const errands = currentListCache().prepare("errands", listKey("errands", exploreQuery(0, "")),
    (signal) => readErrandPrefix(0, boardPageSize, "", signal));
  const lost = prepareBoardList("lost");
  return () => {
    errands();
    lost();
  };
}
