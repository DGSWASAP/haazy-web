import React, { useState } from "react";
import { MapPin, Plus } from "lucide-react";
import { mergedBoardPage } from "../services/boardOrder";
import { E, L } from "../data";
import {
  Link,
  Title,
  SearchBox,
  Result,
  Empty,
  useData,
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
          {item.location}
        </span>
        <small>{getLostStatusLabel(item)}</small>
      </div>
    </Link>
  );
}
export function Explore() {
  const [q, search] = useState(""),
    [filter, setFilter] = useState("all"),
    [page, setPage] = useState(0),
    size = 12;
  const errands = useData(
    async (signal) => {
      const content = [];
      if (filter === "lost") return { content, more: false };
      for (let n = 0; n <= page; n++) {
        const data = await E.listErrands(
          { page: n, size, keyword: q },
          undefined,
          signal,
        );
        content.push(...data.content);
        if (n + 1 >= data.totalPages) return { content, more: false };
      }
      return { content, more: true };
    },
    [page, q, filter],
  );
  const lost = useData(
    (s) => (filter === "errands" ? [] : L.listLostItems(undefined, s)),
    [filter],
  );
  const found = (lost.data || []).filter((x) =>
    [x.title, x.content, x.location].some((v) => v?.includes(q)),
  );
  const { items, more } = mergedBoardPage(
    errands.data?.content || [],
    found,
    page,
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
            search(v);
            setPage(0);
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
                setFilter(k);
                setPage(0);
              }}
            >
              {n}
            </button>
          ))}
        </div>
      </div>
      <Result state={errands}>
        {() => (
          <Result state={lost}>
            {() =>
              items.length ? (
                <div className="boardtiles">
                  {items.map(({ k, x }) =>
                    k === "errands" ? (
                      <ErrandCard board key={k + x.id} item={x} />
                    ) : (
                      <FoundCard key={k + x.id} item={x} />
                    ),
                  )}
                </div>
              ) : (
                <Empty />
              )
            }
          </Result>
        )}
      </Result>
      <Pager page={page} set={setPage} more={more || errands.data?.more} />
    </>
  );
}
