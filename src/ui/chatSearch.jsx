import React, { useLayoutEffect, useRef, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { SearchBox } from "./common";
import "./chatSearch.css";

export function ChatSearch({ query, search, results, scroller, follow, ready }) {
  const [selection, select] = useState(null);
  const composing = useRef(false);
  const active = ready && !!query.trim();
  const count = active ? results.length : 0;
  // Match the displayed row, not its position. A poll can add newer results,
  // remove the old match or shift a whole page without changing the query.
  const index = count && selection?.query === query
    ? results.findIndex(({ message }) => message.id === selection.id)
    : -1;
  if (selection && index < 0) select(null);

  useLayoutEffect(() => {
    if (!selection) return;
    const panel = scroller.current;
    const row = document.getElementById("message-" + selection.id);
    if (!panel?.contains(row)) return;
    row.setAttribute("aria-current", "true");
    const rect = row.getBoundingClientRect();
    const offset = Math.max(6, (panel.clientHeight - rect.height) / 2);
    follow.current = false;
    panel.scrollTop += rect.top - panel.getBoundingClientRect().top - offset;
    return () => row.removeAttribute("aria-current");
  }, [selection, scroller, follow]);

  function move(position) {
    if (position < 0 || position >= count) return;
    select({ query, id: results[position].message.id });
  }
  function navigate(event) {
    if (event.target.tagName !== "INPUT" || event.key !== "Enter" || !count ||
        composing.current || event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
    event.preventDefault();
    move(index <= 0 ? count - 1 : index - 1);
  }
  const older = index < 0 ? count - 1 : index - 1;
  return (
    <div className="chat-filter" onKeyDown={navigate}
      onCompositionStart={() => { composing.current = true; }}
      onCompositionEnd={() => { composing.current = false; }}>
      <SearchBox label="대화 내용 검색" value={query} onChange={search} />
      {active && (
        <div className="chat-matches" role="group" aria-label="현재 목록의 검색 결과">
          <span role="status" aria-atomic="true">
            {index < 0 ? <><span className="sr">검색 결과 </span>{count}개</> :
              <><span className="sr">최신순 </span>{count - index}/{count}</>}
          </span>
          <button type="button" aria-label="이전 검색 결과" title="이전 검색 결과"
            aria-disabled={older < 0} onClick={() => move(older)}>
            <ChevronUp size={18} aria-hidden="true" />
          </button>
          <button type="button" aria-label="다음 검색 결과" title="다음 검색 결과"
            aria-disabled={index < 0 || index + 1 >= count}
            onClick={() => { if (index >= 0) move(index + 1); }}>
            <ChevronDown size={18} aria-hidden="true" />
          </button>
        </div>
      )}
    </div>
  );
}
