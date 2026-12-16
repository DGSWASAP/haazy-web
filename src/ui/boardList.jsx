import React from "react";
import { Pencil, HandHelping, MessagesSquare, ScanSearch } from "lucide-react";
import { L } from "../data";
import { communityBoardQuery, communityPageSize, readCommunityBoard } from "../services/communityBoard";
import { matchesBoardText, readErrandPage } from "../services/boardSearch";
import {
  Link, Row, Empty, Title, SearchBox, Pager, Result, useListData, useBoardView, useBoardPaging,
} from "./common";
import { ErrandCard, PostRow } from "./home";
import { FoundCard } from "./explore";
import { boardConfig } from "./boardConfig";

export default function BoardList({ kind }) {
  if (kind === "write")
    return (
      <>
        <Title title="글쓰기" />
        <div className="panel">
          {[
            [MessagesSquare, "community", "커뮤니티 글"],
            [HandHelping, "errands", "심부름 요청"],
            [ScanSearch, "lost", "분실·습득물 등록"],
          ].map(([icon, k, n]) => (
            <Row key={k} icon={icon} to={"/" + k + "/new"} title={n} />
          ))}
        </div>
      </>
    );
  return <List kind={kind} />;
}

function List({ kind }) {
  const [{page, q, type}, update] = useBoardView({page:0, q:"", type:""});
  const size = communityPageSize;
  const keyword = q.trim();
  const query = kind === "community" ? communityBoardQuery(page)
    : kind === "lost" ? ["items"] : ["board", page, size, keyword];
  const state = useListData(kind, query,
    async (s) => {
      if (kind === "community") return readCommunityBoard(page, s);
      if (kind === "errands") {
        const d = await readErrandPage(page, size, keyword, s);
        return { items: d.content, more: page + 1 < d.totalPages };
      }
      return L.listLostItems(undefined, s);
    },
  );
  const [list, turn] = useBoardPaging(page, state.busy, update);
  return (
    <>
      <Title
        title={boardConfig[kind].title}
        action={
          <Link to={"/" + kind + "/new"} className="primary">
            <Pencil size={17} /> 글쓰기
          </Link>
        }
      />
      <div className="tools">
        <SearchBox
          value={q}
          onChange={(v) => {
            update({page: kind === "community" || v.trim() === keyword ? page : 0, q:v});
          }}
          placeholder={
            kind === "community"
              ? "현재 페이지 게시글 검색"
              : kind === "lost"
                ? "제목·내용·장소 검색"
                : "제목 또는 키워드로 검색"
          }
        />
        {kind === "lost" && (
          <select
            aria-label="분실·습득 유형"
            value={type}
            onChange={(e) => update({type:e.target.value})}
          >
            <option value="">전체</option>
            <option value="LOST">분실물</option>
            <option value="FOUND">습득물</option>
          </select>
        )}
      </div>
      <Result state={state}>
        {(data) => {
          const { items, more } = kind === "lost" ? { items: data, more: false } : data;
          const rows = items.filter(
            (x) => (!type || x.type === type) && (kind === "errands" || matchesBoardText(x, q)),
          );
          return (
            <>
              <h2 className="sr" aria-live="polite" aria-atomic="true">
                {keyword || type ? "검색 결과" : "게시글 목록"} · {page + 1}페이지에 {rows.length}개
              </h2>
              {rows.length ? (
                <div
                  ref={list}
                  className={
                    kind === "community" ? "panel communitylist" : "boardtiles"
                  }
                >
                  {rows.map((x) =>
                    kind === "community" ? (
                      <PostRow key={x.id} p={x} />
                    ) : kind === "errands" ? (
                      <ErrandCard key={x.id} item={x} deferPhoto />
                    ) : (
                      <FoundCard key={x.id} item={x} />
                    ),
                  )}
                </div>
              ) : (
                <Empty>{q.trim() || type ? "검색 결과가 없어요." : undefined}</Empty>
              )}
              <Pager page={page} set={turn} more={more} />
            </>
          );
        }}
      </Result>
    </>
  );
}
