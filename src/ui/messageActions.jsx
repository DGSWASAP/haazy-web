import React, { useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Ellipsis, Reply, Trash2, UserRound } from "lucide-react";
import { readReply, replyExcerpt } from "../services/chatReply";
import { Feedback, useTask } from "./common";
import { CopyMessage } from "./copyMessage";
import "./messageActions.css";

// Only open menus need timers. Recheck the absolute deadline on wake-up
// (including after a suspended tab or a clock correction).
function DeleteAction({ deadline, clockOffset, remove, children }) {
  const item = useRef(null);
  const [expired, setExpired] = useState(() => Date.now() + clockOffset > deadline);
  useLayoutEffect(() => {
    let timer;
    function check() {
      clearTimeout(timer);
      const left = deadline - (Date.now() + clockOffset);
      if (left < 0 && item.current && document.activeElement === item.current)
        item.current.closest('[role="menu"]').querySelector("button").focus({ preventScroll: true });
      setExpired(left < 0);
      if (left >= 0) timer = setTimeout(check, Math.min(left + 1, 2147483647));
    }
    check();
    document.addEventListener("visibilitychange", check);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, [deadline, clockOffset]);
  if (expired) return null;
  return <button ref={item} role="menuitem" type="button" tabIndex={-1} onClick={remove}>
    <Trash2 size={17} aria-hidden="true" /> {children}
  </button>;
}

function MessageMenu({ anchor, trigger, close, reply, copy, remove, removeText, profile, message, clockOffset }) {
  const { id, textDeleteUntil, photoDeleteUntil } = message;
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
  }, [anchor, trigger, close]);

  function navigate(event) {
    if (event.target.closest("dialog")) return;
    const items = [...panel.current.querySelectorAll('[role="menuitem"]')];
    const index = items.indexOf(event.target);
    switch (event.key) {
      case "Tab": close(); return;
      case "Escape": close(); break;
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
    <div className="message-menu" ref={panel} role="menu" aria-label="메시지 메뉴" onKeyDown={navigate}>
      <button role="menuitem" type="button" tabIndex={-1} onClick={reply}>
        <Reply size={17} aria-hidden="true" /> 답장하기
      </button>
      {copy && <CopyMessage id={id} text={copy} close={close} />}
      {profile && <button role="menuitem" type="button" tabIndex={-1} aria-haspopup="dialog" onClick={profile}>
        <UserRound size={17} aria-hidden="true" /> 프로필 보기
      </button>}
      {removeText && textDeleteUntil != null &&
        <DeleteAction deadline={textDeleteUntil} clockOffset={clockOffset} remove={removeText}>글 삭제</DeleteAction>}
      {remove && photoDeleteUntil != null &&
        <DeleteAction deadline={photoDeleteUntil} clockOffset={clockOffset} remove={remove}>사진 삭제</DeleteAction>}
    </div>, document.body,
  );
}

export function MessageRow({ message, own, sender, continued, label, renderProfile, clockOffset,
  bubbleRef, meta, title, textLink, children, onReply, onRemove, onDeleteText }) {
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
  const canRemove = own && message.photo && !message.photo.deletedAt;
  const open = anchor && anchor.text === message.text && anchor.revision === message.revision;
  if (anchor && !open) setAnchor(null);
  function show(point) {
    const rect = trigger.current.getBoundingClientRect();
    setAnchor({ x: point?.clientX ?? rect.left, y: point?.clientY ?? rect.bottom,
      top: point?.clientY ?? rect.top, fromButton: !point,
      text: message.text, revision: message.revision });
  }
  function reply() {
    close();
    onReply(replyExcerpt(visible));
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
    if (canRemove) confirmDeletion(message.photoDeleteUntil, question, onRemove);
  }
  function removeText() {
    if (own && hasText) confirmDeletion(message.textDeleteUntil, "이 글을 삭제할까요?", onDeleteText);
  }
  return (
    <div role="group" aria-label={label}
      className={"msg" + (own ? " mine" : "") + (continued ? " continued" : "")}>
      {sender}
      <div className="bubble" id={"message-" + id} ref={bubbleRef}
        onContextMenu={event => {
          if (!event.currentTarget.contains(event.target)) return;
          event.preventDefault();
          show(event.clientX || event.clientY ? event : null);
        }}>
        {children}
        {message.photo?.deletedAt && (message.caption || message.contentDeletedAt) && <div>삭제된 사진</div>}
        {(!children || message.caption || message.contentDeletedAt) && (textLink || (parsed
          ? <><blockquote dir="auto">{parsed.quote}</blockquote>{parsed.body}</>
          : visible))}
      </div>
      <div className="msgmeta">
        {meta}
        <span className="message-tools">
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
          <button type="button" tabIndex={-1} aria-label="답장하기" title="답장하기"
            aria-describedby={"message-" + id} onClick={reply}>
            <Reply size={16} aria-hidden="true" />
          </button>
        </span>
        {deletion.busy && <span role="status">삭제 중…</span>}
        <Feedback task={deletion} />
        {open && <MessageMenu anchor={anchor} trigger={trigger} close={close} message={message}
          reply={reply} copy={hasText && (parsed?.body ?? visible)}
          removeText={own && hasText && !deletion.busy ? removeText : null}
          clockOffset={clockOffset}
          profile={renderProfile && (() => { close(); setViewProfile(true); })}
          remove={canRemove && !deletion.busy ? remove : null} />}
        {viewProfile && renderProfile && renderProfile(() => setViewProfile(false))}
      </div>
    </div>
  );
}
