import React, { useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { CornerLeftUp, Ellipsis, Reply, Trash2, UserRound } from "lucide-react";
import { canReplyTo, readReply, replyExcerpt } from "../services/chatReply";
import { Feedback, useTask } from "./common";
import { ChatReport } from "./chatReport";
import { CopyMessage } from "./copyMessage";
import "./messageActions.css";

// Wake only for an open menu, or when deletion is the row's last action.
function useDeleteOptions(watch, clockOffset, textDeadline, photoDeadline) {
  const [, tick] = React.useReducer(n => n + 1, 0);
  const now = Date.now() + clockOffset;
  const text = textDeadline != null && now <= textDeadline;
  const photo = photoDeadline != null && now <= photoDeadline;
  const next = Math.min(text ? textDeadline : Infinity, photo ? photoDeadline : Infinity);
  useLayoutEffect(() => {
    if (!watch) return;
    let timer;
    function check() {
      const left = next - (Date.now() + clockOffset);
      if (left < 0) tick();
      else if (Number.isFinite(left)) timer = setTimeout(check, Math.min(left + 1, 2147483647));
    }
    check();
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [next, watch, clockOffset]);
  return { text, photo };
}

function MessageMenu({ anchor, trigger, close, reply, copy, remove, removeText, profile, canReport, message }) {
  const { id } = message;
  const [choosing, choose] = useState(false);
  const mixed = !!(remove && removeText);
  const options = choosing && mixed;
  if (choosing && !mixed) choose(false);
  const panel = useRef(null);
  useLayoutEffect(() => {
    const menu = panel.current;
    const view = window.visualViewport;
    function position() {
      const x = view?.offsetLeft ?? 0, y = view?.offsetTop ?? 0;
      const width = view?.width ?? innerWidth, height = view?.height ?? innerHeight;
      menu.style.maxHeight = Math.max(1, height - 16) + "px";
      menu.style.maxWidth = Math.max(1, width - 16) + "px";
      menu.style.left = Math.max(x + 8, Math.min(anchor.x, x + width - menu.offsetWidth - 8)) + "px";
      const above = anchor.top - menu.offsetHeight - 4;
      const top = above >= y + 8 && (anchor.fromButton || anchor.y > y + height / 2)
        ? above : anchor.y;
      menu.style.top = Math.max(y + 8, Math.min(top, y + height - menu.offsetHeight - 8)) + "px";
    }
    function dismiss(event) {
      if (menu.contains(event.target) || trigger.current?.contains(event.target) ||
          menu.querySelector("dialog[open]")) return;
      close(event.type !== "focusin");
    }
    position();
    menu.querySelector("button").focus({ preventScroll: true });
    const observer = new ResizeObserver(position);
    observer.observe(menu);
    document.addEventListener("pointerdown", dismiss, true);
    document.addEventListener("focusin", dismiss, true);
    document.addEventListener("wheel", dismiss, { capture: true, passive: true });
    window.addEventListener("resize", position);
    view?.addEventListener("resize", position);
    view?.addEventListener("scroll", position);
    return () => {
      observer.disconnect();
      document.removeEventListener("pointerdown", dismiss, true);
      document.removeEventListener("focusin", dismiss, true);
      document.removeEventListener("wheel", dismiss, true);
      window.removeEventListener("resize", position);
      view?.removeEventListener("resize", position);
      view?.removeEventListener("scroll", position);
    };
  }, [anchor, trigger, close, options, !!remove, !!removeText]);

  function navigate(event) {
    if (event.target.closest("dialog")) return;
    const items = [...panel.current.querySelectorAll('[role="menuitem"]')];
    const index = items.indexOf(event.target);
    switch (event.key) {
      case "Tab": close(); return;
      case "Escape": if (options) choose(false); else close(); break;
      case "ArrowDown": items[(index + 1) % items.length].focus(); break;
      case "ArrowUp": items[(index + items.length - 1) % items.length].focus(); break;
      case "Home": items[0].focus(); break;
      case "End": items.at(-1).focus(); break;
      default: return;
    }
    event.preventDefault();
    event.stopPropagation();
  }

  return createPortal(
    <div className="message-menu" ref={panel} role="menu"
      aria-label={options ? "삭제할 항목 선택" : "메시지 메뉴"} onKeyDown={navigate}>
      {options ? <>
        <button role="menuitem" type="button" tabIndex={-1} onClick={removeText}>
          <Trash2 size={17} aria-hidden="true" /> 글만 삭제
        </button>
        <button role="menuitem" type="button" tabIndex={-1} onClick={remove}>
          <Trash2 size={17} aria-hidden="true" /> {message.additionalPhotos ? "묶음 사진만 삭제" : "사진만 삭제"}
        </button>
        <button role="menuitem" type="button" tabIndex={-1} onClick={() => choose(false)}>뒤로</button>
      </> : <>
        {reply && <button role="menuitem" type="button" tabIndex={-1} onClick={reply}>
          <Reply size={17} aria-hidden="true" /> 답장하기
        </button>}
        {copy && <CopyMessage id={id} text={copy} close={close} />}
        {profile && <button role="menuitem" type="button" tabIndex={-1} aria-haspopup="dialog" onClick={profile}>
          <UserRound size={17} aria-hidden="true" /> 프로필 보기
        </button>}
        {canReport && <ChatReport id={id} closeMenu={close} />}
        {(removeText || remove) && <button role="menuitem" type="button" tabIndex={-1}
          aria-haspopup={mixed ? "menu" : undefined}
          onClick={mixed ? () => choose(true) : removeText || remove}>
          <Trash2 size={17} aria-hidden="true" /> 삭제하기
        </button>}
      </>}
    </div>, document.body,
  );
}

export function MessageRow({ message, own, sender, continued, label, renderProfile, clockOffset,
  bubbleRef, meta, title, textLink, children, onReply, onJump, onRemove, onDeleteText }) {
  const [viewProfile, setViewProfile] = useState(false);
  const [anchor, setAnchor] = useState(null);
  const trigger = useRef(null);
  const deletion = useTask();
  const close = React.useCallback((restore = true) => {
    setAnchor(null);
    if (restore) trigger.current?.focus({ preventScroll: true });
  }, []);
  const id = message.id;
  const visible = title ?? message.text;
  const hasText = !message.contentDeletedAt && (!message.photo || !!message.caption);
  const parsed = hasText && title == null && readReply(visible);
  const hasPhoto = !!message.photo && !message.photo.deletedAt;
  const replyable = canReplyTo(message);
  const copy = hasText && (parsed?.body ?? visible);
  // A fully removed row keeps its existing inline link, without reopening a menu.
  const canReport = !own && !message.system && (hasText || hasPhoto);
  const otherActions = replyable || copy || renderProfile || canReport;
  const allowed = own && !deletion.busy;
  const options = useDeleteOptions(!!anchor || (own && hasPhoto && !otherActions), clockOffset,
    allowed && hasText ? message.textDeleteUntil : null,
    allowed && hasPhoto ? message.photoDeleteUntil : null);
  const hasMenu = !!(otherActions || options.text || options.photo);
  const open = anchor && hasMenu && anchor.text === message.text && anchor.revision === message.revision &&
    anchor.replyable === replyable;
  if (anchor && !open) setAnchor(null);
  function show(point) {
    const rect = trigger.current.getBoundingClientRect();
    setAnchor({ x: point?.clientX ?? rect.left, y: point?.clientY ?? rect.bottom,
      top: point?.clientY ?? rect.top, fromButton: !point,
      text: message.text, revision: message.revision, replyable });
  }
  function reply() {
    close();
    if (replyable) onReply(message, replyExcerpt(visible));
  }
  function confirmDeletion(deadline, question, action) {
    close();
    if (deadline == null || deletion.busy || !window.confirm(question)) return;
    if (Date.now() + clockOffset > deadline) {
      deletion.setError("삭제할 수 있는 시간이 지났어요.");
      return;
    }
    deletion.run(action);
  }
  function remove() {
    const question = message.additionalPhotos ? "묶음의 사진을 모두 삭제할까요?" : "이 사진을 삭제할까요?";
    if (options.photo) confirmDeletion(message.photoDeleteUntil, question + (hasText ? " 글은 남습니다." : ""), onRemove);
  }
  function removeText() {
    if (options.text) confirmDeletion(message.textDeleteUntil,
      hasPhoto ? "글만 삭제할까요? 사진은 남습니다." : "이 글을 삭제할까요?", onDeleteText);
  }
  return (
    <div role="group" aria-label={label}
      className={"msg" + (own ? " mine" : "") + (continued ? " continued" : "")}>
      {sender}
      <div className="bubble" tabIndex={-1} id={"message-" + id} ref={bubbleRef}
        onContextMenu={event => {
          if (!hasMenu || !event.currentTarget.contains(event.target)) return;
          event.preventDefault();
          show(event.clientX || event.clientY ? event : null);
        }}>
        {children}
        {message.photo?.deletedAt && hasText && <div className="removed-part">삭제된 사진</div>}
        {message.contentDeletedAt && hasPhoto && <div className="removed-part">삭제된 글</div>}
        {(!hasPhoto || hasText) && (textLink || (parsed
          ? <>
              {message.replyToMessageId ? (
                <blockquote className="linked-quote">
                  <button type="button" onClick={event => onJump(message, event.currentTarget)}
                    aria-label={"원문으로 이동 · " + parsed.quote}>
                    <CornerLeftUp size={15} aria-hidden="true" />
                    <span dir="auto">{parsed.quote}</span>
                  </button>
                </blockquote>
              ) : (
                <blockquote dir="auto" title="원문 정보가 없는 이전 답장입니다.">
                  {parsed.quote}<small>이전 답장 · 원문 연결 없음</small>
                </blockquote>
              )}
              {parsed.body}
            </>
          : visible))}
      </div>
      <div className="msgmeta">
        {meta}
        {hasMenu && <span className="message-tools">
          <button ref={trigger} type="button" aria-label="메시지 메뉴" aria-haspopup="menu"
            aria-describedby={"message-" + id} aria-expanded={!!open}
            onClick={() => open ? close() : show()}
            onKeyDown={event => {
              if (event.key === "ContextMenu" || event.key === "ArrowDown" ||
                  (event.shiftKey && event.key === "F10")) {
                event.preventDefault();
                show();
              }
            }}>
            <Ellipsis size={17} aria-hidden="true" />
          </button>
          {replyable && <button type="button" tabIndex={-1} aria-label="답장하기" title="답장하기"
            aria-describedby={"message-" + id} onClick={reply}>
            <Reply size={16} aria-hidden="true" />
          </button>}
        </span>}
        {deletion.busy && <span role="status">삭제 중…</span>}
        <Feedback task={deletion} />
        {open && <MessageMenu anchor={anchor} trigger={trigger} close={close} message={message}
          reply={replyable ? reply : null} copy={copy} canReport={canReport}
          removeText={options.text ? removeText : null}
          profile={renderProfile && (() => { close(); setViewProfile(true); })}
          remove={options.photo ? remove : null} />}
        {viewProfile && renderProfile && renderProfile(() => setViewProfile(false))}
      </div>
    </div>
  );
}
