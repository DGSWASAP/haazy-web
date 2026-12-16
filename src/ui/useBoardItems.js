import { useEffect } from "react";
import { boardQuery, readBoardPage } from "../services/boardLists";
import { useListData } from "./common";

// Lost items arrive newest first (createdAt, id). Reuse the first page for
// previews, then extend the same list if search or paging needs more rows.
export function useBoardItems(kind, page = 0, keyword = "", required = Infinity, progress) {
  const state = useListData(kind, required ? boardQuery(kind, page, keyword) : ["explore-skipped"],
    (signal, reuse) => required ? readBoardPage(kind, page, keyword, signal, reuse, required, progress?.current) : [],
  );
  const lost = kind === "lost" && required > 0;
  const incomplete = lost && state.data?.more && state.data.content.length < required;
  useEffect(() => {
    if (incomplete && !state.refreshError) state.reload();
  }, [incomplete, state.data, state.refreshError]);
  if (incomplete) {
    return state.refreshError ? { error: state.refreshError, reload: state.reload } : { busy: true, prefix: state.data };
  }
  return lost ? { ...state, data: state.data?.content } : state;
}
