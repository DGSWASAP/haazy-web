import React, { useLayoutEffect, useRef, useState } from "react";
import { getSession, getSessionRevision } from "../services/session";
import { Feedback, useTask } from "./common";

function DraftDialog({ proposal, accept, cancel }) {
  const dialog = useRef(null);
  const { result, photo, number, context } = proposal;
  useLayoutEffect(() => {
    const el = dialog.current;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog className="draft-dialog" ref={dialog} aria-labelledby="draft-dialog-title"
      onCancel={(event) => { event.preventDefault(); cancel(); }}>
      <h2 id="draft-dialog-title">{result ? "AI 초안 검토" : "외부 AI 전송"}</h2>
      <div className="draft-body" tabIndex={0}>
        {result ? (
          <>
            <h3>{result.title}</h3>
            <p>{result.content}</p>
            <small>적용하면 작성 중인 제목과 내용만 바뀝니다.</small>
          </>
        ) : (
          <>
            <p>선택한 사진 한 장과 추가 설명을 서버로 보내 외부 AI로 초안을 만듭니다. 개인정보가 포함된 사진이나 설명은 보내지 마세요.</p>
            <p><strong>{number}번 사진</strong> {photo.file.name}</p>
            {context && <p><strong>추가 설명</strong> {context}</p>}
            <small>결과를 검토한 뒤 적용 여부를 결정할 수 있어요.</small>
          </>
        )}
      </div>
      <div className="actions">
        <button type="button" onClick={cancel}>취소</button>
        <button type="button" className="primary" onClick={accept}>
          {result ? "초안 적용" : "동의하고 생성"}
        </button>
      </div>
    </dialog>
  );
}

export function PostDraft({ photos, postType, context, setContext, title, content, disabled, request, generate, apply }) {
  const task = useTask();
  const [selected, select] = useState(null);
  const [proposal, present] = useState(null);
  const photo = photos.find((entry) => entry.key === selected) ?? photos[0];
  const number = photos.indexOf(photo) + 1;
  const trigger = useRef(null);
  const wasActive = useRef(false);
  useLayoutEffect(() => {
    const active = !!proposal || task.busy;
    if (!active && wasActive.current && document.activeElement === document.body)
      trigger.current?.focus();
    wasActive.current = active;
  }, [proposal, task.busy]);

  function dismiss() {
    present(null);
    request.cancel();
  }

  function accept() {
    present(null);
    // Recheck the source on both sides of the request. The editor also
    // aborts on input, so changing a field back cannot revive an old result.
    if (disabled || task.busy || proposal.photo !== photo || proposal.postType !== postType ||
        proposal.context !== context || proposal.title !== title || proposal.content !== content ||
        proposal.signal?.aborted || getSession()?.revision !== proposal.revision) return;
    if (proposal.result) {
      request.cancel();
      apply(proposal.result);
      return;
    }
    task.run(async () => {
      const signal = request.start();
      try {
        const result = await generate(proposal, signal);
        if (!signal.aborted && getSession()?.revision === proposal.revision)
          present({ ...proposal, signal, result });
      } catch (error) {
        if (!signal.aborted) throw error;
      }
    });
  }

  return (
    <details className="extra" onToggle={(event) => {
      if (!event.currentTarget.open) dismiss();
    }}>
      <summary>사진으로 AI 초안 작성</summary>
      <div className="draft-fields">
        {photos.length > 1 && (
          <label className="field">
            AI에 보낼 사진
            <select value={photo.key} disabled={disabled} onChange={(event) => select(event.target.value)}>
              {photos.map((entry, i) => (
                <option key={entry.key} value={entry.key}>{i + 1}번 · {entry.file.name}</option>
              ))}
            </select>
          </label>
        )}
        <label className="field">
          추가 설명
          <input value={context} disabled={disabled} maxLength={1000}
            onChange={(event) => setContext(event.target.value)} />
        </label>
        <button type="button" ref={trigger} aria-haspopup="dialog" disabled={disabled || task.busy}
          onClick={() => {
            task.setError("");
            present({ photo, number, context, postType, title, content, revision: getSessionRevision() });
          }}>
          {photos.length === 1 ? "첫 사진" : number + "번 사진"}으로 초안 만들기
        </button>
        {task.busy && (
          <div className="draft-progress">
            <small role="status">AI 초안을 만들고 있어요. 입력 내용을 바꾸면 요청이 취소됩니다.</small>
            <button type="button" autoFocus onClick={request.cancel}>초안 생성 취소</button>
          </div>
        )}
        <Feedback task={task} reveal />
        {proposal && <DraftDialog proposal={proposal} accept={accept} cancel={dismiss} />}
      </div>
    </details>
  );
}
