import { listPosts } from "./api/community/communityApi";
import { currentListCache } from "./listCache";

export const communityPageSize = 12;

export const communityBoardQuery = (page) => ["board", page, communityPageSize, ""];

export async function readCommunityBoard(page, signal) {
  const items = await listPosts(undefined, signal, { page, size: communityPageSize });
  return { items, more: items.length === communityPageSize };
}

export function prepareCommunityBoard() {
  const key = JSON.stringify(["community", ...communityBoardQuery(0)]);
  return currentListCache().prepare("community", key, signal => readCommunityBoard(0, signal));
}
