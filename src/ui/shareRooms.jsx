import React, { useLayoutEffect, useRef, useState } from "react";
import { Chat } from "../data";
import { roomOptions } from "../services/chatLabels";
import { getSession, getSessionRevision } from "../services/session";
import { Empty, Field, Form, useRequestScope } from "./common";

export async function deliver(targets, content, keys, view) {
  const session = getSession();
  const sent = [];
  let error;
  for (const room of targets) {
    if (view.aborted || !session || getSessionRevision() !== session.revision) break;
    const attempt = JSON.stringify([room.id, content]);
    try {
      await Chat.createChatMessage({
        conversationId: room.id, content, requestId: keys.get(attempt), accessToken: session.accessToken,
      });
      keys.confirm(attempt);
      sent.push(room);
    } catch (failure) {
      error = failure;
      if ([401, 403, 429].includes(failure.status)) break;
    }
  }
  return { sent, error, closed: view.aborted };
}

function pageOf(first) {
  return { rooms: new Map(first.content.map(room => [room.id, room])), next: first.hasNext ? 1 : null };
}

export function ShareRooms({ first, open, ready, share, children }) {
  const [list, setList] = useState(() => pageOf(first));
  const [choice, choose] = useState("");
  const [added, setAdded] = useState([]);
  const [confirmed, setConfirmed] = useState([]);
  const selector = useRef(null);
  const moreButton = useRef(null);
  const refocus = useRef(false);
  const available = useRef(list.rooms);
  const more = useRequestScope();
  useLayoutEffect(() => {
    available.current = list.rooms;
    if (!refocus.current || list.busy) return;
    refocus.current = false;
    if (document.activeElement !== document.body) return;
    if (list.error) moreButton.current?.focus();
    else selector.current?.querySelector("select")?.focus();
  }, [list]);
  useLayoutEffect(() => {
    more.cancel();
    if (!open) {
      setConfirmed([]);
      refocus.current = false;
      return;
    }
    const next = pageOf(first);
    setList(next);
    choose(id => next.rooms.has(id) ? id : "");
    setAdded(ids => ids.filter(id => next.rooms.has(id)));
  }, [first, open]);

  async function loadMore() {
    if (list.busy || list.next == null || !ready) return;
    refocus.current = document.activeElement === moreButton.current;
    const signal = more.start();
    setList({ ...list, busy: true, error: null });
    try {
      const page = await Chat.fetchConversationPage({ page: list.next, signal });
      if (signal.aborted) return;
      const rooms = new Map(list.rooms);
      for (const room of page.content) rooms.set(room.id, room);
      if (page.hasNext && rooms.size === list.rooms.size)
        throw Error("목록이 반복돼요. 대화방을 다시 불러와 주세요.");
      setList({ rooms, next: page.hasNext ? page.page + 1 : null });
    } catch (error) {
      if (signal.aborted) return;
      if ([401, 403].includes(error.status)) {
        setList({ rooms: new Map(), error, next: null });
        choose("");
        setAdded([]);
      } else setList({ ...list, error });
    }
  }

  const options = roomOptions([...list.rooms.values()]);
  const labels = new Map(options);
  const selected = choice ? [...added, choice] : added;
  const multiple = added.length > 0;
  const excluded = new Set([...confirmed, ...added]);
  const choices = options.filter(([id]) => !excluded.has(id));
  const empty = !list.rooms.size && list.next == null;
  function change(ids) {
    setAdded(ids);
    selector.current?.querySelector("select")?.focus();
  }
  async function submit() {
    if (!ready || list.busy || !selected.length) return;
    const targets = selected.map(id => list.rooms.get(id));
    if (targets.some(room => !room)) throw Error("공유할 대화방을 다시 확인해주세요.");
    const { sent, error, closed } = await share(targets, multiple);
    const completed = new Set(sent.map(room => room.id));
    const remaining = selected.filter(id => !completed.has(id));
    if (multiple) {
      setAdded(remaining.filter(id => available.current.has(id)));
      choose("");
      if (!closed) setConfirmed(ids => [...ids, ...completed]);
    } else if (sent.length) choose("");
    if (remaining.length) {
      if (!multiple && error) throw error;
      throw Error(remaining.length + "개 대화방에 공유를 확인하지 못했어요. 남은 대화방만 다시 시도해주세요.");
    }
  }

  return (
    <>
      {ready && ![401, 403].includes(list.error?.status) && children}
      {list.error && <p role="alert">{list.error.message}</p>}
      {empty && !list.error && <Empty>공유할 대화방이 없어요.</Empty>}
      {!empty && (choices.length > 0 || multiple || list.next != null) && (
        <Form label={selected.length > 1 ? selected.length + "개 대화방에 공유" : "채팅으로 공유"}
          disabled={!ready || list.busy} onSave={submit}>
          {added.map(id => (
            <div className="actions" key={id}>
              <strong>{labels.get(id)}</strong>
              <button type="button" aria-label={labels.get(id) + " 선택 해제"}
                onClick={() => change(added.filter(value => value !== id))}>빼기</button>
            </div>
          ))}
          <div ref={selector}>
            <Field name="room" label="공유할 대화방" controlled value={choice} optional={multiple}
              options={[["", "대화방 선택"], ...choices]}
              onChange={event => choose(event.target.value)} />
          </div>
          {choice && (
            <small><strong>{labels.get(choice)}</strong> 대화방에 이 글의 링크를 보냅니다.</small>
          )}
          <div className="actions">
            <button type="button" disabled={!choice} onClick={() => {
              change(selected);
              choose("");
            }}>대화방 추가</button>
            {list.next != null && (
              <button type="button" ref={moreButton} onClick={loadMore}>
                {list.busy ? "불러오는 중…" : list.error ? "다시 불러오기" : "대화방 더 보기"}
              </button>
            )}
          </div>
        </Form>
      )}
    </>
  );
}
