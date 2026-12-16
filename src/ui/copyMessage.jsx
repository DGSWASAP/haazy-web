import React, { useLayoutEffect, useRef, useState } from "react";
import { useApp } from "./common";

function ManualCopy({ text, close }) {
  const dialog = useRef(null);
  const source = useRef(null);
  useLayoutEffect(() => {
    const el = dialog.current;
    el.showModal();
    source.current.focus();
    source.current.select();
    return () => el.close();
  }, []);
  return (
    <dialog ref={dialog} className="copy-dialog" aria-label="메시지 직접 복사"
      onCancel={(event) => { event.preventDefault(); close(); }}>
      <p>자동으로 복사할 수 없어요. 선택한 원문을 직접 복사해 주세요.</p>
      <textarea ref={source} rows={4} readOnly aria-label="메시지 원문" value={text}
        onFocus={(event) => event.currentTarget.select()} />
      <button type="button" onClick={close}>닫기</button>
    </dialog>
  );
}

export const CopyMessage = React.memo(function CopyMessage({ id, text }) {
  const { announce } = useApp();
  const [state, setState] = useState(null);

  async function copy(event) {
    if (state) return;
    const button = event.currentTarget;
    setState("pending");
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      if (button.isConnected) setState("manual");
      return;
    }
    // The button is keyed by the original text. A late result must not
    // announce a copy in a different room or after the message was replaced.
    if (!button.isConnected) return;
    setState(null);
    announce("메시지를 복사했어요.");
  }

  return (
    <>
      <button type="button" className="copy-message" aria-label="메시지 복사"
        aria-describedby={"message-" + id} aria-disabled={state === "pending" || undefined}
        onClick={copy}>
        {state === "pending" ? "복사 중" : "복사"}
      </button>
      {state === "manual" && <ManualCopy text={text} close={() => setState(null)} />}
    </>
  );
});
