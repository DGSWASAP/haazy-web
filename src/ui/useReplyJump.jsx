import React, { useCallback, useLayoutEffect, useRef, useState } from "react";
import { Chat } from "../data";
import { canReplyTo } from "../services/chatReply";

const removed = "삭제된 원문으로 이동할 수 없어요.";
const inaccessible = "이 대화방에서 원문을 볼 수 없어요.";

// The room component is keyed by room ID. Never search by quoted text or
// treat a reply reference as permission to read any additional history.
export function useReplyJump({ id, unavailable, messages, earlier, q, search, scroller, follow }) {
  const pending = useRef(null);
  const [state, setState] = useState(null);
  const cancel = useCallback((restore = false) => {
    const request = pending.current;
    request?.controller.abort();
    pending.current = null;
    setState(null);
    if (restore) request?.trigger.focus({ preventScroll: true });
  }, []);

  const observe = useCallback(message => {
    const request = pending.current;
    if (!request || message.chatRoomId !== id || canReplyTo(message)) return;
    if (request.target === message.id || request.source === message.id) {
      cancel();
      setState({ error: removed });
    }
  }, [id, cancel]);

  // Polling can also replace a reply while its original is loading.
  const visible = earlier.page?.rows ?? messages;
  useLayoutEffect(() => {
    const request = pending.current;
    if (!request) return;
    const source = visible.find(row => row.id === request.source);
    if (source?.replyToMessageId !== request.target) {
      cancel();
      setState({ error: source?.contentDeletedAt ? removed : inaccessible });
    }
  }, [visible, cancel]);

  // Manual paging, changing a search and leaving the room supersede the jump.
  useLayoutEffect(() => {
    if (pending.current || unavailable) cancel();
    return () => pending.current?.controller.abort();
  }, [id, earlier.before, q, unavailable, cancel]);

  const open = useCallback(async (message, trigger) => {
    const target = message.replyToMessageId;
    if (!target || unavailable || message.chatRoomId !== id || pending.current?.target === target) return;
    cancel();
    let original = visible.find(row => row.id === target);
    if (!original) {
      // beforeId is exclusive. The target precedes the reply, so target+1
      // fits in a signed BIGINT even at the very end of the ID range.
      const cursor = String(BigInt(target) + 1n);
      const controller = new AbortController();
      const request = { source: message.id, target, trigger, controller };
      pending.current = request;
      setState({ loading: true });
      try {
        const page = await Chat.fetchChatHistoryPage({ conversationId: id, beforeId: cursor, signal: controller.signal });
        if (pending.current !== request || controller.signal.aborted) return;
        original = page.at(-1);
        if (original?.id !== target) return setState({ error: inaccessible });
        if (canReplyTo(original)) earlier.openPage(cursor, page);
      } catch (error) {
        if (pending.current !== request || controller.signal.aborted) return;
        setState({ error: error.status === 403 || error.status === 404 ? inaccessible :
          "원문을 불러오지 못했어요. 인용문을 다시 눌러 주세요." });
        return;
      } finally {
        if (pending.current === request) pending.current = null;
      }
    }
    if (!canReplyTo(original)) return setState({ error: removed });
    follow.current = false;
    if (q) search("");
    setState({ target });
  }, [id, unavailable, visible, earlier.page, q, cancel, follow]);

  useLayoutEffect(() => {
    if (!state?.target) return;
    const panel = scroller.current;
    const row = document.getElementById("message-" + state.target);
    if (!panel?.contains(row)) {
      setState({ error: inaccessible });
      return;
    }
    const rect = row.getBoundingClientRect();
    const offset = Math.max(8, (panel.clientHeight - rect.height) / 2);
    follow.current = false;
    panel.scrollTop += rect.top - panel.getBoundingClientRect().top - offset;
    row.focus({ preventScroll: true });
    row.setAttribute("data-reply-target", "");
    const timer = setTimeout(() => setState(null), 2000);
    return () => {
      clearTimeout(timer);
      row.removeAttribute("data-reply-target");
    };
  }, [state, scroller, follow]);

  return {
    open, cancel, observe,
    onKeyDown(event) {
      if (state?.loading && event.key === "Escape" && !event.defaultPrevented) {
        event.preventDefault();
        cancel(true);
      }
    },
    notice: (state?.loading || state?.error) && !unavailable && (
      <div className="chatnotice reply-jump">
        <span role="status">{state.loading ? "원문을 찾고 있어요…" : state.error}</span>
        <button type="button" onClick={() => cancel(true)}>{state.loading ? "취소" : "닫기"}</button>
      </div>
    ),
  };
}
