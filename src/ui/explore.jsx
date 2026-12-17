import { ListAuthor } from "./withdrawnAuthor";
import React from "react";
import { MapPin, Plus } from "lucide-react";
import { boardPageSize, exploreQuery } from "../services/boardLists";
import { mergedBoardPage } from "../services/boardOrder";
import { matchesBoardText, readErrandPrefix } from "../services/boardSearch";
import { L } from "../data";
import { useBoardItems } from "./useBoardItems";
import {
  Link,
  Title,
  SearchBox,
  ListRefresh,
  Empty,
  useListData,
  useBoardView,
  useBoardPaging,
  Pager,
} from "./common";
import { getLostStatusLabel } from "../constants/lostFound";
import { useImageVisibility } from "./useImageVisibility";
import { ErrandCard, ItemPicture } from "./home";

export const FoundCard = React.memo(function FoundCard({ item }) {
  const photo = item.photos?.[0];
  const image = useImageVisibility(photo?.id);
  return (
    <Link className="offer foundcard" to={"/lost/" + item.id} onFocus={image.reveal}>
      <div className="offerimg" ref={image.ref}>
        <ItemPicture
          ready={image.ready}
          kind={item.type === "FOUND" ? "found" : "lost"}
          url={photo?.id ? item.id + "/" + photo.id : null}
          load={(s) => L.getLostPhoto(item.id, photo.id, undefined, s)}
        />
      </div>
      <div className="offerbody">
        <span className="availability">
          {item.type === "FOUND" ? "습득물" : "분실물"}
        </span>
        <h3>{item.title}</h3>
        <ListAuthor item={item} />
        <span className="offerloc">
          <MapPin size={13} />
          <span>{item.location}</span>
        </span>
        <small>{getLostStatusLabel(item)}</small>
      </div>
    </Link>
  );
});
function useExploreLost(required) {
  const [preview, show] = React.useState(null);
  // The same list subscription survives page turns. Give an extension the
  // latest window, and never let a partial list answer a search.
  const progress = React.useRef(null);
  React.useLayoutEffect(() => {
    progress.current = Number.isFinite(required) && required > 0 ? { required, show } : null;
  }, [required]);
  const state = useBoardItems("lost", 0, "", required, progress);
  // This window belongs only to this view and this in-flight prefix.
  const current = preview && !preview.signal.aborted && state.prefix === preview.source;
  React.useEffect(() => {
    if (preview && !current) show(null);
  }, [preview, current]);
  return current && preview.items.length >= required ? { data: preview.items, refreshing: true } : state;
}

export function Explore() {
  const [{q, filter, page}, update] = useBoardView({q:"", filter:"all", page:0});
  const size = boardPageSize;
  const keyword = q.trim();
  const errandQuery = (n) => exploreQuery(n, keyword);
  const errands = useListData("errands", filter === "lost" ? ["explore-skipped"] : errandQuery(page),
    async (signal, reuse) => {
      if (filter === "lost") return { content: [], more: false };
      // The merged order needs every preceding errand, including on a direct return.
      const previous = page > 0 ? reuse(errandQuery(page - 1)) : undefined;
      return readErrandPrefix(page, size, keyword, signal, previous);
    },
  );
  // One extra row establishes whether the next page exists.
  const required = keyword ? Infinity : (page + 1) * size + 1;
  const lost = useExploreLost(filter === "errands" ? 0 : required);
  const incomplete = errands.error || lost.error;
  const busy = errands.busy || lost.busy;
  const sources = [
    { key: "errands", name: "심부름", state: errands },
    { key: "lost", name: "분실물", state: lost },
  ].filter((source) => filter === "all" || source.key === filter);
  const waiting = sources.filter(({ state }) => state.busy).map(({ name }) => name).join("과 ");
  const [list, turn] = useBoardPaging(page, busy, update);
  const { items, more } = busy ? { items: [], more: false } : mergedBoardPage(
    errands.data?.content || [],
    keyword ? (lost.data || []).filter((x) => matchesBoardText(x, keyword)) : lost.data || [],
    incomplete ? 0 : page,
    size,
  );
  return (
    <>
      <Title
        title="전체보기"
        action={
          <div className="explore-actions">
            <ListRefresh lists={sources.map(({ state }) => state)} label="전체보기 목록 새로고침" />
            <Link to="/write" className="primary">
              <Plus size={16} />
              등록하기
            </Link>
          </div>
        }
      />
      <div className="browsebar">
        <SearchBox
          value={q}
          onChange={(v) => {
            update({q:v, page: v.trim() === keyword ? page : 0});
          }}
          placeholder="심부름과 분실물 검색"
        />
        <div className="seg">
          {[
            ["all", "전체"],
            ["errands", "심부름"],
            ["lost", "분실물"],
          ].map(([k, n]) => (
            <button
              key={k}
              aria-pressed={filter === k}
              onClick={() => {
                update({filter:k, page:0});
              }}
            >
              {n}
            </button>
          ))}
        </div>
      </div>
      {waiting && <div className="state" role="status">{waiting} 불러오는 중…</div>}
      {sources.map(({ key, name, state }) => {
        if (!state.error && !state.refreshError) return null;
        const messageId = "explore-error-" + key;
        return (
          <div key={key} className={state.error ? "state" : "actions"} role={state.error ? "alert" : "status"}>
            {state.error
              ? <span id={messageId}>{name} 목록을 불러오지 못했어요.</span>
              : <small id={messageId}>{name} 새로고침에 실패했어요.</small>}
            <button aria-describedby={messageId} onClick={state.reload}>다시 시도</button>
          </div>
        );
      })}
      {!busy && (!incomplete || items.length > 0) && (
        <h2 className="sr" aria-live="polite" aria-atomic="true">
          {keyword || filter !== "all" ? "검색 결과" : "게시글 목록"} · {incomplete ? 1 : page + 1}페이지에 {items.length}개
        </h2>
      )}
      {!busy && (items.length ? (
        <>
          {incomplete && <p>불러온 글 중 최신 글만 표시하고 있어요.</p>}
          <div className="boardtiles" ref={list}>
            {items.map(({ k, x }) =>
              k === "errands" ? (
                <ErrandCard board key={k + x.id} item={x} />
              ) : (
                <FoundCard key={k + x.id} item={x} />
              ),
            )}
          </div>
        </>
      ) : !incomplete && <Empty>{q.trim() ? "검색 결과가 없어요." : undefined}</Empty>)}
      {!incomplete && !busy && (
        <Pager page={page} set={turn} more={more || errands.data?.more} />
      )}
    </>
  );
}
