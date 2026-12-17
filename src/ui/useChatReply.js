import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { Chat } from "../data";
import { canReplyTo, matchesReply } from "../services/chatReply";

// The preview is local to this room. Synchronously invalidate the reference
// too, so a pending lookup or a legacy photo upload cannot send an old quote.
export function useChatReply(editor, recent, earlier) {
  const [reply, setReply] = useState(null);
  const current = useRef(null);
  const clearReply = useCallback(() => {
    current.current = null;
    setReply(null);
  }, []);
  const startReply = useCallback((message, excerpt) => {
    const input = editor.current;
    if (!canReplyTo(message) || !input || input.readOnly || input.disabled) return;
    const target = { id: message.id, room: message.chatRoomId, revision: message.revision, excerpt };
    current.current = target;
    setReply(target);
    input.focus();
  }, [editor]);
  const observeReply = useCallback(message => {
    const target = current.current;
    if (target && target.id === message.id && target.room === message.chatRoomId &&
        message.revision >= target.revision && !matchesReply(target, message)) clearReply();
  }, [clearReply]);

  useLayoutEffect(() => {
    if (!reply) return;
    const row = recent.find(m => m.id === reply.id) ?? earlier?.find(m => m.id === reply.id);
    if (!matchesReply(reply, row)) clearReply();
  }, [reply, recent, earlier, clearReply]);

  // A text quotation has no server-side reference. Check the original as
  // close to submission as possible, including after a separate legacy upload.
  async function checkReply(signal, onDeleted) {
    if (!reply) return;
    if (current.current === reply) {
      let rows;
      try {
        rows = await Chat.lookupChatMessages(reply.room, [reply.id], signal);
      } catch (error) {
        if (signal.aborted) return;
        if (error.status !== 403 && error.status !== 404)
          throw new Error("답장할 메시지를 확인하지 못했어요. 잠시 후 다시 시도해 주세요.");
      }
      if (signal.aborted) return;
      const latest = rows?.[0];
      if (current.current === reply && matchesReply(reply, latest)) return;
      if (latest && !canReplyTo(latest)) onDeleted(latest);
      if (current.current === reply) clearReply();
    }
    throw new Error("답장할 메시지가 변경되었거나 삭제되어 전송하지 않았어요.");
  }

  return { reply, startReply, clearReply, observeReply, checkReply };
}
