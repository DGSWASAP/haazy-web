import React, { useLayoutEffect, useRef, useState } from "react";
import { Chat } from "../data";
import "./earlierMessages.css";

// Keep only the open page and the IDs needed to walk forward again.
// Recent messages, the unread cursor and any pending draft stay in Room.
export function useEarlierMessages(id, unavailable, onFailure, orderedHistory) {
  const [page, setPage] = useState(null);
  const before = page?.cursors.at(-1);
  const control = useRef(null);
  useLayoutEffect(() => {
    if (unavailable) {
      setPage(null);
      return;
    }
    if (!before) return;
    const controller = new AbortController();
    const { signal } = controller;
    let reading = false, again = false;
    async function refresh() {
      if (signal.aborted) return;
      if (reading) {
        again = true;
        return;
      }
      reading = true;
      try {
        const rows = await Chat.fetchChatHistoryPage({ conversationId: id, beforeId: before, signal });
        if (!signal.aborted) setPage((current) => current?.cursors.at(-1) === before
          ? { ...current, rows: orderedHistory(rows, current.rows), failed: false }
          : current);
      } catch (error) {
        if (signal.aborted) return;
        if (error.status === 403 || error.status === 404) {
          again = false;
          onFailure({ error, retrying: false });
        } else {
          setPage((current) => current?.cursors.at(-1) === before
            ? { cursors: current.cursors, failed: true }
            : current);
        }
      } finally {
        reading = false;
        if (again) {
          again = false;
          refresh();
        }
      }
    }
    control.current = {
      refresh,
      deleted(message) {
        setPage((current) => current?.rows?.some(row => row.id === message.id)
          ? { ...current, rows: orderedHistory([...current.rows, message]) }
          : current);
      },
    };
    // A direct jump already fetched and validated this page.
    if (!page.rows) refresh();
    return () => {
      control.current = null;
      controller.abort();
    };
  }, [id, before, unavailable, onFailure, orderedHistory]);

  return {
    page, before, control,
    close: () => setPage(null),
    openPage: (cursor, rows) => setPage(current => ({
      cursors: [...(current?.cursors ?? []), cursor], rows,
    })),
    older: (cursor) => setPage({ cursors: [...(page?.cursors ?? []), cursor] }),
    newer: () => setPage({ cursors: page.cursors.slice(0, -1) }),
    retry() {
      setPage({ cursors: page.cursors });
      control.current?.refresh();
    },
  };
}

export function EarlierControls({ earlier, messages, showLatest, searching }) {
  const { page, older, newer, retry } = earlier;
  if (!page && messages.length < Chat.CHAT_RECENT_LIMIT) return null;
  const rows = page?.rows;
  return (
    <div className="history-controls" data-earlier={!!page} role="group" aria-label="이전 대화 탐색">
      {!page ? (
        <>
          {searching && <small>최근 대화에서 검색 중이에요.</small>}
          <button onClick={() => older(messages[0].id)}>이전 대화 보기</button>
        </>
      ) : (
        <>
          {page.failed ? (
            <>
              <small role="alert">이전 대화를 불러오지 못했어요.</small>
              <button onClick={retry}>다시 시도</button>
            </>
          ) : (
            <small role="status">
              {!rows ? "이전 대화를 불러오는 중…" : !rows.length ? "더 이전 대화가 없어요." :
                `이전 대화 ${page.cursors.length}쪽 · ${rows.length}개 · 현재 쪽만 검색`}
            </small>
          )}
          {rows?.length === Chat.CHAT_HISTORY_PAGE_SIZE && (
            <button onClick={() => older(rows[0].id)}>더 이전 대화</button>
          )}
          {page.cursors.length > 1 && <button onClick={newer}>다음 대화</button>}
          <button onClick={showLatest}>최근 대화로 돌아가기</button>
        </>
      )}
    </div>
  );
}
