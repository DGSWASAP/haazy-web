import React from "react";
import { MapPin, Plus } from "lucide-react";
import { mergedBoardPage } from "../services/boardOrder";
import { matchesBoardText, readErrandPage } from "../services/boardSearch";
import { L } from "../data";
import {
  Link,
  Title,
  SearchBox,
  Empty,
  useListData,
  useBoardView,
  useBoardPaging,
  Pager,
  date,
} from "./common";
import { getLostStatusLabel } from "../constants/lostFound";
import { ErrandCard, ItemPicture } from "./home";

export function FoundCard({ item }) {
  const photo = item.photos?.[0];
  return (
    <Link className="offer foundcard" to={"/lost/" + item.id}>
      <div className="offerimg">
        <ItemPicture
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
        <span className="offerloc">
          <MapPin size={13} />
          <span>{item.location}</span>
        </span>
        <small>{getLostStatusLabel(item)}</small>
      </div>
    </Link>
  );
}
export function Explore() {
  const [{q, filter, page}, update] = useBoardView({q:"", filter:"all", page:0});
  const size = 12;
  const keyword = q.trim();
  const errandQuery = (n) => ["explore", n, size, keyword];
  const errands = useListData("errands", filter === "lost" ? ["explore-skipped"] : errandQuery(page),
    async (signal, reuse) => {
      if (filter === "lost") return { content: [], more: false };
      // The merged order needs every preceding errand, including on a direct return.
      const previous = page > 0 ? reuse(errandQuery(page - 1)) : undefined;
      if (previous && !previous.more) return previous;
      const content = previous ? [...previous.content] : [];
      for (let n = previous ? page : 0; n <= page; n++) {
        const data = await readErrandPage(n, size, keyword, signal);
        content.push(...data.content);
        if (n + 1 >= data.totalPages) return { content, more: false };
      }
      return { content, more: true };
    },
  );
  const lost = useListData("lost", filter === "errands" ? ["explore-skipped"] : ["items"],
    (s) => (filter === "errands" ? [] : L.listLostItems(undefined, s)),
  );
  const found = (lost.data || []).filter((x) => matchesBoardText(x, q));
  const incomplete = errands.error || lost.error;
  const busy = errands.busy || lost.busy;
  const sources = [
    { key: "errands", name: "심부름", state: errands },
    { key: "lost", name: "분실물", state: lost },
  ].filter((source) => filter === "all" || source.key === filter);
  const waiting = sources.filter(({ state }) => state.busy).map(({ name }) => name).join("과 ");
  const [list, turn] = useBoardPaging(page, busy, update);
  const { items, more } = mergedBoardPage(
    errands.data?.content || [],
    found,
    incomplete ? 0 : page,
    size,
  );
  return (
    <>
      <Title
        title="전체보기"
        action={
          <Link to="/write" className="primary">
            <Plus size={16} />
            등록하기
          </Link>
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
